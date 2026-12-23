#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 4 端到端验收脚本。

覆盖：
1. 场景 A（便携太阳能露营灯 → 德国，含德国买手询盘）完整 SSE 闭环；
2. 场景 B（智能无线宠物喂食器 → 美国，含 DTC/分销买手询盘）完整 SSE 闭环，
   重点验证 FCC Part 15、宠物接触材料与加州 Prop 65 的 v1 打回 → v2 合规通过；
3. POST /api/memory/reset：种子计数、磁盘与 API 一致性、重置后再次运行；
4. 成本/重量非正数、异常大值、非数字字符串自动校正并回传 input_adjustments；
5. memory_db.json 解析损坏 / 结构非法时自动重建种子并保留损坏备份；
6. 缺失必填字段仍返回 422（不是 500）的契约回归。

默认自行启动本地 uvicorn（随机空闲端口、临时记忆文件），不会修改真实记忆库。

用法：
    .\\.venv\\Scripts\\python.exe test_step4.py
    .\\.venv\\Scripts\\python.exe test_step4.py --timeout 180 --report step4_report.json
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

from test_pipeline import (
    CheckBook,
    artifact_versions,
    free_port,
    read_sse_workflow,
    wait_for_health,
)

ROOT = Path(__file__).resolve().parent
SEED_PATH = ROOT / "backend" / "data" / "memory_seed.json"
EXPECTED_AGENTS = [
    "market_radar",
    "localization_studio",
    "compliance_critic",
    "inquiry_closer",
    "memory_strategist",
]

SCENARIO_A_PAYLOAD: dict[str, Any] = {
    "product_name": "便携太阳能露营灯",
    "product_desc": (
        "便携太阳能露营灯：IPX4 防水、单晶硅太阳能板、内置可充电电池、USB-C 补电、"
        "三档亮度、轻量便携；适合露营、徒步、应急备用。"
    ),
    "cost_cny": 45,
    "weight_kg": 0.45,
    "target_country": "德国",
    "target_channel": "独立站",
    "buyer_inquiry": """Betreff: Anfrage: Tragbare Solarlampe für Camping – MOQ, CIF Hamburg und Konformitätsunterlagen

Guten Tag,

wir sind Nordhafen Outdoor GmbH, ein Händler für Outdoor & Camping in Deutschland. Wir prüfen die Aufnahme einer tragbaren Solarlampe in unser Sortiment und bitten um:
- MOQ und Staffelpreise für 100 / 500 / 1.000 Stück
- CIF-Hamburg-Angebot
- CE-Konformitätserklärung, WEEE-Registrierung und Verpackungsregister-Nachweis (LUCID)
- Produktions- und Lieferzeit

Bitte senden Sie uns Ihre Konditionen inklusive Zahlungsbedingungen.

Mit freundlichen Grüßen
Einkaufsteam
Nordhafen Outdoor GmbH""",
    "demo_mode": True,
}

SCENARIO_B_PAYLOAD: dict[str, Any] = {
    "product_name": "智能无线宠物喂食器",
    "product_desc": (
        "智能无线宠物喂食器：2.4GHz Wi-Fi + 手机 App 远程定时定量喂食，4L 密封粮仓，"
        "防卡粮出粮结构，可拆洗食品级 304 不锈钢食盆与密封粮桶，双电源（USB-C + 备用电池），"
        "适合猫犬日常与出行照护。"
    ),
    "cost_cny": 110,
    "weight_kg": 1.35,
    "target_country": "美国",
    "target_channel": "独立站",
    "buyer_inquiry": """Subject: Wholesale inquiry — Smart Wireless Pet Feeder for DTC + regional retail

Hello,

We are Northstar Pet Supply Co., a Portland-based pet retailer and DTC operator. We are evaluating the Smart Wireless Pet Feeder for our online store and Pacific Northwest retail accounts and would like your best terms for:
- 100, 500 and 1,000 units
- CIF Los Angeles pricing
- FCC Part 15 declaration and FCC ID documentation
- Pet-contact material safety statement with BPA and migration test reports
- California Proposition 65 assessment
- Production lead time and payment terms

Please also confirm scheduled feeding via Wi-Fi app control. We look forward to your quotation.

Best regards,
Maya Chen
Buyer & Partnerships
Northstar Pet Supply Co.""",
    "demo_mode": True,
}

BOUNDARY_LOW_HIGH: dict[str, Any] = {
    "product_name": "边界测试露营灯",
    "product_desc": "便携太阳能露营灯，IPX4 防水，太阳能充电，USB-C 补电，三档亮度。",
    "cost_cny": -5,
    "weight_kg": 9_999_999,
    "target_country": "德国",
    "target_channel": "独立站",
    "demo_mode": True,
}

BOUNDARY_NON_NUMERIC: dict[str, Any] = {
    "product_name": "边界测试露营灯",
    "product_desc": "便携太阳能露营灯，IPX4 防水，太阳能充电，USB-C 补电，三档亮度。",
    "cost_cny": "not-a-number",
    "weight_kg": 0.5,
    "target_country": "德国",
    "target_channel": "独立站",
    "demo_mode": True,
}


def _start_server(
    memory_file: Path,
    log_path: Path,
    extra_env: dict[str, str] | None = None,
) -> tuple[subprocess.Popen[Any], str, Any]:
    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["MEMORY_DB_PATH"] = str(memory_file)
    # 测试隔离：线索与素材写入同一临时目录，不污染真实 backend/data。
    env["LEADS_DB_PATH"] = str(memory_file.with_name("leads.json"))
    env["ASSETS_DB_PATH"] = str(memory_file.with_name("assets.json"))
    env["UPLOADS_DIR"] = str(memory_file.with_name("uploads"))
    if extra_env:
        env.update({str(key): str(value) for key, value in extra_env.items()})
    env.setdefault("PYTHONUTF8", "1")
    log_handle = log_path.open("w", encoding="utf-8")
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    print(f"启动服务：{' '.join(cmd)}")
    print(f"记忆文件：{memory_file}")
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        env=env,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        text=True,
    )
    return proc, base_url, log_handle


def _stop_server(proc: subprocess.Popen[Any] | None, log_handle: Any) -> None:
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
    if log_handle is not None:
        try:
            log_handle.close()
        except Exception:  # noqa: BLE001
            pass


def _events_of(events: list[dict[str, Any]], event_name: str) -> list[dict[str, Any]]:
    return [event for event in events if event.get("event") == event_name]


def _agent_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        event["data"]
        for event in events
        if event.get("event") == "agent_event" and isinstance(event.get("data"), dict)
    ]


def _artifact_map(events: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (str(event["data"].get("id")), str(event["data"].get("version"))): event["data"]
        for event in _events_of(events, "artifact")
        if isinstance(event.get("data"), dict)
    }


def _completion_of(events: list[dict[str, Any]]) -> dict[str, Any]:
    completed = _events_of(events, "workflow_complete")
    return completed[0]["data"] if completed and isinstance(completed[0].get("data"), dict) else {}


def _lookup_results(agent_events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for event in agent_events:
        detail = event.get("tool_detail") or {}
        if detail.get("tool_name") == "lookup_compliance_rules" and detail.get("success") is not False:
            result = detail.get("result")
            if isinstance(result, dict):
                results.append(result)
    return results


def _reset_memory(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    memory_file: Path,
    label: str,
) -> dict[str, Any]:
    response = client.post(f"{base_url}/api/memory/reset", timeout=20.0)
    checks.check(response.status_code == 200, f"{label} · POST /api/memory/reset 返回 200", f"HTTP {response.status_code}")
    try:
        payload = response.json()
    except Exception as exc:  # noqa: BLE001
        checks.check(False, f"{label} · reset 响应为 JSON", f"{type(exc).__name__}: {exc}")
        return {}
    snapshot = payload.get("snapshot") or {}
    checks.check(payload.get("status") == "reset", f"{label} · reset status=reset", str(payload.get("status")))
    counts = payload.get("counts") or {}
    checks.check(
        counts.get("interaction_history") == 1
        and counts.get("pitfalls") == 3
        and counts.get("winning_strategies") == 3
        and counts.get("priority_markets") == 3,
        f"{label} · reset counts 恢复种子 1/3/3/3",
        str(counts),
    )
    checks.check(
        len(snapshot.get("interaction_history") or []) == 1
        and len(snapshot.get("pitfalls") or []) == 3
        and len(snapshot.get("winning_strategies") or []) == 3,
        f"{label} · reset 响应快照为种子（历史 1 / 踩坑 3 / 策略 3）",
    )
    checks.check(
        (snapshot.get("interaction_history") or [{}])[0].get("id") == "episode-seed-001",
        f"{label} · reset 后历史仅保留 episode-seed-001",
    )
    checks.check(bool(payload.get("reset_at")) and bool(snapshot.get("updated_at")), f"{label} · reset 返回重置时间与 updated_at")
    try:
        file_payload = json.loads(memory_file.read_text(encoding="utf-8"))
        checks.check(
            len(file_payload.get("interaction_history") or []) == 1
            and len(file_payload.get("pitfalls") or []) == 3
            and len(file_payload.get("winning_strategies") or []) == 3,
            f"{label} · reset 磁盘文件同步恢复种子",
        )
        checks.check(file_payload.get("updated_at") == snapshot.get("updated_at"), f"{label} · reset 磁盘与响应 updated_at 一致")
    except Exception as exc:  # noqa: BLE001
        checks.check(False, f"{label} · reset 后磁盘 JSON 可读", f"{type(exc).__name__}: {exc}")
    after = client.get(f"{base_url}/api/memory", timeout=10.0).json()
    checks.check(
        len(after.get("interaction_history") or []) == 1
        and len(after.get("pitfalls") or []) == 3
        and len(after.get("winning_strategies") or []) == 3,
        f"{label} · GET /api/memory 与 reset 一致",
    )
    return payload


def _check_common_workflow(
    checks: CheckBook,
    label: str,
    status: int,
    events: list[dict[str, Any]],
    body: str,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    agent_events = _agent_events(events)
    artifacts = _artifact_map(events)
    completion = _completion_of(events)
    checks.check(status == 200, f"{label} · SSE HTTP 200", f"HTTP {status} {body[:160]}")
    checks.check(not [event for event in events if event.get("event") == "error"], f"{label} · SSE 无 error 事件")
    checks.check(bool(completion), f"{label} · 收到 workflow_complete")
    checks.check(completion.get("status") == "completed", f"{label} · 工作流完成态", str(completion.get("status")))
    checks.check(
        {"market_radar", "landing_page", "marketing_pack", "quotation_sheet", "memory_insight"}.issubset(
            {str((item or {}).get("id")) for item in completion.get("artifacts") or []}
        ),
        f"{label} · 完成摘要列出 5 类产物",
    )
    checks.check(
        artifact_versions(events, "landing_page") == ["v1", "v2"]
        and artifact_versions(events, "marketing_pack") == ["v1", "v2"],
        f"{label} · landing_page / marketing_pack 各有 v1→v2",
        f"{artifact_versions(events, 'landing_page')} / {artifact_versions(events, 'marketing_pack')}",
    )
    checks.check(
        completion.get("event_count") == 33
        and completion.get("tool_call_count") == 10
        and completion.get("rejection_count") == 1
        and completion.get("compliance_rounds") == 2,
        f"{label} · 完成摘要 33 事件 / 10 工具 / 1 次打回 / 2 轮复核",
        str({k: completion.get(k) for k in ("event_count", "tool_call_count", "rejection_count", "compliance_rounds")}),
    )
    checks.check(completion.get("memory_recorded") is True, f"{label} · completion.memory_recorded=true")
    checks.check(completion.get("input_adjustments") == [], f"{label} · 正常参数无 input_adjustments")
    checks.check(
        all(agent_id in {event.get("agent_id") for event in agent_events} for agent_id in EXPECTED_AGENTS),
        f"{label} · 五个 Agent 全部出现在事件流中",
    )
    checks.check(
        sum(1 for event in agent_events if event.get("action_type") == "tool_call") == 10,
        f"{label} · 事件流含 10 次 tool_call",
    )
    returns = [event for event in agent_events if event.get("action_type") == "debate_reject"]
    passes = [event for event in agent_events if event.get("action_type") == "debate_pass"]
    checks.check(len(returns) == 1 and len(passes) == 1, f"{label} · 恰有 1 次合规驳回与 1 次通过")
    checks.check(
        "1 次驳回" in str(completion.get("message") or "") and "2 轮复核" in str(completion.get("message") or ""),
        f"{label} · completion.message 汇总 1 次驳回 / 2 轮复核",
    )
    return completion, agent_events, artifacts, {"reject": returns, "pass": passes}


def _check_memory_after_run(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    memory_file: Path,
    *,
    label: str,
    expected_history: int,
    product_name: str,
    country: str,
) -> None:
    memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
    history = memory.get("interaction_history") or []
    checks.check(len(history) == expected_history, f"{label} · 运行后历史条数={expected_history}", str(len(history)))
    last = history[-1] if history else {}
    checks.check(
        last.get("product_name") == product_name and last.get("market") == country,
        f"{label} · 最新 episode 为本轮产品与市场",
        f"{last.get('product_name')} / {last.get('market')}",
    )
    checks.check(last.get("accepted_artifact_version") == "v2", f"{label} · 最新 episode 记录通过版本 v2")
    checks.check(bool(last.get("rejected_reasons")), f"{label} · 最新 episode 含驳回原因")
    checks.check(bool(last.get("next_round_playbook")), f"{label} · 最新 episode 含下一轮建议")
    checks.check(bool(last.get("compliance_lessons")), f"{label} · 最新 episode 含合规教训")
    try:
        file_payload = json.loads(memory_file.read_text(encoding="utf-8"))
        file_history = file_payload.get("interaction_history") or []
        checks.check(
            len(file_history) == expected_history
            and (file_history[-1] if file_history else {}).get("product_name") == product_name,
            f"{label} · 磁盘记忆同步新增 episode",
        )
    except Exception as exc:  # noqa: BLE001
        checks.check(False, f"{label} · 运行后磁盘 JSON 可读", f"{type(exc).__name__}: {exc}")


def _check_scenario_a(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    memory_file: Path,
    timeout: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    print("\n" + "=" * 78)
    print("场景 A · 便携太阳能露营灯 → 德国（含 Nordhafen 买手询盘）")
    print("=" * 78)
    status, events, body = read_sse_workflow(client, base_url, SCENARIO_A_PAYLOAD, timeout_seconds=timeout)
    completion, agent_events, artifacts, debate = _check_common_workflow(checks, "场景 A", status, events, body)
    v1_html = str(artifacts.get(("landing_page", "v1"), {}).get("content") or "")
    v2_html = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
    v1_md = str(artifacts.get(("marketing_pack", "v1"), {}).get("content") or "")
    v2_md = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
    radar_md = str(artifacts.get(("market_radar", "v1"), {}).get("content") or "")

    reject_message = str((debate["reject"][0] if debate["reject"] else {}).get("message") or "")
    pass_message = str((debate["pass"][0] if debate["pass"] else {}).get("message") or "")
    checks.check("100% Eco-Friendly" in reject_message, "场景 A · 驳回记录命中 100% Eco-Friendly")
    checks.check("WEEE" in reject_message and "Impressum" in reject_message, "场景 A · 驳回记录含 WEEE 与 Impressum 缺失")
    checks.check("4 项必填披露" in pass_message and "3 项驳回问题已全部修复" in pass_message, "场景 A · 通过记录确认 4 项披露与 3 项问题修复")
    checks.check("100% Eco-Friendly" in v1_html and "100% Eco-Friendly" in v1_md, "场景 A · v1 落地页与营销包含环保绝对化种子")
    checks.check("WEEE-Reg.-Nr." not in v1_html and "Impressum" not in v1_html, "场景 A · v1 未含 WEEE / Impressum 强制披露")
    checks.check("WEEE-Reg.-Nr." in v2_html and "Impressum" in v2_html, "场景 A · v2 落地页补齐 WEEE 与 Impressum")
    checks.check("100% Eco-Friendly" not in v2_html and "100% Eco-Friendly" not in v2_md, "场景 A · v2 已移除 100% Eco-Friendly")
    checks.check('lang="de"' in v2_html and "50,57 €" in v2_html, "场景 A · v2 为德语页面且展示 EUR 锚点价 50,57 €")
    checks.check(v2_html.count('class="legal-lines"') == 1 and v2_md.count("EU-Bevollmächtigter") >= 1, "场景 A · v2 落地页与营销包均含法律披露")
    checks.check(
        all(
            marker in v2_html and marker in v2_md
            for marker in ("EU-Bevollmächtigter", "LUCID", "WEEE-Reg.-Nr.", "Impressum")
        ),
        "场景 A · v2 落地页与营销包覆盖 4 项必填披露文案",
    )
    checks.check("WEEE" in radar_md and "Impressum" in radar_md and "EU_CE_EMC_LVD_ROHS" in radar_md, "场景 A · 市场雷达含 CE/WEEE/Impressum 合规要点")

    lookups = _lookup_results(agent_events)
    required_codes = {str(item.get("code")) for item in (lookups[0].get("required_disclosures") if lookups else []) or []}
    codes = {str(item.get("code")) for item in (lookups[0].get("requirements") if lookups else []) or []}
    checks.check(
        {"EU_GPSR_REP_DISCLOSURE", "EU_EPR_PACKAGING_DISCLOSURE", "EU_WEEE_DISCLOSURE", "DE_IMPRESSUM_DISCLOSURE"}.issubset(required_codes),
        "场景 A · 合规工具返回 4 项必填披露",
        str(sorted(required_codes)),
    )
    checks.check({"EU_CE_EMC_LVD_ROHS", "EU_WEEE"}.issubset(codes), "场景 A · 合规工具命中 CE 与 WEEE 要求")

    quote = completion.get("quote_summary") or {}
    checks.check(
        quote.get("currency") == "EUR" and quote.get("incoterm") == "CIF" and quote.get("port") == "Hamburg",
        "场景 A · 报价摘要为 EUR / CIF Hamburg",
        str({k: quote.get(k) for k in ("currency", "incoterm", "port")}),
    )
    checks.check(quote.get("quantity_tiers") == [100, 500, 1000], "场景 A · 报价摘要 100/500/1000 三档")
    checks.check(quote.get("buyer_inquiry_source") == "用户提供" and quote.get("buyer_inquiry_auto_generated") is False, "场景 A · 使用用户提供的德国买手询盘")
    tiers = quote.get("tiers") or []
    checks.check(
        len(tiers) == 3 and all(tier.get("cif_unit") is not None and tier.get("net_margin_rate") is not None for tier in tiers),
        "场景 A · 三档报价均含 CIF 单价与净利率",
    )
    checks.check(abs(float((tiers[0] if tiers else {}).get("cif_unit") or 0) - 27.91) < 0.02, "场景 A · 100 件档 CIF 约 EUR 27.91", str((tiers[0] if tiers else {}).get("cif_unit")))
    checks.check(0.29 <= float((tiers[0] if tiers else {}).get("net_margin_rate") or 0) <= 0.31, "场景 A · 100 件档净利率约 30%")

    _check_memory_after_run(
        checks,
        client,
        base_url,
        memory_file,
        label="场景 A",
        expected_history=2,
        product_name=SCENARIO_A_PAYLOAD["product_name"],
        country="德国",
    )
    memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
    last = (memory.get("interaction_history") or [{}])[-1]
    checks.check(
        any("WEEE" in str(tip) or "Impressum" in str(tip) for tip in (last.get("next_round_playbook") or []))
        and any("100% Eco-Friendly" in str(reason) for reason in (last.get("rejected_reasons") or [])),
        "场景 A · 记忆记录具体 WEEE 教训与 100% Eco-Friendly 驳回原因",
    )
    return events, completion


def _check_scenario_b(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    memory_file: Path,
    timeout: float,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    print("\n" + "=" * 78)
    print("场景 B · 智能无线宠物喂食器 → 美国（含北美 DTC / 分销买手询盘）")
    print("=" * 78)
    status, events, body = read_sse_workflow(client, base_url, SCENARIO_B_PAYLOAD, timeout_seconds=timeout)
    completion, agent_events, artifacts, debate = _check_common_workflow(checks, "场景 B", status, events, body)
    v1_html = str(artifacts.get(("landing_page", "v1"), {}).get("content") or "")
    v2_html = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
    v1_md = str(artifacts.get(("marketing_pack", "v1"), {}).get("content") or "")
    v2_md = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
    radar_md = str(artifacts.get(("market_radar", "v1"), {}).get("content") or "")
    insight_md = str(artifacts.get(("memory_insight", "v1"), {}).get("content") or "")

    reject_message = str((debate["reject"][0] if debate["reject"] else {}).get("message") or "")
    pass_message = str((debate["pass"][0] if debate["pass"] else {}).get("message") or "")
    checks.check("FDA Approved" in reject_message, "场景 B · 驳回记录命中 FDA Approved 认证误用")
    checks.check(
        "FCC Part 15 合规声明" in reject_message
        and "宠物接触材料安全声明" in reject_message
        and "加州 Proposition 65 提示" in reject_message,
        "场景 B · 驳回记录含 FCC / 宠物接触材料 / Prop 65 三项缺失披露",
    )
    checks.check("1 项宣称风险" in reject_message and "3 项缺失披露" in reject_message, "场景 B · 驳回统计为 1 项宣称风险 + 3 项缺失披露")
    checks.check("3 项必填披露" in pass_message and "4 项驳回问题已全部修复" in pass_message, "场景 B · 通过记录确认 3 项披露、4 项问题修复")
    checks.check("100% Eco-Friendly" not in reject_message and "100% Eco-Friendly" not in v1_html, "场景 B · 初稿使用美国语境种子，而非环保徽章")

    for marker, label in (
        ("FDA Approved", "v1 含 FDA Approved 种子宣称"),
        ("Meals on schedule", "v1 含 Meals on schedule 卖点"),
        ("Dinner on time, even when you", "v1 含英文生活方式主标题"),
    ):
        checks.check(marker in v1_html, f"场景 B · {label}")
    checks.check(
        all(
            marker not in v1_html and marker not in v1_md
            for marker in (
                "FCC Part 15 compliance statement",
                "Pet-contact material safety",
                "California Proposition 65 notice",
            )
        ),
        "场景 B · v1 落地页与营销包未含三项美国必填披露",
    )
    checks.check("FDA Approved" not in v2_html and "FDA Approved" not in v2_md, "场景 B · v2 已移除 FDA Approved")
    checks.check(
        all(
            marker in v2_html and marker in v2_md
            for marker in (
                "FCC Part 15 compliance statement",
                "Pet-contact material safety",
                "California Proposition 65 notice",
            )
        ),
        "场景 B · v2 落地页与营销包均补齐 FCC / 宠物接触材料 / Prop 65 披露",
    )
    checks.check(v2_html.count('class="legal-lines"') == 1 and v2_md.count("FCC Part 15 compliance statement") >= 1, "场景 B · v2 存在法律披露区")
    checks.check('lang="en"' in v2_html and "Smart Wireless Pet Feeder" in v2_html, "场景 B · v2 为英文页面并使用本地化产品名")
    checks.check(
        "Dinner on time, even when you" in v2_html
        and "Dinner on time, even when you're away." in v2_md,
        "场景 B · v2 使用北美生活方式主标题",
    )
    checks.check(
        all(title in v2_html for title in ("Meals on schedule", "Wi-Fi app control", "Low-jam dispensing", "Tool-free cleaning")),
        "场景 B · v2 落地页含 4 个宠物喂食器卖点",
    )
    checks.check(
        all(use_case in v2_html for use_case in ("Long workdays", "Weekend getaways", "Multi-pet homes", "Everyday feeding routines")),
        "场景 B · v2 落地页含北美生活方式场景",
    )
    checks.check("Meals on schedule" in v2_md and "Wi-Fi app control" in v2_md, "场景 B · 营销包同步卖点")
    checks.check(
        "The 7 a.m. breakfast? Already handled." in v2_md
        and "Long day at work. Dinner still lands on schedule." in v2_md
        and "北美" in v2_md,
        "场景 B · 营销包含北美生活方式钩子与受众",
    )
    checks.check("Pet supplies" in v2_html and "to be inserted before launch" in v2_html, "场景 B · 页面展示宠物用品类目与待补录占位符")
    checks.check("Impressum" not in v2_html and "WEEE" not in v2_html and "户外生活方式" not in radar_md, "场景 B · 美式页面与报告不再泄漏欧盟专用文案")

    lookups = _lookup_results(agent_events)
    required_codes = {str(item.get("code")) for item in (lookups[0].get("required_disclosures") if lookups else []) or []}
    codes = {str(item.get("code")) for item in (lookups[0].get("requirements") if lookups else []) or []}
    checks.check(
        {"US_FCC_DISCLOSURE", "US_PET_CONTACT_DISCLOSURE", "US_PROP65_DISCLOSURE"}.issubset(required_codes),
        "场景 B · 合规工具返回 FCC / 宠物接触材料 / Prop 65 三项必填披露",
        str(sorted(required_codes)),
    )
    checks.check(
        {"US_FCC_PART_15", "US_PET_CONTACT_MATERIALS", "US_CALIFORNIA_PROP65"}.issubset(codes),
        "场景 B · 合规工具命中 FCC Part 15、宠物接触材料与 Prop 65 要求",
        str(sorted(codes)),
    )
    checks.check("US_PET_CONTACT_MATERIALS" in radar_md and "US_FCC_PART_15" in radar_md, "场景 B · 市场雷达文档写明 FCC / 宠物接触材料轨道")

    quote = completion.get("quote_summary") or {}
    checks.check(
        quote.get("currency") == "USD" and quote.get("incoterm") == "CIF" and quote.get("port") == "Los Angeles",
        "场景 B · 报价摘要为 USD / CIF Los Angeles",
        str({k: quote.get(k) for k in ("currency", "incoterm", "port")}),
    )
    checks.check(quote.get("quantity_tiers") == [100, 500, 1000], "场景 B · 报价摘要 100/500/1000 三档")
    checks.check(quote.get("buyer_inquiry_source") == "用户提供" and quote.get("buyer_intent") == "高", "场景 B · 使用用户提供的北美买手询盘且意图高")
    tiers = quote.get("tiers") or []
    checks.check(
        len(tiers) == 3 and all(tier.get("cif_unit") is not None and tier.get("net_margin_rate") is not None for tier in tiers),
        "场景 B · 三档报价均含 CIF 单价与净利率",
    )
    checks.check(abs(float((tiers[0] if tiers else {}).get("cif_unit") or 0) - 61.69) < 0.02, "场景 B · 100 件档 CIF 约 USD 61.69（体积重计费）", str((tiers[0] if tiers else {}).get("cif_unit")))
    checks.check(0.29 <= float((tiers[0] if tiers else {}).get("net_margin_rate") or 0) <= 0.31, "场景 B · 100 件档净利率约 30%")
    checks.check("USD 82.41" in radar_md or "82.41" in radar_md, "场景 B · 市场雷达给出独立站 82.41 USD 锚点（体积重计费）")

    _check_memory_after_run(
        checks,
        client,
        base_url,
        memory_file,
        label="场景 B",
        expected_history=2,
        product_name=SCENARIO_B_PAYLOAD["product_name"],
        country="美国",
    )
    memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
    last = (memory.get("interaction_history") or [{}])[-1]
    playbook = " ".join(str(item) for item in (last.get("next_round_playbook") or []))
    checks.check("FCC Part 15" in playbook and "宠物接触材料" in playbook, "场景 B · 下一轮建议已替换为美国 FCC / 宠物接触材料要点")
    checks.check("FDA Approved" in " ".join(str(item) for item in (last.get("rejected_reasons") or [])), "场景 B · 记忆保留 FDA Approved 被驳回的具体原因")
    checks.check("FDA Approved" in insight_md and "宠物接触材料安全声明" in insight_md, "场景 B · 记忆复盘卡片保留本轮真实驳回与修复")
    return events, completion


def _check_boundaries(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    memory_file: Path,
    timeout: float,
) -> None:
    print("\n" + "=" * 78)
    print("异常输入边界 · 成本/重量自动校正与提示")
    print("=" * 78)
    _reset_memory(checks, client, base_url, memory_file, "边界前")

    status, events, body = read_sse_workflow(client, base_url, BOUNDARY_LOW_HIGH, timeout_seconds=timeout)
    completion = _completion_of(events)
    agent_events = _agent_events(events)
    start_events = [
        event
        for event in agent_events
        if event.get("agent_id") == "supervisor" and event.get("action_type") == "thinking"
    ]
    start_message = str(start_events[0].get("message") or "") if start_events else ""
    adjustments = completion.get("input_adjustments") or []
    checks.check(status == 200, "边界 01 · 负数成本 + 超限重量仍返回 HTTP 200", f"HTTP {status} {body[:140]}")
    checks.check(completion.get("status") == "completed", "边界 01 · 自动校正后完整跑完", str(completion.get("status")))
    checks.check(not [event for event in events if event.get("event") == "error"], "边界 01 · 无 SSE error 事件")
    checks.check(len(adjustments) == 2, "边界 01 · completion.input_adjustments 返回两条提示", str(adjustments))
    checks.check(any("出厂成本" in item and "0.01" in item for item in adjustments), "边界 01 · 成本校正提示含 0.01")
    checks.check(any("单件重量" in item and "1,000" in item for item in adjustments), "边界 01 · 重量校正提示含上限 1,000 kg")
    checks.check("参数校正提示" in start_message and "0.01" in start_message and "1,000" in start_message, "边界 01 · 起步事件亦包含校正提示")
    checks.check("成本 ¥0.01/件" in start_message and "重量 1000 kg" in start_message, "边界 01 · 起步事件使用校正后的参数")
    checks.check(len(completion.get("artifacts") or []) == 5, "边界 01 · 完成摘要仍列出 5 类产物")
    checks.check(completion.get("rejection_count") == 1 and completion.get("compliance_rounds") == 2, "边界 01 · 合规辩论闭环仍完整")

    _reset_memory(checks, client, base_url, memory_file, "边界二前")
    status, events, body = read_sse_workflow(client, base_url, BOUNDARY_NON_NUMERIC, timeout_seconds=timeout)
    completion = _completion_of(events)
    adjustments = completion.get("input_adjustments") or []
    checks.check(status == 200, "边界 02 · 非数字成本字符串仍返回 HTTP 200", f"HTTP {status} {body[:140]}")
    checks.check(completion.get("status") == "completed", "边界 02 · 非数字成本自动兜底后完成")
    checks.check(any("无法识别为有效数值" in item and "0.01" in item for item in adjustments), "边界 02 · 非数字提示含无法识别与 0.01", str(adjustments))
    checks.check(not [event for event in events if event.get("event") == "error"], "边界 02 · 无 SSE error 事件")

    missing_payload = dict(SCENARIO_A_PAYLOAD)
    missing_payload.pop("weight_kg")
    response = client.post(f"{base_url}/api/workflow/stream", json=missing_payload, timeout=20.0)
    checks.check(response.status_code == 422, "边界 03 · 缺失必填 weight_kg 返回 422（非 500）", f"HTTP {response.status_code}")
    checks.check(response.status_code != 500, "边界 03 · 缺失必填字段无 500")
    last_memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
    checks.check(len(last_memory.get("interaction_history") or []) == 2, "边界 02 · 完成一次边界运行后历史 +1")

    _reset_memory(checks, client, base_url, memory_file, "边界后")


def _check_corrupt_memory(checks: CheckBook, timeout: float) -> dict[str, Any]:
    print("\n" + "=" * 78)
    print("长期记忆损坏自动重建 · memory_db.json 解析异常 / 结构非法")
    print("=" * 78)
    summary: dict[str, Any] = {}
    with tempfile.TemporaryDirectory(prefix="ofo_step4_corrupt_", ignore_cleanup_errors=True) as td:
        corrupt_dir = Path(td)
        corrupt_file = corrupt_dir / "memory_db.json"
        corrupt_file.write_text('{"schema_version": 1, "pitfalls": [', encoding="utf-8")
        log_path = corrupt_dir / "uvicorn.log"
        proc: subprocess.Popen[Any] | None = None
        log_handle: Any = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(corrupt_file, log_path)
            health = wait_for_health(client, base_url, proc, log_path)
            checks.check(health is not None, "损坏重建 · 含坏 JSON 记忆也能启动 /api/health", "健康检查失败")
            if not health:
                return summary
            memory_health = health.get("memory") or {}
            recovery = memory_health.get("recovery") or {}
            summary["recovery"] = recovery
            checks.check(memory_health.get("recovered") is True, "损坏重建 · health.memory.recovered=true")
            checks.check(recovery.get("reason") == "invalid_json", "损坏重建 · 恢复原因标记 invalid_json", str(recovery.get("reason")))
            checks.check(bool(recovery.get("backup_path")), "损坏重建 · health 返回损坏文件备份路径")
            checks.check(memory_health.get("interaction_history") == 1 and memory_health.get("pitfalls") == 3 and memory_health.get("winning_strategies") == 3, "损坏重建 · 恢复为种子 1/3/3", str(memory_health))
            memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
            checks.check(
                len(memory.get("interaction_history") or []) == 1
                and (memory.get("interaction_history") or [{}])[0].get("id") == "episode-seed-001",
                "损坏重建 · GET /api/memory 返回种子记忆",
            )
            try:
                rebuilt = json.loads(corrupt_file.read_text(encoding="utf-8"))
                checks.check(
                    len(rebuilt.get("interaction_history") or []) == 1
                    and len(rebuilt.get("pitfalls") or []) == 3
                    and len(rebuilt.get("winning_strategies") or []) == 3,
                    "损坏重建 · 坏文件已被重写为合法种子 JSON",
                )
            except Exception as exc:  # noqa: BLE001
                checks.check(False, "损坏重建 · 重建后的 memory_db.json 合法", f"{type(exc).__name__}: {exc}")
            backups = sorted(corrupt_dir.glob("memory_db.corrupt-*.json"))
            checks.check(bool(backups), "损坏重建 · 原始坏文件已保留 .corrupt 备份", str([p.name for p in backups]))
            if backups:
                checks.check("schema_version" in backups[0].read_text(encoding="utf-8", errors="replace")[:80], "损坏重建 · 备份保留原始损坏内容")
            reset_resp = client.post(f"{base_url}/api/memory/reset", timeout=20.0)
            checks.check(reset_resp.status_code == 200, "损坏重建 · 恢复后仍可调用 reset 接口")
            health_after = client.get(f"{base_url}/api/health", timeout=10.0).json()
            checks.check((health_after.get("memory") or {}).get("recovered") is False, "损坏重建 · 手动 reset 后 recovered 标记清除")
            checks.check(bool(backups), "损坏重建 · 备份文件在 reset 后仍保留")
            summary["backup_count"] = len(backups)
        finally:
            _stop_server(proc, log_handle)
            client.close()

    # 结构非法（合法 JSON 但字段类型错误）也应重建
    from backend.memory.long_term_memory import LongTermMemory

    with tempfile.TemporaryDirectory(prefix="ofo_step4_badschema_", ignore_cleanup_errors=True) as td:
        bad_file = Path(td) / "memory_db.json"
        bad_file.write_text(json.dumps({"schema_version": "not-an-int", "pitfalls": "oops"}), encoding="utf-8")
        memory = LongTermMemory(bad_file)
        recovery = memory.recovery_info or {}
        checks.check(recovery.get("reason") == "invalid_schema", "损坏重建 · 结构非法时自动重建（invalid_schema）", str(recovery.get("reason")))
        checks.check(
            len(memory.snapshot().get("interaction_history") or []) == 1
            and len(memory.snapshot().get("pitfalls") or []) == 3,
            "损坏重建 · 结构非法时快照为种子 1/3/3",
        )
        checks.check(len(list(Path(td).glob("memory_db.corrupt-*.json"))) == 1, "损坏重建 · 结构非法时保留损坏备份")
        summary["invalid_schema_recovery"] = recovery.get("reason")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Step 4 端到端验收（自动启动 uvicorn，不污染真实记忆）")
    parser.add_argument("--timeout", type=float, default=180.0, help="单次 SSE 超时秒数")
    parser.add_argument("--report", default=None, help="可选：将验收摘要写入 JSON 报告")
    args = parser.parse_args()

    checks = CheckBook()
    report: dict[str, Any] = {"scenario_a": {}, "scenario_b": {}, "boundary": {}, "corrupt_memory": {}}

    with tempfile.TemporaryDirectory(prefix="ofo_step4_main_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        proc: subprocess.Popen[Any] | None = None
        log_handle: Any = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(memory_file, log_path)
            health = wait_for_health(client, base_url, proc, log_path)
            if not health:
                return 2
            print(f"服务就绪：{base_url}")
            initial_memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
            checks.check(len(initial_memory.get("interaction_history") or []) == 1, "启动 · 初始记忆为种子历史 1 条")
            checks.check(len(initial_memory.get("pitfalls") or []) == 3 and len(initial_memory.get("winning_strategies") or []) == 3, "启动 · 初始踩坑 3 / 策略 3")
            checks.check((health.get("memory") or {}).get("recovered") is False, "启动 · 初始健康检查无恢复标记")

            _reset_memory(checks, client, base_url, memory_file, "启动")
            _check_scenario_a(checks, client, base_url, memory_file, args.timeout)
            report["scenario_a"] = {"history_before_reset": 2}
            _reset_memory(checks, client, base_url, memory_file, "场景 A 后")

            _check_scenario_b(checks, client, base_url, memory_file, args.timeout)
            report["scenario_b"] = {"history_after": 2}
            _reset_memory(checks, client, base_url, memory_file, "场景 B 后")

            _check_boundaries(checks, client, base_url, memory_file, args.timeout)
            report["boundary"] = {"completed": True}
        finally:
            _stop_server(proc, log_handle)
            client.close()

    report["corrupt_memory"] = _check_corrupt_memory(checks, args.timeout)
    report["checks_total"] = len(checks.results)
    report["checks_passed"] = len(checks.results) - len(checks.failures)
    report["failures"] = [name for _, name, _ in checks.failures]

    print("\n" + "=" * 78)
    if checks.failures:
        print(f"Step 4 验收未通过：{len(checks.failures)} 项失败 / {len(checks.results)} 项检查")
        for _, name, detail in checks.failures:
            print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 4 验收通过：{len(checks.results)} 项检查全部通过")
    if args.report:
        report_path = Path(args.report)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"验收报告已写入：{report_path}")
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
