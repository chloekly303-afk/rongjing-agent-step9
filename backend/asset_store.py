"""本地品牌 / 产品图片素材存储。

安全约束：
- 只接受 PNG / JPEG / WebP，并同时校验 MIME 与文件魔数；不接受 SVG（可执行脚本）；
- base64 解码后限制 4 MB；文件名随机化，原始文件名仅用于展示；
- 文件落在 `UPLOADS_DIR`，通过 `/api/assets/{id}` 读取，不暴露任意文件路径；
- 元数据清单原子写盘，便于工作台重新加载与选择已上传素材。
"""

from __future__ import annotations

import base64
import binascii
import copy
import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

MAX_BYTES = 4 * 1024 * 1024
MAX_DOC_BYTES = 6 * 1024 * 1024
MIME_EXTENSIONS = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/webp": "webp",
    "application/pdf": "pdf",
    "text/plain": "txt",
    "text/markdown": "md",
}
_IMAGE_KINDS = {"logo", "product"}
_KIND_LABELS = {
    "logo": "品牌 Logo",
    "product": "产品实拍图",
    "manual": "产品说明书",
    "test_report": "检测报告",
    "certificate": "认证文件",
    "brand": "品牌资料",
    "quotation": "报价文件",
    "other": "其他附件",
}
_ASSET_ID_RE = re.compile(r"^asset_[a-f0-9]{12}$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _clean_filename(value: str) -> str:
    name = Path(str(value or "")).name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return (name or "image")[:120]


def _detect_kind(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _detect_document(data: bytes) -> str | None:
    """Detect safe PDF / plain-text documents. SVG & executable content are rejected."""
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    head = data[:2048].lstrip()
    if head[:5].lower() == b"<svg" or b"<script" in data[:4096].lower():
        return None
    if b"\x00" in data[:1024]:
        return None
    try:
        data.decode("utf-8")
        return "text/plain"
    except UnicodeDecodeError:
        return None


class AssetStore:
    """线程安全的图片素材库（文件 + JSON 清单）。"""

    def __init__(self, uploads_dir: Path, manifest_path: Path) -> None:
        self.uploads_dir = Path(uploads_dir)
        self.manifest_path = Path(manifest_path)
        self._lock = threading.RLock()
        self._data = self._load()

    def _empty(self) -> dict[str, Any]:
        return {"schema_version": 1, "updated_at": None, "assets": []}

    def _load(self) -> dict[str, Any]:
        if not self.manifest_path.exists():
            return self._empty()
        try:
            with self.manifest_path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict) or not isinstance(loaded.get("assets"), list):
                raise ValueError("assets 清单格式非法")
            return {
                "schema_version": int(loaded.get("schema_version") or 1),
                "updated_at": loaded.get("updated_at"),
                "assets": [dict(item) for item in loaded.get("assets", []) if isinstance(item, dict)],
            }
        except (OSError, json.JSONDecodeError, ValueError):
            backup = self.manifest_path.with_name(
                f"{self.manifest_path.stem}.corrupt-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
            )
            try:
                self.manifest_path.replace(backup)
            except OSError:
                pass
            return self._empty()

    def _write_candidate(self, candidate: dict[str, Any]) -> None:
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f"{self.manifest_path.name}.", suffix=".tmp", dir=str(self.manifest_path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(candidate, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.manifest_path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def add(self, *, kind: str, filename: str, mime: str, data_base64: str) -> dict[str, Any]:
        if kind not in _KIND_LABELS:
            raise ValueError("kind 只支持 logo / product / manual / test_report / certificate / brand / quotation / other")
        normalized_mime = str(mime or "").strip().lower()
        if normalized_mime not in MIME_EXTENSIONS:
            raise ValueError("仅支持 PNG / JPEG / WebP 图片，或 PDF / TXT / Markdown 文档")
        is_image = kind in _IMAGE_KINDS
        allowed_mimes = {"image/png", "image/jpeg", "image/jpg", "image/webp"} if is_image else {
            "application/pdf",
            "text/plain",
            "text/markdown",
            "image/png",
            "image/jpeg",
            "image/jpg",
            "image/webp",
        }
        if normalized_mime not in allowed_mimes:
            raise ValueError("图片素材仅支持 PNG / JPEG / WebP；文档类资料支持 PDF / TXT / Markdown")
        raw = str(data_base64 or "").strip()
        if raw.startswith("data:"):
            _, _, raw = raw.partition(",")
        raw = "".join(raw.split())
        if not raw:
            raise ValueError("图片内容为空")
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("图片 base64 内容非法") from exc
        limit = MAX_BYTES if is_image else MAX_DOC_BYTES
        if len(data) > limit:
            raise ValueError("图片不能超过 4 MB" if is_image else "文档不能超过 6 MB")
        if is_image:
            detected = _detect_kind(data)
            if detected is None:
                raise ValueError("图片文件头不是受支持的 PNG / JPEG / WebP")
        elif normalized_mime == "application/pdf":
            detected = _detect_document(data)
            if detected != "application/pdf":
                raise ValueError("PDF 文件头校验失败")
        elif normalized_mime in {"text/plain", "text/markdown"}:
            detected = _detect_document(data)
            if detected != "text/plain":
                raise ValueError("文本 / Markdown 文档校验失败（不接受 SVG 或脚本内容）")
        else:
            detected = _detect_kind(data)
            if detected is None:
                raise ValueError("图片文件头不是受支持的 PNG / JPEG / WebP")
        ext = MIME_EXTENSIONS[normalized_mime]
        if is_image and MIME_EXTENSIONS[detected] != ext:
            raise ValueError("MIME 与图片真实格式不一致")
        record_mime = detected if is_image else normalized_mime
        asset_id = f"asset_{uuid4().hex[:12]}"
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        target = self.uploads_dir / f"{asset_id}.{ext}"
        with self._lock:
            candidate = copy.deepcopy(self._data)
            try:
                with target.open("wb") as handle:
                    handle.write(data)
                    handle.flush()
                    os.fsync(handle.fileno())
                record = {
                    "id": asset_id,
                    "kind": kind,
                    "kind_label": _KIND_LABELS[kind],
                    "filename": _clean_filename(filename),
                    "mime": record_mime,
                    "size": len(data),
                    "url": f"/api/assets/{asset_id}",
                    "verification_status": "visual_asset" if is_image else "pending_human_review",
                    "verification_label": "视觉素材（不作证据）" if is_image else "待人工核验（上传不等于认证通过）",
                    "evidence_role": "material" if is_image else "document_candidate",
                    "source": "local_upload",
                    "created_at": _utc_now(),
                }
                candidate["assets"].append(record)
                candidate["updated_at"] = _utc_now()
                self._write_candidate(candidate)
            except Exception:
                try:
                    target.unlink(missing_ok=True)
                except OSError:
                    pass
                raise
            self._data = candidate
            return copy.deepcopy(record)

    def list(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def get(self, asset_id: str) -> tuple[dict[str, Any], Path] | None:
        if not _ASSET_ID_RE.fullmatch(str(asset_id or "")):
            return None
        with self._lock:
            record = next(
                (copy.deepcopy(item) for item in self._data.get("assets", []) if item.get("id") == asset_id),
                None,
            )
        if record is None:
            return None
        ext = MIME_EXTENSIONS.get(str(record.get("mime") or ""), "")
        path = (self.uploads_dir / f"{asset_id}.{ext}").resolve()
        try:
            path.relative_to(self.uploads_dir.resolve())
        except ValueError:
            return None
        if not path.is_file():
            return None
        return record, path

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "count": len(self._data.get("assets", [])),
                "updated_at": self._data.get("updated_at"),
                "uploads_dir": str(self.uploads_dir),
            }
