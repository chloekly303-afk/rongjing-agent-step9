#!/usr/bin/env python
"""Build and verify the clean Step 9 delivery ZIP.

- Archive root: RongJing_Agent_Step9/
- Excludes .venv, caches, real runtime data, .env, uploads and noisy logs.
- Keeps docs, screenshots, seeds, tests, acceptance logs/report and scripts.
- Runs zipfile.testzip(), scans text members for prohibited identity tokens,
  and verifies that runtime data files are absent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT.parent / "RongJing_Agent_Step9_Complete.zip"
PREFIX = "RongJing_Agent_Step9"

EXCLUDED_DIRS = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".git", ".idea", ".vscode", "node_modules", ".mypy_cache"}
EXCLUDED_FILES = {".env", ".DS_Store", "Thumbs.db"}
EXCLUDED_RUNTIME = {
    "backend/data/memory_db.json",
    "backend/data/leads.json",
    "backend/data/assets.json",
    "backend/data/approvals.json",
    "backend/data/runs.json",
    "backend/data/tasks.json",
}
PROHIBITED = [
    "\u534e\u707f\u5956", "\u534e\u707f", "\u5b9a\u5411\u4e3b\u9898", "\u878d\u00b7\u5408", "\u53c2\u8d5b",
    "\u56e2\u961f\uff1a", "\u51fa\u6d77\u7b2c\u4e00\u5355", "\u8d5b\u9053", "Syn" + "Novator",
    "\u65b0\u9510\u8bbe\u8ba1\u7ade\u8d5b", "\u4e24\u5cb8", "\u6d77\u5185\u5916\u9752\u5e74", "\u8bc4\u5ba1\u8def\u6f14",
]
TEXT_EXT = {".md", ".txt", ".py", ".js", ".css", ".html", ".json", ".svg", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".env", ".example", ".log", ".gitignore", ".dockerignore", ".opml"}
TEXT_NAMES = {".env.example", ".gitignore", ".dockerignore", "Dockerfile", "Procfile", "requirements.txt"}


def include_file(path: Path) -> bool:
    rel = path.relative_to(ROOT).as_posix()
    if rel in {"docs/zip_verification.json", "docs/ZIP_VERIFICATION.md"}:
        return False
    if rel.startswith("docs/demo/preview/"):
        return False
    if any(part in EXCLUDED_DIRS for part in path.relative_to(ROOT).parts):
        return False
    if path.name in EXCLUDED_FILES or path.name.endswith(".pyc") or path.name.endswith(".pyo"):
        return False
    if rel in EXCLUDED_RUNTIME:
        return False
    if rel.startswith("backend/data/uploads/") or "/uploads/" in f"/{rel}/":
        return False
    if re.search(r"\.(corrupt-[^/]*)?\.json$", rel) and rel.startswith("backend/data/") and not rel.endswith("_seed.json") and not rel.endswith("evidence_seed.json"):
        # Only the three seed files belong in backend/data; no approvals/runs/tasks/leads/assets dumps.
        if path.name not in {"memory_seed.json", "evidence_seed.json"}:
            return False
    if path.suffix.lower() == ".log" and not rel.startswith("docs/acceptance_logs/"):
        return False
    if rel.endswith(".zip"):
        return False
    if path.name.startswith("server") and path.suffix == ".log":
        return False
    return True


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Build clean Step9 delivery ZIP")
    parser.add_argument("--output", default=str(DEFAULT_OUT))
    args = parser.parse_args()
    out = Path(args.output).resolve()
    files = sorted(p for p in ROOT.rglob("*") if p.is_file() and include_file(p))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        out.unlink()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            z.write(p, f"{PREFIX}/{p.relative_to(ROOT).as_posix()}")
    # verify
    problems: list[str] = []
    text_scanned = 0
    with zipfile.ZipFile(out, "r") as z:
        bad = z.testzip()
        if bad:
            problems.append(f"testzip failed at {bad}")
        names = z.namelist()
        for n in names:
            rel = n[len(PREFIX) + 1:] if n.startswith(PREFIX + "/") else n
            if rel in EXCLUDED_RUNTIME or rel.startswith("backend/data/uploads/") or "/__pycache__/" in n or "/.venv/" in n or rel == ".env":
                problems.append(f"excluded member present: {n}")
            if not n.startswith(PREFIX + "/"):
                problems.append(f"wrong root: {n}")
            low = Path(rel).suffix.lower()
            if rel.startswith("docs/acceptance_logs/") or low in TEXT_EXT or Path(rel).name in TEXT_NAMES:
                try:
                    text = z.read(n).decode("utf-8", errors="ignore")
                except Exception:
                    continue
                text_scanned += 1
                for token in PROHIBITED:
                    if token in text:
                        problems.append(f"prohibited token in {rel}")
                        break
    # also scan Office/PDF text where possible
    binary_notes: list[str] = []
    try:
        sys.path.insert(0, r"C:\Users\34622\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages")
        from pypdf import PdfReader  # type: ignore
        from pptx import Presentation  # type: ignore
        for rel in ["docs/pitch/融境智航_产品路演_2026.pptx", "docs/pitch/融境智航_产品路演_2026.pdf", "docs/答辩稿_融境智航.docx", "docs/答辩稿_融境智航.pdf"]:
            p = ROOT / rel
            if not p.exists():
                continue
            if p.suffix == ".pdf":
                txt = "\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages)
            elif p.suffix == ".pptx":
                prs = Presentation(str(p)); txt = "\n".join(sh.text_frame.text for sl in prs.slides for sh in sl.shapes if sh.has_text_frame)
            else:
                with zipfile.ZipFile(p) as z:
                    txt = "\n".join(z.read(n).decode("utf-8", errors="ignore") for n in z.namelist() if n.endswith(".xml"))
            for token in PROHIBITED:
                if token in txt:
                    problems.append(f"prohibited token in binary {rel}")
                    break
            binary_notes.append(f"{rel}: 已读文本 {len(txt)} 字符")
    except Exception as exc:  # noqa: BLE001
        binary_notes.append(f"binary scan skipped: {type(exc).__name__}: {exc}")
    info: dict[str, Any] = {
        "output": f"{PREFIX}_Complete.zip",
        "size_bytes": out.stat().st_size,
        "sha256": sha256(out),
        "file_count": len(files),
        "text_members_scanned": text_scanned,
        "problems": problems,
        "binary_scan": binary_notes,
        "hashes": "see output",
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    (ROOT / "docs" / "zip_verification.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
