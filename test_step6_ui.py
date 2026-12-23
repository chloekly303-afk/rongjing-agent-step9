#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 6/7 浏览器回归：素材、线索、平台门禁、多市场与 390px。

按新多页面结构重写：
- 素材上传 / 预览 / 切换 / 回退在「任务与素材」；
- 平台门禁 + 素材挂载在「独立站与营销」；
- 真实线索提交、线索列表与 CSV/JSON 导出在「报价与线索」；
- 390px 长期记忆账本（reuse_advice）与顶栏重置当前任务；
- 浏览器内法国美妆（fr）与日本电子（ja）完整运行。

默认启动临时服务与临时数据目录，不触碰真实库。截图 37–42。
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
from test_step6 import _make_png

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
        page.wait_for_timeout(230)

    def landing_frame(page):
        for frame in page.frames:
            try:
                if frame.locator("#inquiry-form").count() > 0:
                    return frame
            except Exception:  # noqa: BLE001
                continue
        return None

    def fill_setup(page, *, name: str, desc: str, cost: str, weight: str, country: str, channel: str, inquiry: str) -> None:
        go(page, "setup")
        if page.locator("#contextPanel").get_attribute("hidden") is not None:
            page.locator("#contextToggle").click()
            page.wait_for_timeout(220)
        page.locator("#productName").fill(name)
        page.locator("#productDesc").fill(desc)
        page.locator("#costCny").fill(cost)
        page.locator("#weightKg").fill(weight)
        page.locator("#targetCountry").select_option(country)
        page.locator("#targetChannel").select_option(channel)
        page.locator("#buyerInquiry").fill(inquiry)
        page.wait_for_timeout(250)

    with tempfile.TemporaryDirectory(prefix="ofo_step6_ui_mp_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        logo_path = temp_dir / "brand-logo.png"
        product_path = temp_dir / "pet-feeder.png"
        logo_path.write_bytes(_make_png(96, 96, (229, 160, 74)))
        product_path.write_bytes(_make_png(320, 240, (20, 84, 70)))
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
                page = context.new_page()
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type in {"error", "warning"} else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))
                page.on("response", lambda resp: failed_responses.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)
                page.goto(base_url + "/", wait_until="load", timeout=45000)
                page.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page.wait_for_timeout(700)

                # ---------- assets on setup page ----------
                check("初始 · 工作台线索入口与线索计数 0", page.locator("#leadsBtn").is_visible() and page.locator("#leadCount").inner_text() == "0")
                go(page, "setup")
                page.wait_for_timeout(350)
                check(
                    "任务与素材 · 默认显示内置 01 / SVG 兜底",
                    page.locator("#logoAssetPreview .asset-fallback").inner_text() == "01"
                    and page.locator("#productAssetPreview .asset-fallback").inner_text() == "SVG"
                    and page.locator("#logoAssetSelect option").count() == 1
                    and page.locator("#productAssetSelect option").count() == 1,
                )
                page.locator("#logoUpload").set_input_files(str(logo_path))
                page.wait_for_function("() => document.querySelector('#logoAssetMeta')?.textContent?.includes('已选择') && !!document.querySelector('#logoAssetPreview img')", timeout=15000)
                page.locator("#productUpload").set_input_files(str(product_path))
                page.wait_for_function("() => document.querySelector('#productAssetMeta')?.textContent?.includes('已选择') && !!document.querySelector('#productAssetPreview img')", timeout=15000)
                page.wait_for_timeout(500)
                asset_list = client.get(f"{base_url}/api/assets", timeout=15.0).json()
                check(
                    "素材 · 上传 Logo 与产品图并自动选中",
                    asset_list.get("count") == 2
                    and page.locator("#logoAssetSelect").input_value() != ""
                    and page.locator("#productAssetSelect").input_value() != ""
                    and "/api/assets/" in (page.locator("#logoAssetPreview img").get_attribute("src") or "")
                    and "/api/assets/" in (page.locator("#productAssetPreview img").get_attribute("src") or "")
                    and "素材 2 / 2 已选" in page.locator("#setupReadinessBadge").inner_text(),
                    str(asset_list)[:160],
                )
                page.locator("#logoClear").click()
                page.wait_for_timeout(250)
                check("素材 · 「改用内置」恢复 01 兜底", page.locator("#logoAssetSelect").input_value() == "" and page.locator("#logoAssetPreview .asset-fallback").count() == 1)
                page.locator("#logoAssetSelect").select_option(index=1)
                page.wait_for_timeout(300)
                check("素材 · 从下拉框重新选择 Logo", page.locator("#logoAssetSelect").input_value() != "" and page.locator("#logoAssetPreview img").count() == 1)
                page.locator("#logoAssetPreview").scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                page.screenshot(path=str(SCREEN_DIR / "37-step6-assets-upload.png"))

                # ---------- run A with assets + platform gate ----------
                page.locator("#startBtn").click()
                page.wait_for_timeout(90)
                go(page, "workbench")
                page.wait_for_selector(".event-item.is-reject", timeout=30000)
                page.wait_for_selector(".event-item.is-pass", timeout=30000)
                page.wait_for_selector("#runState[data-state='complete']", timeout=40000)
                page.wait_for_timeout(1000)
                reject_text = page.locator(".event-item.is-reject").inner_text()
                pass_text = page.locator(".event-item.is-pass").inner_text()
                check("平台门禁 UI · 驳回卡含平台审核红线与阻断计数", "平台广告 / 内容审核门禁" in reject_text and "平台审核：绝对化百分比" in reject_text and "平台审核门禁命中" in reject_text)
                check("平台门禁 UI · 通过卡含平台门禁放行", "平台审核门禁通过" in pass_text and "平台红线已消除" in pass_text)
                go(page, "studio")
                page.wait_for_timeout(800)
                landing_srcdoc = page.locator("#landingFrame").get_attribute("srcdoc") or ""
                check("素材 · 独立站 v2 页头 Logo / 首屏产品图使用上传素材", 'class="brand-logo"' in landing_srcdoc and 'class="product-photo"' in landing_srcdoc and "/api/assets/" in landing_srcdoc)
                page.locator(".studio-tab[data-tab='marketing_pack']").click()
                page.wait_for_timeout(500)
                marketing_text = page.locator("#markdownBody").inner_text()
                check("素材 · 营销包含素材使用区与图片预览", "品牌与产品素材使用" in marketing_text and page.locator("#markdownBody img").count() >= 2 and "品牌 Logo" in marketing_text and "产品实拍图" in marketing_text)
                page.locator(".studio-tab[data-tab='landing_page']").click()
                page.wait_for_timeout(500)

                # ---------- real lead submission ----------
                frame = landing_frame(page)
                check("线索 · 独立站表单在 studio 的 iframe 中可见", frame is not None and frame.locator("#inquiry-form").is_visible())
                if frame is not None:
                    page.locator("#landingFrame").scroll_into_view_if_needed()
                    page.wait_for_timeout(180)
                    frame.locator("#inquiry").scroll_into_view_if_needed()
                    frame.locator("#inquiry-name").fill("QA Lead Buyer")
                    frame.locator("#inquiry-email").fill("qa.lead@example.com")
                    frame.locator("#inquiry-quantity").fill("500")
                    frame.locator("#inquiry-message").fill("Please send the compliance pack and CIF quote.")
                    frame.locator(".inquiry-submit").click()
                    frame.locator("#inquiry-status.is-visible").wait_for(timeout=7000)
                    success = frame.locator("#inquiry-status").inner_text()
                    check("线索 · 表单提交显示真实保存成功（德语）", "Anfrage wurde gespeichert" in success or "Anfrage gespeichert" in success, success[:160])
                    check("线索 · 提交后表单重置", frame.locator("#inquiry-name").input_value() == "" and frame.locator("#inquiry-quantity").input_value() == "1")
                    page.wait_for_function("() => document.querySelector('#leadCount')?.textContent?.trim() === '1'", timeout=6000)
                    leads = client.get(f"{base_url}/api/leads", timeout=15.0).json()
                    lead = (leads.get("leads") or [{}])[0]
                    check(
                        "线索 · 真实写入本地 leads.json（含上下文）",
                        leads.get("count") == 1
                        and lead.get("name") == "QA Lead Buyer"
                        and lead.get("email") == "qa.lead@example.com"
                        and lead.get("quantity") == "500"
                        and "compliance pack" in str(lead.get("message", ""))
                        and lead.get("product_name") == "便携太阳能露营灯"
                        and lead.get("target_country") == "德国"
                        and lead.get("language") == "de"
                        and lead.get("landing_version") == "v2"
                        and bool(lead.get("run_id"))
                        and bool(lead.get("created_at")),
                        str(lead)[:260],
                    )

                # ---------- deals page: leads in page + exports ----------
                go(page, "deals")
                page.wait_for_selector("#leadsBody .lead-card", timeout=8000)
                page.wait_for_timeout(450)
                modal_text = page.locator("#leadsBody").inner_text()
                check(
                    "报价与线索 · 线索列表在独立页展示完整字段",
                    "QA Lead Buyer" in modal_text
                    and "qa.lead@example.com" in modal_text
                    and "500" in modal_text
                    and "compliance pack" in modal_text
                    and "便携太阳能露营灯" in modal_text
                    and "德国" in modal_text
                    and "建议跟进" in modal_text,
                    modal_text[:200],
                )
                check("报价与线索 · 无旧线索弹窗、摘要显示 1 条", page.locator("#leadsModal").count() == 0 and "共 1 条线索" in page.locator("#leadsSummary").inner_text())
                check("报价与线索 · 有效线索 KPI 与线索一致", page.locator("#dealLeadCount").inner_text() == "1")
                page.screenshot(path=str(SCREEN_DIR / "38-step6-leads-inbox.png"))
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#leadsExportCsv").click()
                    dl = dl_info.value
                    raw = Path(dl.path()).read_bytes()
                    csv_text = raw.decode("utf-8-sig", errors="replace")
                    check("线索导出 · CSV 文件名含作品名/中文表头/内容/BOM", dl.suggested_filename.startswith("融境智航_全球跨境OPC智能决策与执行平台_线索记录_") and dl.suggested_filename.endswith(".csv") and not any(token in dl.suggested_filename for token in ("\u51fa\u6d77\u7b2c\u4e00\u5355", "\u56e2\u961f", "\u534e\u707f\u5956", "\u5b9a\u5411\u4e3b\u9898")) and raw.startswith(b"\xef\xbb\xbf") and "QA Lead Buyer" in csv_text and "qa.lead@example.com" in csv_text and "线索编号" in csv_text, dl.suggested_filename)
                except Exception as exc:  # noqa: BLE001
                    check("线索导出 · CSV 下载", False, str(exc)[:220])
                try:
                    with page.expect_download(timeout=6000) as dl_info:
                        page.locator("#leadsExportJson").click()
                    dl = dl_info.value
                    payload = json.loads(Path(dl.path()).read_text(encoding="utf-8"))
                    check("线索导出 · JSON 文件名含作品名且可解析", dl.suggested_filename.startswith("融境智航_全球跨境OPC智能决策与执行平台_线索记录_") and dl.suggested_filename.endswith(".json") and not any(token in dl.suggested_filename for token in ("\u51fa\u6d77\u7b2c\u4e00\u5355", "\u56e2\u961f", "\u534e\u707f\u5956", "\u5b9a\u5411\u4e3b\u9898")) and payload.get("count") == 1 and payload["leads"][0].get("email") == "qa.lead@example.com", dl.suggested_filename)
                except Exception as exc:  # noqa: BLE001
                    check("线索导出 · JSON 下载", False, str(exc)[:220])

                # ---------- 390px: memory ledger reuse + reset current task ----------
                go(page, "memory")
                page.wait_for_timeout(800)
                page.set_viewport_size({"width": 390, "height": 820})
                page.wait_for_timeout(500)
                memory_count_before = page.locator("#memoryCount").inner_text()
                reuse_count = page.locator("#memoryContent .mem-reuse").count()
                ledger_text = page.locator("#memoryContent").inner_text()
                dims_narrow = page.evaluate(
                    """() => {
                        const d = document.querySelector('#memoryDrawer');
                        const c = document.querySelector('#memoryContent');
                        return {sw: document.documentElement.scrollWidth, iw: window.innerWidth,
                                dw: Math.round(d.getBoundingClientRect().width), dsw: d.scrollWidth, dcw: d.clientWidth,
                                csw: c?.scrollWidth ?? null, ccw: c?.clientWidth ?? null};
                    }"""
                )
                check(
                    "390px 记忆账本 · reuse_advice 可见、无横向溢出",
                    reuse_count >= 6
                    and "后续复用建议" in ledger_text
                    and dims_narrow["sw"] <= dims_narrow["iw"] + 1
                    and dims_narrow["dw"] <= dims_narrow["iw"] + 1
                    and dims_narrow["dsw"] <= dims_narrow["dcw"] + 1
                    and (dims_narrow["csw"] is None or dims_narrow["csw"] <= (dims_narrow["ccw"] or 0) + 1),
                    f"reuse={reuse_count} {dims_narrow}",
                )
                page.locator("#memoryContent .mem-reuse").first.scroll_into_view_if_needed()
                page.wait_for_timeout(400)
                page.screenshot(path=str(SCREEN_DIR / "41-step6-narrow-memory-reuse.png"))

                go(page, "workbench")
                page.wait_for_timeout(450)
                check("390px · 重置当前任务按钮可见可用", page.locator("#resetTaskBtn").is_visible() and page.locator("#resetTaskBtn").is_enabled())
                lead_count_before = page.locator("#leadCount").inner_text()
                page.locator("#resetTaskBtn").click()
                page.wait_for_timeout(850)
                reset_toast = page.locator("#toastStack").inner_text()
                reset_dims = page.evaluate(
                    """() => ({
                        eventCount: document.querySelector('#eventCount')?.textContent?.trim(),
                        events: document.querySelectorAll('.event-item').length,
                        timelineEmpty: !!document.querySelector('#timelineEmpty') && !document.querySelector('#timelineEmpty').hidden,
                        product: document.querySelector('#productName')?.value,
                        cost: document.querySelector('#costCny')?.value,
                        runState: document.querySelector('#runStateLabel')?.textContent?.trim(),
                        memoryCount: document.querySelector('#memoryCount')?.textContent?.trim(),
                        leadCount: document.querySelector('#leadCount')?.textContent?.trim(),
                        sw: document.documentElement.scrollWidth, iw: window.innerWidth
                    })"""
                )
                check(
                    "390px 重置当前任务 · 清空结果、恢复 A 预设、保留记忆与线索",
                    reset_dims["eventCount"] == "0 条事件"
                    and reset_dims["events"] == 0
                    and reset_dims["timelineEmpty"]
                    and reset_dims["product"] == "便携太阳能露营灯" and reset_dims["cost"] == "45"
                    and reset_dims["runState"] == "待命"
                    and reset_dims["memoryCount"] == memory_count_before
                    and reset_dims["leadCount"] == lead_count_before
                    and "当前任务已重置" in reset_toast and "长期记忆未受影响" in reset_toast
                    and reset_dims["sw"] <= reset_dims["iw"] + 1,
                    f"{reset_dims} {reset_toast[:120]}",
                )
                page.screenshot(path=str(SCREEN_DIR / "42-step6-narrow-reset-task.png"))
                page.set_viewport_size({"width": 1440, "height": 900})
                page.wait_for_timeout(350)

                # ---------- browser multi-market: France beauty + Japan electronics ----------
                page2 = context.new_page()
                page2.on("console", lambda msg: console_errors.append(msg.text) if msg.type in {"error", "warning"} else None)
                page2.on("pageerror", lambda err: page_errors.append(str(err)))
                page2.on("response", lambda resp: failed_responses.append(f"{resp.status} {resp.url}") if resp.status >= 400 else None)
                page2.goto(base_url + "/", wait_until="load", timeout=45000)
                page2.wait_for_selector("#modeBadge[data-mode='sandbox'], #modeBadge[data-mode='real']", timeout=15000)
                page2.wait_for_timeout(600)

                fill_setup(
                    page2,
                    name="植物精华修护面霜",
                    desc="植物精华修护面霜：含神经酰胺、角鲨烷与植物鞘脂，50ml；日常保湿与舒缓，适合干性与敏感肌。无香精、无酒精。",
                    cost="68",
                    weight="0.18",
                    country="法国",
                    channel="独立站",
                    inquiry=(
                        "Objet : Demande de devis – crème réparatrice à l'extrait végétal\n\nBonjour,\n\n"
                        "Nous sommes Maison Verde SAS, détaillant beauté à Lyon. Nous souhaitons référencer votre crème "
                        "pour 100 / 500 / 1 000 unités, CIF Le Havre. Merci de confirmer le MOQ, le prix, le délai et "
                        "les documents de conformité UE.\n\nContact : Camille Laurent\n\nCordialement,\nCamille Laurent\nMaison Verde SAS"
                    ),
                )
                page2.locator("#startBtn").click()
                page2.wait_for_timeout(90)
                go(page2, "workbench")
                page2.wait_for_selector("#runState[data-state='complete']", timeout=45000)
                page2.wait_for_timeout(800)
                go(page2, "studio")
                page2.wait_for_timeout(800)
                fr_html = page2.locator("#landingFrame").get_attribute("srcdoc") or ""
                check(
                    "多市场 UI · 法国美妆（fr）浏览器全流程 completed + 法文询盘 CTA",
                    page2.locator("#runStateLabel").inner_text() == "已完成"
                    and page2.locator("#sumMarket").inner_text() == "法国"
                    and '<html lang="fr"' in fr_html
                    and "quality-section" in fr_html and "inquiry-form" in fr_html
                    and "Demander un devis" in fr_html
                    and "Ajouter au panier" not in fr_html,
                    f"lang={page2.locator('#sumMarket').inner_text()} len={len(fr_html)}",
                )
                page2.screenshot(path=str(SCREEN_DIR / "39-step6-france-beauty.png"), full_page=False)

                fill_setup(
                    page2,
                    name="便携式蓝牙音箱",
                    desc="便携式蓝牙音箱：蓝牙 5.3、IPX6 防水、12 小时续航、USB-C 充电、重 320g；适合居家、旅行与桌面。",
                    cost="85",
                    weight="0.5",
                    country="日本",
                    channel="独立站",
                    inquiry="",
                )
                page2.locator("#startBtn").click()
                page2.wait_for_timeout(90)
                go(page2, "workbench")
                page2.wait_for_selector("#runState[data-state='complete']", timeout=45000)
                page2.wait_for_timeout(800)
                go(page2, "studio")
                page2.wait_for_timeout(800)
                ja_html = page2.locator("#landingFrame").get_attribute("srcdoc") or ""
                check(
                    "多市场 UI · 日本电子（ja）浏览器全流程 completed + 日文询盘 CTA",
                    page2.locator("#runStateLabel").inner_text() == "已完成"
                    and page2.locator("#sumMarket").inner_text() == "日本"
                    and '<html lang="ja"' in ja_html
                    and "quality-section" in ja_html and "inquiry-form" in ja_html
                    and "見積を依頼" in ja_html
                    and "カートに追加" not in ja_html,
                    f"lang={page2.locator('#sumMarket').inner_text()} len={len(ja_html)}",
                )
                page2.screenshot(path=str(SCREEN_DIR / "40-step6-japan-electronics.png"), full_page=False)

                check("错误检查 · 无 console error/warning", not console_errors, console_errors[:3])
                check("错误检查 · 无 pageerror", not page_errors, page_errors[:3])
                check("错误检查 · 无失败静态/API 响应", not failed_responses, failed_responses[:3])
                page2.close()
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
        print(f"Step 6/7 UI 验收未通过：{sum(1 for ok, _, _ in checks if not ok)} 项失败 / {len(checks)} 项检查")
        for ok, name, detail in checks:
            if not ok:
                print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 6/7 UI 验收通过：{len(checks)} 项检查全部通过")
    report_path = Path(os.environ.get("TEMP", ".")) / "ofo_step6_ui_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("UI 报告：", report_path)
    return 1 if any(not ok for ok, _, _ in checks) else 0


if __name__ == "__main__":
    raise SystemExit(main())
