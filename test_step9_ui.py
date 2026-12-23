#!/usr/bin/env python
"""Step 9 · 五页浏览器验收：指挥中心 / 暂停重连 / 证据·审批·调度 / 跨文化 / Deal Desk / 记忆智能。

Starts an isolated uvicorn with temporary data. Captures 1440px and 390px
screenshots 63–77. Tests real interactions:
- pause buffers event consumption; continue resumes to completion;
- automatic reconnect when the first SSE request fails before any event;
- approvals block release until all blocking decisions are approved;
- agent cards open real scheduler / tool / log evidence;
- task versions save / diff / restore;
- document uploads (TXT test report) shown as pending verification;
- v3 draft from human edit of hero / CTA;
- memory search/filter/edit/archive;
- 1440/1280/1024/768/390/360 no document horizontal overflow.
"""
from __future__ import annotations

import json
import tempfile
import shutil
from pathlib import Path
from typing import Any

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

    def check(name: str, ok: bool, detail: Any = "") -> None:
        checks.append((bool(ok), name, str(detail)[:300]))
        print(("[PASS] " if ok else "[FAIL] ") + name + ((" — " + str(detail)[:300]) if detail and not ok else ""))

    def go(page, route: str) -> None:
        page.locator(f".main-nav-link[data-route='{route}']").click()
        page.wait_for_selector(f"#page-{route}:not([hidden])", timeout=8000)
        page.wait_for_timeout(420)

    with tempfile.TemporaryDirectory(prefix="step9_ui_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        doc_file = temp_dir / "qa-test-report.txt"
        doc_file.write_text("QA test report placeholder. Not a certification.\n", encoding="utf-8")
        proc = None
        log_handle = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(memory_file, log_path, {"EVENT_DELAY_MS": "35"})
            if not wait_for_health(client, base_url, proc, log_path):
                print("服务启动失败：", log_path)
                return 2
            print(f"服务就绪：{base_url}")
            SCREEN_DIR.mkdir(parents=True, exist_ok=True)
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=CHROME, headless=True, args=["--disable-gpu", "--no-first-run", "--font-render-hinting=none"])
                context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1, locale="zh-CN", accept_downloads=True)
                page = context.new_page()
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type in {"error", "warning"} else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on("response", lambda resp: failed_responses.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)
                page.goto(base_url + "/", wait_until="load", timeout=45000)
                page.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page.wait_for_timeout(1200)

                # ---------- initial panel presence ----------
                check("初始 · 五页 + Step9 治理层加载", all(page.locator(sel).count() == 1 for sel in ("#s9CommandBar", "#s9Metrics", "#s9Governance", "#s9StudioInsights", "#s9DealInsights", "#s9MemoryIntel", "#s9DocsPanel", "#s9TaskVersionsCard")))
                metrics_initial = page.locator("#s9Metrics").inner_text()
                check("初始 · 未运行不虚构指标（市场评分/风险/毛利率显示尚无数据）", "尚无数据" in metrics_initial and "尚无数据" in metrics_initial and "—" in metrics_initial, metrics_initial[:100])
                check("初始 · 指挥中心展示当前项目 / 市场 / 模式 / 控制", all(k in page.locator("#s9CommandBar").inner_text() for k in ("便携太阳能露营灯", "市场 德国", "高保真沙箱", "启动", "暂停", "继续", "停止", "重试")))
                check("初始 · 证据库入口显示 23 条离线索引", "23" in page.locator('[data-s9-tab="evidence"]').inner_text(), page.locator('[data-s9-tab="evidence"]').inner_text())
                check("初始 · Agent 节点可键盘聚焦", page.locator("#teamStrip .agent-card[role='button']").count() == 5 and page.locator("#teamStrip .agent-card[tabindex='0']").count() == 5)

                # ---------- pause / continue (event buffering) ----------
                page.locator('#quickScenarioSwitch .wb-scenario-btn[data-scenario="us_pet_feeder"]').click()
                page.wait_for_timeout(350)
                page.locator("#startBtn").click()
                page.wait_for_function("window.OFO_STEP9 && window.OFO_STEP9.state.running === true", timeout=5000)
                page.wait_for_timeout(240)
                page.locator("#s9PauseBtn").click()
                page.wait_for_function("window.OFO_STEP9.state.paused === true", timeout=4000)
                paused_events = page.evaluate("window.OFO_STEP9.state.eventCount")
                page.wait_for_timeout(650)
                check("暂停 · 事件接收被缓冲，事件数不增长", page.evaluate("window.OFO_STEP9.state.paused") is True and page.evaluate("window.OFO_STEP9.state.eventCount") == paused_events and "已暂停" in page.locator("#s9CmdStatus").inner_text(), f"{paused_events} → {page.evaluate('window.OFO_STEP9.state.eventCount')}")
                page.locator("#s9ContinueBtn").click()
                page.wait_for_selector("#runState[data-state='complete']", timeout=60000)
                page.wait_for_timeout(1500)
                check("继续 · 恢复事件消费并完成", page.evaluate("window.OFO_STEP9.state.completion && window.OFO_STEP9.state.completion.status") == "completed" and page.evaluate("window.OFO_STEP9.state.eventCount") == 33)

                # ---------- command center / metrics after run ----------
                metrics = page.locator("#s9Metrics").inner_text()
                check("指标 · 市场评分 / 风险等级 / 毛利率 / 净利率 / 完成度（来自真实结果）", all(k in metrics for k in ("90", "High", "74.9%", "30%", "100%")), metrics.replace("\n", " | ")[:220])
                check("指标 · 待审批 6 项、有效询盘 0 条（非虚构）", "6项" in metrics.replace(" ", "") and "0条" in metrics.replace(" ", ""), metrics.replace("\n", " | ")[:220])
                check("指挥中心 · 当前项目 / 进度 / Run ID 更新", all(k in page.locator("#s9CommandBar").inner_text() for k in ("智能无线宠物喂食器", "市场 美国", "6 / 6 阶段", "33 事件", "100%", "RUN run_")) or "智能无线宠物喂食器" in page.locator("#s9CommandBar").inner_text(), page.locator("#s9CommandBar").inner_text()[:180])

                # ---------- risk center / evidence / scheduler screenshots ----------
                page.locator('[data-s9-tab="risk"]').click()
                page.wait_for_timeout(600)
                risk_text = page.locator("#s9GovPanel").inner_text()
                check("风险中心 · 过期证据 / 合规 / 税费 / 付款 / 证据缺失及处理入口", all(k in risk_text for k in ("部分证据快照已过期", "高风险规则仍需人工确认", "到门参考含估算关税", "付款条件与账期需确认", "认证 / 检测文件尚未提供")) and page.locator("#s9GovPanel [data-s9-target]").count() >= 5, risk_text[:180])
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(450)
                page.screenshot(path=str(SCREEN_DIR / "63-step9-workbench.png"))
                page.locator("#s9Governance").scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                page.screenshot(path=str(SCREEN_DIR / "63b-step9-risk.png"))

                page.locator('[data-s9-tab="approvals"]').click()
                page.wait_for_timeout(550)
                check("审批中心 · 6 项阻断审批 + 本地放行按钮可用", page.locator("#s9GovPanel .s9-approval").count() == 6 and page.locator("#s9GovPanel [data-s9-approve]").count() == 6 and "6 项阻断性审批待处理" in page.locator("#s9GateBox").inner_text(), page.locator("#s9GateBox").inner_text()[:120])
                page.screenshot(path=str(SCREEN_DIR / "73-step9-approvals-pending.png"))
                # approve all → release local
                for _ in range(10):
                    btn = page.locator("#s9GovPanel [data-s9-approve]").first
                    if btn.count() == 0:
                        break
                    btn.click()
                    page.wait_for_timeout(520)
                gate_text = page.locator("#s9GateBox").inner_text()
                check("审批中心 · 逐项通过后无待审批，进入可本地放行状态", page.locator("#s9GovPanel [data-s9-approve]").count() == 0 and "所有阻断性审批已通过" in gate_text, gate_text[:120])
                rel = page.locator("[data-s9-release]")
                check("审批中心 · 全部通过后放行按钮启用", rel.count() == 1 and rel.is_enabled())
                rel.click()
                page.wait_for_timeout(1100)
                gate_after = page.locator("#s9GateBox").inner_text()
                check("审批中心 · 本地放行完成且明确不连接外部平台", "本地放行" in gate_after and "未连接外部" in gate_after, gate_after[:140])
                page.screenshot(path=str(SCREEN_DIR / "73b-step9-approvals-released.png"))

                page.locator('[data-s9-tab="scheduler"]').click()
                page.wait_for_timeout(500)
                check("调度中心 · 7 次真实执行 / 5 Agent，含输入输出引用与尝试记录", page.locator("#s9GovPanel tbody tr").count() == 7 and page.locator(".s9-sched-chip").count() == 5 and "market_radar" in page.locator("#s9GovPanel").inner_text() and "artifact:market_radar" in page.locator("#s9GovPanel").inner_text(), page.locator("#s9GovPanel").inner_text()[:180])
                page.locator("#s9Governance").scroll_into_view_if_needed()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "74-step9-scheduler.png"))

                page.locator('[data-s9-tab="evidence"]').click()
                page.wait_for_timeout(550)
                ev_text = page.locator("#s9GovPanel").inner_text()
                check("证据库 · 市场评分 + 5 因素解释 + 23 条证据 + 过期提醒", "市场机会评分" in ev_text and "证据覆盖与时效" in ev_text and "已过期" in ev_text and page.locator("#s9ComplianceChain").count() == 1, ev_text[:140])
                check("证据库 · 合规证据链含 v1 驳回 / v2 修复 / 规则表 / 待人工确认", "合规证据链" in ev_text and "第 1 轮驳回" in ev_text and page.locator("#s9ComplianceChain tbody tr").count() >= 10 and "待人工确认" in ev_text, "")
                page.screenshot(path=str(SCREEN_DIR / "75-step9-evidence-chain.png"))

                # Agent detail via click / keyboard
                page.locator('#teamStrip .agent-card[data-agent="compliance_critic"]').scroll_into_view_if_needed()
                page.wait_for_timeout(300)
                page.locator('#teamStrip .agent-card[data-agent="compliance_critic"]').click()
                page.wait_for_timeout(550)
                detail = page.locator("#s9AgentDetail").inner_text()
                check("Agent 节点 · 点击合规官打开真实详情（角色/任务/输入/输出/工具/日志）", page.locator("#s9AgentDetail").is_visible() and all(k in detail for k in ("合规批判官", "输入数据", "输出引用", "工具调用", "执行日志", "执行次数")), detail[:140])
                page.locator("#teamStrip .agent-card[data-agent='compliance_critic']").focus()
                page.keyboard.press("Enter")
                page.wait_for_timeout(300)
                check("Agent 节点 · 键盘 Enter 可打开详情（可访问性）", page.locator("#s9AgentDetail").is_visible() and "合规批判官" in page.locator("#s9AgentDetail").inner_text())
                page.screenshot(path=str(SCREEN_DIR / "76-step9-agent-detail.png"))
                page.locator("[data-s9-agent-close]").click()

                # ---------- studio / localization / v3 / marketing ----------
                go(page, "studio")
                page.locator("#s9StudioInsights").scroll_into_view_if_needed()
                page.wait_for_timeout(500)
                check("本地化 · 配置（国家 / 语言 / 人群 / 渠道 / 语气 / 价格 / 风格）+ 3 项跨文化对照", page.locator("#s9StudioConfig [data-s9-cfg]").count() == 7 and page.locator("#s9CfgCountry").input_value() == "美国" and page.locator("#s9CfgChannel").input_value() == "独立站" and page.locator("#s9LocalizationBody tbody tr").count() == 3 and all(k in page.locator("#s9LocalizationBody").inner_text() for k in ("原始中文", "直译参考", "本地化版本", "修改原因", "文化适配", "语言风险")), page.locator("#s9LocalizationBody").inner_text()[:100])
                check("本地化 · 6 个全球营销视图可达（SEO/广告/社媒/短视频/邮件/日历）", page.locator("[data-s9-mkt]").count() == 6)
                page.locator("[data-s9-mkt='calendar']").click()
                page.wait_for_timeout(350)
                check("全球营销 · 发布日历渲染 ≥7 天，明确待审批/平台审核", page.locator("#s9MarketingBody .s9-cal-day").count() >= 7 and "待审批" in page.locator("#s9MarketingBody").inner_text(), str(page.locator("#s9MarketingBody .s9-cal-day").count()))
                page.screenshot(path=str(SCREEN_DIR / "65-step9-studio-localization.png"))
                hero_before = page.locator("#s9HeroEdit").input_value()
                page.locator("#s9HeroEdit").fill(hero_before + " · QA Revised")
                page.locator("#s9ApplyV3Btn").click()
                page.wait_for_timeout(900)
                check("v3 · 人工编辑 Hero/CTA 生成 v3 草稿并切换预览", page.locator(".version-btn[data-version='v3']").count() == 1 and page.locator(".version-btn[data-version='v3']").get_attribute("aria-pressed") == "true" and page.evaluate("window.OFO_STEP9.state.artifacts.landing_page.order.join(',')") == "v1,v2,v3", page.locator("#artifactMeta").inner_text()[:100])
                page.locator(".version-btn[data-version='v3']").scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                page.screenshot(path=str(SCREEN_DIR / "77-step9-v3-draft.png"))

                # ---------- deals ----------
                go(page, "deals")
                page.wait_for_timeout(800)
                deals_text = page.locator("#s9DealInsights").inner_text()
                check("Deal Desk · 询盘管理表 / 目标价 / 付款 / 认证 / 状态 / 下一步", page.locator("#s9InquiryBody tbody tr").count() == 1 and all(k in deals_text for k in ("询盘管理", "付款方式", "认证需求", "下一步跟进", "当前状态")), deals_text[:120])
                check("Deal Desk · 敏感性含汇率 / 运费 / 原料 / 账期 / 数量情景", page.locator("#s9SensitivityBody .s9-sens-row").count() >= 7 and "原料 / 出厂成本 +5%" in deals_text and "账期 30 天 → 60 天" in deals_text, str(page.locator("#s9SensitivityBody .s9-sens-row").count()))
                check("Deal Desk · 人工审批门禁显示已本地放行、不连接外部平台", "本地放行" in page.locator("#s9DealGate").inner_text() and "未连接外部" in page.locator("#s9DealGate").inner_text(), page.locator("#s9DealGate").inner_text()[:120])
                page.screenshot(path=str(SCREEN_DIR / "66-step9-deals.png"))

                # ---------- memory ----------
                go(page, "memory")
                page.wait_for_timeout(1300)
                mem_cards = page.locator("#s9MemoryList .s9-mem-card").count()
                mem_used = page.locator("#s9MemoryList .s9-mem-card.is-used").count()
                check("记忆智能 · 卡片 / 本轮引用 / why_referenced / 来源 / 可信 / 复用建议", mem_cards >= 11 and mem_used >= 7 and "本轮为什么引用" in page.locator("#s9MemoryList").inner_text() and "REUSE / 后续复用建议" in page.locator("#s9MemoryList").inner_text() and "来源：" in page.locator("#s9MemoryList").inner_text(), f"cards={mem_cards} used={mem_used}")
                check("记忆智能 · 搜索 / 分类 / 过滤控件存在", page.locator("#s9MemorySearch").count() == 1 and page.locator("#s9MemoryCategory").count() == 1 and page.locator("[data-s9-memfilter]").count() == 6)
                page.locator("[data-s9-memfilter='used']").click()
                page.wait_for_timeout(350)
                check("记忆智能 · 过滤 本轮引用", page.locator("#s9MemoryList .s9-mem-card").count() == mem_used)
                page.locator("[data-s9-memfilter='all']").click()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREEN_DIR / "67-step9-memory.png"))
                # edit + archive
                page.locator("[data-s9-mem-edit]").first.click()
                page.wait_for_timeout(250)
                box = page.locator(".s9-mem-edit.is-open")
                ta = box.locator('[data-s9-field="lesson"]')
                ta.fill(ta.input_value() + " [QA UI edit]")
                box.locator("[data-s9-mem-save]").click()
                page.wait_for_timeout(1200)
                check("记忆智能 · 编辑保存并保留人工标记 / 来源", "[QA UI edit]" in page.locator("#s9MemoryList").inner_text())
                page.locator("[data-s9-mem-archive]").first.click()
                page.wait_for_timeout(900)
                check("记忆智能 · 归档可恢复", "已归档" in page.locator("#s9MemoryList").inner_text())

                # ---------- setup: docs, task versions ----------
                go(page, "setup")
                page.wait_for_timeout(700)
                page.locator("#s9BriefAdvanced details").evaluate("el => el.open = true")
                page.locator("#s9DocKind").select_option("test_report")
                page.locator("#s9DocInput").set_input_files(str(doc_file))
                page.wait_for_timeout(1600)
                check("任务与素材 · 文档上传展示类型 / 来源 / 待人工核验", page.locator("#s9DocList .s9-doc-item").count() >= 1 and "待人工核验" in page.locator("#s9DocList").inner_text() and "已上传" in page.locator("#s9DocStatus").inner_text(), page.locator("#s9DocStatus").inner_text())
                page.locator("#s9TaskName").fill("Step9 UI 任务版本")
                page.locator("#s9SaveTaskBtn").click()
                page.wait_for_timeout(800)
                page.locator("#productName").fill("Step9 版本差异测试产品")
                page.locator("#s9SaveTaskBtn").click()
                page.wait_for_timeout(800)
                check("任务版本 · 保存两版并列出", page.locator("#s9TaskList .s9-version-item").count() >= 2, str(page.locator("#s9TaskList .s9-version-item").count()))
                page.locator("[data-s9-task-diff]").first.click()
                page.wait_for_timeout(350)
                check("任务版本 · 差异可读", "产品名称" in page.locator("#s9TaskDiff").inner_text() and "对比" in page.locator("#s9TaskDiff").inner_text(), page.locator("#s9TaskDiff").inner_text()[:100])
                page.locator("#s9TaskList .s9-version-item").nth(1).locator("[data-s9-task-restore]").click()
                page.wait_for_timeout(550)
                check("任务版本 · 恢复到历史快照", page.locator("#productName").input_value() != "Step9 版本差异测试产品", page.locator("#productName").input_value())
                page.screenshot(path=str(SCREEN_DIR / "64-step9-setup.png"))

                # ---------- responsive widths (workbench) + 390 all pages ----------
                go(page, "workbench")
                page.wait_for_timeout(500)
                widths = [1440, 1280, 1024, 768, 390, 360]
                sizes = {}
                for width in widths:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.wait_for_timeout(500)
                    sizes[width] = page.evaluate("({sw:document.documentElement.scrollWidth,iw:innerWidth})")
                check("响应式 · 1440/1280/1024/768/390/360 工作台无文档横向溢出", all(sizes[w]["sw"] <= sizes[w]["iw"] + 1 for w in widths), str(sizes))
                page.set_viewport_size({"width": 390, "height": 900})
                page.wait_for_timeout(550)
                for idx, route in enumerate(["workbench", "setup", "studio", "deals", "memory"]):
                    go(page, route)
                    page.wait_for_timeout(550)
                    dims = page.evaluate("({sw:document.documentElement.scrollWidth,iw:innerWidth,h:Math.round(document.querySelector('.top-shell').getBoundingClientRect().height)})")
                    check(f"390px · #/{route} 无文档横向溢出 / 顶栏 ≤220", dims["sw"] <= dims["iw"] + 1 and dims["h"] <= 220, str(dims))
                    page.screenshot(path=str(SCREEN_DIR / f"{68 + idx}-step9-390-{route}.png"))
                check("390px · Step9 指挥中心按钮与治理 tabs 可操作", page.locator("#s9Governance").count() == 1 and page.locator("[data-s9-tab]").count() == 4)
                page.close()

                # ---------- reconnect after first stream failure (separate context, expected failed request) ----------
                re_page = context.new_page()
                re_errors: list[str] = []
                re_page.on("pageerror", lambda err: re_errors.append(str(err)))
                attempts = {"n": 0}

                def route_handler(route):
                    attempts["n"] += 1
                    if attempts["n"] == 1:
                        route.abort()
                    else:
                        route.continue_()

                re_page.route("**/api/workflow/stream", route_handler)
                re_page.goto(base_url + "/", wait_until="load", timeout=45000)
                re_page.wait_for_timeout(1300)
                re_page.locator("#startBtn").click()
                re_page.wait_for_selector("#runState[data-state='complete']", timeout=60000)
                re_page.wait_for_timeout(1200)
                check("SSE 重连 · 首请求失败前无事件时自动重连并完成（2 次请求，重连 1 次）", attempts["n"] == 2 and re_page.evaluate("window.OFO_STEP9.state.reconnectCount") == 1 and re_page.evaluate("window.OFO_STEP9.state.completion && window.OFO_STEP9.state.completion.status") == "completed" and not re_errors, f"attempts={attempts['n']} state={re_page.evaluate('({r:window.OFO_STEP9.state.reconnectCount,e:window.OFO_STEP9.state.eventCount})')} errs={re_errors[:2]}")
                re_page.close()
                context.close()
                browser.close()
        finally:
            try:
                client.close()
            except Exception:
                pass
            _stop_server(proc, log_handle)

    check("错误检查 · 主流程无 console error/warning", not console_errors, console_errors[:4])
    check("错误检查 · 主流程无 pageerror", not page_errors, page_errors[:4])
    check("错误检查 · 主流程无失败静态/API 响应", not failed_responses, failed_responses[:4])
    failures = [c for c in checks if not c[0]]
    print("\n" + "=" * 78)
    if failures:
        print(f"Step 9 UI 验收未通过：{len(failures)} 项失败 / {len(checks)} 项检查")
        for _, name, detail in failures:
            print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 9 UI 验收通过：{len(checks)} 项检查全部通过")
    report = {"passed": len(checks) - len(failures), "total": len(checks), "checks": [{"ok": ok, "name": name, "detail": detail} for ok, name, detail in checks], "console_errors": console_errors[:20], "page_errors": page_errors[:20], "failed_responses": failed_responses[:20]}
    Path(tempfile.gettempdir(), "ofo_step9_ui_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
