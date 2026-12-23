"""Run trace / observability store and task-brief version store (Step 9)."""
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


class _JsonStore:
    def __init__(self, path: str | Path, key: str) -> None:
        self.path = Path(path)
        self.key = key
        self._lock = threading.RLock()
        self._data = self._load()

    def _empty(self) -> dict[str, Any]:
        return {"schema_version": 1, "updated_at": None, self.key: []}

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get(self.key), list):
                raise ValueError("store invalid")
            return {
                "schema_version": int(data.get("schema_version") or 1),
                "updated_at": data.get("updated_at"),
                self.key: [dict(i) for i in data.get(self.key, []) if isinstance(i, dict)],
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


class RunStore(_JsonStore):
    """Append-only run log (last 80 runs) with scheduler trace and release gate."""

    def __init__(self, path: str | Path) -> None:
        super().__init__(path, "runs")

    def record(self, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            candidate = copy.deepcopy(self._data)
            run_id = str(record.get("run_id") or f"run_{uuid4().hex[:12]}")
            record = copy.deepcopy(record)
            record["run_id"] = run_id
            record.setdefault("created_at", _now())
            record["updated_at"] = _now()
            runs = candidate.setdefault("runs", [])
            runs = [r for r in runs if r.get("run_id") != run_id]
            runs.append(record)
            candidate["runs"] = runs[-80:]
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
            return copy.deepcopy(record)

    def get(self, run_id: str) -> dict[str, Any] | None:
        with self._lock:
            for run in self._data.get("runs", []):
                if run.get("run_id") == run_id:
                    return copy.deepcopy(run)
        return None

    def list(self, limit: int = 30) -> dict[str, Any]:
        with self._lock:
            runs = copy.deepcopy(self._data.get("runs", []))
        runs.sort(key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
        return {"count": len(runs), "total": len(self._data.get("runs", [])), "runs": runs[: max(1, min(limit, 80))]}

    def update_release(self, run_id: str, *, status: str, approval_id: str | None = None, note: str = "") -> dict[str, Any] | None:
        with self._lock:
            candidate = copy.deepcopy(self._data)
            target = None
            for run in candidate.get("runs", []):
                if run.get("run_id") == run_id:
                    target = run
                    break
            if target is None:
                return None
            target["release_status"] = status
            target["released_at"] = _now() if status == "released_local" else target.get("released_at")
            target["release_note"] = note
            if approval_id:
                target["release_approval_id"] = approval_id
            target["external_publish"] = False
            target["updated_at"] = _now()
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
            return copy.deepcopy(target)


class TaskStore(_JsonStore):
    """Saved task brief versions; used for version diff and restore."""

    def __init__(self, path: str | Path) -> None:
        super().__init__(path, "tasks")

    def add(self, *, name: str, snapshot: dict[str, Any], note: str = "") -> dict[str, Any]:
        with self._lock:
            candidate = copy.deepcopy(self._data)
            tasks = candidate.setdefault("tasks", [])
            same = [t for t in tasks if t.get("name") == name]
            version = len(same) + 1
            record = {
                "id": f"task_{uuid4().hex[:12]}",
                "name": name[:120],
                "version": f"v{version}",
                "created_at": _now(),
                "note": (note or "")[:500],
                "snapshot": copy.deepcopy(snapshot),
            }
            tasks.append(record)
            candidate["tasks"] = tasks[-120:]
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
            return copy.deepcopy(record)

    def list(self, *, name: str | None = None, limit: int = 40) -> dict[str, Any]:
        with self._lock:
            tasks = copy.deepcopy(self._data.get("tasks", []))
        if name:
            tasks = [t for t in tasks if t.get("name") == name]
        tasks.sort(key=lambda t: str(t.get("created_at") or ""), reverse=True)
        groups: dict[str, list[dict[str, Any]]] = {}
        for task in tasks:
            groups.setdefault(str(task.get("name") or "未命名任务"), []).append(
                {k: v for k, v in task.items() if k != "snapshot"}
            )
        return {
            "count": len(tasks),
            "tasks": tasks[: max(1, min(limit, 120))],
            "groups": [{"name": n, "versions": v} for n, v in groups.items()],
            "updated_at": self._data.get("updated_at"),
        }

    def get(self, task_id: str) -> dict[str, Any] | None:
        with self._lock:
            for task in self._data.get("tasks", []):
                if task.get("id") == task_id:
                    return copy.deepcopy(task)
        return None

    def delete(self, task_id: str) -> bool:
        with self._lock:
            candidate = copy.deepcopy(self._data)
            before = len(candidate.get("tasks", []))
            candidate["tasks"] = [t for t in candidate.get("tasks", []) if t.get("id") != task_id]
            if len(candidate["tasks"]) == before:
                return False
            candidate["updated_at"] = _now()
            self._write(candidate)
            self._data = candidate
            return True
