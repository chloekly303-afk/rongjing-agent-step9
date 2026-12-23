#!/usr/bin/env python
"""Render the Step 9 showcase HTML to a 12-page 16:9 PDF via headless Chrome.

Output: docs/融境智航_Step9_作品演示.pdf
Previews: docs/demo/preview_*.png (page QA; optional, not required by the PDF)
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
HTML = ROOT / "docs" / "demo" / "作品演示_Step9.html"
OUT = ROOT / "docs" / "融境智航_Step9_作品演示.pdf"
PREVIEW_DIR = ROOT / "docs" / "demo" / "preview"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main() -> int:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, headless=True, args=["--disable-gpu", "--no-first-run", "--font-render-hinting=none"])
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5, locale="zh-CN")
        page.goto(HTML.as_uri(), wait_until="load", timeout=60000)
        page.evaluate("document.fonts.ready.then(() => true)")
        page.wait_for_timeout(900)
        # all images loaded?
        imgs = page.evaluate("[...document.images].map(i => ({src:i.getAttribute('src'), ok:i.complete && i.naturalWidth>0, w:i.naturalWidth, h:i.naturalHeight}))")
        failed = [i for i in imgs if not i["ok"]]
        # page overflow check
        dims = page.evaluate("[...document.querySelectorAll('.page')].map((p,i) => ({page:i+1, sw:p.scrollWidth, cw:p.clientWidth, sh:p.scrollHeight, ch:p.clientHeight, over:p.scrollHeight>p.clientHeight+2 || p.scrollWidth>p.clientWidth+2}))")
        fonts = page.evaluate("({serif:document.fonts.check('32px \"Noto Serif SC\"'), sans:document.fonts.check('16px \"Noto Sans SC\"'), inst:document.fonts.check('32px \"Instrument Serif\"')})")
        pages = page.locator(".page").count()
        print("pages:", pages, "| fonts:", fonts, "| images:", len(imgs), "| failed imgs:", failed)
        print("overflow pages:", [d for d in dims if d["over"]])
        for i in range(pages):
            page.locator(".page").nth(i).screenshot(path=str(PREVIEW_DIR / f"preview_{i+1:02d}.png"))
        # remove previews not needed? keep for QA if small; they are ~0.4-0.8MB each; okay, maybe temp only.
        page.pdf(path=str(OUT), width="13.333in", height="7.5in", print_background=True, prefer_css_page_size=True, margin={"top": "0in", "bottom": "0in", "left": "0in", "right": "0in"})
        info = {"pages": pages, "fonts": fonts, "images": len(imgs), "failed_images": failed, "overflow": [d for d in dims if d["over"]], "pdf": OUT.name, "pdf_bytes": OUT.stat().st_size if OUT.exists() else 0}
        (ROOT / "docs" / "demo" / "build_report.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(info, ensure_ascii=False, indent=2))
        browser.close()
    return 0 if not failed and not any(d["over"] for d in dims) and pages == 12 else 1


if __name__ == "__main__":
    raise SystemExit(main())
