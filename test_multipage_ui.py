#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 7 多页面浏览器回归。

验证五页 Hash 路由（#/workbench、#/setup、#/studio、#/deals、#/memory）、跨页 SSE 不中断、
页面职责与产物挂载、390px 无横向溢出，以及新页面骨架下的核心闭环。

默认自行启动临时 uvicorn + 临时记忆/线索/素材；不会触碰真实运行数据。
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
ROUTES = ["workbench", "setup", "studio", "deals", "memory"]
TITLE_BY_ROUTE = {
    "workbench": "把这一单，交给五位 Agent 接力",
    "setup": "先把一单说清楚，再让 Agent 动手",
    "studio": "对外只说，有证据的话",
    "deals": "把询盘谈成可履约的首单",
    "memory": "把这一单的经验，留给下一单",
}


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

    def landing_frame(page):
        for frame in page.frames:
            try:
                if frame.locator("#inquiry-form").count() > 0:
                    return frame
            except Exception:  # noqa: BLE001
                continue
        return None

    with tempfile.TemporaryDirectory(prefix="ofo_multipage_ui_", ignore_cleanup_errors=True) as td:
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
                extra_env={
                    "APP_ACCESS_USERNAME": "demo",
                    "APP_ACCESS_PASSWORD": "",
                    "EVENT_DELAY_MS": "110",
                },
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
                page.wait_for_timeout(800)

                # ---------- route shell ----------
                check("路由 · 默认进入 #/workbench", page.url.endswith("#/workbench") and page.locator("#page-workbench").is_visible(), page.url)
                check(
                    "品牌 · 作品名 / 英文副标（不含赛事与团队信息）",
                    page.locator(".brand-cn").inner_text() == "融境智航"
        and "全球跨境 OPC 智能决策与执行平台" in page.locator(".brand-work").inner_text()
                    and "RongJing Agent" in page.locator(".brand-en").inner_text()
                    and "融境智航" in page.title(),
                    f"{page.title()} | {page.locator('.brand-block').inner_text()[:120]}",
                )
                privacy_tokens = ("\u534e\u707f\u5956", "\u65b0\u9510\u8bbe\u8ba1", "\u5b9a\u5411\u4e3b\u9898", "\u878d\u00b7\u5408", "\u51fa\u6d77\u7b2c\u4e00\u5355", "\u53c2\u8d5b", "\u56e2\u961f\uff1a", "\u8d5b\u9053")
                all_text = f"{page.title()}\n{page.locator('body').text_content() or ''}"
                check(
                    "隐私 · 全页无非产品身份标识",
                    page.locator(".team-chip, .track-strip, .award-line").count() == 0
                    and not any(token in all_text for token in privacy_tokens),
                    [token for token in privacy_tokens if token in all_text],
                )
                check("导航 · 五个页面入口完整", page.locator(".main-nav-link").count() == 5 and [a.get_attribute("data-route") for a in page.locator(".main-nav-link").all()] == ROUTES)
                check("工作台 · 页面标题与五 Agent 团队存在", "把这一单，交给五位 Agent 接力" in page.locator("#workbenchTitle").inner_text() and page.locator("#teamStrip .agent-card").count() == 5)

                for idx, route in enumerate(ROUTES):
                    if route != "workbench":
                        go(page, route)
                    page.wait_for_timeout(350)
                    visible = page.evaluate("[...document.querySelectorAll('.page-view')].filter(v => !v.hidden).map(v => v.dataset.page)")
                    active = page.evaluate("[...document.querySelectorAll('.main-nav-link.is-active')].map(a => a.dataset.route)")
                    dims = page.evaluate("({sw: document.documentElement.scrollWidth, iw: window.innerWidth})")
                    check(
                        f"路由 · #/{route} 仅显示本页且导航高亮",
                        visible == [route] and active == [route] and TITLE_BY_ROUTE[route] in page.locator(f"#page-{route} h1").inner_text(),
                        f"visible={visible} active={active}",
                    )
                    check(f"布局 · #/{route} 1440 无横向溢出", dims["sw"] <= dims["iw"] + 1, dims)
                    page.screenshot(path=str(SCREEN_DIR / f"{43 + idx}-multipage-{route}.png"))
                check("标题 · 文档标题随页面更新", "长期记忆 · 融境智航" in page.title(), page.title())

                # ---------- per-page content responsibilities ----------
                go(page, "workbench")
                check(
                    "工作台 · 快捷操作 / 结果速览 / 雷达入口",
                    page.locator("#quickScenarioSwitch .wb-scenario-btn").count() == 2
                    and page.locator("#demoBtn").is_visible()
                    and page.locator("#pitchBtn").is_visible()
                    and page.locator("#outcomeRibbon").is_visible()
                    and page.locator("#radarCopyBtn").is_visible(),
                )
                go(page, "setup")
                check(
                    "任务与素材 · 场景/参数/询盘/素材输入均在独立页",
                    page.locator("#missionForm").is_visible()
                    and page.locator("#productName").is_visible()
                    and page.locator("#productDesc").is_visible()
                    and page.locator("#buyerInquiry").is_visible()
                    and page.locator("#logoUpload").count() == 1
                    and page.locator("#setupReadinessBadge").is_visible(),
                )
                go(page, "studio")
                check(
                    "独立站与营销 · 仅保留两个视图 + 预览框架",
                    page.locator("#studioTabs .studio-tab").count() == 2
                    and [b.get_attribute("data-tab") for b in page.locator("#studioTabs .studio-tab").all()] == ["landing_page", "marketing_pack"]
                    and page.locator("#landingFrame").count() == 1
                    and page.locator("#copyBtn").count() == 1,
                )
                go(page, "deals")
                check(
                    "报价与线索 · 报价/线索/SOP 同页",
                    page.locator("#dealsQuotationBody").count() == 1
                    and page.locator("#leadsBody").count() == 1
                    and page.locator("#leadsExportCsv").count() == 1
                    and page.locator(".sop-step").count() == 8
                    and page.locator("#dealCif").is_visible(),
                )
                go(page, "memory")
                check(
                    "长期记忆 · 本轮复盘 + 长期账本同页 + 返回工作台",
                    page.locator("#memoryInsightBody").count() == 1
                    and page.locator("#memoryDrawer").is_visible()
                    and page.locator("#memoryContent .mem-section").count() >= 5
                    and page.locator("#memoryClose").is_visible(),
                )

                # ---------- quick scenario on workbench ----------
                go(page, "workbench")
                page.locator("#quickScenarioSwitch .wb-scenario-btn[data-scenario='us_pet_feeder']").click()
                page.wait_for_timeout(350)
                check(
                    "跨页联动 · 工作台快捷场景改变任务底稿",
                    page.locator("#productName").input_value() == "智能无线宠物喂食器"
                    and page.locator("#targetCountry").input_value() == "美国"
                    and "B · 美国 · 喂食器" in page.locator("#quickScenarioLabel").inner_text()
                    and page.locator("#sumMarket").inner_text() == "美国",
                    page.locator("#quickScenarioLabel").inner_text(),
                )
                page.locator("#quickScenarioSwitch .wb-scenario-btn[data-scenario='germany_lamp']").click()
                page.wait_for_timeout(350)
                check(
                    "跨页联动 · 切回 A 场景且工作台仍停留",
                    page.locator("#productName").input_value() == "便携太阳能露营灯"
                    and page.locator("#page-workbench").is_visible()
                    and page.locator("#sumMarket").inner_text() == "德国",
                )

                # ---------- start on setup, navigate during run ----------
                go(page, "setup")
                page.locator("#startBtn").click()
                page.wait_for_timeout(160)
                running_now = page.locator("#globalRunStateLabel").inner_text()
                check("跨页 SSE · 在 setup 启动后停留本页且全局状态运行中", running_now == "协同运行中" and page.locator("#page-setup").is_visible(), running_now)
                go(page, "workbench")
                page.wait_for_selector(".event-item", timeout=12000)
                events_during = page.locator(".event-item").count()
                check("跨页 SSE · 切到工作台后事件流继续", events_during > 0 and page.locator("#runStateLabel").inner_text() == "协同运行中", f"events={events_during} state={page.locator('#runStateLabel').inner_text()}")
                go(page, "studio")
                page.wait_for_timeout(350)
                still_running = page.locator("#globalRunStateLabel").inner_text()
                check("跨页 SSE · 运行中切到 studio 未被打断", still_running == "协同运行中" and page.locator("#page-studio").is_visible(), still_running)
                go(page, "workbench")
                page.wait_for_selector("#runState[data-state='complete']", timeout=60000)
                page.wait_for_timeout(1000)
                check(
                    "跨页 SSE · 最终在工作台完成且保留完整事件",
                    page.locator("#runStateLabel").inner_text() == "已完成"
                    and page.locator("#globalRunStateLabel").inner_text() == "已完成"
                    and page.locator(".event-item").count() >= 30,
                    f"events={page.locator('.event-item').count()}",
                )
                check(
                    "工作台 · 驳回/通过/平台门禁/雷达/下一步状态",
                    page.locator(".event-item.is-reject").count() == 1
                    and page.locator(".event-item.is-pass").count() == 1
                    and page.locator(".platform-gate-section").count() >= 2
                    and "★" not in page.locator("#radarMeta").inner_text()
                    and "已通过" in page.locator("#wbStatusStudio").inner_text()
                    and "报价单" in page.locator("#wbStatusDeals").inner_text()
                    and "历史" in page.locator("#wbStatusMemory").inner_text(),
                    page.locator("#wbStatusStudio").inner_text(),
                )
                check("工作台 · 结果速览不再截断合规辩论摘要", "v2 合规通过" in page.locator("#sumDebate").inner_text(), page.locator("#sumDebate").inner_text())

                # ---------- studio views after run ----------
                go(page, "studio")
                page.wait_for_timeout(800)
                landing = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check(
                    "独立站 · 默认 v2 且 07 表单 + CTA 正确",
                    "<html lang=\"de\"" in landing and "inquiry-form" in landing and "Angebot anfragen" in landing and "Jetzt bestellen" not in landing,
                )
                check("独立站 · 版本切换保留 v1/v2 + 移动设备预览", page.locator(".version-btn:visible").count() == 2 and page.locator(".device-btn").count() == 2)
                page.locator(".version-btn[data-version='v1']").click()
                page.wait_for_timeout(500)
                landing_v1 = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("独立站 · v1 仍保留被驳回的 100% 宣称以作对照", "100% Eco-Friendly" in landing_v1, landing_v1[:0])
                page.locator(".version-btn[data-version='v2']").click()
                page.wait_for_timeout(450)
                landing_v2 = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("独立站 · 切回 v2 后宣称已修正", "100% Eco-Friendly" not in landing_v2)
                page.locator(".device-btn[data-device='mobile']").click()
                page.wait_for_timeout(350)
                check("独立站 · 移动预览状态生效", "is-mobile" in (page.locator("#landingView").get_attribute("class") or ""))
                page.locator(".device-btn[data-device='desktop']").click()
                page.wait_for_timeout(250)

                page.locator(".studio-tab[data-tab='marketing_pack']").click()
                page.wait_for_timeout(500)
                marketing = page.locator("#markdownBody").inner_text()
                check(
                    "营销 · 独立页承载分平台文案 / 渠道脚本 / 关键词 / 冷启动",
                    "分平台社媒文案与标签组" in marketing
                    and "分渠道短视频脚本" in marketing
                    and "关键词词库" in marketing
                    and "首单冷启动获客与触达话术" in marketing
                    and page.locator("#markdownBody table").count() >= 2,
                )
                check("营销 · 使用独立站页的复制/下载按钮上下文", page.locator("#artifactTitle").inner_text() != "" and page.locator("#downloadBtn").is_enabled())
                page.locator("#copyBtn").click()
                page.wait_for_timeout(450)
                try:
                    clip = page.evaluate("navigator.clipboard.readText()")
                except Exception:  # noqa: BLE001
                    clip = ""
                check("营销 · 复制当前营销包正文", "TikTok" in clip and len(clip) > 500, f"len={len(clip)}")
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#downloadBtn").click()
                    dl = dl_info.value
                    check("营销 · 下载 v2 营销包 Markdown（中文安全文件名）", dl.suggested_filename.endswith(".md") and "营销" in dl.suggested_filename, dl.suggested_filename)
                except Exception as exc:  # noqa: BLE001
                    check("营销 · 下载 v2 营销包 Markdown", False, str(exc)[:200])
                page.locator(".studio-tab[data-tab='landing_page']").click()
                page.wait_for_timeout(450)
                frame = landing_frame(page)
                check("独立站 · iframe 可定位并可见", frame is not None and frame.locator("#inquiry-form").is_visible())
                if frame is not None:
                    page.locator("#landingFrame").scroll_into_view_if_needed()
                    page.wait_for_timeout(180)
                    frame.locator("#inquiry").scroll_into_view_if_needed()
                    frame.locator("#inquiry-name").fill("联调测试买家")
                    frame.locator("#inquiry-email").fill("multi.page@example.com")
                    frame.locator("#inquiry-quantity").fill("300")
                    frame.locator("#inquiry-message").fill("Please share compliance documents and CIF quote.")
                    frame.locator(".inquiry-submit").click()
                    frame.locator("#inquiry-status.is-visible").wait_for(timeout=7000)
                    page.wait_for_timeout(900)
                    check("独立站 · 模拟留资成功并更新全局线索计数", "gespeichert" in frame.locator("#inquiry-status").inner_text() and page.locator("#leadCount").inner_text() == "1")
                    leads = client.get(f"{base_url}/api/leads", timeout=10.0).json()
                    check("线索 · 页面提交真实写入本地 leads.json", leads.get("count") == 1 and leads["leads"][0].get("email") == "multi.page@example.com")

                # ---------- deals page ----------
                go(page, "deals")
                page.wait_for_selector("#leadsBody .lead-card", timeout=8000)
                page.wait_for_timeout(450)
                quote = page.locator("#dealsQuotationBody").inner_text()
                lead_text = page.locator("#leadsBody").inner_text()
                check("报价页 · 阶梯报价单完整渲染（CIF/成本/敏感性/邮件）", "海外 B2B 询盘报价单" in quote and "2.4 EXW / FOB" in quote and "敏感性" in quote and "回复邮件" in quote, f"len={len(quote)}")
                check("报价页 · KPI 与报价单一致", "27.91" in page.locator("#dealCif").inner_text() and "50.57" in page.locator("#dealRetail").inner_text() and "29.99%" in page.locator("#dealMargin").inner_text() and page.locator("#dealLeadCount").inner_text() == "1")
                check("线索页 · 展示真实线索与下一步建议", "联调测试买家" in lead_text and "multi.page@example.com" in lead_text and "300" in lead_text and "建议跟进" in lead_text)
                check("线索页 · 无弹窗，导出按钮直接可用", page.locator("#leadsModal").count() == 0 and page.locator("#leadsExportCsv").is_enabled() and page.locator("#leadsExportJson").is_enabled())
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#leadsExportCsv").click()
                    csv_dl = dl_info.value
                    csv_raw = Path(csv_dl.path()).read_bytes()
                    check("线索页 · CSV 导出带 BOM 且含线索字段", csv_dl.suggested_filename.endswith(".csv") and csv_raw.startswith(b"\xef\xbb\xbf") and "multi.page@example.com" in csv_raw.decode("utf-8-sig", errors="replace"), csv_dl.suggested_filename)
                except Exception as exc:  # noqa: BLE001
                    check("线索页 · CSV 导出", False, str(exc)[:200])
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#leadsExportJson").click()
                    js = json.loads(Path(dl_info.value.path()).read_text(encoding="utf-8"))
                    check("线索页 · JSON 导出可解析", js.get("count") == 1 and js["leads"][0].get("email") == "multi.page@example.com")
                except Exception as exc:  # noqa: BLE001
                    check("线索页 · JSON 导出", False, str(exc)[:200])
                page.locator("#quoteCopyBtn").click()
                page.wait_for_timeout(450)
                try:
                    quote_clip = page.evaluate("navigator.clipboard.readText()")
                except Exception:  # noqa: BLE001
                    quote_clip = ""
                check("报价页 · 独立复制按钮复制的是报价单", "海外 B2B 询盘报价单" in quote_clip and len(quote_clip) > 500, f"len={len(quote_clip)}")
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#quoteDownloadBtn").click()
                    qdl = dl_info.value
                    check("报价页 · 独立下载按钮生成报价单文件", qdl.suggested_filename.endswith(".md") and "报价与跟单" in qdl.suggested_filename, qdl.suggested_filename)
                except Exception as exc:  # noqa: BLE001
                    check("报价页 · 独立下载按钮", False, str(exc)[:200])

                # ---------- memory page ----------
                go(page, "memory")
                page.wait_for_timeout(700)
                insight = page.locator("#memoryInsightBody").inner_text()
                ledger = page.locator("#memoryContent").inner_text()
                stats = page.locator("#memoryStats .mem-stat").count()
                check("记忆页 · 本轮复盘同步挂载", "长期记忆复盘" in insight and "便携太阳能露营灯" in insight, f"len={len(insight)}")
                check("记忆页 · 长期账本含品牌/偏好/踩坑/策略/历史", stats == 4 and page.locator("#memoryContent .mem-section").count() >= 5 and "品牌基因" in ledger and "融境智航" in ledger)
                check("记忆页 · 每条踩坑/策略展示 reuse_advice", page.locator("#memoryContent .mem-reuse").count() >= 6 and "后续复用建议" in ledger)
                check("记忆页 · 记忆计数随本轮增长", page.locator("#memoryCount").inner_text() == "2", page.locator("#memoryCount").inner_text())
                page.locator("#memoryInsightCopyBtn").click()
                page.wait_for_timeout(400)
                try:
                    mem_clip = page.evaluate("navigator.clipboard.readText()")
                except Exception:  # noqa: BLE001
                    mem_clip = ""
                check("记忆页 · 独立复制本轮复盘", "长期记忆复盘" in mem_clip, f"len={len(mem_clip)}")

                # ---------- deep links and reset ----------
                page.goto(base_url + "/#/studio", wait_until="load", timeout=45000)
                page.wait_for_selector("#page-studio:not([hidden])", timeout=8000)
                page.wait_for_timeout(500)
                check("深链 · 直接打开 #/studio 显示独立站与营销", page.locator("#page-studio").is_visible() and page.locator(".main-nav-link.is-active").get_attribute("data-route") == "studio")
                page.goto(base_url + "/#/deals", wait_until="load", timeout=45000)
                page.wait_for_selector("#page-deals:not([hidden])", timeout=8000)
                page.wait_for_timeout(500)
                check("深链 · 直接打开 #/deals 显示报价与线索", page.locator("#page-deals").is_visible() and page.locator(".main-nav-link.is-active").get_attribute("data-route") == "deals")
                page.goto(base_url + "/#/not-a-route", wait_until="load", timeout=45000)
                page.wait_for_timeout(600)
                check("路由 · 未知 Hash 回退工作台", page.locator("#page-workbench").is_visible() and page.url.endswith("#/workbench"), page.url)

                # reload loses in-memory artifacts by design; run once more for the 390 checks
                page.goto(base_url + "/#/workbench", wait_until="load", timeout=45000)
                page.wait_for_timeout(600)
                page.locator("#startBtn").click()
                page.wait_for_selector("#runState[data-state='complete']", timeout=60000)
                page.wait_for_timeout(800)

                # ---------- 390px across all pages ----------
                page.set_viewport_size({"width": 390, "height": 820})
                page.wait_for_timeout(350)
                for idx, route in enumerate(ROUTES):
                    go(page, route)
                    page.wait_for_timeout(550)
                    dims = page.evaluate(
                        """() => {
                            const visible = [...document.querySelectorAll('.page-view')].filter(v => !v.hidden).map(v => v.dataset.page);
                            return {sw: document.documentElement.scrollWidth, iw: window.innerWidth, visible,
                                    nav: [...document.querySelectorAll('.main-nav-link')].filter(a => {const r=a.getBoundingClientRect(); return r.width>0 && r.left>=-1 && r.right<=innerWidth+1;}).length,
                                    header: Math.round(document.querySelector('.top-shell').getBoundingClientRect().height)};
                        }"""
                    )
                    check(
                        f"390px · #/{route} 无文档横向溢出 / 导航全部可见",
                        dims["sw"] <= dims["iw"] + 1 and dims["visible"] == [route] and dims["nav"] == 5 and dims["header"] <= 220,
                        dims,
                    )
                    page.screenshot(path=str(SCREEN_DIR / f"{48 + idx}-multipage-390-{route}.png"))
                # key controls on narrow
                check("390px · 顶部启动/停止/重置仍可用", page.locator("#startBtn").is_visible() and page.locator("#stopBtn").count() == 1 and page.locator("#resetTaskBtn").is_visible())
                go(page, "deals")
                page.wait_for_timeout(350)
                check("390px · 线索卡片、KPI 与导出按钮可见", page.locator("#leadsBody .lead-card").count() == 1 and page.locator("#leadsExportCsv").is_visible() and page.locator("#dealCif").is_visible())
                go(page, "workbench")
                page.wait_for_timeout(350)
                check("390px · 记忆入口与工作台事件时间线可见", page.locator("#memoryBtn").is_visible() and page.locator("#timeline").is_visible())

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
        print(f"Step 7 多页面 UI 验收未通过：{sum(1 for ok, _, _ in checks if not ok)} 项失败 / {len(checks)} 项检查")
        for ok, name, detail in checks:
            if not ok:
                print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 7 多页面 UI 验收通过：{len(checks)} 项检查全部通过")
    report_path = Path(os.environ.get("TEMP", ".")) / "ofo_multipage_ui_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UI 报告：", report_path)
    return 1 if any(not ok for ok, _, _ in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
