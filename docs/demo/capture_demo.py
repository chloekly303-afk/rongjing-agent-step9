#!/usr/bin/env python
"""Capture a clean Step 9 demo run for the showcase PDF.

Uses an isolated temporary runtime (seed only), real local server, real browser;
no test names or QA labels are written into the visible state.
Output: docs/demo/assets/demo_*.png
"""
from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from test_pipeline import wait_for_health
from test_step4 import ROOT, SEED_PATH, _start_server, _stop_server

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT = ROOT / "docs" / "demo" / "assets"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="step9_demo_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        doc_file = temp_dir / "FCC_合规资料清单_演示.txt"
        doc_file.write_text("演示资料：仅用于展示资料上传与待人工核验流程，不代表认证文件或检测报告。\n", encoding="utf-8")
        proc = None
        log_handle = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(memory_file, log_path, {"EVENT_DELAY_MS": "0"})
            if not wait_for_health(client, base_url, proc, log_path):
                print("server failed", log_path)
                return 2
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=CHROME, headless=True, args=["--disable-gpu", "--no-first-run", "--font-render-hinting=none"])
                context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN", accept_downloads=True)
                page = context.new_page()
                page.goto(base_url + "/", wait_until="load", timeout=45000)
                page.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page.wait_for_timeout(1100)

                def clean_toasts(timeout: int = 6000) -> None:
                    try:
                        page.wait_for_function("document.querySelectorAll('#toastStack .toast').length === 0", timeout=timeout)
                    except Exception:
                        pass
                    page.wait_for_timeout(180)

                def go(route: str) -> None:
                    page.locator(f".main-nav-link[data-route='{route}']").click()
                    page.wait_for_selector(f"#page-{route}:not([hidden])", timeout=8000)
                    page.wait_for_timeout(650)

                # ---- real B run ----
                page.locator('#quickScenarioSwitch .wb-scenario-btn[data-scenario="us_pet_feeder"]').click()
                page.wait_for_timeout(400)
                page.locator("#startBtn").click()
                page.wait_for_selector("#runState[data-state='complete']", timeout=60000)
                page.wait_for_timeout(1300)
                clean_toasts()
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(450)
                page.screenshot(path=str(OUT / "demo_workbench.png"))

                # ---- governance: scheduler / evidence / agent detail / approvals ----
                page.locator('[data-s9-tab="scheduler"]').click()
                page.locator("#s9Governance").scroll_into_view_if_needed()
                page.wait_for_timeout(650)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_scheduler.png"))

                page.locator('[data-s9-tab="risk"]').click()
                page.wait_for_timeout(500)
                page.locator("#s9Governance").scroll_into_view_if_needed()
                page.wait_for_timeout(500)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_risk.png"))

                page.locator('[data-s9-tab="evidence"]').click()
                page.wait_for_timeout(800)
                page.evaluate("() => { const el = document.getElementById('s9ComplianceChain'); const y = el.getBoundingClientRect().top + window.scrollY; window.scrollTo(0, Math.max(0, y - 172)); }")
                page.wait_for_timeout(700)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_compliance_chain.png"))

                page.locator('#teamStrip .agent-card[data-agent="compliance_critic"]').scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.locator('#teamStrip .agent-card[data-agent="compliance_critic"]').click()
                page.wait_for_timeout(650)
                page.locator("#s9AgentDetail").screenshot(path=str(OUT / "demo_agent_detail_card.png"))
                page.locator("#s9AgentDetail").scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_agent_detail.png"))
                page.locator("[data-s9-agent-close]").click()

                page.locator('[data-s9-tab="approvals"]').click()
                page.locator("#s9Governance").scroll_into_view_if_needed()
                page.wait_for_timeout(650)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_approvals.png"))

                # approve all, then local release
                for _ in range(10):
                    btn = page.locator("#s9GovPanel [data-s9-approve]").first
                    if btn.count() == 0:
                        break
                    btn.click()
                    page.wait_for_timeout(450)
                page.wait_for_timeout(500)
                rel = page.locator("[data-s9-release]")
                if rel.count() and rel.is_enabled():
                    rel.click()
                    page.wait_for_timeout(900)
                clean_toasts()

                # ---- setup: task versions + document upload ----
                go("setup")
                page.locator("#s9BriefAdvanced details").evaluate("el => el.open = true")
                page.locator("#s9ProductCategory").fill("宠物用品 / pet")
                page.locator("#s9Sku").fill("RJ-PF-US-01")
                page.locator("#s9Moq").fill("100 件起订 · 可混批")
                page.locator("#s9Capacity").fill("3,000 件 / 月")
                page.locator("#s9TargetCustomer").fill("北美 DTC 与区域宠物用品买手")
                page.locator("#s9DestinationPort").fill("Los Angeles")
                page.locator("#s9BrandTone").fill("克制、专业、有温度")
                page.locator("#s9PricePosition").fill("中高端专业级")
                page.locator("#s9BrandStyle").fill("现代自然 · 功能清晰")
                page.locator("#s9DocKind").select_option("certificate")
                page.locator("#s9DocInput").set_input_files(str(doc_file))
                page.wait_for_timeout(1400)
                page.locator("#s9TaskName").fill("美国宠物喂食器 · 首单 V1")
                page.locator("#s9SaveTaskBtn").click()
                page.wait_for_timeout(800)
                page.locator("#s9Moq").fill("100 件起订 · 支持混批")
                page.locator("#s9SaveTaskBtn").click()
                page.wait_for_timeout(800)
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(500)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_setup.png"))

                # ---- studio: localization / marketing / v3 ----
                go("studio")
                page.locator("#s9StudioInsights").scroll_into_view_if_needed()
                page.wait_for_timeout(650)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_studio_localization.png"))

                hero_before = page.locator("#s9HeroEdit").input_value()
                page.locator("#s9HeroEdit").fill(hero_before + " Plans change. Meals don't.")
                page.locator("#s9ApplyV3Btn").click()
                page.wait_for_timeout(900)
                page.locator(".studio-layout").scroll_into_view_if_needed()
                page.wait_for_timeout(550)
                clean_toasts()
                page.screenshot(path=str(OUT / "demo_studio_v3.png"))

                # ---- deals ----
                go("deals")
                page.wait_for_timeout(850)
                clean_toasts()
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(350)
                page.screenshot(path=str(OUT / "demo_deals.png"))

                # ---- memory ----
                go("memory")
                page.wait_for_timeout(1200)
                clean_toasts()
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(350)
                page.screenshot(path=str(OUT / "demo_memory.png"))

                browser.close()
        finally:
            try:
                client.close()
            except Exception:
                pass
            _stop_server(proc, log_handle)
    print("captured:", ", ".join(p.name for p in sorted(OUT.glob("demo_*.png"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
