"""长期记忆复盘 Agent。

职责：
1. 汇总本轮任务参数、合规驳回/修复经验、最优报价策略与下一轮复用建议；
2. 调用 long_term_memory.record_episode 真实写回 backend/data/memory_db.json；
3. 生成 memory_insight Markdown 经验卡片，并记录写入回执与存储路径。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from ..config import PROJECT_ROOT
from ..schemas import ArtifactFormat, ArtifactType, WorkflowPhase
from .base import BaseAgent, StreamItem
from .common import (
    clip_text,
    fmt_cny,
    fmt_foreign,
    fmt_pct,
    get_business_tips,
    pricing_policy,
)

_GENERAL_TIPS = [
    "先读取长期记忆，再按目标国 + 品类 + 产品特征调用合规规则库；电子/电池/无线产品要主动扩展到电子与电池合规轨道，不能只看大类。",
    "阶梯报价先锁目标净利与利润底线，再让计算器一次生成 100/500/1000 件 FOB/CIF、关税、头程+尾程、平台/支付费与净利；回复邮件只引用工具价格。",
    "首次合作坚持 30% T/T 定金 + 70% 发货前付清；买家提出账期时上调风险评级；任何还盘先用同一工具复核净利率，再决定还价区间。",
]
_EU_TIPS = [
    "德国/欧盟页面发布前逐项核对 EU 授权代表、包装 EPR（LUCID/VerpackG）、WEEE 与 Impressum；只放前两项不足以上线。",
    "初稿不要保留未本地化的英文环保徽章或任何“100%”式绝对化环境宣称；用参数、测试条件、材料说明与使用条件替代。",
]
_US_TIPS = [
    "美国页面发布前核对 FCC Part 15 合规声明/FCC ID、宠物接触材料与 BPA/迁移测试、Prop 65 评估，以及 UL/ETL（如渠道要求）；不要把“FDA Approved”当作一般消费品的合规捷径。",
    "美国初稿不要保留未经证实的监管批准、“100% Safe”或绝对化环境宣称；保留北美生活方式场景，但用可验证的参数、材料、测试条件与清晰披露支撑。",
]


def _next_round_tips(country: str) -> list[str]:
    tips = [_GENERAL_TIPS[0]]
    if country in {"德国", "法国"}:
        tips.extend(_EU_TIPS)
    elif country == "美国":
        tips.extend(_US_TIPS)
    else:
        tips.append("按目标国规则核对认证、标签与页面必填披露；所有宣称须有证据，正式销售前由当地专业机构复核。")
    tips.extend(_GENERAL_TIPS[1:])
    return tips


def _relative_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        return str(path)


def _violation_reuse_advice(item: dict[str, Any], country: str) -> str:
    rule_id = str(item.get("rule_id") or "")
    if rule_id == "CERT_MISUSE":
        return (
            "发布前用“认证/批准声明核对表”逐项确认：只写实际取得的法规、标准、证书编号与适用范围；"
            "不用 FDA Approved、CE 认证等捷径替代真实证据。"
        )
    if rule_id in {"ABS_GREEN_100", "GREEN_CLAIM"}:
        return (
            f"下一轮 {country} 初稿先把绝对化环保表述改为材料、测试条件与限定语；"
            "上线前先用 scan_marketing_text 复检，再进设计终稿。"
        )
    return (
        f"把“{item.get('label', '违规宣称')}”加入 {country} 上线前 checklist；"
        "每次改写后先用 scan_marketing_text 复检，再用参数、测试条件与证据替换绝对化表述。"
    )


def _missing_reuse_advice(item: dict[str, Any], country: str) -> str:
    return (
        f"把“{item.get('label', '必填披露')}”加入 {country} 页面与营销包的发布前 preflight 清单；"
        "先用真实注册号、联系人或测试报告补齐，再由合规官复检通过后才允许上架。"
    )


class MemoryStrategistAgent(BaseAgent):
    agent_id = "memory_strategist"
    agent_name = "记忆复盘官"
    role = "长期记忆、合规教训与报价策略沉淀"
    default_phase = WorkflowPhase.retrospective

    async def run(self) -> AsyncIterator[StreamItem]:
        runtime = self.runtime
        request = runtime.request
        country = request.target_country
        product_name = request.product_name
        memory_path = runtime.memory.path
        relative_path = _relative_path(memory_path)
        prior_stats = runtime.memory.stats()
        prior_summary = runtime.memory.context_summary()
        target_margin, floor_margin = pricing_policy(runtime.memory)
        if "target_margin" in runtime.facts:
            target_margin = float(runtime.facts.get("target_margin") or target_margin)
        if "floor_margin" in runtime.facts:
            floor_margin = float(runtime.facts.get("floor_margin") or floor_margin)

        quote = runtime.quote_result.get("summary") if isinstance(runtime.quote_result, dict) else None
        if not isinstance(quote, dict):
            quote = runtime.facts.get("quote_summary") or {}
        tiers = list(quote.get("tiers") or [])
        currency = str(quote.get("currency") or "USD")
        payment_provider = str(quote.get("payment_provider") or "—")
        incoterm = str(quote.get("incoterm") or "CIF")
        port = str(quote.get("port") or "—")
        risk_label = str(quote.get("risk_level") or "—")
        intent_label = str(quote.get("buyer_intent") or "—")
        first_tier = tiers[0] if tiers else {}
        buyer_requirements = quote.get("buyer_requirements") or {}
        business_tips = runtime.facts.get("business_tips") or get_business_tips(country)

        localization = runtime.facts.get("localization") or {}
        approval = runtime.facts.get("compliance_approval") or {}
        review_history = list(runtime.facts.get("review_history") or [])
        approved_version = str(approval.get("version") or runtime.final_version or "—")
        engine_mode = str(
            runtime.facts.get("engine_mode")
            or ("real" if any(mode == "real" for mode in runtime.llm_modes) else "sandbox")
        )

        rejection_notes = [
            note for note in runtime.rejection_notes if note.get("kind") == "rejection"
        ]
        unique_violations: list[dict[str, Any]] = []
        seen_violations: set[tuple[str, str]] = set()
        unique_missing: list[dict[str, Any]] = []
        seen_missing: set[str] = set()
        for note in rejection_notes:
            for item in note.get("violations", []):
                key = (
                    str(item.get("rule_id", "")),
                    str(item.get("matched_text", "")).lower(),
                )
                if key in seen_violations:
                    continue
                seen_violations.add(key)
                unique_violations.append(item)
            for item in note.get("missing_disclosures", []):
                code = str(item.get("code", ""))
                if code in seen_missing:
                    continue
                seen_missing.add(code)
                unique_missing.append(item)

        rejected_reasons = [
            f"违规片段：{clip_text(item.get('matched_text'), 80)}（{item.get('label', '')}）"
            for item in unique_violations
        ] + [f"缺失披露：{item.get('label', '')}" for item in unique_missing]

        pitfalls_to_add: list[dict[str, Any]] = []
        compliance_lessons: list[str] = []
        for item in unique_violations[:2]:
            matched = clip_text(item.get("matched_text"), 80)
            label = str(item.get("label") or "")
            regulation = clip_text(item.get("regulation"), 180)
            suggestion = clip_text(item.get("suggestion"), 160)
            lesson = (
                f"{country}·{product_name}：v1 初稿因违规片段“{matched}”（{label}）被合规官驳回；"
                f"依据：{regulation or '目标市场广告规则'}。修复：{suggestion} v2 已移除该表述并改为可验证参数/使用条件。"
            )
            compliance_lessons.append(lesson)
            pitfalls_to_add.append(
                {
                    "market": country,
                    "category": "营销文案",
                    "lesson": lesson,
                    "source_run": runtime.run_id,
                    "code": item.get("rule_id"),
                    "tags": ["合规辩论", "宣称风险", country, str(item.get("rule_id") or "规则")],
                    "reuse_advice": _violation_reuse_advice(item, country),
                }
            )
        for item in unique_missing[:2]:
            label = str(item.get("label") or "")
            source = clip_text(item.get("source"), 180)
            suggestion = clip_text(item.get("suggestion"), 140)
            lesson = (
                f"{country}·{product_name}：v1 初稿缺少“{label}”（依据：{source or '目标市场强制披露规则'}）被驳回；"
                f"修复：{suggestion} v2 已在落地页与营销包中补齐，后续同类产品上线前逐项核对。"
            )
            compliance_lessons.append(lesson)
            pitfalls_to_add.append(
                {
                    "market": country,
                    "category": "合规披露",
                    "lesson": lesson,
                    "source_run": runtime.run_id,
                    "code": item.get("code"),
                    "tags": ["合规辩论", "强制披露", country, str(item.get("code") or "披露")],
                    "reuse_advice": _missing_reuse_advice(item, country),
                }
            )

        strategies_to_add: list[dict[str, Any]] = []
        quote_strategy_lesson = (
            "B2B 阶梯报价先锁目标净利与底线，再用确定性计算器一次生成 100/500/1000 件的 "
            "FOB/CIF、关税、头程+尾程物流、平台/支付手续费、单件净利与净利率；"
            "报价前先判定实重/体积重与计费重，附 EXW/FOB/CIF/到门参考、单位成本拆解与汇率/运费敏感性；"
            f"回复邮件只引用工具出参，首单坚持 30% T/T 定金，任何还盘先回工具复核。"
            f"适用：{country}·{product_name}。"
        )
        tier_evidence = ""
        if tiers:
            tier_evidence = "；".join(
                f"{int(tier.get('quantity', 0))} 件 CIF {fmt_foreign(tier.get('cif_unit'), currency)}"
                f"（净利率 {fmt_pct(tier.get('net_margin_rate'))}）"
                for tier in tiers
            )
            strategies_to_add.append(
                {
                    "market": "通用",
                    "category": "B2B询盘",
                    "lesson": quote_strategy_lesson,
                    "evidence": (
                        f"{country}·{product_name}：{tier_evidence}；"
                        f"支付通道估算 {payment_provider}，贸易术语 {incoterm} {port}。"
                    ),
                    "source_run": runtime.run_id,
                    "tags": ["B2B询盘", "阶梯报价", "计费重", "贸易术语", "敏感性", country],
                    "reuse_advice": (
                        f"下一轮同类 {country} 首单：先跑计费重、四档贸易术语与敏感性，再用目标净利率反推；"
                        "任何还盘、汇率或运费变化都回同一工具复核。"
                    ),
                }
            )
        if first_tier:
            chargeable = first_tier.get("chargeable_weight_kg")
            shipping_evidence = (
                f"{country}·{product_name}：100 件档计费重 {chargeable}kg"
                f"（{first_tier.get('billing_basis') or '—'}）；"
                f"EXW {fmt_foreign(first_tier.get('exw_unit'), currency)} / "
                f"FOB {fmt_foreign(first_tier.get('fob_unit'), currency)} / "
                f"CIF {fmt_foreign(first_tier.get('cif_unit'), currency)} / "
                f"到门参考 {fmt_foreign(first_tier.get('door_reference_unit'), currency)}；"
                f"交期以定金到账与文件确认起算。"
            )
            strategies_to_add.append(
                {
                    "market": country,
                    "category": "首单履约",
                    "lesson": (
                        "首单先锁样品与签样，再锁交期：报价写清计费重（实重/体积重取大、0.5kg 进位）与 "
                        "EXW/FOB/CIF/到门参考；交期以定金到账 + 包装/合规文件确认为起算；"
                        "首次合作坚持 30% T/T 定金 + 70% 发货前付清，证单不齐不发货；"
                        f"按目标市场商务节奏跟进，任何变更先更新 PI。适用：{country}·{product_name}。"
                    ),
                    "evidence": shipping_evidence,
                    "source_run": runtime.run_id,
                    "tags": ["首单履约", "样品签样", "交期", "收款风控", "沟通节奏", country],
                    "reuse_advice": (
                        "首单先签样再锁交期；把样品费、交期起算、30% T/T 定金与单证齐套写进 PI；"
                        "按目标市场节奏跟进，并为节假日、订舱与验货留缓冲。"
                    ),
                }
            )

        next_round_tips = _next_round_tips(country)
        next_round_advice = "；".join(next_round_tips)
        recommended_quote = {
            "currency": currency,
            "incoterm": incoterm,
            "port": port,
            "payment_provider": payment_provider,
            "target_margin_rate": target_margin,
            "floor_margin_rate": floor_margin,
            "tiers": [
                {
                    "quantity": int(tier.get("quantity", 0)),
                    "fob_unit": tier.get("fob_unit"),
                    "cif_unit": tier.get("cif_unit"),
                    "exw_unit": tier.get("exw_unit"),
                    "door_reference_unit": tier.get("door_reference_unit"),
                    "chargeable_weight_kg": tier.get("chargeable_weight_kg"),
                    "billing_basis": tier.get("billing_basis"),
                    "net_profit_unit_cny": tier.get("net_profit_unit_cny"),
                    "net_margin_rate": tier.get("net_margin_rate"),
                    "volume_discount_rate": tier.get("volume_discount_rate"),
                    "package": {
                        "gross_weight_kg": tier.get("gross_weight_kg"),
                        "volumetric_weight_kg": tier.get("volumetric_weight_kg"),
                        "chargeable_weight_kg": tier.get("chargeable_weight_kg"),
                        "billing_basis": tier.get("billing_basis"),
                    },
                }
                for tier in tiers
            ],
            "shipment": {
                "gross_weight_kg": first_tier.get("gross_weight_kg"),
                "volumetric_weight_kg": first_tier.get("volumetric_weight_kg"),
                "chargeable_weight_kg": first_tier.get("chargeable_weight_kg"),
                "billing_basis": first_tier.get("billing_basis"),
            },
            "payment_terms": "30% T/T deposit, 70% before shipment; 100% before shipment for first orders",
            "quote_validity": "14 days",
        }

        episode: dict[str, Any] = {
            "product_name": product_name,
            "market": country,
            "channel": runtime.channel,
            "category": runtime.category,
            "summary": (
                f"首单多智能体演练：{product_name} 出海{country}（{runtime.channel}）；"
                f"市场雷达 → 本地化 v1 被合规驳回 → v2 修复通过 → B2B 100/500/1000 件阶梯报价 → 记忆复盘。"
            ),
            "tags": ["合规辩论", "本地化", "B2B询盘", "工具计算", "首单履约", country, product_name],
            "rejected_reasons": rejected_reasons,
            "accepted_artifact_version": approved_version,
            "recommended_quote": recommended_quote,
            "net_margin_rate": float(first_tier.get("net_margin_rate", target_margin))
            if first_tier
            else target_margin,
            "buyer_target_price": None,
            "buyer_target_net_margin_rate": None,
            "advice": next_round_advice,
            "outcome": (
                f"合规复核 v{approved_version.lstrip('v')} 通过；"
                f"买家意图 {intent_label}、交易风险 {risk_label}；"
                f"B2B 阶梯报价已生成（{incoterm} {port}，{payment_provider} 费用口径）。"
            ),
            "review_rounds": runtime.review_rounds,
            "engine_mode": engine_mode,
            "tool_call_count": runtime.tool_call_count,
            "cost_cny": request.cost_cny,
            "weight_kg": request.weight_kg,
            "target_margin_rate": target_margin,
            "floor_margin_rate": floor_margin,
            "quote_channel": "B2B询盘",
            "buyer_requirements": buyer_requirements,
            "follow_up_first_action": (
                (quote.get("follow_up_plan") or [{}])[0].get("action")
                if isinstance(quote.get("follow_up_plan"), list)
                else None
            ),
            "business_tips": business_tips,
            "buyer_inquiry_auto_generated": bool(quote.get("buyer_inquiry_auto_generated")),
            "retail_anchor_price": localization.get("price_value"),
            "retail_anchor_currency": localization.get("currency"),
            "localization_language": localization.get("language"),
            "localization_version": localization.get("version"),
            "compliance_approved_version": approved_version,
            "compliance_lessons": compliance_lessons,
            "next_round_playbook": list(next_round_tips),
        }

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"任务：为「{product_name}」出海{country}做本轮记忆复盘。\n"
                    f"长期记忆写入路径：{relative_path}；当前 interaction_history {prior_stats.get('interaction_history')} 条、"
                    f"pitfalls {prior_stats.get('pitfalls')} 条、winning_strategies {prior_stats.get('winning_strategies')} 条。\n"
                    f"本轮：合规驳回 {len(rejection_notes)} 轮；阶梯报价 {len(tiers)} 档；评审通过版本 {approved_version}。\n"
                    "请说明：哪些合规教训必须写回长期记忆；如何把本轮报价策略抽象成下一轮可复用原则；"
                    "以及为什么记忆写入必须落到真实 memory_db.json 而不是只写进内存日志。"
                ),
                sandbox_text=(
                    f"读取长期记忆：{clip_text(prior_summary, 260)}\n"
                    f"已有 {prior_stats.get('interaction_history')} 条历史、"
                    f"{prior_stats.get('pitfalls')} 条踩坑、{prior_stats.get('winning_strategies')} 条策略；"
                    f"本轮会从合规官驳回记录提取 {len(unique_violations)} 项违规与 {len(unique_missing)} 项缺失披露，"
                    "抽象为可跨任务复用的合规踩坑；从报价单提炼 100/500/1000 件阶梯报价与 30% T/T 定金策略。\n"
                    f"调用 long_term_memory.record_episode 真实写入 {memory_path}（项目内 {relative_path}），"
                    "采用原子替换 + 线程锁，保证 JSON 不损坏；随后生成 memory_insight 记忆卡片。\n"
                    f"下一轮可复用建议涵盖：读取记忆→合规检索→参数化宣称→工具报价→预付款风控。"
                ),
                phase=WorkflowPhase.retrospective,
            ),
        )

        write_result: dict[str, Any] | None = None
        write_error: str | None = None
        try:
            write_result = runtime.memory.record_episode(
                episode,
                pitfalls=pitfalls_to_add,
                strategies=strategies_to_add,
            )
            runtime.memory_recorded = True
            runtime.memory_record_error = None
        except Exception as exc:  # noqa: BLE001 - 写入失败要如实暴露给前端与验收
            runtime.memory_recorded = False
            runtime.memory_record_error = f"{type(exc).__name__}: {exc}"
            runtime.needs_human_review = True
            write_error = runtime.memory_record_error

        post_stats = runtime.memory.stats()
        write_payload = {
            "recorded": runtime.memory_recorded,
            "path": str(memory_path),
            "relative_path": relative_path,
            "episode_id": (write_result or {}).get("episode_id"),
            "new_pitfalls": (write_result or {}).get("new_pitfalls", 0),
            "new_strategies": (write_result or {}).get("new_strategies", 0),
            "error": write_error,
            "stats": post_stats,
        }
        runtime.facts["memory_write"] = write_payload
        runtime.facts["memory_insight_version"] = "v1"

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    "记忆写入已完成。请用 3 句话总结本轮新增的合规教训、报价策略与下一轮复用建议，"
                    "并确认记忆写入的实际文件路径和新增条目。"
                ),
                sandbox_text=(
                    (
                        f"写入成功：{relative_path}；新增 episode {write_payload['episode_id']}，"
                        f"新增踩坑 {write_payload['new_pitfalls']} 条、策略 {write_payload['new_strategies']} 条；"
                        f"当前记忆共有历史 {post_stats.get('interaction_history')} 条、踩坑 {post_stats.get('pitfalls')} 条、"
                        f"策略 {post_stats.get('winning_strategies')} 条。"
                        if runtime.memory_recorded
                        else f"写入失败：{write_error}；请检查 memory 文件权限与路径。"
                    )
                    + "\n下一轮建议：" + "；".join(next_round_tips) + "。"
                ),
                phase=WorkflowPhase.retrospective,
            ),
        )

        artifact = self.build_artifact(
            artifact_id="memory_insight",
            artifact_type=ArtifactType.memory_insight,
            title=f"记忆复盘 · {country} · {product_name}",
            fmt=ArtifactFormat.markdown,
            content=self._render_insight(
                episode=episode,
                pitfalls=pitfalls_to_add,
                strategies=strategies_to_add,
                write_payload=write_payload,
                prior_stats=prior_stats,
                post_stats=post_stats,
                unique_violations=unique_violations,
                unique_missing=unique_missing,
                target_margin=target_margin,
                floor_margin=floor_margin,
                approved_version=approved_version,
                localization=localization,
                quote=quote,
                risk_label=risk_label,
                intent_label=intent_label,
                review_history=review_history,
            ),
        )
        async for item in self.publish_artifact(
            artifact,
            phase=WorkflowPhase.retrospective,
            message=(
                "《记忆复盘》已生成："
                + (
                    f"已写入 {relative_path}，新增踩坑 {write_payload['new_pitfalls']} 条、"
                    f"策略 {write_payload['new_strategies']} 条，历史 {post_stats.get('interaction_history')} 条。"
                    if runtime.memory_recorded
                    else f"写入失败：{write_error}"
                )
            ),
        ):
            yield item

    # ------------------------------------------------------------------
    # 记忆卡片渲染
    # ------------------------------------------------------------------
    def _render_insight(
        self,
        *,
        episode: dict[str, Any],
        pitfalls: list[dict[str, Any]],
        strategies: list[dict[str, Any]],
        write_payload: dict[str, Any],
        prior_stats: dict[str, Any],
        post_stats: dict[str, Any],
        unique_violations: list[dict[str, Any]],
        unique_missing: list[dict[str, Any]],
        target_margin: float,
        floor_margin: float,
        approved_version: str,
        localization: dict[str, Any],
        quote: dict[str, Any],
        risk_label: str,
        intent_label: str,
        review_history: list[dict[str, Any]],
    ) -> str:
        request = self.runtime.request
        tiers = list(quote.get("tiers") or [])
        currency = str(quote.get("currency") or "USD")
        incoterm = str(quote.get("incoterm") or "CIF")
        port = str(quote.get("port") or "—")
        payment_provider = str(quote.get("payment_provider") or "—")
        first_tier = tiers[0] if tiers else {}
        buyer_requirements = quote.get("buyer_requirements") or {}
        sensitivity = quote.get("sensitivity") or {}
        sensitivity_lookup = {
            (str(item.get("driver")), str(item.get("shock"))): item
            for item in (sensitivity.get("scenarios") or [])
        }
        freight_up = sensitivity_lookup.get(("Freight", "+10%"), {})
        fx_down = sensitivity_lookup.get(("FX", "-3%"), {})
        stress_case = sensitivity_lookup.get(("Stress", "FX -3% / Freight +10%"), {})
        business_tips = self.runtime.facts.get("business_tips") or get_business_tips(request.target_country)
        target_price = buyer_requirements.get("target_price") or None
        target_price_text = (
            f"{target_price.get('currency')} {float(target_price.get('value')):g}"
            if target_price
            else "未给出（按目标净利率反推三档）"
        )
        certs_text = "、".join(buyer_requirements.get("certifications") or []) or "未指定具体清单"
        moq_value = (buyer_requirements.get("moq") or {}).get("value")
        moq_text = f"{moq_value} 件" if moq_value is not None else "未明确"
        lead_text = (
            str(buyer_requirements.get("requested_lead_time"))
            if buyer_requirements.get("requested_lead_time")
            else ("询问交期，未指定天数" if buyer_requirements.get("asks_lead_time") else "未明确")
        )
        payment_asked = "是" if buyer_requirements.get("asks_payment_terms") else "否"
        localization_facts = localization or {}
        write_status = (
            f"成功 · 新增 episode `{write_payload.get('episode_id')}`，"
            f"新增踩坑 {write_payload.get('new_pitfalls', 0)} 条、策略 {write_payload.get('new_strategies', 0)} 条"
            if write_payload.get("recorded")
            else f"失败：{write_payload.get('error')}"
        )

        lines: list[str] = [
            f"# OPC 长期记忆复盘 · {request.target_country} · {request.product_name}",
            "",
            f"> 记忆写入：**{write_status}** ｜ 实际路径：`{write_payload.get('relative_path')}` ｜ "
            f"最终合规版本：**{approved_version}**",
            "> 本轮闭环：市场雷达 → 本地化 v1 → 合规驳回 → 本地化 v2 → 合规通过 → B2B 询盘报价 → 记忆复盘。",
            "",
            "## 1. 本轮任务参数",
            "",
            f"- **产品**：{request.product_name}（{request.product_desc[:80]}{'…' if len(request.product_desc) > 80 else ''}）",
            f"- **目标市场 / 渠道 / 品类**：{request.target_country} / {self.runtime.channel} / {self.runtime.category}",
            f"- **成本与重量**：¥{request.cost_cny:,.2f}/件；{request.weight_kg} kg/件",
            f"- **定价纪律**：目标净利率 {fmt_pct(target_margin)}；利润底线 {fmt_pct(floor_margin)}",
            f"- **本地化**：语言 `{localization_facts.get('language', '—')}`；页面主标题「{localization_facts.get('hero_title', '—')}」；"
            f"独立站锚点价 {localization_facts.get('price_display', '—')}；最终版本 {localization_facts.get('version', '—')}",
            f"- **本轮统计**：工具调用 {episode.get('tool_call_count')} 次；合规复核 {episode.get('review_rounds')} 轮；"
            f"引擎模式 {episode.get('engine_mode')}。",
            "",
            "## 2. 本轮经验卡片",
            "",
            "### 卡片 01 · 合规避坑卡",
            "",
        ]

        if unique_violations:
            for item in unique_violations:
                lines.extend(
                    [
                        f"- **被驳回的违规片段**：“{clip_text(item.get('matched_text'), 100)}”"
                        f"（{item.get('label', '')}；{item.get('severity', '')}）",
                        f"  - 依据：{item.get('regulation', '—')}",
                        f"  - 修复方式：{item.get('suggestion', '—')}",
                        "  - 复用提醒：初稿不要保留任何绝对化环境/性能承诺；用参数、测试条件与限定语重写。",
                    ]
                )
        else:
            lines.append("- 本轮没有触发宣称类驳回。")

        if unique_missing:
            for item in unique_missing:
                lines.extend(
                    [
                        f"- **被驳回的缺失披露**：{item.get('label', '')}"
                        f"（依据：{item.get('source', '—')}）",
                        f"  - 修复方式：{item.get('suggestion', '—')}",
                        "  - 复用提醒：v2 已把该披露同时写入落地页与营销包；同类市场/品类上线前按合规清单逐项打勾。",
                    ]
                )
        else:
            lines.append("- 本轮没有缺失披露问题。")

        lines.extend(
            [
                "",
                "### 卡片 02 · 最优报价策略卡",
                "",
                f"- **策略原则**：{strategies[0]['lesson'] if strategies else '先用确定性工具锁定目标净利与底线，再生成阶梯报价。'}",
                f"- **报价口径**：B2B询盘；{incoterm} {port}；币种 {currency}；目标净利率 {fmt_pct(target_margin)}；底线 {fmt_pct(floor_margin)}；支付通道估算 {payment_provider}。",
                f"- **买家意图 / 交易风险**：{intent_label} / {risk_label}；"
                + (
                    "用户未填写 buyer_inquiry，自动生成高拟真演示询盘。"
                    if quote.get("buyer_inquiry_auto_generated")
                    else "询盘由用户提供，需核验买家主体。"
                ),
                "",
                "| 数量 | FOB 单价 | CIF 单价 | 单件净利 | 净利率 |",
                "|---:|---:|---:|---:|---:|",
            ]
        )
        for tier in tiers:
            lines.append(
                f"| {int(tier.get('quantity', 0)):,} | {fmt_foreign(tier.get('fob_unit'), currency)} | "
                f"{fmt_foreign(tier.get('cif_unit'), currency)} | {fmt_cny(tier.get('net_profit_unit_cny'))} | "
                f"{fmt_pct(tier.get('net_margin_rate'))} |"
            )
        tier0 = tiers[0] if tiers else {}
        dims = tier0.get("package_dimensions_cm") or []
        dims_text = " × ".join(f"{float(item):g}" for item in dims) if dims else "—"
        billing_basis = "体积重" if tier0.get("billing_basis") == "volumetric" else "实重"
        lines.extend(
            [
                "",
                f"- **计费重与包装**：实重 {float(tier0.get('gross_weight_kg') or 0):g}kg / "
                f"体积重 {float(tier0.get('volumetric_weight_kg') or 0):g}kg / "
                f"计费重 **{float(tier0.get('chargeable_weight_kg') or 0):g}kg**（{billing_basis}判定，0.5kg 进位）；"
                f"估算箱规 {dims_text} cm；国际运费 {fmt_cny(tier0.get('international_freight_unit_cny'))}。",
                f"- **贸易术语参考（100 件档）**：EXW {fmt_foreign(tier0.get('exw_unit'), currency)} / "
                f"FOB {fmt_foreign(tier0.get('fob_unit'), currency)} / "
                f"CIF {fmt_foreign(tier0.get('cif_unit'), currency)} / "
                f"到门参考 {fmt_foreign(tier0.get('door_reference_unit'), currency)}；"
                "到门参考含预估关税、尾程与 1.0% 清关费，不含进口 VAT/GST。",
                f"- **敏感性（外币报价不变）**：运费 +10% → 净利率 {fmt_pct(freight_up.get('net_margin_rate'))}；"
                f"汇率 -3% → {fmt_pct(fx_down.get('net_margin_rate'))}；"
                f"组合压力 → {fmt_pct(stress_case.get('net_margin_rate'))}。",
                f"- **买家诉求**：目标价 {target_price_text}；MOQ {moq_text}；"
                f"认证/文件 {certs_text}；交期 {lead_text}；是否询问付款条件 {payment_asked}。",
                "- **付款条件**：30% T/T 定金，70% 发货前付清（或见提单副本）；首次合作不接受赊账、OA 或货到付款。",
                "- **报价有效期**：14 天；以 PI 为准。",
                "- **复用提醒**：任何还盘先用同一工具按目标价复核净利率，再决定还价区间；不要口算或绕过计算器。",
                "",
                "### 卡片 03 · 本地化表达卡",
                "",
                f"- 目标语言：`{localization_facts.get('language', '—')}`；商品名：**{localization_facts.get('product_name', '—')}**",
                f"- 首屏主张：{localization_facts.get('hero_title', '—')}",
                f"- 卖点：{' · '.join(localization_facts.get('feature_titles') or [])}",
                f"- 价格锚点：{localization_facts.get('price_display', '—')}（只读取独立站确定性计算）",
                "- 表达原则：用当地语言与当地场景组织信息，不直接搬运中文/英文模板；但所有性能宣称都要落到参数与使用条件。",
                "",
                "### 卡片 04 · 流程协作卡",
                "",
                f"- 合规复核轨迹：{len(review_history)} 次评审；最终通过版本 {approved_version}。",
            ]
        )
        for entry in review_history:
            status = "通过" if entry.get("passed") else "驳回"
            lines.append(
                f"  - 第 {entry.get('round', '—')} 轮：{status}（版本 {entry.get('version', '—')}；"
                f"违规 {entry.get('violation_count', 0)} 项、缺失 {entry.get('missing_count', 0)} 项）"
            )
        lines.extend(
            [
                "- 协作顺序：先读共享记忆 → 合规检索 → 本地化 v1 → 合规官真实扫描并驳回 → 本地化 v2 修复 → 复审通过 → 询盘报价 → 记忆沉淀。",
                "- 关键约束：所有价格/费用数字来自 `calculate_cross_border_quote`；所有合规结论来自 `lookup_compliance_rules` 与 `scan_marketing_text`，不编造认证或竞品数据。",
                "",
                "## 3. 写回长期记忆回执",
                "",
                f"- **存储路径**：`{write_payload.get('path')}`（项目内路径：`{write_payload.get('relative_path')}`）",
                f"- **写入状态**：{write_status}",
                f"- **写入前规模**：历史 {prior_stats.get('interaction_history')} 条；踩坑 {prior_stats.get('pitfalls')} 条；策略 {prior_stats.get('winning_strategies')} 条。",
                f"- **写入后规模**：历史 {post_stats.get('interaction_history')} 条；踩坑 {post_stats.get('pitfalls')} 条；策略 {post_stats.get('winning_strategies')} 条。",
                f"- **本轮 episode id**：`{write_payload.get('episode_id') or (episode.get('id') or '待写入')}`",
                f"- **本轮提交踩坑**：{len(pitfalls)} 条，实际新增 {write_payload.get('new_pitfalls', 0)} 条；"
                f"**提交策略**：{len(strategies)} 条，实际新增 {write_payload.get('new_strategies', 0)} 条。",
                "",
                "### 已写回的踩坑条目",
                "",
            ]
        )
        for item in pitfalls:
            lines.append(f"- `{item.get('category', '—')}` · {item.get('lesson', '')}")
            if item.get("reuse_advice"):
                lines.append(f"  - 后续复用建议：{item.get('reuse_advice')}")
        if not pitfalls:
            lines.append("- 本轮无新增踩坑。")
        lines.extend(
            [
                "",
                "### 已写回的策略条目",
                "",
            ]
        )
        for item in strategies:
            lines.append(f"- {item.get('lesson', '')}")
            if item.get("evidence"):
                lines.append(f"  - 证据：{item.get('evidence')}")
            if item.get("reuse_advice"):
                lines.append(f"  - 后续复用建议：{item.get('reuse_advice')}")
        if not strategies:
            lines.append("- 本轮无新增策略。")

        lines.extend(
            [
                "",
                "## 4. 下一轮可直接复用",
                "",
                "### 跨文化沟通与首单履约提醒",
                "",
            ]
        )
        for tip in business_tips:
            lines.append(f"- **{tip.get('topic', '')}**：{tip.get('tip', '')}")
        lines.extend(
            [
                "- **首单履约清单**：先确认样品费/打样周期/签样标准，再锁大货；交期以定金到账 + 包装/合规文件确认为起算；"
                "首次合作坚持 30% T/T 定金 + 70% 发货前付清；出货前验货、证单不齐不发货；汇率/运费按报价有效期复核。",
                "- **沟通红线**：不在未确认产能、认证或测试结果时作口头保证；不用“最低价/保证通过认证”等表述换单；"
                "所有承诺回到 PI、测试报告与既有工具出参。",
                "",
                "### 下一轮行动清单",
                "",
            ]
        )
        next_tips = _next_round_tips(request.target_country)
        for index, tip in enumerate(next_tips, start=1):
            lines.append(f"{index}. {tip}")
        lines.extend(
            [
                "",
                "> 说明：长期记忆中的“踩坑”保留真实驳回原因，用于未来检索与规避；"
                "记忆内容不作为对外营销文案，但仍应在新的营销物料中执行同样的合规标准。",
                "",
            ]
        )
        return "\n".join(lines).strip() + "\n"
