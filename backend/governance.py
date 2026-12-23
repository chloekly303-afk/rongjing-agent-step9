"""Step 9 governance: scheduler trace, evidence chain, risk register, approvals.

Everything returned here is derived from deterministic facts gathered by the agents
(plus the read-only evidence registry) so that the decision trail can be audited.
"""
from __future__ import annotations

import copy
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .evidence_registry import EvidenceRegistry


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


# ---------------------------------------------------------------------------
# Run trace / scheduler
# ---------------------------------------------------------------------------
class RunTrace:
    """Per-run task ledger. One task per actual execution (attempt), not a fake animation."""

    def __init__(self, run_id: str, request: Any) -> None:
        self.run_id = run_id
        self.request = request
        self.started_at = _now()
        self.ended_at: str | None = None
        self.tasks: list[dict[str, Any]] = []
        self._attempts: dict[str, int] = defaultdict(int)
        self._open: dict[str, dict[str, Any]] = {}
        self.fault_injected: set[str] = set()

    def begin(
        self,
        *,
        agent_id: str,
        agent_name: str,
        role: str,
        input_refs: list[str],
        depends_on: list[str] | None = None,
        attempt: int | None = None,
    ) -> dict[str, Any]:
        self._attempts[agent_id] += 1
        actual_attempt = int(attempt or self._attempts[agent_id])
        task = {
            "task_id": f"task_{uuid4().hex[:10]}",
            "run_id": self.run_id,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "role": role,
            "attempt": actual_attempt,
            "status": "running",
            "started_at": _now(),
            "ended_at": None,
            "duration_ms": None,
            "input_refs": list(dict.fromkeys(str(i) for i in (input_refs or []))),
            "output_refs": [],
            "tool_calls": [],
            "error_code": None,
            "error_message": None,
            "retry_state": "none",
            "human_takeover": False,
            "depends_on": list(depends_on or []),
        }
        self.tasks.append(task)
        self._open[agent_id] = task
        return task

    def add_event(self, task: dict[str, Any], event: Any, *, artifact_id: str | None = None) -> None:
        try:
            detail = getattr(event, "tool_detail", None)
            if detail is not None:
                task["tool_calls"].append(
                    {
                        "tool_name": detail.tool_name,
                        "success": bool(detail.success),
                        "duration_ms": round(float(detail.duration_ms or 0.0), 3),
                        "arguments": copy.deepcopy(detail.arguments),
                        "error": detail.error,
                    }
                )
                task["output_refs"].append(f"tool:{detail.tool_name}")
            attr_art = getattr(event, "artifact_id", None)
            if attr_art:
                task["output_refs"].append(f"artifact:{attr_art}")
            if artifact_id:
                task["output_refs"].append(f"artifact:{artifact_id}")
            task["output_refs"] = list(dict.fromkeys(task["output_refs"]))
        except Exception:  # pragma: no cover - trace must never break a run
            pass

    def finish(
        self,
        task: dict[str, Any],
        *,
        status: str = "completed",
        error_code: str | None = None,
        error_message: str | None = None,
        retry_state: str | None = None,
    ) -> dict[str, Any]:
        task["status"] = status
        task["ended_at"] = _now()
        task["error_code"] = error_code
        task["error_message"] = (error_message or "")[:800] or None
        if retry_state:
            task["retry_state"] = retry_state
        try:
            started = datetime.fromisoformat(str(task["started_at"]).replace("Z", "+00:00"))
            ended = datetime.fromisoformat(str(task["ended_at"]).replace("Z", "+00:00"))
            task["duration_ms"] = round((ended - started).total_seconds() * 1000, 3)
        except Exception:
            task["duration_ms"] = None
        self._open.pop(task.get("agent_id"), None)
        return task

    def close(self) -> None:
        self.ended_at = _now()

    def to_dict(self) -> dict[str, Any]:
        tasks = copy.deepcopy(self.tasks)
        agents: dict[str, dict[str, Any]] = {}
        for task in tasks:
            a = agents.setdefault(
                task["agent_id"],
                {
                    "agent_id": task["agent_id"],
                    "agent_name": task["agent_name"],
                    "role": task["role"],
                    "executions": 0,
                    "status": "waiting",
                    "attempts": 0,
                    "tool_calls": 0,
                    "last_task_id": None,
                },
            )
            a["executions"] += 1
            a["attempts"] = max(a["attempts"], int(task.get("attempt") or 1))
            a["tool_calls"] += len(task.get("tool_calls") or [])
            a["last_task_id"] = task.get("task_id")
            a["status"] = task.get("status")
        return {
            "run_id": self.run_id,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "task_count": len(tasks),
            "tasks": tasks,
            "agents": list(agents.values()),
        }


# ---------------------------------------------------------------------------
# Evidence references / market score
# ---------------------------------------------------------------------------
def _rules(runtime: Any) -> list[dict[str, Any]]:
    compliance = (runtime.facts.get("compliance_snapshot") or {}) if hasattr(runtime, "facts") else {}
    return list(compliance.get("requirements") or []) + list(compliance.get("required_disclosures") or [])


def collect_evidence_refs(runtime: Any, registry: EvidenceRegistry) -> list[str]:
    country = str(getattr(runtime, "country", "") or runtime.request.target_country)
    category = str(getattr(runtime, "category", "general"))
    refs = registry.references_for_run(country=country, category=category, rules=_rules(runtime))
    # include any facts-level evidence refs injected by agents
    for key in ("evidence_refs", "extra_evidence_refs"):
        value = runtime.facts.get(key)
        if isinstance(value, list):
            refs.extend(str(v) for v in value)
    return list(dict.fromkeys(refs))


def build_market_score(runtime: Any, registry: EvidenceRegistry, evidence_refs: list[str]) -> dict[str, Any]:
    """Explainable deterministic heuristic (not a market-research estimate)."""
    facts = runtime.facts
    compliance = facts.get("compliance_snapshot") or {}
    rules = compliance.get("requirements") or []
    disclosures = compliance.get("required_disclosures") or []
    last_review = facts.get("last_review") or {}
    band = facts.get("price_band") or {}
    anchor_margin = _num(band.get("anchor_margin"), _num(facts.get("target_margin"), 0.30))
    target_margin = _num(facts.get("target_margin"), 0.30) or 0.30
    platform_count = int(_num(last_review.get("platform_risk_count"), 0))
    passed = bool(last_review.get("passed"))
    evidence_items = registry.by_ids(evidence_refs)
    expired = [i for i in evidence_items if i.get("expired")]
    expiring = [i for i in evidence_items if i.get("freshness") == "expiring"]

    price_score = round(25.0 * _clamp(anchor_margin / max(target_margin, 0.01), 0.0, 1.0), 1)
    compliance_score = round(
        _clamp(20.0 - max(0, len(rules) - 4) * 1.6 - (0 if passed else 6), 0.0, 20.0), 1
    )
    coverage_base = 20.0 * _clamp(len(evidence_items) / 9.0, 0.0, 1.0)
    evidence_score = round(_clamp(coverage_base - len(expired) * 2.0 - len(expiring) * 0.5, 0.0, 20.0), 1)
    market_fit = 15.0 if (facts.get("playbook") or facts.get("market_playbook")) else 10.0
    platform_score = round(_clamp(20.0 - platform_count * 7.0, 0.0, 20.0), 1)
    total = round(price_score + compliance_score + evidence_score + market_fit + platform_score, 1)
    grade = "A" if total >= 85 else "B" if total >= 70 else "C" if total >= 55 else "D"
    label = {
        "A": "可推进（附人工审批）",
        "B": "有条件推进",
        "C": "先补证据再推进",
        "D": "暂不建议",
    }[grade]

    factors = [
        {
            "key": "price_room",
            "label": "价格与利润空间",
            "score": price_score,
            "max": 25.0,
            "rationale": f"独立站锚点净利率 {round(anchor_margin * 100, 2)}% / 目标净利率 {round(target_margin * 100, 2)}%；锚点由工具按目标净利反推",
            "raw": {"anchor_margin": anchor_margin, "target_margin": target_margin},
        },
        {
            "key": "compliance_fit",
            "label": "合规可满足性",
            "score": compliance_score,
            "max": 20.0,
            "rationale": f"识别 {len(rules)} 条适用规则、{len(disclosures)} 项必填披露；{'v2 复检通过' if passed else '尚无通过的复检'}；规则越多，前置审查成本越高",
            "raw": {"requirements": len(rules), "required_disclosures": len(disclosures), "passed": passed},
        },
        {
            "key": "evidence_coverage",
            "label": "证据覆盖与时效",
            "score": evidence_score,
            "max": 20.0,
            "rationale": f"引用 {len(evidence_items)} 条证据；过期 {len(expired)} 条、即将到期 {len(expiring)} 条；过期证据会降低可放行置信度",
            "raw": {"evidence_count": len(evidence_items), "expired": len(expired), "expiring": len(expiring)},
        },
        {
            "key": "market_fit",
            "label": "市场与渠道匹配",
            "score": market_fit,
            "max": 15.0,
            "rationale": "已命中目标市场运营手册 / 品类需求注记" + ("，可进入本地化与报价" if market_fit >= 15 else "（规则库覆盖较弱，需补充研究）"),
            "raw": {"playbook": bool(facts.get("playbook") or facts.get("market_playbook"))},
        },
        {
            "key": "platform_readiness",
            "label": "平台与交付准备度",
            "score": platform_score,
            "max": 20.0,
            "rationale": f"最终版本平台红线 {platform_count} 项；平台审核与法规审核是两套独立闸门",
            "raw": {"platform_risk_count": platform_count},
        },
    ]
    return {
        "score": total,
        "grade": grade,
        "label": label,
        "factors": factors,
        "evidence_refs": evidence_refs,
        "uncertainties": [
            "需求强度、竞品价格与搜索量没有接入实时数据；评分不使用任何虚构市场规模。",
            "汇率、运费、关税与平台费率为演示快照；其中汇率快照已过期，需人工确认后才能报价。",
            "评分是内置演示启发式，用于解释进入市场的决策因素，不构成投资、法律或税务意见。",
        ],
        "disclaimer": "可解释启发式评分（演示），非市场调研报告；真实项目应以官方数据与一手调研复核。",
        "method": "5 个因素加权：价格 25 / 合规 20 / 证据 20 / 市场匹配 15 / 平台就绪 20；每个因素均回传原始输入。",
    }


# ---------------------------------------------------------------------------
# Compliance evidence chain
# ---------------------------------------------------------------------------
def build_compliance_evidence(runtime: Any, registry: EvidenceRegistry) -> list[dict[str, Any]]:
    facts = runtime.facts
    snapshot = facts.get("compliance_snapshot") or {}
    country = runtime.request.target_country
    category = runtime.category
    checked_at = snapshot.get("checked_at") or _now()
    last_review = facts.get("last_review") or {}
    checks: list[dict[str, Any]] = []

    def one(item: dict[str, Any], *, source_kind: str = "rule") -> dict[str, Any]:
        code = str(item.get("code") or "")
        source = str(item.get("source") or "")
        ev = registry.evidence_for_rule(code, source, country, category)
        severity = str(item.get("severity") or "info").lower()
        status = "pending_human" if severity in {"high", "critical"} else "rule_scan_only"
        if code == "PLATFORM_GATE":
            status = "pending_human" if int(_num(item.get("count"), 0)) > 0 else "rule_scan_passed"
        return {
            "rule_code": code,
            "rule_name": str(item.get("title") or item.get("label") or code),
            "country": country,
            "scope": str(item.get("scope") or "目标市场"),
            "risk_level": severity,
            "risk_label": {"critical": "Critical", "high": "High", "medium": "Medium", "info": "Info"}.get(severity, severity),
            "trigger": str(item.get("required_action") or item.get("description") or ""),
            "suggestion": str(item.get("suggested_text") or item.get("recommended_action") or item.get("required_action") or ""),
            "official_source": source,
            "source_kind": source_kind,
            "evidence_id": ev.get("id") if ev else None,
            "evidence_title": ev.get("title") if ev else None,
            "evidence_url": (ev or {}).get("url") or "",
            "publisher": (ev or {}).get("publisher") or "规则库来源",
            "published_at": (ev or {}).get("published_at"),
            "valid_until": (ev or {}).get("valid_until"),
            "freshness": (ev or {}).get("freshness") or "unknown",
            "freshness_label": (ev or {}).get("freshness_label") or "未设置有效期",
            "checked_at": checked_at,
            "human_review_status": status,
            "human_review_label": {
                "pending_human": "待人工确认",
                "rule_scan_only": "仅规则扫描（中低风险）",
                "rule_scan_passed": "规则扫描通过",
            }.get(status, status),
        }

    for item in snapshot.get("requirements") or []:
        checks.append(one(item))
    for item in snapshot.get("required_disclosures") or []:
        checks.append(one(item))
    # Platform gate as an independent evidence row
    platform_count = int(_num(last_review.get("platform_risk_count"), 0))
    platform_ev = registry.get("ev-platform-ad-redline")
    checks.append(
        {
            "rule_code": "PLATFORM_GATE",
            "rule_name": "平台广告 / 内容审核门禁",
            "country": country,
            "scope": "独立站与营销物料的对外发布 / 投放",
            "risk_level": "high" if platform_count else "info",
            "risk_label": "High" if platform_count else "Info",
            "trigger": f"最终版本平台红线命中 {platform_count} 项",
            "suggestion": "平台红线与法规披露分属两道闸门；投放前须核对平台最新政策，并由人工确认发布。",
            "official_source": "平台广告政策（演示摘要）",
            "source_kind": "platform",
            "evidence_id": platform_ev.get("id") if platform_ev else None,
            "evidence_title": platform_ev.get("title") if platform_ev else None,
            "evidence_url": (platform_ev or {}).get("url") or "",
            "publisher": (platform_ev or {}).get("publisher") or "内部演示规则",
            "published_at": (platform_ev or {}).get("published_at"),
            "valid_until": (platform_ev or {}).get("valid_until"),
            "freshness": (platform_ev or {}).get("freshness") or "unknown",
            "freshness_label": (platform_ev or {}).get("freshness_label") or "未设置有效期",
            "checked_at": checked_at,
            "human_review_status": "pending_human" if platform_count else "rule_scan_passed",
            "human_review_label": "待人工确认" if platform_count else "规则扫描通过",
        }
    )
    return checks


def _compact_rejection(note: dict[str, Any]) -> dict[str, Any]:
    def brief(items: Any, limit: int = 8) -> list[dict[str, Any]]:
        out = []
        for item in list(items or [])[:limit]:
            if not isinstance(item, dict):
                continue
            out.append(
                {
                    "label": item.get("label") or item.get("title") or item.get("code") or "",
                    "matched_text": item.get("matched_text") or "",
                    "severity": item.get("severity") or "",
                    "regulation": item.get("regulation") or item.get("source") or "",
                    "suggestion": item.get("suggestion") or item.get("recommended_action") or "",
                }
            )
        return out

    return {
        "version": note.get("version"),
        "round": note.get("round"),
        "violations": brief(note.get("violations")),
        "missing_disclosures": brief(note.get("missing_disclosures")),
        "platform_risks": brief(note.get("platform_risks")),
        "blocking_violation_count": note.get("blocking_violation_count", 0),
        "blocking_missing_count": note.get("blocking_missing_count", 0),
        "blocking_platform_count": note.get("blocking_platform_count", 0),
    }


def build_compliance_chain(runtime: Any, registry: EvidenceRegistry) -> dict[str, Any]:
    facts = runtime.facts
    snapshot = facts.get("compliance_snapshot") or {}
    last = facts.get("last_review") or {}
    approval = facts.get("compliance_approval") or {}
    rules = build_compliance_evidence(runtime, registry)
    pending = [r["rule_code"] for r in rules if r["human_review_status"] == "pending_human"]
    return {
        "country": runtime.request.target_country,
        "category": runtime.category,
        "checked_at": snapshot.get("checked_at"),
        "final_version": facts.get("approved_version") or runtime.final_version,
        "review_history": list(facts.get("review_history") or []),
        "rejections": [_compact_rejection(n) for n in runtime.rejection_notes],
        "resolved_previous": list(approval.get("resolved_previous") or []),
        "platform_gate": approval.get("platform_gate")
        or {
            "passed": bool(last.get("passed")),
            "risk_count": int(_num(last.get("platform_risk_count"), 0)),
        },
        "rules": rules,
        "pending_human_rules": pending,
        "required_disclosure_count": int(_num(approval.get("required_disclosure_count"), len(snapshot.get("required_disclosures") or []))),
        "claim": "每条规则均可回溯到规则来源；规则扫描不等于法律意见或认证审批。",
        "disclaimer": snapshot.get("disclaimer") or "演示规则，不构成法律意见；正式交易前请由目标市场专业机构复核。",
    }


# ---------------------------------------------------------------------------
# Marketing center, localization analysis, extra scenarios, memory references
# ---------------------------------------------------------------------------
def build_marketing_center(runtime: Any) -> dict[str, Any]:
    facts = runtime.facts
    loc = facts.get("localization") or {}
    struct = loc.get("marketing_struct") or {}
    feature_titles = list(loc.get("feature_titles") or [])
    cta = loc.get("cta") or ""
    price = loc.get("price_display") or ""
    price_note = loc.get("price_note") or ""
    ad_titles = list(struct.get("ad_titles") or [])
    hooks = list(struct.get("hooks") or [])
    core = list(struct.get("core_keywords") or [])
    long_tail = list(struct.get("long_tail_keywords") or [])
    modifiers = list(struct.get("modifiers") or [])
    negatives = list(struct.get("negative_keywords") or [])
    outreach = dict(struct.get("outreach") or {})
    ads = []
    for i in range(max(1, min(3, len(ad_titles) or 1))):
        headline = (ad_titles[i] if i < len(ad_titles) else (hooks[i] if i < len(hooks) else f"{runtime.request.product_name}"))
        desc_parts = [t for t in feature_titles[:2] if t]
        ads.append(
            {
                "headline": str(headline)[:80],
                "description": (" · ".join(desc_parts) + f" — {price} {price_note}")[:180],
                "cta": cta or "Request a quote",
                "channel": "Google Search / 展示广告（草稿）",
                "status": "草稿 · 待平台审核",
            }
        )
    calendar = [
        {"day": "D1", "channel": "独立站 / SEO", "theme": "上线首屏与核心关键词；检查披露区与询盘表单", "asset": "独立站 v2 + 核心关键词"},
        {"day": "D2", "channel": "LinkedIn", "theme": "B2B 场景与合规证据（不替代法规披露）", "asset": "LinkedIn 帖文 / 开发信"},
        {"day": "D3", "channel": "TikTok", "theme": "15 秒竖屏功能演示：钩子 → 使用场景 → CTA", "asset": "渠道短视频脚本"},
        {"day": "D5", "channel": "Instagram", "theme": "真实使用场景与产品细节；标注测试条件", "asset": "Instagram 帖文 / 分镜"},
        {"day": "D7", "channel": "邮件", "theme": "目标语言开发信首触；人工审批后发送", "asset": "outreach.email_subject / email_body"},
        {"day": "D10", "channel": "独立站", "theme": "FAQ 与质量 / 合规区复核；收集首轮问题", "asset": "FAQ + 质量区 + 询盘表单"},
        {"day": "D14", "channel": "全渠道", "theme": "首轮复盘：线索、报价、驳回与下一轮记忆", "asset": "memory_insight + reuse_advice"},
    ]
    return {
        "seo": {
            "core": core,
            "long_tail": long_tail,
            "modifiers": modifiers,
            "negative": negatives,
            "note": "关键词来自产品事实、功能标题与场景组合；上线前需核对搜索意图与平台政策。",
        },
        "google_ads": ads,
        "email_marketing": {
            "subject": outreach.get("email_subject") or "",
            "body": outreach.get("email_body") or "",
            "followup": outreach.get("followup") or "",
            "note": "邮件为草稿；未连接 SMTP / 外部发送服务，发送前必须人工审批。",
        },
        "social_posts": list(struct.get("platform_posts") or []),
        "short_videos": list(struct.get("channel_videos") or []),
        "content_calendar": calendar,
        "hashtags": struct.get("hashtags") or "",
        "localization_note": "不同国家使用独立文案、价格与披露策略；严禁简单替换语言的机翻。",
    }


def build_extra_sensitivity(runtime: Any) -> dict[str, Any] | None:
    """Extra Step-9 scenarios derived from actual quote tiers; none of these alter the official quote."""
    summary = runtime.facts.get("quote_summary") or {}
    tiers = list(summary.get("tiers") or [])
    if not tiers:
        return None
    first = tiers[0]
    net_profit = _num(first.get("net_profit_unit_cny"))
    margin = _num(first.get("net_margin_rate"))
    cost = _num(runtime.request.cost_cny)
    floor = _num(summary.get("floor_margin_rate"), 0.18)
    net_revenue = net_profit / margin if margin > 0 else 0.0
    raw_new_profit = net_profit - cost * 0.05
    raw_new_margin = raw_new_profit / net_revenue if net_revenue > 0 else 0.0
    # Explicit demo financing assumption: annual 12%, extra 30 days ≈ 1% of net revenue
    payment_cost = net_revenue * 0.01
    pay_new_profit = net_profit - payment_cost
    pay_new_margin = pay_new_profit / net_revenue if net_revenue > 0 else 0.0
    quantity = [
        {
            "quantity": int(t.get("quantity") or 0),
            "net_profit_unit_cny": _num(t.get("net_profit_unit_cny")),
            "net_margin_rate": _num(t.get("net_margin_rate")),
            "below_floor": _num(t.get("net_margin_rate")) < floor,
        }
        for t in tiers
    ]
    return {
        "basis": "额外情景仅用于解释风险，不改变正式报价；所有数值来自当前报价单或明确标注的演示假设。",
        "currency": summary.get("currency"),
        "below_floor": any(_num(t.get("net_margin_rate")) < floor for t in tiers),
        "floor_margin_rate": floor,
        "raw_material": {
            "label": "原料 / 出厂成本 +5%",
            "description": "假设其他条件不变，出厂成本上涨 5% 的线性压力（未考虑重新议价或改供应商）。",
            "delta_margin_pp": round((raw_new_margin - margin) * 100, 2),
            "net_margin_rate": round(raw_new_margin, 6),
            "net_profit_unit_cny": round(raw_new_profit, 2),
            "assumption": f"出厂成本 ¥{cost:g} × 5%；按 100 件档净收入反推。",
        },
        "payment_cycle": {
            "label": "账期 30 天 → 60 天",
            "description": "演示假设：资金占用年化 12%，多 30 天约占净收入 1%；实际以财务与银行成本为准。",
            "delta_margin_pp": round((pay_new_margin - margin) * 100, 2),
            "net_margin_rate": round(pay_new_margin, 6),
            "net_profit_unit_cny": round(pay_new_profit, 2),
            "assumption": "未计入坏账、汇兑与催收成本。",
        },
        "quantity": quantity,
        "disclaimer": "情景分析（演示假设），不是预测或承诺；正式报价以锁定汇率、货代与付款条件后的 PI 为准。",
    }


def build_business_metrics(runtime: Any) -> dict[str, Any] | None:
    """Command-center metrics; only derived from real quote outputs (no fabricated market data)."""
    summary = runtime.facts.get("quote_summary") or {}
    tiers = list(summary.get("tiers") or [])
    if not tiers:
        return None
    first = tiers[0]
    net_margin = _num(first.get("net_margin_rate"))
    net_profit = _num(first.get("net_profit_unit_cny"))
    cost = _num(runtime.request.cost_cny)
    net_revenue = net_profit / net_margin if net_margin > 0 else 0.0
    gross_margin = (net_revenue - cost) / net_revenue if net_revenue > 0 else None
    return {
        "gross_margin_rate": round(gross_margin, 6) if gross_margin is not None else None,
        "net_margin_rate": round(net_margin, 6),
        "net_profit_unit_cny": round(net_profit, 2),
        "net_revenue_unit_cny": round(net_revenue, 2),
        "formula": "报价毛利率 =（净收入 − 出厂成本）/ 净收入；未扣物流、关税、平台、支付与营销预留。净利率来自报价工具出参。",
        "basis": "100 件档；仅为经营速览，不是会计口径毛利。",
    }


def build_memory_references(runtime: Any) -> list[dict[str, Any]]:
    try:
        snapshot = runtime.memory.snapshot()
    except Exception:
        return []
    country = str(runtime.request.target_country or "")
    category = str(getattr(runtime, "category", "") or "")
    out: list[dict[str, Any]] = []
    for section in ("pitfalls", "winning_strategies"):
        for item in list(snapshot.get(section) or []):
            if not isinstance(item, dict):
                continue
            tags = [str(t) for t in (item.get("tags") or [])]
            market = str(item.get("market") or "")
            cat = str(item.get("category") or "")
            matched_by: list[str] = []
            if country and (country == market or country in tags):
                matched_by.append(f"目标市场命中：{country}")
            if category and (category == cat or any(category in t.lower() for t in tags)):
                matched_by.append(f"品类/主题相关：{category}")
            if not matched_by:
                # keywords overlap with product name / description
                hay = f"{runtime.request.product_name} {runtime.request.product_desc}".lower()
                for tag in tags:
                    if len(tag) >= 2 and tag.lower() in hay:
                        matched_by.append(f"产品事实命中标签：{tag}")
            source_run = str(item.get("source_run") or "seed-2026-11")
            trust = "verified_seed" if source_run.startswith("seed") else "pending_review"
            out.append(
                {
                    "id": item.get("id"),
                    "section": section,
                    "section_label": "踩坑档案" if section == "pitfalls" else "已验证策略",
                    "market": market,
                    "category": cat,
                    "tags": tags,
                    "summary": item.get("lesson") or "",
                    "reuse_advice": item.get("reuse_advice") or "",
                    "source_run": source_run,
                    "recorded_at": item.get("recorded_at"),
                    "trust_status": trust,
                    "trust_label": "已验证（人工种子）" if trust == "verified_seed" else "待复核（本轮写入）",
                    "used": bool(matched_by),
                    "matched_by": matched_by,
                    "why_referenced": "；".join(matched_by) if matched_by else "本轮未命中该条记忆的市场/品类/标签；仍留在账本供后续复用。",
                }
            )
    return out


# ---------------------------------------------------------------------------
# Risk center + approvals + release gate
# ---------------------------------------------------------------------------
def build_risk_center(
    runtime: Any,
    registry: EvidenceRegistry,
    evidence_refs: list[str],
    compliance_chain: dict[str, Any],
    extra_sensitivity: dict[str, Any] | None,
    no_doc_uploads: bool = True,
) -> dict[str, Any]:
    facts = runtime.facts
    last_review = facts.get("last_review") or {}
    summary = facts.get("quote_summary") or {}
    evidence_items = registry.by_ids(evidence_refs)
    expired = [i for i in evidence_items if i.get("expired")]
    expiring = [i for i in evidence_items if i.get("freshness") == "expiring"]
    risks: list[dict[str, Any]] = []

    if expired:
        risks.append(
            {
                "id": "risk-evidence-expired",
                "category": "证据时效",
                "title": "部分证据快照已过期",
                "severity": "high",
                "detail": "；".join(f"{e.get('title')}（{e.get('freshness_label')}）" for e in expired),
                "action": {"label": "查看证据", "target": "evidence"},
            }
        )
    elif expiring:
        risks.append(
            {
                "id": "risk-evidence-expiring",
                "category": "证据时效",
                "title": "证据快照即将到期",
                "severity": "medium",
                "detail": "；".join(f"{e.get('title')}（{e.get('freshness_label')}）" for e in expiring),
                "action": {"label": "查看证据", "target": "evidence"},
            }
        )

    high_rules = [r for r in compliance_chain.get("rules", []) if r.get("risk_level") in {"high", "critical"}]
    risks.append(
        {
            "id": "risk-compliance-human",
            "category": "合规风险",
            "title": "高风险规则仍需人工确认",
            "severity": "high" if high_rules else "info",
            "detail": f"高/关键规则 {len(high_rules)} 条；规则扫描与 v2 复检只代表规则命中检查，不等于法律意见或认证批准。" if high_rules else "未识别出高/关键规则；仍建议在发布前复核。",
            "action": {"label": "查看合规证据链" if high_rules else "查看合规证据", "target": "compliance"},
        }
    )
    platform_count = int(_num(last_review.get("platform_risk_count"), 0))
    if platform_count:
        risks.append(
            {
                "id": "risk-platform",
                "category": "平台风险",
                "title": "平台广告 / 内容审核红线未清零",
                "severity": "high",
                "detail": f"最终版本仍命中 {platform_count} 项平台红线；不得对外发布或投放。",
                "action": {"label": "查看审批", "target": "approvals"},
            }
        )
    if summary:
        if _num(summary.get("risk_level") == "高") or summary.get("risk_level") == "高":
            sev = "high"
        elif str(summary.get("risk_level")) == "中":
            sev = "medium"
        else:
            sev = "info"
        risks.append(
            {
                "id": "risk-payment",
                "category": "付款风险",
                "title": "付款条件与账期需确认",
                "severity": sev,
                "detail": f"询盘风险等级：{summary.get('risk_level', '—')}；付款条件与可能的账期 / 尾款安排必须人工确认后再对外承诺。",
                "action": {"label": "查看审批", "target": "approvals"},
            }
        )
        risks.append(
            {
                "id": "risk-duty",
                "category": "价格风险",
                "title": "到门参考含估算关税与运费",
                "severity": "medium",
                "detail": "到门参考不是 DDP 承诺；税率、运费与汇率快照需复核，正式报价以锁定条件后的 PI 为准。",
                "action": {"label": "查看报价", "target": "quote"},
            }
        )
        tiers = summary.get("tiers") or []
        if any(str(t.get("billing_basis") or "").lower() == "volumetric" for t in tiers):
            risks.append(
                {
                    "id": "risk-logistics",
                    "category": "物流风险",
                    "title": "体积重计费基于估算箱规",
                    "severity": "medium",
                    "detail": "当前包装箱规来自品类包装系数估算；更换包装、改港或整柜会改变计费重与运费，需重新核价。",
                    "action": {"label": "查看报价", "target": "quote"},
                }
            )
        if extra_sensitivity and extra_sensitivity.get("below_floor"):
            risks.append(
                {
                    "id": "risk-margin",
                    "category": "价格风险",
                    "title": "部分阶梯报价低于利润底线",
                    "severity": "high",
                    "detail": "存在净利率低于底线的阶梯，必须人工审批；不得自动向客户承诺。",
                    "action": {"label": "查看审批", "target": "approvals"},
                }
            )
    if no_doc_uploads:
        risks.append(
            {
                "id": "risk-evidence-missing",
                "category": "证据缺失",
                "title": "认证 / 检测文件尚未提供",
                "severity": "high",
                "detail": "当前任务没有上传认证文件、检测报告或产品说明书；上传成功也不等于认证通过，需品牌方补录并可被核验的文件。",
                "action": {"label": "前往任务与素材", "target": "setup"},
            }
        )
    order = {"critical": 0, "high": 1, "medium": 2, "info": 3}
    risks.sort(key=lambda r: order.get(str(r.get("severity")), 9))
    top = risks[0]["severity"] if risks else "info"
    return {
        "overall": top,
        "overall_label": {"critical": "Critical", "high": "High", "medium": "Medium", "info": "Info"}.get(top, "Info"),
        "count": len(risks),
        "high_count": sum(1 for r in risks if r.get("severity") in {"high", "critical"}),
        "pending_approval_count": 0,  # filled after approvals are created
        "items": risks,
        "note": "风险中心只呈现可追溯的风险与处理入口；人为审批完成前不会对外发布或发送邮件。",
    }


def build_approval_specs(
    runtime: Any,
    *,
    evidence_refs: list[str],
    compliance_chain: dict[str, Any],
    extra_sensitivity: dict[str, Any] | None,
    run_status: str,
) -> list[dict[str, Any]]:
    """Describe approvals that should be created for this run (before store IDs)."""
    facts = runtime.facts
    summary = facts.get("quote_summary") or {}
    last_review = facts.get("last_review") or {}
    specs: list[dict[str, Any]] = []
    rules = compliance_chain.get("rules") or []
    high_rule_codes = [r["rule_code"] for r in rules if r.get("risk_level") in {"high", "critical"}]
    pending_human = compliance_chain.get("pending_human_rules") or []
    platform_count = int(_num(last_review.get("platform_risk_count"), 0))

    if run_status == "needs_human_review":
        specs.append(
            {
                "action": "compliance_hitl",
                "title": "合规复核未通过：人工接管",
                "reason": f"自动复核 {runtime.review_rounds} 轮后仍未通过；必须在人工接管下检查驳回项、修复后重新扫描。",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": evidence_refs,
                "metadata": {"high_rule_codes": high_rule_codes, "platform_risk_count": platform_count},
            }
        )
        return specs

    specs.extend(
        [
            {
                "action": "compliance_release",
                "title": "高风险合规规则与披露的人工确认",
                "reason": f"高/关键规则 {len([r for r in rules if r.get('risk_level') in {'high', 'critical'}])} 条、必填披露 {compliance_chain.get('required_disclosure_count', 0)} 项；规则扫描/复检通过不等于法律意见或认证批准。请人工确认后再对外使用。",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": [r.get("evidence_id") for r in rules if r.get("evidence_id")],
                "metadata": {"pending_human_rules": pending_human, "rule_codes": [r.get("rule_code") for r in rules]},
            },
            {
                "action": "tax_snapshot_ack",
                "title": "到门参考的估算关税 / 运费快照确认",
                "reason": "到门参考含演示税率、运费与包装假设，不是 DDP 承诺；须由人工确认数据时点与实际货代/税率后，方可用于正式报价。",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": ["ev-trade-duty-demo", "ev-trade-freight-2026h2"],
                "metadata": {"estimated_duty": "品类平均税率快照", "incoterm": summary.get("incoterm")},
            },
            {
                "action": "data_freshness_ack",
                "title": "过期 / 即将到期证据的更新确认",
                "reason": "部分证据快照已过有效期（如汇率快照）；不能把过期证据当作当前事实。请人工确认已重新核对或更新数据后再对外承诺。",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": ["ev-trade-fx-2026q4"],
                "metadata": {"validity": "FX snapshot valid until 2026-12-15"},
            },
            {
                "action": "payment_terms_review",
                "title": "付款条件 / 账期与收款安排确认",
                "reason": f"询盘风险等级：{summary.get('risk_level', '—')}；付款条件、账期与收款安排涉及现金风险，须人工确认后才能写入正式回复。",
                "risk_level": "high" if str(summary.get("risk_level")) == "高" else "medium",
                "blocking": True,
                "evidence_refs": ["ev-trade-payment-fee-demo"],
                "metadata": {"risk_level": summary.get("risk_level"), "payment_provider": summary.get("payment_provider")},
            },
            {
                "action": "publish_release",
                "title": "独立站 v2 对外发布前确认",
                "reason": "页面为 AI 生成 + 规则扫描的草稿；本系统未连接外部建站平台。经人工确认后才记录为本地放行；对外发布需人工另行操作。",
                "risk_level": "medium",
                "blocking": True,
                "evidence_refs": evidence_refs,
                "metadata": {"landing_version": runtime.final_version},
            },
            {
                "action": "send_email",
                "title": "B2B 报价邮件发送前确认",
                "reason": "邮件为草稿，本系统未连接 SMTP / 外部邮件服务；价格、条款、披露与收件人须由人工审核后发送。",
                "risk_level": "medium",
                "blocking": True,
                "evidence_refs": ["ev-trade-duty-demo", "ev-trade-fx-2026q4"],
                "metadata": {"quote_currency": summary.get("currency"), "incoterm": summary.get("incoterm")},
            },
        ]
    )
    if extra_sensitivity and extra_sensitivity.get("below_floor"):
        specs.insert(
            0,
            {
                "action": "low_margin_quote",
                "title": "低于利润底线的报价需人工审批",
                "reason": f"存在低于底线净利率 {round(_num(extra_sensitivity.get('floor_margin_rate')) * 100, 2)}% 的阶梯报价，禁止自动承诺。",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": [],
                "metadata": {"quantity": extra_sensitivity.get("quantity")},
            },
        )
    return specs


def release_gate_for(approval_records: list[dict[str, Any]], run_status: str) -> dict[str, Any]:
    blocking = [a for a in approval_records if a.get("blocking")]
    pending = [a["id"] for a in blocking if a.get("status") == "pending"]
    rejected = [a["id"] for a in blocking if a.get("status") == "rejected"]
    approved = [a["id"] for a in blocking if a.get("status") == "approved"]
    if run_status not in {"completed", "completed_with_warnings"}:
        state = "blocked_run_not_complete"
    elif rejected:
        state = "rejected"
    elif pending:
        state = "pending_approval"
    else:
        state = "ready_for_local_release"
    return {
        "status": state,
        "approval_ids": [a["id"] for a in approval_records],
        "pending_ids": pending,
        "rejected_ids": rejected,
        "approved_ids": approved,
        "blocking_count": len(blocking),
        "external_publish": False,
        "message": {
            "blocked_run_not_complete": "本轮未完成或需要人工接管，不能进入发布审批。",
            "rejected": "存在被驳回的审批项，不能放行。",
            "pending_approval": f"还有 {len(pending)} 项阻断性审批待处理；对外发布与邮件发送均被阻断。",
            "ready_for_local_release": "所有阻断性审批已通过；可执行本地放行检查（不连接外部平台）。",
        }[state],
    }


def finalize_governance(
    runtime: Any,
    *,
    run_id: str,
    trace: RunTrace,
    run_status: str,
    approval_store: Any,
    run_store: Any,
    registry: EvidenceRegistry,
    no_doc_uploads: bool = True,
) -> dict[str, Any]:
    """Create approvals, compute all Step-9 data, persist a run trace; never raises."""
    facts = runtime.facts
    try:
        evidence_refs = collect_evidence_refs(runtime, registry)
        evidence_items = registry.by_ids(evidence_refs)
        evidence_alerts = registry.alerts(evidence_refs)
        market_score = build_market_score(runtime, registry, evidence_refs)
        compliance_chain = build_compliance_chain(runtime, registry)
        marketing_center = build_marketing_center(runtime)
        extra_sensitivity = build_extra_sensitivity(runtime)
        business_metrics = build_business_metrics(runtime)
        memory_refs = build_memory_references(runtime)
        risk_center = build_risk_center(
            runtime,
            registry,
            evidence_refs,
            compliance_chain,
            extra_sensitivity,
            no_doc_uploads=no_doc_uploads,
        )
        specs = build_approval_specs(
            runtime,
            evidence_refs=evidence_refs,
            compliance_chain=compliance_chain,
            extra_sensitivity=extra_sensitivity,
            run_status=run_status,
        )
        records = approval_store.add_many(
            [
                {**spec, "run_id": run_id, "product_name": runtime.request.product_name, "target_country": runtime.request.target_country}
                for spec in specs
            ]
        )
        release_gate = release_gate_for(records, run_status)
        risk_center["pending_approval_count"] = len(release_gate["pending_ids"])
        trace.close()
        scheduler = trace.to_dict()
        governance = {
            "evidence_refs": evidence_refs,
            "evidence_items": evidence_items,
            "evidence_alerts": evidence_alerts,
            "market_score": market_score,
            "compliance_evidence": compliance_chain.get("rules") or [],
            "compliance_chain": compliance_chain,
            "marketing_center": marketing_center,
            "localization_analysis": list((facts.get("localization") or {}).get("localization_analysis") or []),
            "extra_sensitivity": extra_sensitivity,
            "business_metrics": business_metrics,
            "memory_refs": memory_refs,
            "risk_center": risk_center,
            "approvals": records,
            "approval_ids": [a["id"] for a in records],
            "release_gate": release_gate,
            "scheduler": scheduler,
        }
        # Persist a readable run record for audit / scheduler center / release endpoint.
        run_store.record(
            {
                "run_id": run_id,
                "product_name": runtime.request.product_name,
                "target_country": runtime.request.target_country,
                "target_channel": runtime.request.target_channel.value
                if hasattr(runtime.request.target_channel, "value")
                else str(runtime.request.target_channel),
                "status": run_status,
                "engine_mode": runtime.facts.get("engine_mode"),
                "final_version": runtime.final_version,
                "event_count": runtime.event_count,
                "tool_call_count": runtime.tool_call_count,
                "rejection_count": len(runtime.rejection_notes),
                "compliance_rounds": runtime.review_rounds,
                "evidence_refs": evidence_refs,
                "evidence_alerts": evidence_alerts,
                "market_score": market_score,
                "risk_center": risk_center,
                "scheduler": scheduler,
                "approval_ids": governance["approval_ids"],
                "release_gate": release_gate,
                "release_status": "blocked" if release_gate["status"] == "blocked_run_not_complete" else (
                    "ready_for_local_release" if release_gate["status"] == "ready_for_local_release" else "pending_approval"
                ),
                "memory_recorded": runtime.memory_recorded,
                "completion_message": facts.get("completion_message", ""),
            }
        )
        return governance
    except Exception as exc:  # noqa: BLE001 - governance must never break the workflow
        import logging

        logging.getLogger(__name__).exception("Step9 governance finalize failed: %s", exc)
        return {
            "evidence_refs": [],
            "evidence_items": [],
            "evidence_alerts": [],
            "market_score": None,
            "compliance_evidence": [],
            "compliance_chain": None,
            "marketing_center": None,
            "localization_analysis": [],
            "extra_sensitivity": None,
            "business_metrics": None,
            "memory_refs": [],
            "risk_center": None,
            "approvals": [],
            "approval_ids": [],
            "release_gate": {"status": "unavailable", "pending_ids": [], "message": "审计数据暂时不可用"},
            "scheduler": trace.to_dict(),
        }


def build_release_decision(
    run: dict[str, Any] | None, approvals: list[dict[str, Any]]
) -> tuple[int, dict[str, Any]]:
    if run is None:
        return 404, {"status": "not_found", "message": "未找到该运行记录"}
    gate = release_gate_for(approvals, str(run.get("status") or ""))
    if run.get("release_status") == "released_local":
        return 200, {
            "status": "released_local",
            "run_id": run.get("run_id"),
            "external_publish": False,
            "message": "本轮已完成本地放行；本系统未连接外部发布或邮件平台。",
            "release_gate": gate,
        }
    if gate["status"] == "rejected":
        return 409, {"status": "blocked", "message": gate["message"], "release_gate": gate}
    if gate["status"] == "pending_approval":
        return 409, {"status": "blocked", "message": gate["message"], "release_gate": gate}
    if gate["status"] != "ready_for_local_release":
        return 409, {"status": "blocked", "message": gate["message"], "release_gate": gate}
    return 200, {"status": "ready", "message": "审批已齐；可以执行本地放行。", "release_gate": gate}
