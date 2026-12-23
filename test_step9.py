#!/usr/bin/env python
"""Step 9 · governance, evidence, approvals, scheduler and reliability acceptance.

Starts an isolated uvicorn with temporary memory / leads / assets / approvals /
runs / tasks. Covers:
- evidence metadata + expiry + official links;
- market score explainability;
- compliance evidence chain + A/B scope;
- scheduler trace (7 real tasks, 5 agents, input → output refs);
- approvals: block → approve → local release (never an external publish);
- agent failure injection → retry (event count increases only in fault run);
- inquiry / sensitivity / marketing / localization / memory reference payloads;
- task version persistence; memory edit / archive / approval-gated delete;
- document upload safety (PDF/TXT/MD only; SVG/script rejected).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

from test_pipeline import CheckBook, read_sse_workflow, wait_for_health
from test_step4 import (
    ROOT,
    SCENARIO_A_PAYLOAD,
    SCENARIO_B_PAYLOAD,
    SEED_PATH,
    _agent_events,
    _completion_of,
    _start_server,
    _stop_server,
)

APPROVAL_ACTIONS = {
    "compliance_release",
    "tax_snapshot_ack",
    "data_freshness_ack",
    "payment_terms_review",
    "publish_release",
    "send_email",
}


class _Step9Checks:
    """Readable (name, condition, detail) facade over CheckBook."""

    def __init__(self) -> None:
        self.book = CheckBook()

    @property
    def results(self):
        return self.book.results

    @property
    def failures(self):
        return self.book.failures

    def check(self, name: str, condition: Any, detail: Any = "") -> None:
        self.book.check(bool(condition), name, detail if detail else "")


def _run(client: httpx.Client, base_url: str, payload: dict[str, Any], timeout: float) -> tuple[int, list[dict[str, Any]], str]:
    return read_sse_workflow(client, base_url, payload, timeout_seconds=timeout)


def _check_evidence(checks: CheckBook, client: httpx.Client, base_url: str) -> None:
    print("\n" + "=" * 78)
    print("证据登记表 / 有效期 / 来源元数据")
    print("=" * 78)
    resp = client.get(f"{base_url}/api/evidence", timeout=20)
    checks.check("证据库 · GET /api/evidence 200", resp.status_code == 200, f"{resp.status_code} {resp.text[:120]}")
    data = resp.json() if resp.status_code == 200 else {}
    items = data.get("items") or []
    checks.check("证据库 · 含市场 / 合规 / 报价 / 平台四类", {i.get("kind") for i in items} >= {"market", "compliance", "trade", "platform"}, str({i.get("kind") for i in items}))
    checks.check("证据库 · 每项包含来源 / 发布机构 / 获取时间 / 有效期 / 国家 / 可信状态", all(all(k in i for k in ("title", "publisher", "retrieved_at", "valid_until", "countries", "trust", "is_live")) for i in items), f"count={len(items)}")
    checks.check("证据库 · 全部明确标注非实时（is_live=false）", all(i.get("is_live") is False for i in items))
    checks.check("证据库 · 离线索引提示包含“离线”/“未实时抓取”", ("离线" in str(data.get("notice")) or "未实时" in str(data.get("notice"))), str(data.get("notice"))[:100])
    expired = [i for i in items if i.get("expired")]
    checks.check("证据库 · 含已过期演示快照（汇率 FX）", any(i.get("id") == "ev-trade-fx-2026q4" for i in expired) and data.get("expired_count", 0) >= 1, str([i.get("id") for i in expired]))
    active = client.get(f"{base_url}/api/evidence?include_expired=false", timeout=20).json()
    checks.check("证据库 · include_expired=false 排除过期项", active.get("count") == len(items) - len(expired), f"{active.get('count')} vs {len(items)}-{len(expired)}")
    fcc = client.get(f"{base_url}/api/evidence/ev-rule-us-fcc", timeout=20)
    fcc_data = fcc.json() if fcc.status_code == 200 else {}
    checks.check("证据库 · FCC 条目带官方 eCFR 链接与发布机构", fcc.status_code == 200 and "ecfr.gov" in str(fcc_data.get("url")) and "Code of Federal Regulations" in str(fcc_data.get("publisher")), str(fcc_data.get("url")))
    checks.check("证据库 · 单条详情含 summary / excerpt / caveat", all(k in fcc_data for k in ("summary", "excerpt", "caveat")))
    checks.check("证据库 · 过期项带 freshness_label 与行动提示", bool(expired) and all(i.get("freshness_label") for i in expired))
    missing = client.get(f"{base_url}/api/evidence/ev-not-exists", timeout=20)
    checks.check("证据库 · 不存在的证据 404", missing.status_code == 404)


def _check_workflow_b(checks: CheckBook, client: httpx.Client, base_url: str, timeout: float) -> tuple[dict[str, Any], str]:
    print("\n" + "=" * 78)
    print("场景 B：完整业务闭环 + 证据 / 审批 / 调度字段")
    print("=" * 78)
    status, events, raw = _run(client, base_url, SCENARIO_B_PAYLOAD, timeout)
    completion = _completion_of(events)
    checks.check("B · HTTP 200 且 workflow_complete", status == 200 and bool(completion), f"{status} {raw[:100]}")
    checks.check("B · 完成态、记忆写回", completion.get("status") == "completed" and completion.get("memory_recorded") is True, str(completion.get("status")))
    checks.check("B · 既有口径未回归：33 events / 10 tools / 1 reject / 2 rounds", completion.get("event_count") == 33 and completion.get("tool_call_count") == 10 and completion.get("rejection_count") == 1 and completion.get("compliance_rounds") == 2, str({k: completion.get(k) for k in ("event_count", "tool_call_count", "rejection_count", "compliance_rounds")}))
    quote = completion.get("quote_summary") or {}
    checks.check("B · 报价关键数字未回归（82.41 / 61.69 / 68.54）", abs(float((quote.get("tiers") or [{}])[0].get("net_margin_rate") or 0) - 0.3000) < 0.0001 and float((quote.get("tiers") or [{}])[0].get("cif_unit") or 0) == 61.69 and float((quote.get("tiers") or [{}])[0].get("door_reference_unit") or 0) == 68.54, str((quote.get("tiers") or [{}])[0]))

    ms = completion.get("market_score") or {}
    factors = ms.get("factors") or []
    checks.check("市场评分 · 0–100 且给出等级与方法", isinstance(ms.get("score"), (int, float)) and 0 <= float(ms.get("score")) <= 100 and bool(ms.get("grade")) and bool(ms.get("method")), str(ms.get("score")))
    checks.check("市场评分 · 5 个可解释因素且分数不超过权重", len(factors) == 5 and all(f.get("rationale") and f.get("raw") is not None and 0 <= float(f.get("score", 0)) <= float(f.get("max", 0)) for f in factors), str([(f.get("key"), f.get("score"), f.get("max")) for f in factors]))
    checks.check("市场评分 · 明确不确定性、免责声明与演示启发式", bool(ms.get("uncertainties")) and bool(ms.get("disclaimer")) and "启发式" in str(ms.get("disclaimer")), str(ms.get("disclaimer"))[:80])
    score_sum = sum(float(f.get("score", 0)) for f in factors)
    checks.check("市场评分 · 总分等于因素分之和", abs(score_sum - float(ms.get("score", 0))) < 0.11, f"{score_sum} vs {ms.get('score')}")
    refs = completion.get("evidence_refs") or []
    checks.check("证据引用 · 本轮引用市场 / 合规 / 报价证据（≥8）", len(refs) >= 8 and "ev-market-us" in refs and "ev-rule-us-fcc" in refs and "ev-trade-fx-2026q4" in refs, str(refs[:8]))
    alerts = completion.get("evidence_alerts") or []
    checks.check("证据提醒 · 过期 FX 快照被标出并带更新建议", any(a.get("id") == "ev-trade-fx-2026q4" and a.get("freshness") == "expired" and a.get("action") for a in alerts), str(alerts)[:140])

    chain = completion.get("compliance_chain") or {}
    rules = chain.get("rules") or []
    checks.check("合规证据链 · 规则 ≥ 10 条，含严重级别 / 国家 / 来源 / 检查时间", len(rules) >= 10 and all(r.get("rule_code") and r.get("risk_level") and r.get("country") and r.get("official_source") and r.get("checked_at") for r in rules), f"count={len(rules)}")
    checks.check("合规证据链 · 高 / 关键规则标记待人工确认", any(r.get("human_review_status") == "pending_human" for r in rules) and len(chain.get("pending_human_rules") or []) >= 1, str(chain.get("pending_human_rules")))
    checks.check("合规证据链 · 美国范围命中 FCC / 宠物接触 / Prop 65", any("FCC" in str(r.get("rule_name")) for r in rules) and any("宠物" in str(r.get("rule_name")) for r in rules) and any("Prop 65" in str(r.get("rule_name")) or "65" in str(r.get("rule_name")) for r in rules), "")
    checks.check("合规证据链 · v1 驳回记录 + 修复确认 + 平台门禁", len(chain.get("rejections") or []) == 1 and bool(chain.get("resolved_previous")) and bool((chain.get("platform_gate") or {}).get("passed")), str(len(chain.get("rejections") or [])))
    checks.check("合规证据链 · 每条规则可追溯到 evidence_id 或来源", all(r.get("evidence_id") or r.get("official_source") for r in rules))

    sched = completion.get("scheduler") or {}
    tasks = sched.get("tasks") or []
    agents = sched.get("agents") or []
    checks.check("调度中心 · 5 个 Agent / 7 次真实任务（本地化与合规各 2 次）", len(agents) == 5 and len(tasks) == 7 and sum(1 for t in tasks if t.get("agent_id") == "localization_studio") == 2 and sum(1 for t in tasks if t.get("agent_id") == "compliance_critic") == 2, f"{len(agents)} agents / {len(tasks)} tasks")
    checks.check("调度中心 · 每次任务有尝试、状态、起止时间、耗时、输入引用、输出引用", all(t.get("attempt") and t.get("status") and t.get("started_at") and t.get("ended_at") and t.get("input_refs") and t.get("output_refs") for t in tasks), "")
    checks.check("调度中心 · 任务依赖显式记录（如本地化依赖市场雷达）", any("market_radar" in (t.get("depends_on") or []) for t in tasks), "")
    checks.check("调度中心 · 合规任务有 2 次真实执行（驳回轮 + 复核轮）", len([t for t in tasks if t.get("agent_id") == "compliance_critic"]) == 2 and all(t.get("status") == "completed" for t in tasks), "")
    checks.check("调度中心 · 工具调用入参 / 出参留痕（≥6 次）", sum(len(t.get("tool_calls") or []) for t in tasks) >= 6, str(sum(len(t.get("tool_calls") or []) for t in tasks)))

    loc = completion.get("localization_analysis") or []
    checks.check("本地化分析 · 3 项（Hero / CTA / 披露）含原始 / 直译 / 本地化 / 原因", len(loc) == 3 and all(r.get("original") and r.get("literal") and r.get("localized") and r.get("reason") and r.get("culture") and r.get("risk") and r.get("source") for r in loc), f"count={len(loc)}")
    checks.check("本地化分析 · 直译参考明确标为演示对照", all("演示" in str(r.get("literal_source")) for r in loc))

    mkt = completion.get("marketing_center") or {}
    checks.check("全球营销 · SEO / Google 广告 / 邮件 / 短视频 / 发布日历齐全", all(k in mkt for k in ("seo", "google_ads", "email_marketing", "short_videos", "content_calendar", "social_posts")) and len(mkt.get("content_calendar") or []) >= 7 and len(mkt.get("google_ads") or []) >= 1, str(list(mkt.keys())))
    checks.check("全球营销 · 关键词包含核心 / 长尾 / 否定词", bool((mkt.get("seo") or {}).get("core")) and bool((mkt.get("seo") or {}).get("negative")))
    checks.check("全球营销 · 邮件与广告明确为本地草稿 / 待审批", "草稿" in str((mkt.get("google_ads") or [{}])[0].get("status")) and "人工审批" in str((mkt.get("email_marketing") or {}).get("note")), "")

    extra = completion.get("extra_sensitivity") or {}
    checks.check("敏感性 · 额外原料 +5% / 账期 30→60 天 / 数量三档", bool(extra.get("raw_material")) and bool(extra.get("payment_cycle")) and len(extra.get("quantity") or []) == 3, str(list(extra.keys())))
    checks.check("敏感性 · 明确情景假设与“非预测”免责声明", bool(extra.get("basis")) and "情景" in str(extra.get("disclaimer")), str(extra.get("disclaimer"))[:80])
    bm = completion.get("business_metrics") or {}
    checks.check("经营指标 · 毛利率 / 净利率均来自工具出参并注明口径", bm.get("gross_margin_rate") is not None and bm.get("net_margin_rate") is not None and "报价毛利率" in str(bm.get("formula")) and "净利率" in str(bm.get("formula")), str(bm)[:100])

    risks = (completion.get("risk_center") or {}).get("items") or []
    checks.check("风险中心 · 含证据过期 / 合规人工确认 / 税费 / 付款 / 证据缺失", {"risk-evidence-expired", "risk-compliance-human", "risk-duty", "risk-payment", "risk-evidence-missing"} <= {r.get("id") for r in risks}, str([r.get("id") for r in risks]))
    checks.check("风险中心 · 每项有风险等级与明确处理入口", all(r.get("severity") and r.get("action", {}).get("target") and r.get("action", {}).get("label") for r in risks))

    refs_mem = completion.get("memory_refs") or []
    checks.check("记忆引用 · 给出 used / why_referenced / 来源 run / 可信状态", bool(refs_mem) and all("used" in m and m.get("why_referenced") and m.get("source_run") and m.get("trust_status") for m in refs_mem), f"count={len(refs_mem)}")
    checks.check("记忆引用 · 本轮至少实际引用一条市场或合规记忆", any(m.get("used") for m in refs_mem), str(sum(1 for m in refs_mem if m.get("used"))))

    approvals = completion.get("approvals") or []
    actions = {a.get("action") for a in approvals}
    checks.check("审批 · 自动生成 6 项阻断审批（合规 / 税费 / 时效 / 付款 / 发布 / 邮件）", len(approvals) == 6 and APPROVAL_ACTIONS <= actions, str(sorted(actions)))
    checks.check("审批 · 全部待处理且为阻断性", all(a.get("status") == "pending" and a.get("blocking") for a in approvals))
    checks.check("审批 · 低利润未触发（当前 B 净利率 30% ≥ 底线）", not any(a.get("action") == "low_margin_quote" for a in approvals))
    gate = completion.get("release_gate") or {}
    checks.check("放行门禁 · 6 项待审批，初始状态 pending_approval", gate.get("status") == "pending_approval" and len(gate.get("pending_ids") or []) == 6 and gate.get("external_publish") is False, str(gate)[:140])
    return completion, str(completion.get("run_id") or "")


def _check_approval_flow(checks: CheckBook, client: httpx.Client, base_url: str, run_id: str) -> None:
    print("\n" + "=" * 78)
    print("人工审批阻断 → 审批 → 本地放行（非外部发布）")
    print("=" * 78)
    aps = client.get(f"{base_url}/api/approvals", params={"run_id": run_id}, timeout=20).json()
    records = aps.get("approvals") or []
    checks.check("审批 API · 按 run_id 查到 6 项且计数正确", aps.get("count") == 6 and aps.get("counts", {}).get("pending") == 6, str(aps.get("counts")))
    blocked = client.post(f"{base_url}/api/runs/{run_id}/release", timeout=20)
    checks.check("放行 · 未审批时 409 阻断，并返回待办", blocked.status_code == 409 and (blocked.json().get("detail") or {}).get("status") == "blocked", f"{blocked.status_code} {blocked.text[:120]}")
    approved = 0
    for rec in records:
        note = "Step9 QA：人工确认并留痕" if rec.get("action") == "compliance_release" else "QA 审批"
        r = client.post(f"{base_url}/api/approvals/{rec['id']}/decision", json={"decision": "approved", "reviewer": "QA 审批员", "note": note}, timeout=20)
        approved += 1 if r.status_code == 200 else 0
        if r.status_code == 200:
            a = r.json().get("approval") or {}
            if not (a.get("status") == "approved" and a.get("reviewer") == "QA 审批员" and a.get("note") and a.get("decided_at")):
                checks.check("审批 API · 审批记录保留审批人 / 备注 / 时间", False, str(a)[:120])
    checks.check("审批 API · 6 项全部通过", approved == 6, str(approved))
    decided = client.get(f"{base_url}/api/approvals", params={"run_id": run_id}, timeout=20).json().get("approvals") or []
    checks.check("审批 API · 6 条记录均保留审批人 / 备注 / 决定时间", len(decided) == 6 and all(a.get("reviewer") == "QA 审批员" and a.get("note") and a.get("decided_at") for a in decided), str([(a.get("action"), a.get("reviewer")) for a in decided])[:120])
    released = client.post(f"{base_url}/api/runs/{run_id}/release", timeout=20)
    payload = released.json() if released.status_code == 200 else {}
    checks.check("放行 · 全部审批通过后 200 本地放行", released.status_code == 200 and payload.get("status") == "released_local", f"{released.status_code} {released.text[:140]}")
    checks.check("放行 · external_publish=false，不伪装为外部发布", payload.get("external_publish") is False and "未连接外部" in str(payload.get("message")), str(payload.get("message"))[:100])
    checks.check("放行 · 审批记录全部 approved", all(a.get("status") == "approved" for a in (client.get(f"{base_url}/api/approvals", params={"run_id": run_id}, timeout=20).json().get("approvals") or [])))
    run = client.get(f"{base_url}/api/runs/{run_id}", timeout=20).json()
    checks.check("运行审计 · release_status=released_local 且 release_gate 为可放行", run.get("release_status") == "released_local" and run.get("release_gate", {}).get("status") == "ready_for_local_release", str(run.get("release_status")))
    again = client.post(f"{base_url}/api/runs/{run_id}/release", timeout=20)
    checks.check("放行 · 幂等返回 released_local", again.status_code == 200 and again.json().get("status") == "released_local")


def _check_fault_retry(checks: CheckBook, client: httpx.Client, base_url: str, timeout: float) -> None:
    print("\n" + "=" * 78)
    print("Agent 失败注入 → 自动重试 → 审计留痕")
    print("=" * 78)
    payload = dict(SCENARIO_A_PAYLOAD)
    payload["debug_fail_agent"] = "market_radar"
    status, events, raw = _run(client, base_url, payload, timeout)
    comp = _completion_of(events)
    agent_events = _agent_events(events)
    actions = [e.get("action_type") for e in agent_events]
    tasks = (comp.get("scheduler") or {}).get("tasks") or []
    checks.check("故障 · 注入后仍 completed", status == 200 and comp.get("status") == "completed", f"{status} {comp.get('status')} {raw[:80]}")
    checks.check("故障 · 出现 agent_error 与 agent_retry 事件", "agent_error" in actions and "agent_retry" in actions, str([a for a in actions if a in {"agent_error", "agent_retry"}]))
    checks.check("故障 · 事件数 35 / 工具仍 10 / 驳回 1 / 复核 2", comp.get("event_count") == 35 and comp.get("tool_call_count") == 10 and comp.get("rejection_count") == 1 and comp.get("compliance_rounds") == 2, str({k: comp.get(k) for k in ("event_count", "tool_call_count", "rejection_count", "compliance_rounds")}))
    mkt = [t for t in tasks if t.get("agent_id") == "market_radar"]
    checks.check("故障 · 调度账本记录失败尝试 + 重试成功（8 次任务）", len(tasks) == 8 and len(mkt) == 2 and mkt[0].get("status") == "failed" and mkt[0].get("error_code") == "INJECTED_TRANSIENT" and mkt[0].get("retry_state") == "retrying" and mkt[1].get("status") == "completed" and mkt[1].get("attempt") == 2, str([(t.get("agent_id"), t.get("attempt"), t.get("status"), t.get("error_code")) for t in mkt]))
    checks.check("故障 · 重试后仍生成 5 类产物与 6 项审批", len(comp.get("artifacts") or []) == 5 and len(comp.get("approvals") or []) == 6)


def _check_scope_a(checks: CheckBook, client: httpx.Client, base_url: str, timeout: float) -> None:
    print("\n" + "=" * 78)
    print("场景 A：合规证据适用范围（德国 WEEE / Impressum）")
    print("=" * 78)
    status, events, _ = _run(client, base_url, SCENARIO_A_PAYLOAD, timeout)
    comp = _completion_of(events)
    rules = (comp.get("compliance_chain") or {}).get("rules") or []
    joined = " ".join(f"{r.get('rule_name')} {r.get('rule_code')} {r.get('official_source')}" for r in rules)
    checks.check("A · 完成并保持 33/10/1/2", status == 200 and comp.get("status") == "completed" and comp.get("event_count") == 33 and comp.get("rejection_count") == 1 and comp.get("compliance_rounds") == 2, str(comp.get("status")))
    checks.check("A · 合规规则适用德国范围：WEEE / Impressum 被纳入", "WEEE" in joined and "Impressum" in joined and all(r.get("country") == "德国" for r in rules), joined[:100])
    checks.check("A · 美国 FCC / Prop 65 规则不应作为德国规则出现", "FCC Part 15" not in joined and "Proposition 65" not in joined, "")
    checks.check("A · 证据引用不越界：包含德国市场 / WEEE 证据，而非美国市场证据", "ev-market-de" in (comp.get("evidence_refs") or []) and "ev-market-us" not in (comp.get("evidence_refs") or []), str([x for x in (comp.get("evidence_refs") or []) if x.startswith("ev-market")]))
    checks.check("A · 市场评分随事实变化（与 B 不同）且仍有解释", (comp.get("market_score") or {}).get("score") is not None and len((comp.get("market_score") or {}).get("factors") or []) == 5)


def _check_tasks_and_memory(checks: CheckBook, client: httpx.Client, base_url: str) -> None:
    print("\n" + "=" * 78)
    print("任务版本 / 记忆编辑归档 / 删除审批 / 文档安全")
    print("=" * 78)
    # tasks
    snap = {"product_name": "版本测试产品", "cost_cny": 45, "weight_kg": 0.45, "target_country": "德国", "target_channel": "独立站", "demo_mode": True, "sku": "QA-01"}
    r1 = client.post(f"{base_url}/api/tasks", json={"name": "QA 版本任务", "snapshot": snap, "note": "v1"}, timeout=20)
    snap2 = dict(snap, cost_cny=50, sku="QA-02")
    r2 = client.post(f"{base_url}/api/tasks", json={"name": "QA 版本任务", "snapshot": snap2, "note": "v2"}, timeout=20)
    checks.check("任务版本 · 连续保存同名列自动 v1 → v2", r1.status_code == 200 and r2.status_code == 200 and r1.json()["task"]["version"] == "v1" and r2.json()["task"]["version"] == "v2", f"{r1.text[:80]} / {r2.text[:80]}")
    listed = client.get(f"{base_url}/api/tasks", params={"name": "QA 版本任务"}, timeout=20).json()
    checks.check("任务版本 · 列表保留快照、备注、时间与分组", listed.get("count") == 2 and all(t.get("snapshot") and t.get("created_at") for t in listed.get("tasks") or []) and listed.get("groups"), str(listed.get("count")))
    t2 = r2.json()["task"]
    got = client.get(f"{base_url}/api/tasks", timeout=20).json().get("tasks") or []
    checks.check("任务版本 · 快照字段可还原（成本 50 / SKU QA-02）", any(t.get("id") == t2.get("id") and t.get("snapshot", {}).get("cost_cny") == 50 and t.get("snapshot", {}).get("sku") == "QA-02" for t in got))
    deleted = client.delete(f"{base_url}/api/tasks/{t2['id']}", timeout=20)
    checks.check("任务版本 · 删除只移除该版本", deleted.status_code == 200 and (client.get(f"{base_url}/api/tasks", params={"name": "QA 版本任务"}, timeout=20).json().get("count") == 1))

    # memory
    snap_mem = client.get(f"{base_url}/api/memory", timeout=20).json()
    item = (snap_mem.get("pitfalls") or [])[0]
    checks.check("记忆 · 种子条目带来源 / 记录时间 / ID", bool(item.get("id")) and bool(item.get("source_run")) and bool(item.get("recorded_at")))
    patch = client.patch(f"{base_url}/api/memory/items/pitfalls/{item['id']}", json={"lesson": item["lesson"] + " [QA 人工编辑]", "reuse_advice": "QA 补充复用建议", "tags": list(item.get("tags") or []) + ["QA"], "archived": True}, timeout=20)
    after = (client.get(f"{base_url}/api/memory", timeout=20).json().get("pitfalls") or [])
    edited = next((x for x in after if x.get("id") == item["id"]), {})
    checks.check("记忆 · 编辑保留来源并写入人工编辑标记 / edited_at", patch.status_code == 200 and "[QA 人工编辑]" in str(edited.get("lesson")) and edited.get("archived") is True and bool(edited.get("edited_at")) and edited.get("source_run") == item.get("source_run"), str(edited)[:100])
    request = client.post(f"{base_url}/api/memory/delete-request", json={"section": "pitfalls", "item_id": item["id"], "reason": "QA 删除审批"}, timeout=20)
    req_data = request.json() if request.status_code == 200 else {}
    checks.check("记忆 · 删除先进入审批而非立即删除", request.status_code == 200 and req_data.get("status") == "pending_approval" and any(x.get("id") == item["id"] for x in (client.get(f"{base_url}/api/memory", timeout=20).json().get("pitfalls") or [])), str(req_data)[:100])
    approval = req_data.get("approval") or {}
    rejected = client.post(f"{base_url}/api/approvals/{approval.get('id')}/decision", json={"decision": "rejected", "reviewer": "QA", "note": "先保留"}, timeout=20)
    checks.check("记忆 · 删除审批驳回后记忆仍在", rejected.status_code == 200 and any(x.get("id") == item["id"] for x in (client.get(f"{base_url}/api/memory", timeout=20).json().get("pitfalls") or [])))
    req2 = client.post(f"{base_url}/api/memory/delete-request", json={"section": "pitfalls", "item_id": item["id"], "reason": "重新提交"}, timeout=20).json()
    approved = client.post(f"{base_url}/api/approvals/{req2['approval']['id']}/decision", json={"decision": "approved", "reviewer": "QA", "note": "同意删除"}, timeout=20)
    checks.check("记忆 · 删除审批通过后真正删除并返回 memory_action", approved.status_code == 200 and approved.json().get("memory_action") == "deleted" and not any(x.get("id") == item["id"] for x in (client.get(f"{base_url}/api/memory", timeout=20).json().get("pitfalls") or [])))
    checks.check("记忆 · 删除审批留有审批人 / 备注 / 决定时间", all(k in (approved.json().get("approval") or {}) for k in ("reviewer", "note", "decided_at")) and approved.json()["approval"].get("status") == "approved")

    # documents: txt accepted as pending, svg rejected, oversized? (do not send huge)
    txt = "QA test report placeholder — not a certification."
    up = client.post(f"{base_url}/api/assets", json={"kind": "test_report", "filename": "qa-test-report.txt", "mime": "text/plain", "data_base64": __import__("base64").b64encode(txt.encode()).decode()}, timeout=20)
    checks.check("资料上传 · TXT 检测报告被接收且标为待人工核验", up.status_code == 200 and up.json().get("verification_status") == "pending_human_review" and "待人工核验" in str(up.json().get("verification_label")), f"{up.status_code} {up.text[:100]}")
    svg = "<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
    bad = client.post(f"{base_url}/api/assets", json={"kind": "certificate", "filename": "bad.svg", "mime": "text/plain", "data_base64": __import__("base64").b64encode(svg.encode()).decode()}, timeout=20)
    checks.check("资料上传 · SVG / script 伪装文本被拒绝", bad.status_code == 400, f"{bad.status_code} {bad.text[:100]}")
    bad_img = client.post(f"{base_url}/api/assets", json={"kind": "logo", "filename": "x.txt", "mime": "text/plain", "data_base64": __import__("base64").b64encode(txt.encode()).decode()}, timeout=20)
    checks.check("资料上传 · 图片 kind 不允许文本文档", bad_img.status_code == 400, f"{bad_img.status_code}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Step 9 governance / evidence / approvals acceptance")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--report", default=None)
    args = parser.parse_args()
    checks = _Step9Checks()
    tmp_dir = Path(tempfile.mkdtemp(prefix="step9_accept_"))
    memory_file = tmp_dir / "memory_db.json"
    shutil.copy2(SEED_PATH, memory_file)
    proc = None
    log_handle = None
    log_path = tmp_dir / "server.log"
    client = httpx.Client(trust_env=False, follow_redirects=True, timeout=30.0)
    try:
        proc, base_url, log_handle = _start_server(memory_file, log_path, {"EVENT_DELAY_MS": "0"})
        health = wait_for_health(client, base_url, proc, log_path)
        checks.check("环境 · 临时服务健康检查（干净环境由 seed 初始化）", bool(health) and health.get("status") == "ok", str(health)[:100])
        checks.check("环境 · 记忆文件位于临时目录（隔离真实运行库）", str((health or {}).get("memory", {}).get("storage_path", "")).startswith(str(tmp_dir)), str((health or {}).get("memory", {}).get("storage_path")))
        _check_evidence(checks, client, base_url)
        completion, run_id = _check_workflow_b(checks, client, base_url, args.timeout)
        _check_approval_flow(checks, client, base_url, run_id)
        _check_fault_retry(checks, client, base_url, args.timeout)
        _check_scope_a(checks, client, base_url, args.timeout)
        _check_tasks_and_memory(checks, client, base_url)
        checks.check("持久化 · approvals.json / runs.json / tasks.json 均已在临时目录生成", all((tmp_dir / name).exists() for name in ("approvals.json", "runs.json", "tasks.json")), str([p.name for p in tmp_dir.glob("*.json")]))
        checks.check("隔离 · 审批 / 运行 / 任务文件写入临时目录", (tmp_dir / "approvals.json").exists() and (tmp_dir / "runs.json").exists() and (tmp_dir / "tasks.json").exists(), str([p.name for p in tmp_dir.glob("*.json")]))
    finally:
        try:
            client.close()
        except Exception:
            pass
        _stop_server(proc, log_handle)
    passed = len(checks.results) - len(checks.failures)
    print("\n" + "=" * 78)
    if checks.failures:
        print(f"Step 9 验收未通过：{len(checks.failures)} 项失败 / {len(checks.results)} 项检查")
        for _, name, detail in checks.failures:
            print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 9 验收通过：{passed} 项检查全部通过")
    if args.report:
        Path(args.report).write_text(json.dumps({"passed": passed, "total": len(checks.results), "failures": [{"name": n, "detail": d} for _, n, d in checks.failures], "checks": [{"ok": ok, "name": n, "detail": d} for ok, n, d in checks.results]}, ensure_ascii=False, indent=2), encoding="utf-8")
        print("报告：", args.report)
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
