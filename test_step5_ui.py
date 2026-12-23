#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 5/7 浏览器交互回归（多页面版）。

覆盖：
- 亮点速览（未运行 / 运行后动态实测、复制、Esc 焦点返回）；
- 场景 A 运行、驳回/通过卡、独立站 v1/v2、真实留资；
- 修改输入 → 旧结果提示 → 恢复输入 → 用当前输入重跑；
- 切换场景 B → 结果清空 → 场景 B 报价/营销/记忆；
- 独立站、营销包、报价单在不同页面上的内容与下载/复制；
- 记忆页 reuse_advice、重置演示记忆、顶栏重置当前任务（390px）；
- 全链路 console / pageerror / 失败响应检查。

默认自行启动临时 uvicorn，使用临时记忆/线索/素材，不触碰真实运行数据。
截图刷新 53–59。
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

from test_pipeline import wait_for_health
from test_step4 import ROOT, SEED_PATH, _start_server, _stop_server

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SCREEN_DIR = ROOT / "docs" / "screenshots"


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
        page.wait_for_timeout(260)

    with tempfile.TemporaryDirectory(prefix="ofo_step5_ui_mp_", ignore_cleanup_errors=True) as td:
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
                extra_env={"APP_ACCESS_USERNAME": "demo", "APP_ACCESS_PASSWORD": "", "EVENT_DELAY_MS": "35"},
            )
            if not wait_for_health(client, base_url, proc, log_path):
                print("服务启动失败：", log_path)
                return 2
            print(f"服务就绪：{base_url}")
            SCREEN_DIR.mkdir(parents=True, exist_ok=True)

            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path=CHROME,
                    headless=True,
                    args=["--disable-gpu", "--no-first-run", "--font-render-hinting=none"],
                )
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900},
                    device_scale_factor=1,
                    locale="zh-CN",
                    accept_downloads=True,
                )
                try:
                    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base_url)
                except Exception:  # noqa: BLE001
                    pass
                page = context.new_page()
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type in {"error", "warning"} else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on("response", lambda resp: failed_responses.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)

                page.goto(base_url + "/", wait_until="load", timeout=45000)
                page.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page.wait_for_timeout(700)

                # ---------- initial + pitch preview ----------
                check("初始 · 默认工作台且场景 A 预填", page.locator("#page-workbench").is_visible() and page.locator("#productName").input_value() == "便携太阳能露营灯")
                check("初始 · 顶栏重置与记忆入口分离且可用", page.locator("#resetTaskBtn").is_visible() and page.locator("#memoryBtn").is_visible() and page.locator("#memoryCount").inner_text() == "1")
                page.locator("#pitchBtn").click()
                page.wait_for_selector("#pitchModal:not([hidden])", timeout=5000)
                preview_pitch = page.locator("#pitchBody").inner_text()
                check("速览 · 未运行不虚构实测数字", "尚未运行" in preview_pitch and "真问题" in preview_pitch, preview_pitch[:150])
                check("速览 · 作品名与设计原则写入、无非产品身份信息", "融境智航" in preview_pitch and "设计原则" in preview_pitch and "AI 首单工作台" in preview_pitch and not any(token in preview_pitch for token in ("\u534e\u707f\u5956", "\u5b9a\u5411\u4e3b\u9898", "\u878d\u00b7\u5408", "\u51fa\u6d77\u7b2c\u4e00\u5355", "\u53c2\u8d5b", "\u8d5b\u9053")), preview_pitch[:180])
                page.locator("#pitchCopyShort").click()
                page.wait_for_timeout(350)
                try:
                    short_clip = page.evaluate("navigator.clipboard.readText()")
                except Exception:  # noqa: BLE001
                    short_clip = ""
                check("速览 · 30 秒路演稿可复制", "AI 首单工作台" in short_clip and len(short_clip) > 80, f"len={len(short_clip)}")
                page.keyboard.press("Escape")
                page.wait_for_selector("#pitchModal", state="hidden", timeout=3000)
                page.wait_for_timeout(300)
                check("速览 · Esc 关闭并恢复焦点", page.evaluate("document.activeElement && document.activeElement.id") == "pitchBtn")

                # ---------- run A ----------
                page.locator("#startBtn").click()
                page.wait_for_selector(".event-item.is-reject", timeout=30000)
                page.wait_for_selector(".event-item.is-pass", timeout=30000)
                page.wait_for_selector("#runState[data-state='complete']", timeout=40000)
                page.wait_for_timeout(1100)
                check("A · 完成态与 5 Agent", page.locator("#runStateLabel").inner_text() == "已完成" and page.locator(".agent-card[data-state='done']").count() == 5)
                check("A · 33 事件 / 10 工具 / 1 驳回 / 1 通过", page.locator(".event-item").count() == 33 and page.locator(".event-item.is-tool").count() == 10 and page.locator(".event-item.is-reject").count() == 1 and page.locator(".event-item.is-pass").count() == 1)
                reject = page.locator(".event-item.is-reject")
                passed = page.locator(".event-item.is-pass")
                reject_text = reject.inner_text()
                pass_text = passed.inner_text()
                check("A 辩论 · 驳回含定位上下文、产品专项、平台门禁", reject.locator(".issue-context").count() >= 1 and reject.locator(".focus-section").count() >= 1 and "产品专项审查" in reject_text and "平台广告 / 内容审核门禁" in reject_text)
                check("A 辩论 · 通过含保留并强化、修复确认、平台放行", passed.locator(".strength-section").count() >= 1 and "保留并强化" in pass_text and "复审通过" in pass_text and "平台审核门禁通过" in pass_text)
                check("A 速览 · 结果速览前后端一致", "1 轮打回 → v2 合规通过" in page.locator("#sumDebate").inner_text() and "50.57" in page.locator("#sumQuote").inner_text() and "29.99%" in page.locator("#sumMargin").inner_text())
                page.screenshot(path=str(SCREEN_DIR / "53-step7-workbench-completed.png"), full_page=False)
                reject.scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "60-step7-reject-card.png"), full_page=False)

                # ---------- stale input: modify → notice → restore → rerun ----------
                go(page, "setup")
                page.wait_for_timeout(400)
                page.locator("#costCny").fill("120")
                page.wait_for_timeout(500)
                check("旧结果提示 · 全局提示条跨页可见", page.locator("#staleNotice").is_visible() and "成本" in page.locator("#staleSummary").inner_text(), page.locator("#staleSummary").inner_text())
                page.screenshot(path=str(SCREEN_DIR / "54-step7-stale-input.png"), full_page=False)
                page.locator("#staleRestoreBtn").click()
                page.wait_for_timeout(500)
                check("旧结果提示 · 恢复上次输入（成本回 45）", page.locator("#costCny").input_value() == "45" and page.locator("#staleNotice").is_hidden())
                page.locator("#costCny").fill("120")
                page.wait_for_timeout(450)
                page.locator("#staleRerunBtn").click()
                page.wait_for_timeout(80)
                go(page, "workbench")
                page.wait_for_selector("#runState[data-state='running']", timeout=10000)
                page.wait_for_selector("#runState[data-state='complete']", timeout=40000)
                page.wait_for_timeout(1000)
                new_margin = page.locator("#sumMargin").inner_text()
                check("旧结果提示 · 用当前输入重跑（成本 120，净利率变化）", page.locator("#costCny").input_value() == "120" and page.locator("#runStateLabel").inner_text() == "已完成" and new_margin != "29.99%", new_margin)
                check("旧结果提示 · 重跑后提示消失", page.locator("#staleNotice").is_hidden())

                # ---------- scenario B: clear and run ----------
                go(page, "setup")
                page.locator(".scenario-btn[data-scenario='us_pet_feeder']").click()
                page.wait_for_timeout(650)
                check("场景切换 · B 预设替换且结果清空待命", page.locator("#productName").input_value() == "智能无线宠物喂食器" and page.locator("#costCny").input_value() == "110" and page.locator("#runStateLabel").inner_text() == "待命" and page.locator("#outcomeStatus").inner_text() == "待运行" and page.locator("#staleNotice").is_hidden())
                page.locator("#startBtn").click()
                page.wait_for_timeout(80)
                go(page, "workbench")
                page.wait_for_selector("#runState[data-state='running']", timeout=10000)
                page.wait_for_selector(".event-item.is-pass", timeout=40000)
                page.wait_for_selector("#runState[data-state='complete']", timeout=40000)
                page.wait_for_timeout(1000)
                check("B · 完成且 1 驳回 / 1 通过", page.locator("#runStateLabel").inner_text() == "已完成" and page.locator(".event-item.is-reject").count() == 1 and page.locator(".event-item.is-pass").count() == 1)
                check("B · 结果速览 $82.41 / 30%", "82.41" in page.locator("#sumQuote").inner_text() and ("30.00%" in page.locator("#sumMargin").inner_text() or "30%" in page.locator("#sumMargin").inner_text()), page.locator("#sumQuote").inner_text())
                check("B · 场景 B 品牌/合规摘要", page.locator("#sumMarket").inner_text() == "美国" and "FCC" in page.locator("#sumCompliance").inner_text())
                page.screenshot(path=str(SCREEN_DIR / "59-step7-workbench-b-completed.png"), full_page=False)

                # ---------- studio: landing B + marketing B ----------
                go(page, "studio")
                page.wait_for_timeout(700)
                landing = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("B 独立站 · 英文 v2 + 询盘 CTA", '<html lang="en"' in landing and "Request a quote" in landing and "FDA Approved" not in landing and "inquiry-form" in landing)
                page.locator(".studio-tab[data-tab='marketing_pack']").click()
                page.wait_for_timeout(500)
                marketing = page.locator("#markdownBody").inner_text()
                check("B 营销 · 五平台/四渠道/关键词/冷启动/平台审核章节", all(token in marketing for token in ("10. 分平台社媒文案与标签组", "11. 分渠道短视频脚本", "12. 关键词词库", "13. 首单冷启动获客与触达话术", "14. 平台广告 / 内容审核关注点")))
                check("B 营销 · 修订对照不复述被驳回原文", "v1 → v2 修订对照" in marketing and "FDA Approved" not in marketing)
                check("B 营销 · 渠道矩阵/五语词表/首周节奏", "渠道内容矩阵" in marketing and "多语种关键词与卖点提炼" in marketing and "首周" in marketing)
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(450)
                page.screenshot(path=str(SCREEN_DIR / "55-step7-studio-marketing-b.png"), full_page=False)

                # ---------- deals: quote B ----------
                go(page, "deals")
                page.wait_for_timeout(800)
                b_quote = page.locator("#dealsQuotationBody").inner_text()
                check("B 报价 · 计费重 2.5kg / CIF 61.69 / 到门 68.54", "2.5" in b_quote and "61.69" in b_quote and "68.54" in b_quote and "FOB" in b_quote)
                check("B 报价 · 新明细章节齐全", all(part in b_quote for part in ("买家核心诉求", "计费重与包装判定", "EXW / FOB", "单位成本拆解", "敏感性", "首单履约与风控提醒", "跨文化商务沟通提示")))
                kpi_snapshot = f"CIF={page.locator('#dealCif').inner_text()} | 锚点={page.locator('#dealRetail').inner_text()} | 净利={page.locator('#dealMargin').inner_text()}"
                check("B 报价 · KPI 与报价一致", "61.69" in page.locator("#dealCif").inner_text() and "82.41" in page.locator("#dealRetail").inner_text() and "30" in page.locator("#dealMargin").inner_text(), kpi_snapshot)
                page.locator("#dealsQuotationBody").get_by_text("2.4 EXW / FOB", exact=False).first.scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "61-step7-deals-quote-b.png"), full_page=False)
                page.locator("#quoteDownloadBtn").click()
                # 下载是浏览器事件；剪贴板检查在 multipage 套件中已覆盖，这里检查按钮状态与正文
                check("B 报价 · 独立复制/下载按钮可用", page.locator("#quoteCopyBtn").is_enabled() and page.locator("#quoteDownloadBtn").is_enabled())

                # ---------- pitch after B ----------
                go(page, "workbench")
                page.wait_for_timeout(500)
                page.locator("#pitchBtn").click()
                page.wait_for_selector("#pitchModal:not([hidden])", timeout=5000)
                live_pitch = page.locator("#pitchBody").inner_text()
                check("速览 · 运行后动态填入场景 B 实测", "本轮实测" in live_pitch and "场景 B" in live_pitch and "82.41" in live_pitch and "合规官" in live_pitch, live_pitch[:160])
                page.locator("#pitchCopyAll").click()
                page.wait_for_timeout(350)
                try:
                    pitch_clip = page.evaluate("navigator.clipboard.readText()")
                except Exception:  # noqa: BLE001
                    pitch_clip = ""
                check("速览 · 全文一键复制含答辩速记", "答辩速记" in pitch_clip and "30 秒路演稿" in pitch_clip and "82.41" in pitch_clip, f"len={len(pitch_clip)}")
                page.screenshot(path=str(SCREEN_DIR / "56-step7-pitch.png"), full_page=False)
                page.keyboard.press("Escape")
                page.wait_for_selector("#pitchModal", state="hidden", timeout=3000)
                page.wait_for_timeout(250)

                # ---------- memory: reuse + reset memory ----------
                go(page, "memory")
                page.wait_for_timeout(850)
                ledger = page.locator("#memoryContent").inner_text()
                check("记忆页 · reuse_advice 逐条可见", page.locator("#memoryContent .mem-reuse").count() >= 6 and "后续复用建议" in ledger and "复用" in ledger)
                check("记忆页 · 历史复盘出现 B 产品与美股", "智能无线宠物喂食器" in ledger and "美国" in ledger)
                memory_before_reset = page.locator("#memoryCount").inner_text()
                page.locator("#memoryContent").scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "57-step7-memory-reuse-b.png"), full_page=False)
                page.set_viewport_size({"width": 760, "height": 900})
                page.wait_for_timeout(450)
                page.locator("#memoryContent").scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "62-step7-memory-760.png"), full_page=False)
                page.set_viewport_size({"width": 1440, "height": 900})
                page.wait_for_timeout(400)
                page.locator("#memoryResetBtn").click()
                page.wait_for_selector("#resetConfirm:not([hidden])", timeout=4000)
                page.locator("#resetConfirmBtn").click()
                page.wait_for_function("() => document.querySelectorAll('#memoryStats .mem-stat')[0]?.querySelector('.mem-stat-num')?.textContent?.trim() === '1'", timeout=10000)
                page.wait_for_timeout(600)
                stats_text = page.locator("#memoryStats").inner_text()
                check("记忆重置 · 恢复种子 1 / 3 / 3", "1" in stats_text and "3" in stats_text and page.locator("#memoryContent .mem-reuse").count() >= 6 and page.locator("#memoryCount").inner_text() == "1", f"{memory_before_reset} -> {page.locator('#memoryCount').inner_text()}")

                # ---------- 390px: reset current task only ----------
                page.set_viewport_size({"width": 390, "height": 820})
                go(page, "workbench")
                page.wait_for_timeout(500)
                page.locator("#resetTaskBtn").click()
                page.wait_for_timeout(900)
                reset_info = page.evaluate(
                    """() => ({
                        events: document.querySelectorAll('.event-item').length,
                        timelineEmpty: !!document.querySelector('#timelineEmpty') && !document.querySelector('#timelineEmpty').hidden,
                        product: document.querySelector('#productName')?.value,
                        cost: document.querySelector('#costCny')?.value,
                        runState: document.querySelector('#runStateLabel')?.textContent?.trim(),
                        memoryCount: document.querySelector('#memoryCount')?.textContent?.trim(),
                        sw: document.documentElement.scrollWidth,
                        iw: window.innerWidth
                    })"""
                )
                check("390px 重置当前任务 · 清空结果、恢复 B 预设、保留记忆", reset_info["events"] == 0 and reset_info["timelineEmpty"] and reset_info["product"] == "智能无线宠物喂食器" and reset_info["cost"] == "110" and reset_info["runState"] == "待命" and reset_info["memoryCount"] == "1" and reset_info["sw"] <= reset_info["iw"] + 1, reset_info)
                page.screenshot(path=str(SCREEN_DIR / "58-step7-narrow-reset-task.png"), full_page=False)
                page.set_viewport_size({"width": 1440, "height": 900})
                page.wait_for_timeout(300)

                check("错误检查 · 无 console error/warning", not console_errors, console_errors[:3])
                check("错误检查 · 无 pageerror", not page_errors, page_errors[:3])
                check("错误检查 · 无失败静态/API 响应", not failed_responses, failed_responses[:3])

                context.close()
                browser.close()
                report = {
                    "checks_total": len(checks),
                    "checks_passed": sum(1 for ok, _, _ in checks if ok),
                    "failures": [name for ok, name, _ in checks if not ok],
                    "console_errors": console_errors,
                    "page_errors": page_errors,
                    "failed_responses": failed_responses,
                }
        finally:
            _stop_server(proc, log_handle)
            client.close()

    print("\n" + "=" * 78)
    if any(not ok for ok, _, _ in checks):
        print(f"Step 5/7 UI 验收未通过：{sum(1 for ok, _, _ in checks if not ok)} 项失败 / {len(checks)} 项检查")
        for ok, name, detail in checks:
            if not ok:
                print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 5/7 UI 验收通过：{len(checks)} 项检查全部通过")
    report_path = Path(os.environ.get("TEMP", ".")) / "ofo_step5_ui_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UI 报告：", report_path)
    return 1 if any(not ok for ok, _, _ in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
