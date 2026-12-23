"""OPC 长期记忆引擎。

记录四类会跨次运行复用的信息：
- brand_genome：品牌基因与表达底线
- market_preferences：目标市场偏好、定价纪律与渠道打法
- pitfalls：历史踩坑（例如被合规官驳回的原因）
- winning_strategies：被验证过的高转化策略
- interaction_history：每次工作流的复盘摘要

采用“候选副本 → 原子落盘 → 替换内存”的写策略，避免写到一半损坏 JSON；
线程锁保证同一进程内多个并发 SSE 请求不会互相覆盖。
"""

from __future__ import annotations

import copy
import json
import logging
import os
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from ..config import DEFAULT_MEMORY_DB_PATH, DEFAULT_MEMORY_SEED_PATH
from ..schemas import MemorySnapshot

logger = logging.getLogger(__name__)

MAX_INTERACTIONS = 20
MAX_PITFALLS = 15
MAX_STRATEGIES = 15

DEFAULT_MEMORY: dict[str, Any] = {
    "schema_version": 1,
    "owner": "One-Person Company (OPC) · 融境智航——全球跨境 OPC 智能决策与执行平台",
    "updated_at": None,
    "brand_genome": {
        "brand_name": "融境智航——全球跨境 OPC 智能决策与执行平台",
        "brand_promise": "用可验证的产品力与透明的跨境算账，替代低价内卷。",
        "voice": ["具体", "克制", "用数据说话"],
        "non_negotiables": ["不做未经证实的绝对化宣称", "所有报价可追溯至计算明细"],
    },
    "market_preferences": {
        "priority_markets": [],
        "pricing_policy": {
            "target_net_margin": 0.30,
            "floor_net_margin": 0.18,
        },
        "compliance_red_lines": [],
        "channel_dna": {},
    },
    "pitfalls": [],
    "winning_strategies": [],
    "interaction_history": [],
}


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _normalise_record(raw: Any) -> dict[str, Any]:
    """用 Pydantic 强类型契约校验长期记忆，并转成可落盘的 JSON 字典。"""
    if not isinstance(raw, dict):
        raise ValueError("长期记忆数据必须是 JSON 对象")
    return MemorySnapshot.model_validate(raw).model_dump(mode="json")


class LongTermMemory:
    def __init__(
        self,
        path: str | Path | None = None,
        seed_path: str | Path | None = None,
    ) -> None:
        self.path = Path(path) if path is not None else DEFAULT_MEMORY_DB_PATH
        self.seed_path = Path(seed_path) if seed_path is not None else DEFAULT_MEMORY_SEED_PATH
        self._lock = threading.RLock()
        self.recovery_info: dict[str, Any] | None = None
        self._seed = self._load_seed()
        self._data: dict[str, Any] = self._load()

    # ------------------------------------------------------------------
    # 读写底层
    # ------------------------------------------------------------------
    def _load_seed(self) -> dict[str, Any]:
        """读取仓库内的人工种子快照（用于 reset 与损坏自动重建）。"""

        if self.seed_path.exists():
            try:
                with self.seed_path.open("r", encoding="utf-8") as handle:
                    return _normalise_record(json.load(handle))
            except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
                logger.error("初始种子读取/校验失败：%s (%s)", self.seed_path, exc)
        else:
            logger.warning("初始种子文件不存在：%s", self.seed_path)
        return _normalise_record(copy.deepcopy(DEFAULT_MEMORY))

    def _fresh_seed(self) -> dict[str, Any]:
        seed = copy.deepcopy(self._seed)
        seed["updated_at"] = _iso_now()
        return _normalise_record(seed)

    def _backup_corrupt_file(self) -> str | None:
        if not self.path.exists():
            return None
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = self.path.with_name(
            f"{self.path.stem}.corrupt-{stamp}-{uuid4().hex[:4]}{self.path.suffix or '.json'}"
        )
        try:
            shutil.copy2(self.path, backup)
            return str(backup)
        except OSError as exc:
            logger.warning("损坏记忆文件备份失败：%s (%s)", self.path, exc)
            return None

    def _rebuild_from_seed(self, *, reason: str, detail: str) -> dict[str, Any]:
        seed = self._fresh_seed()
        backup = self._backup_corrupt_file()
        write_note = "ok"
        try:
            self._write_candidate(seed)
        except Exception as exc:  # noqa: BLE001 - 初始化不应因落盘失败而崩溃
            write_note = f"write_failed: {type(exc).__name__}"
            logger.exception("自动重建长期记忆文件失败：%s", self.path)
        self.recovery_info = {
            "recovered": True,
            "reason": reason,
            "detail": detail[:300],
            "backup_path": backup,
            "rebuilt_at": _iso_now(),
            "write": write_note,
        }
        logger.warning(
            "长期记忆已自动重建为初始种子（reason=%s, backup=%s, write=%s）",
            reason,
            backup,
            write_note,
        )
        return seed

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            logger.warning("长期记忆文件不存在，自动写入初始种子：%s", self.path)
            return self._rebuild_from_seed(reason="missing", detail="长期记忆文件不存在")
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                loaded = json.load(handle)
            return _normalise_record(loaded)
        except json.JSONDecodeError as exc:
            logger.error("长期记忆 JSON 解析失败，自动重建初始种子：%s (%s)", self.path, exc)
            return self._rebuild_from_seed(
                reason="invalid_json",
                detail=f"JSONDecodeError: {exc}",
            )
        except ValidationError as exc:
            logger.error("长期记忆结构校验失败，自动重建初始种子：%s (%s)", self.path, exc)
            return self._rebuild_from_seed(
                reason="invalid_schema",
                detail=f"ValidationError: {exc}",
            )
        except (OSError, ValueError) as exc:
            logger.error("长期记忆读取失败，自动重建初始种子：%s (%s)", self.path, exc)
            return self._rebuild_from_seed(
                reason="unreadable",
                detail=f"{type(exc).__name__}: {exc}",
            )

    def reset_to_seed(self) -> dict[str, Any]:
        """恢复初始演示记忆（原子写盘），用于录屏 / 评审前一键重置。"""

        with self._lock:
            seed = self._fresh_seed()
            self._write_candidate(seed)
            self._data = seed
            self.recovery_info = None
            logger.info("长期记忆已重置为初始种子：%s", self.path)
            return copy.deepcopy(seed)

    # ------------------------------------------------------------------
    # Step 9 · user edits / archive / delete on memory assets
    # ------------------------------------------------------------------
    _EDITABLE_SECTIONS = ("pitfalls", "winning_strategies")
    _PATCH_FIELDS = {"lesson", "category", "market", "tags", "reuse_advice", "valid_until", "archived"}

    def update_item(self, section: str, item_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        """Edit one pitfall/strategy; keeps provenance fields intact. Raises KeyError when missing."""
        if section not in self._EDITABLE_SECTIONS:
            raise ValueError("section 只支持 pitfalls / winning_strategies")
        with self._lock:
            candidate = copy.deepcopy(self._data)
            target = None
            for item in candidate.get(section, []):
                if str(item.get("id")) == str(item_id):
                    target = item
                    break
            if target is None:
                raise KeyError("记忆条目不存在")
            for key, value in (patch or {}).items():
                if key not in self._PATCH_FIELDS or value is None:
                    continue
                if key == "tags":
                    target["tags"] = [str(tag).strip()[:40] for tag in list(value)[:20] if str(tag).strip()]
                elif key == "archived":
                    target["archived"] = bool(value)
                else:
                    target[key] = str(value)[:2000]
            target["edited_at"] = _iso_now()
            target["edited_by"] = "human"
            target["trust_status"] = str(target.get("trust_status") or "human_edited")
            candidate["updated_at"] = _iso_now()
            self._write_candidate(_normalise_record(candidate))
            self._data = _normalise_record(candidate)
            return copy.deepcopy(target)

    def delete_item(self, section: str, item_id: str) -> bool:
        if section not in self._EDITABLE_SECTIONS:
            raise ValueError("section 只支持 pitfalls / winning_strategies")
        with self._lock:
            candidate = copy.deepcopy(self._data)
            before = len(candidate.get(section, []))
            candidate[section] = [i for i in candidate.get(section, []) if str(i.get("id")) != str(item_id)]
            if len(candidate[section]) == before:
                return False
            candidate["updated_at"] = _iso_now()
            self._write_candidate(_normalise_record(candidate))
            self._data = _normalise_record(candidate)
            return True

    def find_item(self, section: str, item_id: str) -> dict[str, Any] | None:
        if section not in self._EDITABLE_SECTIONS:
            return None
        with self._lock:
            for item in self._data.get(section, []):
                if str(item.get("id")) == str(item_id):
                    return copy.deepcopy(item)
        return None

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

    # ------------------------------------------------------------------
    # 对外：快照、统计、提示词上下文
    # ------------------------------------------------------------------
    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            brand = self._data.get("brand_genome", {})
            preferences = self._data.get("market_preferences", {})
            return {
                "pitfalls": len(self._data.get("pitfalls", [])),
                "winning_strategies": len(self._data.get("winning_strategies", [])),
                "interaction_history": len(self._data.get("interaction_history", [])),
                "priority_markets": len(preferences.get("priority_markets", [])),
                "brand_name": brand.get("brand_name", ""),
                "updated_at": self._data.get("updated_at"),
                "storage_path": str(self.path),
                "recovered": bool(self.recovery_info),
                "recovery": copy.deepcopy(self.recovery_info) if self.recovery_info else None,
            }

    def context_summary(self, max_chars: int = 2200) -> str:
        """把长期记忆压缩成 Agent 可复用的提示词上下文。"""
        data = self.snapshot()
        brand = data.get("brand_genome", {}) or {}
        prefs = data.get("market_preferences", {}) or {}
        lines: list[str] = []

        lines.append("【品牌基因】")
        for label, key in (
            ("品牌主张", "brand_promise"),
            ("品牌声音", "voice"),
            ("品牌底线", "non_negotiables"),
        ):
            value = brand.get(key)
            if value:
                lines.append(f"- {label}：{self._stringify(value)}")

        lines.append("【市场偏好与定价纪律】")
        markets = prefs.get("priority_markets")
        if isinstance(markets, list) and markets:
            for item in markets:
                if not isinstance(item, dict):
                    continue
                country = item.get("country") or item.get("market") or "未知市场"
                reason = item.get("reason") or item.get("rationale") or ""
                lines.append(f"- 优先市场：{country}（{reason}）")
        pricing = prefs.get("pricing_policy")
        if isinstance(pricing, dict) and pricing:
            lines.append(f"- 定价纪律：{self._stringify(pricing)}")
        channel_dna = prefs.get("channel_dna")
        if isinstance(channel_dna, dict):
            for channel, description in channel_dna.items():
                lines.append(f"- 渠道 {channel}：{description}")
        red_lines = prefs.get("compliance_red_lines")
        if isinstance(red_lines, list) and red_lines:
            lines.append(f"- 合规红线：{'；'.join(str(item) for item in red_lines)}")

        pitfalls = data.get("pitfalls", []) or []
        if pitfalls:
            lines.append("【历史踩坑】")
            for item in pitfalls[-5:]:
                if not isinstance(item, dict):
                    continue
                market = item.get("market", "通用")
                category = item.get("category", "通用")
                lines.append(f"- [{market}/{category}] {item.get('lesson', '')}")
        strategies = data.get("winning_strategies", []) or []
        if strategies:
            lines.append("【已验证策略】")
            for item in strategies[-5:]:
                if not isinstance(item, dict):
                    continue
                lines.append(f"- {item.get('lesson', item.get('strategy', ''))}")

        summary = "\n".join(lines).strip() or "（长期记忆为空）"
        if len(summary) > max_chars:
            summary = summary[: max_chars - 1].rstrip() + "…"
        return summary

    @staticmethod
    def _stringify(value: Any) -> str:
        if isinstance(value, (list, tuple)):
            return "；".join(str(item) for item in value)
        if isinstance(value, dict):
            return "；".join(f"{key}={val}" for key, val in value.items())
        return str(value)

    # ------------------------------------------------------------------
    # 写入：复盘记录、踩坑、策略
    # ------------------------------------------------------------------
    def record_episode(
        self,
        episode: dict[str, Any],
        *,
        pitfalls: list[dict[str, Any]] | None = None,
        strategies: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if not isinstance(episode, dict):
            raise TypeError("episode 必须是字典")
        if pitfalls is not None and not isinstance(pitfalls, list):
            raise TypeError("pitfalls 必须是列表")
        if strategies is not None and not isinstance(strategies, list):
            raise TypeError("strategies 必须是列表")

        with self._lock:
            candidate = copy.deepcopy(self._data)
            now = _iso_now()

            stored_episode = copy.deepcopy(episode)
            stored_episode.setdefault("id", f"episode-{uuid4().hex[:12]}")
            stored_episode.setdefault("recorded_at", now)
            history = candidate.setdefault("interaction_history", [])
            if not isinstance(history, list):
                history = []
                candidate["interaction_history"] = history
            history.append(stored_episode)
            if len(history) > MAX_INTERACTIONS:
                del history[: len(history) - MAX_INTERACTIONS]

            added_pitfalls = self._upsert_learnings(
                candidate, "pitfalls", pitfalls or [], limit=MAX_PITFALLS, key="lesson"
            )
            added_strategies = self._upsert_learnings(
                candidate, "winning_strategies", strategies or [], limit=MAX_STRATEGIES, key="lesson"
            )

            candidate["updated_at"] = now
            normalised = _normalise_record(candidate)
            self._write_candidate(normalised)
            self._data = normalised

            return {
                "recorded": True,
                "episode_id": stored_episode.get("id"),
                "new_pitfalls": added_pitfalls,
                "new_strategies": added_strategies,
                "stats": {
                    "interaction_history": len(normalised.get("interaction_history", [])),
                    "pitfalls": len(normalised.get("pitfalls", [])),
                    "winning_strategies": len(normalised.get("winning_strategies", [])),
                },
            }

    @staticmethod
    def _upsert_learnings(
        candidate: dict[str, Any],
        section: str,
        incoming: list[Any],
        *,
        limit: int,
        key: str,
    ) -> int:
        existing = candidate.setdefault(section, [])
        if not isinstance(existing, list):
            existing = []
            candidate[section] = existing
        seen = {
            str(item.get(key, "")).strip().lower()
            for item in existing
            if isinstance(item, dict) and item.get(key)
        }
        added = 0
        now = _iso_now()
        for raw in incoming:
            if not isinstance(raw, dict):
                continue
            value = str(raw.get(key, "")).strip()
            if not value:
                continue
            normalised_value = value.lower()
            if normalised_value in seen:
                continue
            entry = copy.deepcopy(raw)
            entry.setdefault("id", f"{section}-{uuid4().hex[:10]}")
            entry.setdefault("recorded_at", now)
            existing.append(entry)
            seen.add(normalised_value)
            added += 1
        if len(existing) > limit:
            del existing[: len(existing) - limit]
        return added
