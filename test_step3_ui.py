#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》旧 Step 3 核心契约 · 多页面适配版。

保留原始单页时代最重要的契约：
- 初始种子 / 五 Agent 待命；
- 场景 A 真实完成、驳回 → v2 通过、五类产物；
- 独立站 v1/v2 对照、营销修订、报价锚点；
- 长期记忆、reuse_advice 与记忆重置；
- 重置当前任务与记忆重置分离。

原单页 DOM（旧 studio 五 Tab / 记忆抽屉 / 线索弹窗）已重构为五页面视图；
本套件按新路由重写，作为历史核心断言的多页面等价回归。
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from test_pipeline import wait_for_health
from test_step4 import ROOT, SEED_PATH, _start_server, _stop_server

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"


def main() -> int:
    checks: list[tuple[bool, str, str]] = []
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_responses: list[str] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        checks.append((bool(ok), name, str(detail)[:300]))
        print(("[PASS] " if ok else "[FAIL] ") + name + ((" — " + str(detail)[:300]) if detail and not ok else ""))

    def go(page, route: str) -> None:
        page.locator(f".main-nav-link[data-route='{route}']").click()
        page.wait_for_selector(f"#page-{route}:not([hidden])", timeout=8000)
        page.wait_for_timeout(220)

    with tempfile.TemporaryDirectory(prefix="ofo_step3_ui_mp_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        proc = None
        log_handle = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(
                memory_file,
                log_path,
                extra_env={"APP_ACCESS_USERNAME": "demo", "APP_ACCESS_PASSWORD": "", "EVENT_DELAY_MS": "25"},
            )
            if not wait_for_health(client, base_url, proc, log_path):
                print("服务启动失败：", log_path)
                return 2
            print(f"服务就绪：{base_url}")
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=CHROME, headless=True, args=["--disable-gpu", "--no-first-run", "--font-render-hinting=none"])
                context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN", accept_downloads=True)
                page = context.new_page()
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type in {"error", "warning"} else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on("response", lambda resp: failed_responses.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)
                page.goto(base_url + "/", wait_until="load", timeout=45000)
                page.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page.wait_for_timeout(800)

                check("初始 · 工作台 + 5 Agent 待命 + 种子记忆 1", page.url.endswith("#/workbench") and page.locator("#teamStrip .agent-card").count() == 5 and page.locator(".agent-card[data-state='idle']").count() == 5 and page.locator("#memoryCount").inner_text() == "1")
                page.locator("#startBtn").click()
                page.wait_for_selector(".event-item.is-reject", timeout=30000)
                page.wait_for_selector(".event-item.is-pass", timeout=30000)
                page.wait_for_selector("#runState[data-state='complete']", timeout=40000)
                page.wait_for_timeout(900)
                check("A · 1 轮驳回 → v2 通过 / 5 类产物", page.locator(".event-item.is-reject").count() == 1 and page.locator(".event-item.is-pass").count() == 1 and page.locator("#runStateLabel").inner_text() == "已完成")
                check("A · 驳回含定位与产品专项 / 通过含保留强化", page.locator(".event-item.is-reject .issue-context").count() >= 1 and "产品专项审查" in page.locator(".event-item.is-reject").inner_text() and "保留并强化" in page.locator(".event-item.is-pass").inner_text())
                check("A · 核心成效数字", "50.57" in page.locator("#sumQuote").inner_text() and "29.99%" in page.locator("#sumMargin").inner_text() and "v2 合规通过" in page.locator("#sumDebate").inner_text())

                go(page, "studio")
                page.wait_for_timeout(750)
                v2 = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("A 独立站 · v2 德语 / 质量区 / 表单 / v2 默认", '<html lang="de"' in v2 and "quality-section" in v2 and "inquiry-form" in v2 and "100% Eco-Friendly" not in v2 and page.locator(".studio-tab.is-active").get_attribute("data-tab") == "landing_page")
                page.locator(".version-btn[data-version='v1']").click()
                page.wait_for_timeout(450)
                v1 = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("A 独立站 · v1 保留被驳回原文供对照", "100% Eco-Friendly" in v1)
                page.locator(".version-btn[data-version='v2']").click()
                page.wait_for_timeout(400)
                page.locator(".studio-tab[data-tab='marketing_pack']").click()
                page.wait_for_timeout(450)
                marketing = page.locator("#markdownBody").inner_text()
                check("A 营销 · v2 修订对照 / 五平台 / 冷启动", "v1 → v2 修订对照" in marketing and "10. 分平台社媒文案与标签组" in marketing and "13. 首单冷启动获客与触达话术" in marketing and "100% Eco-Friendly" not in marketing)
                check("A 营销 · 表格正常渲染", page.locator("#markdownBody table").count() >= 2)

                go(page, "deals")
                page.wait_for_timeout(750)
                quote = page.locator("#dealsQuotationBody").inner_text()
                check("A 报价 · 100 件 CIF 与成本/邮件进入同页", "27.91" in quote and "EXW / FOB" in quote and "回复邮件" in quote and "敏感性" in quote)
                check("A 报价 · KPI 与线索空态", "27.91" in page.locator("#dealCif").inner_text() and "0" in page.locator("#dealLeadCount").inner_text() and page.locator("#leadInboxTitle").is_visible())

                go(page, "memory")
                page.wait_for_timeout(800)
                ledger = page.locator("#memoryContent").inner_text()
                check("A 记忆 · 品牌 / 踩坑 / 策略 / 历史", "品牌基因" in ledger and "踩坑档案" in ledger and "已验证策略" in ledger and "历史复盘" in ledger and "便携太阳能露营灯" in ledger)
                check("A 记忆 · reuse_advice 逐条", page.locator("#memoryContent .mem-reuse").count() >= 6 and "后续复用建议" in ledger)
                check("A 记忆 · 本轮复盘与账本计数", "长期记忆复盘" in page.locator("#memoryInsightBody").inner_text() and page.locator("#memoryCount").inner_text() == "2")
                page.locator("#memoryResetBtn").click()
                page.wait_for_selector("#resetConfirm:not([hidden])", timeout=4000)
                page.locator("#resetConfirmBtn").click()
                page.wait_for_function("() => document.querySelectorAll('#memoryStats .mem-stat')[0]?.querySelector('.mem-stat-num')?.textContent?.trim() === '1'", timeout=10000)
                page.wait_for_timeout(500)
                check("记忆重置 · 恢复种子 1 / 3 / 3", page.locator("#memoryCount").inner_text() == "1" and page.locator("#memoryStats").inner_text().count("3") >= 2)
                go(page, "workbench")
                page.wait_for_timeout(400)
                check("记忆重置 · 当前任务时间线与产物不被清除", page.locator(".event-item").count() >= 30 and "已完成" in page.locator("#runStateLabel").inner_text())
                page.locator("#resetTaskBtn").click()
                page.wait_for_timeout(800)
                check("重置当前任务 · 清空结果、不改长期记忆", page.locator(".event-item").count() == 0 and page.locator("#runStateLabel").inner_text() == "待命" and page.locator("#memoryCount").inner_text() == "1")
                check("错误检查 · 无 console/pageerror/失败响应", not console_errors and not page_errors and not failed_responses, f"{console_errors[:1]} {page_errors[:1]} {failed_responses[:1]}")
                context.close()
                browser.close()
        finally:
            _stop_server(proc, log_handle)
            client.close()

    print("\n" + "=" * 78)
    if any(not ok for ok, _, _ in checks):
        print(f"旧 Step3 核心契约（多页面）未通过：{sum(1 for ok, _, _ in checks if not ok)} 项失败 / {len(checks)} 项检查")
        for ok, name, detail in checks:
            if not ok:
                print(f"  FAIL · {name} — {detail}")
    else:
        print(f"旧 Step3 核心契约（多页面）通过：{len(checks)} 项检查全部通过")
    return 1 if any(not ok for ok, _, _ in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
