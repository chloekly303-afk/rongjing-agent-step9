"""本地线索 / 询盘存储。

- 独立站表单通过工作台父页面调用 `POST /api/leads` 后写入本地 JSON；
- 文件采用与长期记忆相同的「候选副本 + fsync + 原子替换」写入方式；
- 不依赖数据库、外部服务或第三方 Key，适合单机演示与小团队试用；
- 线上请把数据文件放在持久化卷，并配置访问口令 / 反向代理访问控制。
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class LeadStore:
    """线程安全的本地 JSON 线索库。"""

    MAX_LEADS = 500

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self._data = self._load()

    def _empty(self) -> dict[str, Any]:
        return {"schema_version": 1, "updated_at": None, "leads": []}

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty()
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            if not isinstance(loaded, dict) or not isinstance(loaded.get("leads"), list):
                raise ValueError("leads 数据格式非法")
            return {
                "schema_version": int(loaded.get("schema_version") or 1),
                "updated_at": loaded.get("updated_at"),
                "leads": [dict(item) for item in loaded.get("leads", []) if isinstance(item, dict)],
            }
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            # 损坏时保留证据，不阻塞独立站继续收集新线索。
            backup = self.path.with_name(
                f"{self.path.stem}.corrupt-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
            )
            try:
                self.path.replace(backup)
            except OSError:
                pass
            return self._empty()

    def _write_candidate(self, candidate: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            prefix=f"{self.path.name}.", suffix=".tmp", dir=str(self.path.parent)
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(candidate, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def add(self, lead: dict[str, Any]) -> dict[str, Any]:
        """追加一条线索并原子写盘，返回完整记录。"""

        with self._lock:
            candidate = copy.deepcopy(self._data)
            record = dict(lead)
            record["id"] = f"lead_{uuid4().hex[:12]}"
            record["created_at"] = _utc_now()
            candidate["leads"].append(record)
            if len(candidate["leads"]) > self.MAX_LEADS:
                candidate["leads"] = candidate["leads"][-self.MAX_LEADS :]
            candidate["updated_at"] = _utc_now()
            self._write_candidate(candidate)
            self._data = candidate
            return copy.deepcopy(record)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "count": len(self._data.get("leads", [])),
                "updated_at": self._data.get("updated_at"),
                "storage_path": str(self.path),
            }
