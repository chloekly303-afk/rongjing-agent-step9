"""Human-in-the-loop approval store (Step 9).

Approvals are local JSON records; no external messages are actually sent or published.
A release gate can only pass when every blocking approval for a run is approved.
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


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class ApprovalStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        self._data = self._load()

    def _empty(self) -> dict[str, Any]:
        return {"schema_version": 1, "updated_at": None, "approvals": []}

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("approvals"), list):
                raise ValueError("approvals invalid")
            return {
                "schema_version": int(data.get("schema_version") or 1),
                "updated_at": data.get("updated_at"),
                "approvals": [dict(i) for i in data.get("approvals", []) if isinstance(i, dict)],
            }
        except Exception:
            backup = self.path.with_name(
                f"{self.path.stem}.corrupt-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
            )
            try:
                self.path.replace(backup)
            except OSError:
                pass
            return self._empty()

    def _write(self, candidate: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=f"{self.path.name}.", suffix=".tmp", dir=str(self.path.parent))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                json.dump(candidate, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._data)

    def list(
        self,
        *,
        run_id: str | None = None,
        status: str | None = None,
        limit: int = 100,
    ) -> dict[str, Any]:
        with self._lock:
            items = copy.deepcopy(self._data.get("approvals", []))
        if run_id:
            items = [i for i in items if i.get("run_id") == run_id]
        if status:
            items = [i for i in items if i.get("status") == status]
        items.sort(key=lambda i: str(i.get("created_at") or ""), reverse=True)
        counts = {"pending": 0, "approved": 0, "rejected": 0}
        for item in copy.deepcopy(self._data.get("approvals", [])):
            st = str(item.get("status") or "pending")
            if st in counts:
                counts[st] += 1
        return {
            "count": len(items),
            "total": len(self._data.get("approvals", [])),
            "counts": counts,
            "updated_at": self._data.get("updated_at"),
            "approvals": items[: max(1, min(int(limit or 100), 500))],
        }

    def get(self, approval_id: str) -> dict[str, Any] | None:
        with self._lock:
            for item in self._data.get("approvals", []):
                if item.get("id") == approval_id:
                    return copy.deepcopy(item)
        return None

    def add_many(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        created: list[dict[str, Any]] = []
        with self._lock:
            candidate = copy.deepcopy(self._data)
            existing = candidate.setdefault("approvals", [])
            for raw in items or []:
                action = str(raw.get("action") or "general")
                run_id = raw.get("run_id")
                target = raw.get("target_id")
                duplicate = next(
                    (
                        old
                        for old in existing
                        if old.get("run_id") == run_id
                        and old.get("action") == action
                        and old.get("target_id") == target
                        and old.get("status") == "pending"
                    ),
                    None,
                )
                if duplicate is not None:
                    created.append(copy.deepcopy(duplicate))
                    continue
                record = {
                    "id": f"apr_{uuid4().hex[:12]}",
                    "run_id": run_id,
                    "action": action,
                    **{k: v for k, v in raw.items() if k not in {"id", "status"}},
                    "status": "pending",
                    "reviewer": None,
                    "note": None,
                    "created_at": _now(),
                    "decided_at": None,
                }
                existing.append(record)
                created.append(copy.deepcopy(record))
            candidate["approvals"] = existing[-400:]
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
        return created

    def decide(self, approval_id: str, *, decision: str, reviewer: str = "", note: str = "") -> dict[str, Any]:
        if decision not in {"approved", "rejected"}:
            raise ValueError("decision 只支持 approved / rejected")
        with self._lock:
            candidate = copy.deepcopy(self._data)
            target = None
            for item in candidate.get("approvals", []):
                if item.get("id") == approval_id:
                    target = item
                    break
            if target is None:
                raise KeyError("审批记录不存在")
            if target.get("status") != "pending":
                raise ValueError("该审批已处理，不能重复操作")
            target["status"] = decision
            target["reviewer"] = (reviewer or "人类审批员")[:80]
            target["note"] = (note or "")[:1000]
            target["decided_at"] = _now()
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
            return copy.deepcopy(target)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            items = self._data.get("approvals", [])
            counts = {"pending": 0, "approved": 0, "rejected": 0}
            for item in items:
                st = str(item.get("status") or "pending")
                if st in counts:
                    counts[st] += 1
            return {"total": len(items), **counts}
