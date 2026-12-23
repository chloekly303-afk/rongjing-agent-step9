"""本地化工作室 Agent。

职责：
1. 以 MarketRadar 写入的价格锚点、合规快照、市场打法为确定性输入；
2. 基于目标市场心理与本地语言生成单文件 HTML5 产品落地页；
3. 同步生成 TikTok / Instagram 短视频分镜、本地化社媒贴文、高点击广告标题；
4. 支持合规驳回后的 revision_feedback 重生成：v1 演示初稿按目标市场含典型瑕疵
   （EU 环保宣称 / US 认证误用），v2 根据驳回反馈移除违规宣称并补齐目标国强制披露。
"""

from __future__ import annotations

import html
import re
from collections.abc import AsyncIterator, Sequence
from typing import Any

from ..schemas import ArtifactFormat, ArtifactType, WorkflowPhase
from ..tools.compliance_rules import PLATFORM_REVIEW_GUIDE_SAFE
from .base import BaseAgent, StreamItem
from .common import (
    CHANNEL_PLAYBOOK,
    clip_text,
    fmt_pct,
    get_persona,
    get_playbook,
    pricing_policy,
)
from .i18n import (
    INQUIRY_COPY,
    QUALITY_COPY,
    build_marketing_creatives,
    build_page_copy,
    build_quality_items,
    language_for_country,
    localize_disclosure,
)

# 首版只放的“基础披露”；演示初稿用于触发缺失强制披露的复核闭环。
_BASELINE_DISCLOSURE_CODES = {
    "EU_GPSR_REP_DISCLOSURE",
    "EU_EPR_PACKAGING_DISCLOSURE",
}

# v1 演示初稿中真实存在的跨境合规瑕疵，按目标市场选择最贴近当地监管语境的待复核宣称。
_V1_ECO_CLAIM = "100% Eco-Friendly"
_US_V1_CLAIM = "FDA Approved"

# v2 营销包中的“v1→v2 修订对照”不能复述被驳回的原始片段，否则复检会再次命中。
_SAFE_REVISION_LABELS: dict[str, str] = {
    "ABS_GREEN_100": "绝对化环保宣称",
    "ABS_100": "绝对化承诺",
    "ABSOLUTE_RANK": "绝对化排名/最高级",
    "ZERO_RISK": "零风险承诺",
    "MEDICAL_CLAIM": "医疗功效宣称",
    "GREEN_CLAIM": "未经证实环保宣称",
    "GUARANTEE": "保证性承诺",
    "PERMANENT": "永久性效果宣称",
    "CERT_MISUSE": "认证/监管批准表述风险",
}


def _seed_claim_for(country: str) -> dict[str, str]:
    """Return the deliberate v1 claim flaw for the target market.

    Germany / EU keeps the green-claims trap used in the Step 1–3 demo; the US preset
    uses a regulator-approval claim so the debate naturally exercises FDA/FCC and
    pet-contact-material review.
    """

    if country == "美国":
        return {
            "text": _US_V1_CLAIM,
            "label": "认证/监管批准表述",
            "kind": "cert",
        }
    return {
        "text": _V1_ECO_CLAIM,
        "label": "绝对化环保宣称",
        "kind": "eco",
    }


def _esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def _md_cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def _fenced_block(value: Any, language: str = "text") -> str:
    text = str(value or "").strip()
    return f"```{language}\n{text}\n```"


class LocalizationStudioAgent(BaseAgent):
    agent_id = "localization_studio"
    agent_name = "本地化工作室"
    role = "跨文化本地化与落地页设计"
    default_phase = WorkflowPhase.localization

    async def run(
        self,
        *,
        revision_feedback: Sequence[str] | None = None,
        required_disclosures: Sequence[dict[str, Any]] | None = None,
        version: str | None = None,
    ) -> AsyncIterator[StreamItem]:
        runtime = self.runtime
        request = runtime.request
        is_revision = bool(
            revision_feedback
            or required_disclosures
            or (version is not None and version != "v1")
        )
        artifact_version = version or ("v2" if is_revision else "v1")
        playbook = get_playbook(request.target_country)
        persona = get_persona(runtime.category, runtime.product_context)
        target_margin, floor_margin = pricing_policy(runtime.memory)
        language = language_for_country(request.target_country)
        seed_claim = _seed_claim_for(request.target_country)
        seed_claim_text = seed_claim["text"]
        memory_context = runtime.facts.get("memory_context") or runtime.memory.context_summary()
        memory_preview = clip_text(memory_context, 240)

        feedback_lines = [
            clip_text(item, 160) for item in (revision_feedback or []) if str(item).strip()
        ]
        feedback_preview = "；".join(feedback_lines) or "无（首次生成）"

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"任务：为「{request.product_name}」生成{request.target_country}市场的本地化产品页与营销包。\n"
                    f"目标语言：{language}；渠道：{runtime.channel}；价格锚点来自独立站确定性计算。\n"
                    f"驳回反馈：{feedback_preview}\n\n"
                    "请说明：你如何在『本地语言质量』与『当地消费心理』之间取舍；"
                    "v1 首稿与 v2 修订稿在承诺、披露、价格呈现上有什么区别；"
                    "以及你如何保证不自行编造价格或认证。"
                ),
                sandbox_text=(
                    f"长期记忆摘要（节选）：{memory_preview}\n"
                    f"本地化策略：{playbook.get('content_angle', '')}；目标人群：{persona['persona']}。"
                    f"目标语言 {language}，页面所有标题、卖点、参数、FAQ、按钮均使用本地语言；"
                    "价格只读取 MarketRadar 的独立站锚点，不在文案里自行计算或编造。\n"
                    f"v1 首稿：先完成卖点、场景与价格呈现，采用首版基础披露集合；"
                    f"为触发真实合规复核，初稿保留演示复核点：待复核宣称「{seed_claim_text}」、"
                    "未补齐目标国强制披露（如适用）。"
                    "这些不是隐藏的假动作，而是等待合规官按规则抓取并打回的真实初稿问题。\n"
                    f"v2 修订：逐条消费合规官反馈（{feedback_preview}），移除被驳回的违规宣称，"
                    "所有宣称回到可验证参数与使用条件；补齐目标国必填披露，并同步更新营销包。"
                    "修复后的卖点与价格锚点不变，只改变承诺强度与披露完整度。"
                ),
                phase=WorkflowPhase.localization,
            ),
        )

        # ---- 确定性输入：优先复用 MarketRadar 写入的 facts -----------------
        compliance = runtime.facts.get("compliance_snapshot")
        if not isinstance(compliance, dict):
            event, detail = await self.call_tool(
                "lookup_compliance_rules",
                {
                    "target_country": request.target_country,
                    "category": runtime.category,
                    "product_context": runtime.product_context,
                },
                message="本地化前置检索：目标国合规规则与必填披露",
                phase=WorkflowPhase.localization,
            )
            yield ("agent_event", event)
            if not detail.success:
                raise RuntimeError(f"合规规则检索失败：{detail.error}")
            compliance = detail.result
            runtime.facts["compliance_snapshot"] = compliance

        retail_anchor = runtime.facts.get("retail_anchor")
        if not isinstance(retail_anchor, dict):
            event, detail = await self.call_tool(
                "calculate_cross_border_quote",
                {
                    "cost_cny": request.cost_cny,
                    "weight_kg": request.weight_kg,
                    "target_country": request.target_country,
                    "target_channel": "独立站",
                    "target_margin_rate": target_margin,
                    "category": runtime.category,
                    "quote_term": "CIF",
                    "quantity": 1,
                    "price_includes_vat": True,
                },
                message=f"本地化前置计算：独立站零售价锚点（目标净利 {fmt_pct(target_margin)}）",
                phase=WorkflowPhase.localization,
            )
            yield ("agent_event", event)
            if not detail.success:
                raise RuntimeError(f"零售价计算失败：{detail.error}")
            retail_anchor = detail.result
            runtime.facts["retail_anchor"] = retail_anchor

        language = language_for_country(request.target_country)
        price_value = float(retail_anchor["pricing"]["unit_price_foreign"])
        currency = str(retail_anchor["market"]["currency"])
        price_basis = str(retail_anchor["pricing"].get("price_basis") or "retail_consumer_price")
        copy = build_page_copy(
            product_name=request.product_name,
            product_desc=request.product_desc,
            country=request.target_country,
            category=runtime.category,
            channel=runtime.channel,
            price_value=price_value,
            currency=currency,
            weight_kg=request.weight_kg,
        )
        copy["quality_items"] = build_quality_items(
            [str(item.get("code") or "") for item in (compliance.get("requirements") or [])],
            language,
            flags=compliance.get("product_flags") or [],
        )
        feature_glossary: dict[str, list[str]] = {}
        for ref_country in ("美国", "德国", "法国", "日本", "阿联酋"):
            ref_language = language_for_country(ref_country)
            if ref_language in feature_glossary:
                continue
            if ref_language == language:
                ref_copy = copy
            else:
                ref_copy = build_page_copy(
                    product_name=request.product_name,
                    product_desc=request.product_desc,
                    country=ref_country,
                    category=runtime.category,
                    channel=runtime.channel,
                    price_value=price_value,
                    currency=currency,
                    weight_kg=request.weight_kg,
                )
            feature_glossary[ref_language] = [str(item.title) for item in ref_copy["features"]]
        all_required = list(compliance.get("required_disclosures") or [])
        if is_revision:
            chosen_required = (
                list(required_disclosures)
                if required_disclosures
                else list(all_required)
            )
        else:
            chosen_required = [
                item
                for item in all_required
                if item.get("code") in _BASELINE_DISCLOSURE_CODES
            ]
        legal_lines = [localize_disclosure(item, language) for item in chosen_required]

        creatives = build_marketing_creatives(
            language=language,
            role=copy["hero_role"],
            product_name=copy["product_name"],
            features=copy["features"],
            use_cases=copy["use_cases"],
            price_display=copy["price_display"],
            price_note=copy["price_note"],
            cta=copy["cta"],
            country=request.target_country,
            category_label=copy["category_label"],
        )

        html_content = self._render_html(
            copy=copy,
            legal_lines=legal_lines,
            is_v1=not is_revision,
            version=artifact_version,
            is_revision=is_revision,
            seed_claim=seed_claim_text,
            brand_logo_url=request.brand_logo_url,
            product_image_url=request.product_image_url,
        )
        marketing_content = self._render_marketing_pack(
            copy=copy,
            creatives=creatives,
            playbook=playbook,
            persona=persona,
            legal_lines=legal_lines,
            required_items=chosen_required,
            all_required_count=len(all_required),
            is_revision=is_revision,
            version=artifact_version,
            feedback_count=len(feedback_lines),
            price_basis=price_basis,
            seed_claim=seed_claim_text,
            feature_glossary=feature_glossary,
            brand_logo_url=request.brand_logo_url,
            product_image_url=request.product_image_url,
        )

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"本地化 {artifact_version} 已生成。请做一次自检："
                    "1) 页面是否完整包含商品标题、本地语言文案、本地货币价格、参数表、信任徽章与 CTA？"
                    "2) 是否出现任何绝对化、环保漂绿、认证/监管批准误用或未经证实的宣称？"
                    "3) 是否已把合规官要求的披露放入页面与营销包？"
                ),
                sandbox_text=(
                    f"自检：{artifact_version} 页面为单文件 HTML5，语言 {language}，"
                    f"商品名「{copy['product_name']}」、主标题「{copy['hero_title']}」、"
                    f"价格 {copy['price_display']}、{len(copy['features'])} 个功能卡、"
                    f"{len(copy['spec_rows'])} 行核心参数、{len(copy['trust_items'])} 个信任徽章、"
                    f"{len(copy['faq'])} 条 FAQ 和多个购买/询盘 CTA；营销包含 "
                    f"{len(creatives['storyboards'])} 套短视频分镜、{len(creatives['social_posts'])} 条社媒贴文、"
                    f"{len(creatives['ad_titles'])} 个广告标题。"
                    + (
                        f"本版为 v1 初稿：仍保留待复核宣称「{seed_claim_text}」，"
                        "且强制披露只覆盖基础集合，等待合规官复核后打回。"
                        if not is_revision
                        else f"本版为 v2 修订稿：已消费 {len(feedback_lines)} 条驳回意见，移除被驳回的违规宣称，"
                        "并将目标市场必填披露补齐进入页面和营销包；不再包含未经证实的环境、医疗、排名或零风险宣称。"
                    )
                ),
                phase=WorkflowPhase.localization,
            ),
        )

        runtime.facts["localization"] = {
            "version": artifact_version,
            "is_revision": is_revision,
            "language": language,
            "product_name": copy["product_name"],
            "hero_title": copy["hero_title"],
            "price_display": copy["price_display"],
            "price_value": price_value,
            "currency": currency,
            "price_basis": price_basis,
            "feature_titles": copy["feature_titles"],
            "disclosure_codes": [item.get("code") for item in chosen_required],
            "claim_seeded": not is_revision,
            "seed_claim": seed_claim,
            "language_name": copy.get("language_name", language),
            "country_localized": copy.get("country_localized", request.target_country),
            "cta": copy.get("cta", ""),
            "use_cases": list(copy.get("use_cases") or []),
            "hero_role": copy.get("hero_role", "default"),
            "legal_lines": list(legal_lines),
            # Step 9: structured, traceable localization / marketing evidence.
            "localization_analysis": [
                {
                    "field": "hero_title",
                    "field_label": "首屏主标题",
                    "original": f"{request.product_name}｜{request.product_desc[:72]}",
                    "literal": f"逐词直译参考：{request.product_name} / {request.product_desc[:48]}（演示对照，非上线机器翻译）",
                    "localized": copy["hero_title"],
                    "reason": "采用目标市场的利益点结构（主标题 + 使用场景 + CTA），而非逐字翻译中文卖点；价格锚点与披露由同一套工具事实约束。",
                    "culture": str(playbook.get("market_note") or "")[:240],
                    "risk": "绝对化、认证误用与平台红线必须在合规扫描中通过；v2 不复述被驳回原文。",
                    "source": f"LocalizationStudioAgent · {language} · {artifact_version} · {copy.get('language_name', language)}",
                    "literal_source": "系统内置演示直译对照（未调用外部机器翻译）",
                },
                {
                    "field": "cta",
                    "field_label": "询盘行动号召（CTA）",
                    "original": "联系 / 询盘 / 获取报价",
                    "literal": "Contact / Send inquiry（直译参考）",
                    "localized": copy.get("cta", ""),
                    "reason": "统一为询盘语义，避免在尚未具备支付与库存时使用会误导的“立即购买”；与 07 真实留资表单一致。",
                    "culture": "高语境市场保留更充分的产品信息与信任证据；CTA 指向可验证的下一步。",
                    "risk": "不得承诺无法兑现的库存、时效或认证；由合规官检查。",
                    "source": f"LocalizationStudioAgent · {language} · {artifact_version} · CTA 统一策略",
                    "literal_source": "系统内置演示直译对照（未调用外部机器翻译）",
                },
                {
                    "field": "disclosure",
                    "field_label": "强制披露与质量区",
                    "original": "；".join(str(item.get("label") or "") for item in chosen_required[:4]) or "基础披露",
                    "literal": "逐字法规翻译（须按目标国监管原文复核）",
                    "localized": "；".join(str(line) for line in legal_lines[:4]),
                    "reason": "按目标市场规则把必需披露写入 landing 与 marketing；不使用“已认证/已批准”作为营销装饰。",
                    "culture": "披露是消费者信任与平台审核的一部分，不等同于认证通过；需要品牌方补录真实注册号或测试报告。",
                    "risk": "缺失披露、认证误用和平台红线均会触发驳回；最终版本仍需人工审批。",
                    "source": f"LocalizationStudioAgent × ComplianceCriticAgent · {language} · {artifact_version}",
                    "literal_source": "系统内置演示直译对照（未调用外部机器翻译）",
                },
            ],
            "marketing_struct": {
                "core_keywords": list((creatives.get("keywords") or {}).get("core") or []),
                "long_tail_keywords": list((creatives.get("keywords") or {}).get("long_tail") or []),
                "modifiers": list((creatives.get("keywords") or {}).get("modifiers") or []),
                "negative_keywords": list((creatives.get("keywords") or {}).get("negative") or []),
                "ad_titles": list(creatives.get("ad_titles") or []),
                "hooks": list(creatives.get("hooks") or []),
                "social_posts": list(creatives.get("social_posts") or []),
                "platform_posts": list(creatives.get("platform_posts") or []),
                "channel_videos": list(creatives.get("channel_videos") or []),
                "storyboards": list(creatives.get("storyboards") or []),
                "hashtags": str(creatives.get("hashtags") or ""),
                "outreach": dict(creatives.get("outreach") or {}),
                "price_display": copy.get("price_display", ""),
                "price_note": copy.get("price_note", ""),
            },
        }
        runtime.facts["landing_version"] = artifact_version
        runtime.facts["marketing_version"] = artifact_version

        landing_artifact = self.build_artifact(
            artifact_id="landing_page",
            artifact_type=ArtifactType.landing_page,
            title=f"独立站落地页 · {request.target_country} · {request.product_name}",
            fmt=ArtifactFormat.html,
            content=html_content,
            version=artifact_version,
        )
        async for item in self.publish_artifact(
            landing_artifact,
            phase=WorkflowPhase.localization,
            message=(
                f"落地页 {artifact_version} 已生成：{copy['product_name']}，"
                f"价格 {copy['price_display']}，{len(copy['features'])} 个卖点，"
                f"语言 {language}，{'已注入演示合规瑕疵' if not is_revision else '已按驳回反馈修复'}。"
            ),
        ):
            yield item

        marketing_artifact = self.build_artifact(
            artifact_id="marketing_pack",
            artifact_type=ArtifactType.marketing_pack,
            title=f"本地化营销包 · {request.target_country} · {request.product_name}",
            fmt=ArtifactFormat.markdown,
            content=marketing_content,
            version=artifact_version,
        )
        async for item in self.publish_artifact(
            marketing_artifact,
            phase=WorkflowPhase.localization,
            message=(
                f"营销包 {artifact_version} 已生成：{len(creatives['storyboards'])} 套短视频分镜、"
                f"{len(creatives['social_posts'])} 条社媒贴文、{len(creatives['ad_titles'])} 个广告标题。"
            ),
        ):
            yield item

    # ------------------------------------------------------------------
    # HTML 产品落地页
    # ------------------------------------------------------------------
    def _render_html(
        self,
        *,
        copy: dict[str, Any],
        legal_lines: list[str],
        is_v1: bool,
        version: str,
        is_revision: bool,
        seed_claim: str,
        brand_logo_url: str = "",
        product_image_url: str = "",
    ) -> str:
        ui = copy["ui"]
        brand_logo_src = str(brand_logo_url or "").strip()
        product_photo_src = str(product_image_url or "").strip()
        if not re.fullmatch(r"/api/assets/asset_[a-f0-9]{12}", brand_logo_src):
            brand_logo_src = ""
        if not re.fullmatch(r"/api/assets/asset_[a-f0-9]{12}", product_photo_src):
            product_photo_src = ""
        features = copy["features"]
        spec_rows = copy["spec_rows"]
        use_cases = copy["use_cases"]
        trust_items = copy["trust_items"]
        faq = copy["faq"]
        product_name = copy["product_name"]
        hero_title = copy["hero_title"]
        theme = "theme-night" if copy["hero_role"] == "lighting_outdoor" else "theme-day"
        language = copy["language"]
        quality = QUALITY_COPY.get(language, QUALITY_COPY["en"])
        inquiry = INQUIRY_COPY.get(language, INQUIRY_COPY["en"])

        meta_desc = f"{product_name}: {', '.join(copy['feature_titles'])}. {ui['hero_lede']}"
        chips = "".join(
            f'<span class="chip">{_esc(title)}</span>' for title in copy["feature_titles"][:4]
        )
        if is_v1:
            claim_class = "chip-eco" if seed_claim == _V1_ECO_CLAIM else "chip-claim"
            chips += f'<span class="chip {claim_class}">{_esc(seed_claim)}</span>'

        feature_cards = []
        for index, feature in enumerate(features, start=1):
            feature_cards.append(
                f"""
                <article class="feature-card">
                  <div class="feature-top">
                    <span class="feature-index">{index:02d}</span>
                    <span class="feature-icon" aria-hidden="true">{_feature_icon(feature.code)}</span>
                  </div>
                  <h3>{_esc(feature.title)}</h3>
                  <p>{_esc(feature.description)}</p>
                </article>"""
            )

        use_case_items = "".join(
            f"""
                <div class="use-case-item">
                  <span class="use-case-num">{index:02d}</span>
                  <span class="use-case-name">{_esc(item)}</span>
                </div>"""
            for index, item in enumerate(use_cases, start=1)
        )

        spec_rows_html = "".join(
            f"""
                <div class="spec-row">
                  <dt>{_esc(label)}</dt>
                  <dd>{_esc(value)}</dd>
                </div>"""
            for label, value in spec_rows
        )

        trust_cards = []
        trust_icons = ["shield", "return", "document", "chat"]
        for label, icon in zip(trust_items, trust_icons, strict=False):
            trust_cards.append(
                f"""
                <div class="trust-card">
                  <span class="trust-icon" aria-hidden="true">{_trust_icon(icon)}</span>
                  <span class="trust-label">{_esc(label)}</span>
                </div>"""
            )

        faq_html = "".join(
            f"""
                <details{' open' if index == 0 else ''}>
                  <summary>{_esc(question)}</summary>
                  <p>{_esc(answer)}</p>
                </details>"""
            for index, (question, answer) in enumerate(faq)
        )

        stat_rows = [
            (label, value)
            for label, value in spec_rows
            if label not in {ui["use_case"], ui["in_box"], ui["category"]}
        ][:2]
        stat_html = "".join(
            f"""
                  <div class="stat">
                    <dt>{_esc(label)}</dt>
                    <dd>{_esc(value)}</dd>
                  </div>"""
            for label, value in stat_rows
        )

        legal_section = ""
        if legal_lines:
            legal_items = "".join(f"<li>{_esc(line)}</li>" for line in legal_lines)
            legal_section = f"""
        <section class="legal-section" id="legal" aria-labelledby="legal-title">
          <div class="container">
            <span class="section-kicker">08 · {_esc(ui['legal_title'])}</span>
            <div class="legal-card">
              <div class="legal-head">
                <h2 id="legal-title">{_esc(ui['legal_title'])}</h2>
                <p>{_esc(ui['footer_note'])}</p>
              </div>
              <ul class="legal-lines">
                {legal_items}
              </ul>
            </div>
          </div>
        </section>"""

        quality_items = copy.get("quality_items") or []
        quality_cards = "".join(
            f"""
              <div class="quality-card">
                <span class="quality-icon" aria-hidden="true">{_trust_icon("shield")}</span>
                <span>{_esc(item.get("label", ""))}</span>
              </div>"""
            for item in quality_items
        )
        quality_section = ""
        if quality_cards:
            quality_section = f"""
        <section class="section quality-section" id="quality" aria-labelledby="quality-title">
          <div class="container">
            <div class="section-head">
              <span class="section-kicker">05 · {_esc(quality['kicker'])}</span>
              <h2 id="quality-title">{_esc(quality['title'])}</h2>
              <p>{_esc(quality['note'])}</p>
            </div>
            <div class="quality-grid">
              {quality_cards}
            </div>
          </div>
        </section>"""

        default_quantity = "100" if copy.get("is_b2b") else "1"
        inquiry_section = f"""
        <section class="section inquiry-section" id="inquiry" aria-labelledby="inquiry-title">
          <div class="container inquiry-grid">
            <div class="inquiry-intro">
              <span class="section-kicker">07 · {_esc(inquiry['kicker'])}</span>
              <h2 id="inquiry-title">{_esc(inquiry['title'])}</h2>
              <p class="section-note">{_esc(inquiry['note'])}</p>
              <ul class="inquiry-points">
                <li>{_esc(ui['trust_payment'])}</li>
                <li>{_esc(ui['trust_returns'])}</li>
                <li>{_esc(ui['trust_docs'])}</li>
                <li>{_esc(ui['trust_support'])}</li>
              </ul>
            </div>
            <form class="inquiry-form" id="inquiry-form" novalidate data-success="{_esc(inquiry['success'])}" data-submitting="{_esc(inquiry.get('submitting', '…'))}" data-error="{_esc(inquiry.get('error', '…'))}" data-lead-endpoint="">
              <label class="inquiry-field" for="inquiry-name">
                <span>{_esc(inquiry['name'])}</span>
                <input id="inquiry-name" name="name" type="text" maxlength="120" autocomplete="name" required placeholder="{_esc(inquiry['name_placeholder'])}">
              </label>
              <label class="inquiry-field" for="inquiry-email">
                <span>{_esc(inquiry['email'])}</span>
                <input id="inquiry-email" name="email" type="email" maxlength="160" autocomplete="email" required placeholder="{_esc(inquiry['email_placeholder'])}">
              </label>
              <label class="inquiry-field full" for="inquiry-quantity">
                <span>{_esc(inquiry['quantity'])}</span>
                <input id="inquiry-quantity" name="quantity" type="text" maxlength="80" required value="{_esc(default_quantity)}" placeholder="{_esc(inquiry['quantity_placeholder'])}" data-default="{_esc(default_quantity)}">
              </label>
              <label class="inquiry-field full" for="inquiry-message">
                <span>{_esc(inquiry['message'])}</span>
                <textarea id="inquiry-message" name="message" maxlength="1000" rows="4" placeholder="{_esc(inquiry['message_placeholder'])}"></textarea>
              </label>
              <button class="btn btn-primary inquiry-submit" type="submit">{_esc(inquiry['submit'])}</button>
              <p class="inquiry-privacy">{_esc(inquiry['privacy'])}</p>
              <p class="inquiry-status" id="inquiry-status" role="status" aria-live="polite" tabindex="-1"></p>
            </form>
          </div>
        </section>"""

        visual_svg = _visual_svg(copy["hero_role"])
        hero_visual = (
            f'<img class="product-photo" src="{_esc(product_photo_src)}" alt="{_esc(product_name)}" loading="eager">'
            if product_photo_src
            else visual_svg
        )
        product_visual = (
            f"""
              <div class="hero-visual">
                <div class="visual-stage">
                  {hero_visual}
                  <div class="floating-spec">
                    <dl>
                      {stat_html}
                    </dl>
                  </div>
                </div>
              </div>"""
            if stat_html
            else f"""
              <div class="hero-visual">
                <div class="visual-stage">
                  {hero_visual}
                </div>
              </div>"""
        )

        brand_mark_html = (
            f'<img class="brand-logo" src="{_esc(brand_logo_src)}" alt="Brand logo">'
            if brand_logo_src
            else '<span class="brand-mark" aria-hidden="true">01</span>'
        )
        version_comment = (
            "compliance revision applied · v2"
            if is_revision
            else "first draft for compliance review · v1"
        )
        use_case_band = f"""
        <section class="use-case-band" aria-labelledby="use-cases-title">
          <div class="container">
            <div class="use-case-head">
              <div>
                <span class="section-kicker light">02 · {_esc(ui['use_cases_kicker'])}</span>
                <h2 id="use-cases-title">{_esc(ui['use_cases_title'])}</h2>
              </div>
              <p>{_esc(ui['use_cases_note'])}</p>
            </div>
            <div class="use-case-grid">
              {use_case_items}
            </div>
          </div>
        </section>"""

        lead_script = """
  <script>
    (function () {
      var form = document.getElementById('inquiry-form');
      if (!form) return;
      var status = document.getElementById('inquiry-status');
      var submitButton = form.querySelector('.inquiry-submit');
      var submitLabel = submitButton ? submitButton.textContent : '';
      var pending = 0;

      function showStatus(message, isError) {
        if (!status) return;
        status.textContent = message;
        status.classList.toggle('is-error', !!isError);
        status.classList.add('is-visible');
        status.focus({ preventScroll: true });
      }
      function setBusy(busy) {
        if (submitButton) {
          submitButton.disabled = !!busy;
          submitButton.textContent = busy ? (form.getAttribute('data-submitting') || '…') : submitLabel;
        }
        form.setAttribute('aria-busy', busy ? 'true' : 'false');
      }
      function resetFields() {
        form.reset();
        var quantity = form.querySelector('[name="quantity"]');
        if (quantity) quantity.value = quantity.getAttribute('data-default') || '';
      }
      function payload() {
        return {
          name: (form.querySelector('[name="name"]') || {}).value || '',
          email: (form.querySelector('[name="email"]') || {}).value || '',
          quantity: (form.querySelector('[name="quantity"]') || {}).value || '',
          message: (form.querySelector('[name="message"]') || {}).value || '',
          source: 'landing_page'
        };
      }
      function submitViaParent(data) {
        return new Promise(function (resolve, reject) {
          var requestId = 'lead_' + Date.now() + '_' + Math.random().toString(36).slice(2);
          pending = requestId;
          var timer = window.setTimeout(function () {
            cleanup();
            reject(new Error('timeout'));
          }, 12000);
          function cleanup() {
            window.removeEventListener('message', onMessage);
            window.clearTimeout(timer);
            if (pending === requestId) pending = 0;
          }
          function onMessage(event) {
            var message = event.data || {};
            if (message.type !== 'ofo:lead:result' || message.requestId !== requestId) return;
            cleanup();
            if (message.ok) resolve(message.lead || {});
            else reject(new Error(message.message || 'submit failed'));
          }
          window.addEventListener('message', onMessage);
          window.parent.postMessage({ type: 'ofo:lead:submit', requestId: requestId, payload: data }, '*');
        });
      }
      function submitDirect(data) {
        var endpoint = form.getAttribute('data-lead-endpoint') || '/api/leads';
        return fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(data),
          credentials: 'same-origin'
        }).then(function (response) {
          return response.json().catch(function () { return {}; }).then(function (body) {
            if (!response.ok) throw new Error(body.detail || 'submit failed');
            return body.lead || body;
          });
        });
      }
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        if (!form.checkValidity()) {
          form.reportValidity();
          return;
        }
        var data = payload();
        setBusy(true);
        var request = (window.parent && window.parent !== window) ? submitViaParent(data) : submitDirect(data);
        request.then(function () {
          showStatus(form.getAttribute('data-success') || 'Saved.', false);
          resetFields();
          form.setAttribute('data-lead-status', 'saved');
        }).catch(function () {
          showStatus(form.getAttribute('data-error') || 'Submission failed.', true);
        }).then(function () {
          setBusy(false);
        });
      });
    })();
  </script>
"""

        return f"""<!DOCTYPE html>
<html lang="{_esc(copy['html_lang'])}" dir="{_esc(copy['direction'])}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#0e2f26">
  <title>{_esc(product_name)} – {_esc(hero_title)}</title>
  <meta name="description" content="{_esc(meta_desc)}">
  <meta property="og:type" content="product">
  <meta property="og:title" content="{_esc(product_name)} – {_esc(hero_title)}">
  <meta property="og:description" content="{_esc(meta_desc)}">
  <meta name="generator" content="First Overseas Order · LocalizationStudio {_esc(version)}">
  <!-- {_esc(version_comment)} -->
  <style>{_PAGE_CSS}</style>
</head>
<body class="{theme}">
  <a class="skip-link" href="#features">{_esc(ui['features_title'])}</a>
  <div class="hero-shell">
    <header class="site-header container">
      <a class="brand" href="#top" aria-label="First Overseas Order">
        {brand_mark_html}
        <span class="brand-name">FIRST OVERSEAS ORDER</span>
      </a>
      <nav class="nav" aria-label="{_esc(ui['features_kicker'])}">
        <a href="#features">{_esc(ui['features_kicker'].title())}</a>
        <a href="#specs">{_esc(ui['specs_kicker'].title())}</a>
        <a href="#faq">{_esc(ui['faq_title'])}</a>
        <a href="#inquiry">{_esc(inquiry['nav'])}</a>
      </nav>
      <a class="header-cta" href="#inquiry">{_esc(copy['cta'])}</a>
    </header>

    <section class="hero container" id="top" aria-labelledby="hero-title">
      <div class="hero-copy">
        <p class="hero-kicker"><span class="kicker-dot" aria-hidden="true"></span>{_esc(copy['category_label'])}</p>
        <p class="product-pill">{_esc(product_name)}</p>
        <h1 id="hero-title">{_esc(hero_title)}</h1>
        <p class="hero-lede">{_esc(ui['hero_lede'])}</p>
        <div class="chip-row" aria-label="{_esc(ui['features_kicker'])}">
          {chips}
        </div>
        <p class="hero-use">{_esc(ui['use_cases_title'])}: {_esc(', '.join(use_cases[:3]))}</p>
        <div class="price-block">
          <span class="price">{_esc(copy['price_display'])}</span>
          <span class="price-note">{_esc(copy['price_note'])}</span>
        </div>
        <div class="hero-actions">
          <a class="btn btn-primary" href="#inquiry">{_esc(copy['cta'])}</a>
          <a class="btn btn-ghost" href="#specs">{_esc(copy['secondary_cta'])}</a>
        </div>
      </div>
      {product_visual}
    </section>
  </div>

  <main>
    <section class="section" id="features" aria-labelledby="features-title">
      <div class="container">
        <div class="section-head">
          <span class="section-kicker">01 · {_esc(ui['features_kicker'])}</span>
          <h2 id="features-title">{_esc(ui['features_title'])}</h2>
          <p>{_esc(ui['features_note'])}</p>
        </div>
        <div class="feature-grid">
          {''.join(feature_cards)}
        </div>
      </div>
    </section>

    {use_case_band}

    <section class="section section-alt" id="specs" aria-labelledby="specs-title">
      <div class="container specs-grid">
        <div class="specs-intro">
          <span class="section-kicker">03 · {_esc(ui['specs_kicker'])}</span>
          <h2 id="specs-title">{_esc(ui['specs_title'])}</h2>
          <p class="section-note">{_esc(ui['specs_note'])}</p>
        </div>
        <dl class="spec-panel">
          {spec_rows_html}
        </dl>
      </div>
    </section>

    <section class="section" id="trust" aria-labelledby="trust-title">
      <div class="container">
        <div class="section-head">
          <span class="section-kicker">04 · {_esc(ui['trust_kicker'])}</span>
          <h2 id="trust-title">{_esc(ui['trust_title'])}</h2>
          <p>{_esc(ui['trust_note'])}</p>
        </div>
        <div class="trust-grid">
          {''.join(trust_cards)}
        </div>
      </div>
    </section>

    {quality_section}

    <section class="section faq-section" id="faq" aria-labelledby="faq-title">
      <div class="container faq-grid">
        <div class="section-head">
          <span class="section-kicker">06 · {_esc(ui['faq_kicker'])}</span>
          <h2 id="faq-title">{_esc(ui['faq_title'])}</h2>
        </div>
        <div class="faq-list">
          {faq_html}
        </div>
      </div>
    </section>

    {inquiry_section}

    <section class="final-cta" id="offer" aria-labelledby="offer-title">
      <div class="container">
        <div class="cta-card">
          <div class="cta-copy">
            <span class="section-kicker light">{_esc(ui['final_kicker'])}</span>
            <h2 id="offer-title">{_esc(ui['final_title'])}</h2>
            <p>{_esc(ui['final_body'])}</p>
          </div>
          <div class="cta-price">
            <span class="price">{_esc(copy['price_display'])}</span>
            <span class="price-note">{_esc(copy['price_note'])}</span>
            <a class="btn btn-primary" href="#inquiry">{_esc(copy['cta'])}</a>
          </div>
        </div>
      </div>
    </section>

    {legal_section}
  </main>

  <footer class="site-footer">
    <div class="container footer-inner">
      <div class="footer-brand">
        <span class="brand-mark mini" aria-hidden="true">01</span>
        <span>{_esc(ui['footer_note'])}</span>
      </div>
      <div class="footer-meta">
        <span>{_esc(copy['language_name'])} · {_esc(copy['country_localized'])}</span>
        {f'<a href="#legal">{_esc(ui["legal_title"])}</a>' if legal_lines else ''}
      </div>
    </div>
  </footer>
  {lead_script}
</body>
</html>
"""

    # ------------------------------------------------------------------
    # 本地化营销包
    # ------------------------------------------------------------------
    def _render_marketing_pack(
        self,
        *,
        copy: dict[str, Any],
        creatives: dict[str, Any],
        playbook: dict[str, Any],
        persona: dict[str, str],
        legal_lines: list[str],
        required_items: list[dict[str, Any]],
        all_required_count: int,
        is_revision: bool,
        version: str,
        feedback_count: int,
        price_basis: str,
        seed_claim: str,
        feature_glossary: dict[str, list[str]] | None = None,
        brand_logo_url: str = "",
        product_image_url: str = "",
    ) -> str:
        ui = copy["ui"]
        language_name = copy["language_name"]
        channel = self.runtime.channel
        channel_playbook = CHANNEL_PLAYBOOK.get(channel, [])
        safe_channel_playbook = [
            line
            for line in channel_playbook
            if not (not is_revision and any(token in line for token in ("WEEE", "Impressum", "LUCID", "EU-Bevollmächtigter")))
        ]
        quality = QUALITY_COPY.get(copy["language"], QUALITY_COPY["en"])
        quality_items = copy.get("quality_items") or []
        quality_pack_note = (
            quality["note"]
            if is_revision
            else "以下质量支柱随页面同步；法定强制披露仍在合规复核中，v2 补齐后再上线。"
        )
        glossary = feature_glossary or {}
        if not glossary:
            glossary = {copy["language"]: list(copy["feature_titles"])}
        channel_matrix_rows = [
            (
                "TikTok / Instagram Reels",
                "3 秒场景钩子 → 演示 → CTA",
                "第 2 节 hooks + 第 3 节两套 15–20 秒分镜",
                "3 秒留存、完播、主页/商品页点击",
            ),
            (
                "Instagram / 图文",
                "场景 + 参数/材质证据",
                "第 4 节本地化贴文 + 标签",
                "收藏/分享、评论中的真实问题",
            ),
            (
                "Meta / Google 广告",
                "小流量测试标题与卖点",
                "第 5 节 5 个广告标题",
                "CTR、CPC、落地页停留与跳出",
            ),
            (
                "独立站落地页",
                "承接转化 + 合规/FAQ",
                "landing_page v2 + 本包首屏架构与 FAQ",
                "加购/询盘、跳出、退货咨询主题",
            ),
            (
                "B2B / 私域跟进",
                "试单与分销转化",
                "第 6 节渠道执行 + 报价单回复邮件",
                "有效询盘、样品→PI 转化",
            ),
        ]
        channel_matrix_table = "\n".join(
            f"| {_md_cell(a)} | {_md_cell(b)} | {_md_cell(c)} | {_md_cell(d)} |"
            for a, b, c, d in channel_matrix_rows
        )
        glossary_languages = [lang for lang in ("en", "de", "fr", "ja", "ar") if lang in glossary] or [copy["language"]]
        glossary_language_names = {
            "en": "English",
            "de": "Deutsch",
            "fr": "Français",
            "ja": "日本語",
            "ar": "العربية",
        }
        glossary_max = max((len(items) for items in glossary.values()), default=0)
        glossary_rows = "\n".join(
            "| "
            + f"{index + 1} | "
            + " | ".join(
                _md_cell(glossary.get(lang, [])[index] if index < len(glossary.get(lang, [])) else "—")
                for lang in glossary_languages
            )
            + " |"
            for index in range(glossary_max)
        )
        rejection_notes = [note for note in self.runtime.rejection_notes if note.get("kind") == "rejection"]
        last_rejection = rejection_notes[-1] if rejection_notes else {}
        revision_rows: list[tuple[str, str, str, str]] = []
        for item in (last_rejection.get("violations") or [])[:4]:
            rule_id = str(item.get("rule_id") or item.get("code") or "未命名规则")
            safe_label = _SAFE_REVISION_LABELS.get(rule_id, "违规宣称")
            revision_rows.append(
                (
                    "宣称违规",
                    f"{safe_label}（`{rule_id}`；原文见 debate_reject 与 v1 产物，本包不复述）",
                    clip_text(item.get("regulation") or "目标市场广告与消费者保护规则", 120),
                    "已移除并改写为可验证的参数、条件与证据；修订要求："
                    + clip_text(item.get("suggestion") or "—", 150),
                )
            )
        for item in (last_rejection.get("missing_disclosures") or [])[:6]:
            revision_rows.append(
                (
                    "缺失披露",
                    f"未出现：{item.get('label') or item.get('code') or '—'}",
                    clip_text(item.get("source") or "目标市场强制披露", 120),
                    "已补齐："
                    + localize_disclosure(item, copy["language"]),
                )
            )
        revision_table = "\n".join(
            f"| {_md_cell(a)} | {_md_cell(b)} | {_md_cell(c)} | {_md_cell(d)} |"
            for a, b, c, d in revision_rows
        )
        platform_posts = creatives.get("platform_posts") or []
        platform_post_sections = "\n\n".join(
            f"### {item.get('platform', '')} · {item.get('length', '')}\n\n"
            f"**正文（{language_name}）**：\n\n> {item.get('body', '')}\n\n"
            f"**标签组**：{item.get('hashtags', '')}"
            for item in platform_posts
        )
        channel_videos = creatives.get("channel_videos") or []
        channel_video_sections: list[str] = []
        for video in channel_videos:
            video_rows = "\n".join(
                f"| {_md_cell(row[0])} | {_md_cell(row[1])} | {_md_cell(row[2])} |"
                for row in video.get("rows", [])
            )
            channel_video_sections.append(
                f"### {video.get('channel', '')} · {video.get('length', '')}\n\n"
                f"> 目标：{video.get('goal', '')}\n\n"
                "| 时间 | 画面 / 字幕提示 | 口播 / 字幕 |\n|---|---|---|\n"
                f"{video_rows}\n"
            )
        channel_video_text = "\n".join(channel_video_sections)
        keywords = creatives.get("keywords") or {}
        core_keyword_text = " · ".join(keywords.get("core") or [])
        long_tail_keyword_text = " · ".join(keywords.get("long_tail") or [])
        modifier_keyword_text = " · ".join(keywords.get("modifiers") or [])
        negative_keyword_text = " · ".join(keywords.get("negative") or [])
        outreach = creatives.get("outreach") or {}
        outreach_path_rows = "\n".join(
            f"| {_md_cell(channel)} | {_md_cell(target)} | {_md_cell(goal)} | {_md_cell(cadence)} | {_md_cell(indicator)} |"
            for channel, target, goal, cadence, indicator in [
                (
                    "B2B 开发信",
                    "进口商 / 区域零售 / 批发采购",
                    "拿到目标数量、目的港、认证清单与采购窗口",
                    "首封邮件；+2 / +5 / +9 个工作日跟进",
                    "回复率、有效询盘、样品/PI 转化",
                ),
                (
                    "LinkedIn / 行业社群",
                    "采购负责人 / 创始人 / 品牌买手",
                    "建立对话，不首条就塞长报价",
                    "Connection note → 1 日内 DM；3 天后再跟一次",
                    "接受率、对话率、转介绍",
                ),
                (
                    "达人 / 联盟",
                    "垂类创作者 / 宠物、户外、生活方式博主",
                    "拿到样品反馈与可授权内容",
                    "DM/邮件 → 寄样 → 内容授权/佣金",
                    "回复率、寄样数、内容点击",
                ),
                (
                    "社媒评论 / 私域",
                    "已互动人群",
                    "引导到表单或询盘，不群发骚扰",
                    "评论回应 → DM → 表单/邮件",
                    "表单完成、私信转化",
                ),
                (
                    "独立站",
                    "自然/广告访问者",
                    "理解产品与证据，提交本地询盘",
                    "首屏 → 场景/证据 → 07 节表单",
                    "表单提交、加购、跳出与咨询主题",
                ),
                (
                    "展会 / 行业名录",
                    "名录与展会中的进口商、渠道商",
                    "建立首次联系与样品机会",
                    "展前预约 → 现场 demo → 展后 48 小时内跟进",
                    "预约数、名片转样品数",
                ),
            ]
        )
        platform_review_table = "\n".join(
            f"| {_md_cell(item.get('theme', ''))} | {_md_cell(item.get('platforms', ''))} | "
            f"{_md_cell(item.get('check', ''))} | {_md_cell(item.get('action', ''))} |"
            for item in PLATFORM_REVIEW_GUIDE_SAFE
        )

        title = f"# 本地化营销包 · {self.runtime.request.target_country} · {self.runtime.request.product_name}"
        lines: list[str] = [
            title,
            "",
            f"> 版本：**{version}** ｜ 目标语言：**{language_name}** ｜ 渠道：**{channel}** ｜ "
            f"定价口径：{price_basis}（{copy['price_display']}） ｜ 合规复核："
            + ("已按驳回反馈修复后提交复核" if is_revision else "待合规官复核"),
            "> 所有价格与成本数字均来自确定性工具；本包不包含自行估算的售价或认证。",
            "",
            "## 1. 市场心理与本地化策略",
            "",
            f"- **目标市场**：{self.runtime.request.target_country}（{copy['category_label']}）",
            f"- **目标受众**：{persona['persona']}",
            f"- **核心痛点**：{persona['pain']}",
            f"- **本地化钩子**：{persona['hook']}",
            f"- **市场判断**：{playbook.get('market_note', '')}",
            f"- **内容角度**：{playbook.get('content_angle', '')}",
            "- **本地化原则**：先让目标语言读者觉得“这是为我写的”，再谈卖点；"
            "所有性能表述都落在可验证的参数、使用条件和测试口径上。",
            "",
            "### 首屏信息架构（目标语言）",
            "",
            f"- 商品标题：**{copy['product_name']}**",
            f"- 主标题：**{copy['hero_title']}**",
            f"- 副文案：{ui['hero_lede']}",
            f"- 卖点标签：{' · '.join(copy['feature_titles'])}",
            f"- 价格与 CTA：{copy['price_display']}（{copy['price_note']}） / {copy['cta']}",
            f"- 场景：{' · '.join(copy['use_cases'])}",
            "- 询盘入口：页面第 07 节本地调研表单（仅预览、不发送数据）",
            "",
            "### 质量与合规保障（与落地页一致）",
            "",
            f"- {quality_pack_note}",
            *[f"- {item.get('label', '')}" for item in quality_items],
            "",
        ]
        if not is_revision:
            lines.extend(
                [
                    f"- **首屏待复核宣称**：{seed_claim}",
                    "",
                ]
            )
        lines.extend(
            [
                "## 2. 本地化核心钩子",
                "",
                "以下英文/目标语言钩子用于 0–3 秒开场，均以场景与可验证结果为主：",
                "",
            ]
        )
        for index, hook in enumerate(creatives["hooks"], start=1):
            lines.append(f"{index}. {hook}")
        lines.extend(
            [
                "",
                "## 3. TikTok / Instagram 短视频分镜脚本",
                "",
                f"字幕与口播语言：{language_name}；每条 15–20 秒，先给结果再给证据。",
                "",
            ]
        )
        for board in creatives["storyboards"]:
            lines.extend(
                [
                    f"### {board['title']}",
                    "",
                    f"| {creatives['labels']['time']} | {creatives['labels']['visual']} | {creatives['labels']['voiceover']} |",
                    "|---|---|---|",
                ]
            )
            for row in board["rows"]:
                lines.append(
                    f"| {_md_cell(row['time'])} | {_md_cell(row['visual'])} | {_md_cell(row['voiceover'])} |"
                )
            lines.append("")

        lines.extend(
            [
                "## 4. 本地化社媒贴文",
                "",
                "可直接粘贴到 Instagram / TikTok 文案区；发布前请按平台字数与标签规则微调。",
                "",
            ]
        )
        for index, post in enumerate(creatives["social_posts"], start=1):
            lines.append(f"**Post {index}**")
            lines.append("")
            lines.append(f"> {post}")
            lines.append("")
        lines.append(f"标签建议：{creatives['hashtags']}")
        lines.append("")

        lines.extend(
            [
                "## 5. 高点击率广告标题",
                "",
                "以下标题均为可验证的功能/场景组合，不含绝对化排名、环保漂绿或医疗功效承诺。",
                "",
            ]
        )
        for index, ad_title in enumerate(creatives["ad_titles"], start=1):
            lines.append(f"{index}. **{ad_title}**")
        lines.extend(
            [
                "",
                "## 6. 渠道执行建议",
                "",
                f"- 以 **{channel}** 为主承接：目标语言落地页是转化承接，短视频负责前 3 秒拉新。",
                f"- 渠道打法：{'；'.join(safe_channel_playbook) if safe_channel_playbook else '先验证场景与询盘质量。'}",
                "- 建议指标（演示目标，不是承诺）：3 秒完播率 ≥ 35%、主页/商品页 CTR ≥ 2%、有效询盘 ≥ 5 条/周；"
                "首单后再根据真实退货率与履约时效调整。",
                "",
                "### 6.1 渠道内容矩阵",
                "",
                "| 渠道 / 资产 | 作用 | 本包中的对应内容 | 首轮观察指标 |",
                "|---|---|---|---|",
                channel_matrix_table,
                "",
                "### 6.2 首周发布节奏（建议）",
                "",
                "- D1–2：上线 landing_page v2 / 质量支柱 / 法务披露；确认表单与 FAQ 可交互。",
                "- D3–4：发布 2 条短视频（先给钩子再给证据）；在评论/私信收集高频问题。",
                "- D5：发布 2 条图文，并用广告标题做小流量 A/B；记录点击、停留与落地页反馈。",
                "- D6–7：汇总点击、加购/询盘、退货问题与竞品反馈；用长期记忆写入下一轮假设。",
                "",
                "## 7. 多语种关键词与卖点提炼",
                "",
                "同一产品文案引擎按 5 种语言生成的核心卖点标题；便于跨市场改稿、素材复用与译员校对。"
                "每列顺序与落地页功能卡一致；不把未经证实的功效、认证或排名写成卖点。",
                "",
                f"| 序号 | {' | '.join(glossary_language_names.get(lang, lang) for lang in glossary_languages)} |",
                "|---:|" + "---|" * len(glossary_languages),
                glossary_rows,
                "",
                f"- 目标语言标签：{creatives['hashtags']}",
                f"- 目标语言关键词：{' · '.join(copy['feature_titles'])}",
                "",
                "## 8. 合规复核与披露",
                "",
            ]
        )

        if is_revision:
            lines.extend(
                [
                    f"- 本轮已消费合规官 **{feedback_count}** 条驳回意见，完成页面与营销包的 v2 修订。",
                    "- 已移除被驳回的违规宣称，并把卖点统一改写为可验证的参数与使用条件。",
                    "- 已按目标市场规则补齐必填披露，并同步到落地页与营销包；上线前请补全方括号中的真实注册号/联系人信息。",
                    "",
                    "### v1 → v2 修订对照",
                    "",
                    "| 类型 | v1 问题 | 依据 | v2 修订动作 |",
                    "|---|---|---|---|",
                    revision_table or "| — | 本轮无驳回记录 | — | — |",
                    "",
                    f"### 已补齐的必填披露（{language_name}）",
                    "",
                ]
            )
            for line in legal_lines:
                lines.append(f"- {line}")
            if not legal_lines:
                lines.append("- 本轮检索未要求额外页面披露。")
            lines.append("")
        else:
            lines.extend(
                [
                    "- v1 为待合规复核初稿：页面与营销包已放入基础运营信息，但目标市场强制披露与宣称仍待合规官逐条核对。",
                    "- 合规官会同时扫描 landing_page 与 marketing_pack；通过后才进入 B2B 询盘报价与记忆沉淀。",
                    "- 本版本没有把未验证的宣称写成事实；但首屏待复核宣称与部分强制披露仍需修复后才能上线。",
                    "",
                ]
            )
            if legal_lines:
                lines.extend(["### 已输出的基础披露", ""])
                for line in legal_lines:
                    lines.append(f"- {line}")
                lines.append("")
            else:
                lines.extend(["- 当前市场未输出基础披露。", ""])

        lines.extend(
            [
                "## 9. 复核提示",
                "",
                f"- 合规快照：共 {all_required_count} 项必填披露（本版本输出 {len(legal_lines)} 项）；"
                + ("已全部覆盖。" if is_revision and len(legal_lines) >= all_required_count else "以合规官复核结果为准。"),
                "- 页面与营销包均在 `runtime.artifacts` 中留有版本；同一产物 id 保持稳定、版本号递增。",
                "- 所有货币金额来自 `calculate_cross_border_quote`，所有合规要求来自 `lookup_compliance_rules`。",
                "",
            ]
        )
        _advanced_sections = (
            [
                "## 10. 分平台社媒文案与标签组",
                "",
                "不同平台不是同一段文案复制粘贴：TikTok 先钩子、Instagram 讲场景、LinkedIn 面向渠道、"
                "X 保留一句卖点、Pinterest 按搜索型描述写。以下正文均为目标语言，可直接作为首发稿修改。",
                "",
                platform_post_sections,
                "",
                "- 发布前按平台当次字数、标签数量与广告标识要求微调；LinkedIn 对 B2B 渠道，其余平台对消费者与兴趣人群。",
                "- 标签组为基础词；不要堆砌不相关热词，不使用未授权的品牌/名人/音乐标签；付费合作与达人内容需明确广告标识。",
                "",
                "## 11. 分渠道短视频脚本（目标语言）",
                "",
                "以下脚本按渠道目标拆分：TikTok 抢 3 秒留存，Reels 讲场景氛围，YouTube Shorts 承担搜索型演示，"
                "独立站首屏做静音循环。每条都含钩子、画面/字幕提示、卖点与 CTA，不是一套通用稿。",
                "",
                channel_video_text,
                "## 12. 关键词词库：核心 / 长尾 / 否定",
                "",
                f"- **核心词**：{_md_cell(core_keyword_text)}",
                f"- **长尾词**：{_md_cell(long_tail_keyword_text)}",
                f"- **搜索 / 投放修饰词**：{_md_cell(modifier_keyword_text)}",
                f"- **否定词 / 规避词**：{_md_cell(negative_keyword_text)}",
                "- **使用建议**：核心词放 title / H1 / meta description / 广告系列名；长尾词放 FAQ、场景段与贴文；"
                "否定词加入 Google / Meta 广告的否定关键词列表，特别是在同时投放 B2B 与 DTC 时。",
                "- **验证方式**：用 Google Keyword Planner、平台搜索联想与广告后台验证搜索量、竞争度与本地语言习惯；"
                "本词库不提供、也不虚构搜索量数字；按国家/语言分计划，不把英语词直接机翻到所有市场。",
                "- **合规底线**：关键词与文案都不复用被驳回的绝对化、认证误用、医疗功效或保证性效果表述；"
                "任何新增关键词都先过 scan_marketing_text 再进素材。",
                "- **风险词管理**：绝对化百分比、官方批准或认证误用、医疗功效、保证性效果等风险词不进入关键词库；"
                "相关命中按规则编号（如 `ABS_100`、`CERT_MISUSE`、`MEDICAL_CLAIM`）管理，"
                "请在广告后台直接录入否定词，本包不复述原词。",
                "",
                "## 13. 首单冷启动获客与触达话术",
                "",
                "目标不是“群发更多”，而是用可验证的产品事实换来一次具体回复。下面先给多渠道路径，再给目标语言话术模板。",
                "",
                "### 13.1 多渠道触达路径与跟进要点",
                "",
                "| 渠道 | 目标对象 | 首触目标 | 跟进节奏 | 首个验证指标 |",
                "|---|---|---|---|---|",
                outreach_path_rows,
                "",
                "### 13.2 首封外贸开发信（目标语言）",
                "",
                f"**Subject:** {outreach.get('email_subject', '')}",
                "",
                _fenced_block(outreach.get("email_body", ""), "text"),
                "",
                "### 13.3 LinkedIn / 行业社群触达消息",
                "",
                _fenced_block(outreach.get("linkedin", ""), "text"),
                "",
                "### 13.4 达人 / 联盟合作邀约开场",
                "",
                _fenced_block(outreach.get("creator", ""), "text"),
                "",
                "### 13.5 第 2 个工作日跟进话术",
                "",
                _fenced_block(outreach.get("followup", ""), "text"),
                "",
                "> 发送前替换 `[Name]` / `[Company]` / `[Email]` / `[Phone]` 等签名占位，并确认收件人是 B2B 相关联系人。"
                "冷触达需遵守目标国电子营销与隐私规则（GDPR/ePrivacy、CAN-SPAM、CASL 等）；不群发、不伪造个人发件身份、"
                "首封不塞大文件。若对方明确拒绝，立即停止后续触达并记录。",
                "",
                "## 14. 平台广告 / 内容审核关注点（法规之外的第二道闸）",
                "",
                "平台审核通过不等于法规合规，法规合规也不保证平台过审。以下为 TikTok / Meta / Google / LinkedIn 等"
                "常见审核关注点，投放前逐项自查；平台政策以官方最新版本为准。",
                "",
                "| 主题 | 常见平台 | 审核关注点 | 预防动作 |",
                "|---|---|---|---|",
                platform_review_table,
                "",
                "> 本表是演示型投放前 checklist，不是平台政策原文或法律意见；不得把“平台审核通过”当作认证或免责声明。",
                "",
            ]
        )
        if is_revision:
            lines.extend(_advanced_sections)
        asset_lines: list[str] = []
        if brand_logo_url or product_image_url:
            asset_lines.extend(
                [
                    "## 品牌与产品素材使用（本次运行）",
                    "",
                    "以下图片来自工作台本次上传的本地素材；预览与导出的独立站会按当前选择挂载，未选择时回退内置 SVG 视觉。",
                    "",
                ]
            )
            if brand_logo_url:
                asset_lines.extend(
                    [
                        "### 品牌 Logo",
                        "",
                        f"![品牌 Logo]({brand_logo_url})",
                        "",
                        "- 使用位置：独立站页头品牌识别；正式发布前请确认 Logo 版权、清晰度与品牌主体一致。",
                        "",
                    ]
                )
            if product_image_url:
                asset_lines.extend(
                    [
                        "### 产品实拍图",
                        "",
                        f"![产品实拍图]({product_image_url})",
                        "",
                        "- 使用位置：独立站首屏主视觉；营销物料可复用为贴文/短视频封面素材。正式发布前请确认实物一致性、版权与授权。",
                        "",
                    ]
                )
            asset_lines.extend(
                [
                    "> 素材通过本地 `/api/assets/...` 提供，仅用于本演示；上线前请替换为经授权的正式图片，并检查 alt 文案与产品事实一致。",
                    "",
                ]
            )
            lines.extend(asset_lines)
        return "\n".join(lines).strip() + "\n"


# ---------------------------------------------------------------------------
# 视觉与图标资产（全部内联，保证单文件可运行）
# ---------------------------------------------------------------------------

_PAGE_CSS = r"""
:root {
  --ink: #14231d;
  --ink-soft: #34483f;
  --paper: #f5efe4;
  --paper-deep: #ede3d2;
  --card: #fffdf8;
  --line: rgba(20, 55, 43, .14);
  --forest: #0d352c;
  --forest-2: #145446;
  --amber: #e0a045;
  --amber-soft: #f0c985;
  --cream: #f8f1e4;
  --muted: #68766e;
  --display: "Iowan Old Style", "Palatino Linotype", "Book Antiqua", "Noto Serif", Georgia, serif;
  --sans: "Inter", "Avenir Next", "Segoe UI", "Hiragino Sans", "Noto Sans", "Microsoft YaHei", sans-serif;
  --mono: ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", monospace;
  --maxw: 1120px;
  --radius: 26px;
  --hero-bg: linear-gradient(135deg, #fbf5ea 0%, #f0e3cf 100%);
  --hero-ink: #14231d;
  --hero-muted: #586a61;
  --hero-line: rgba(20, 55, 43, .15);
  --hero-cta-bg: #0d352c;
  --hero-cta-ink: #f8f1e4;
  --hero-ghost-ink: #14231d;
  --hero-ghost-line: rgba(20, 55, 43, .28);
  --chip-bg: rgba(13, 53, 44, .05);
  --chip-ink: #183a2f;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font-family: var(--sans);
  font-size: 16px;
  line-height: 1.65;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}
body.theme-night {
  --hero-bg:
    radial-gradient(900px 560px at 78% 22%, rgba(242, 180, 94, .20), transparent 62%),
    radial-gradient(700px 520px at 12% 112%, rgba(39, 113, 93, .32), transparent 66%),
    linear-gradient(150deg, #081b16 0%, #0e2f26 56%, #0a241d 100%);
  --hero-ink: #f8f1e4;
  --hero-muted: rgba(248, 241, 228, .72);
  --hero-line: rgba(248, 241, 228, .18);
  --hero-cta-bg: #f0c277;
  --hero-cta-ink: #13251f;
  --hero-ghost-ink: #f8f1e4;
  --hero-ghost-line: rgba(248, 241, 228, .32);
  --chip-bg: rgba(248, 241, 228, .06);
  --chip-ink: #f8f1e4;
}
body.theme-day {
  --hero-bg:
    radial-gradient(820px 520px at 84% 6%, rgba(224, 160, 69, .28), transparent 62%),
    radial-gradient(640px 420px at 8% 100%, rgba(20, 84, 70, .10), transparent 65%),
    linear-gradient(135deg, #fbf5ea 0%, #f1e4d0 100%);
  --hero-ink: #14231d;
  --hero-muted: #586a61;
  --hero-line: rgba(20, 55, 43, .15);
  --hero-cta-bg: #0d352c;
  --hero-cta-ink: #f8f1e4;
  --hero-ghost-ink: #14231d;
  --hero-ghost-line: rgba(20, 55, 43, .28);
  --chip-bg: rgba(13, 53, 44, .05);
  --chip-ink: #183a2f;
}
::selection { background: rgba(224, 160, 69, .35); }
a { color: inherit; }
button, a, summary { -webkit-tap-highlight-color: transparent; }
img, svg { max-width: 100%; }
.skip-link {
  position: absolute;
  left: -999px;
  top: 8px;
  z-index: 100;
  background: var(--card);
  color: var(--ink);
  padding: 10px 16px;
  border-radius: 10px;
}
.skip-link:focus { left: 16px; }
.container {
  width: min(var(--maxw), calc(100% - 48px));
  margin-inline: auto;
}
.hero-shell {
  background: var(--hero-bg);
  color: var(--hero-ink);
  position: relative;
  overflow: hidden;
  border-bottom: 1px solid rgba(20, 55, 43, .08);
}
.hero-shell::after {
  content: "";
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, .08) 1px, transparent 1px);
  background-size: 28px 28px;
  mask-image: linear-gradient(to bottom, rgba(0,0,0,.5), transparent 66%);
  pointer-events: none;
  opacity: .55;
}
.theme-day .hero-shell::after {
  background-image: radial-gradient(rgba(13, 53, 44, .14) 1px, transparent 1px);
  opacity: .35;
}
.site-header {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding-block: 22px;
}
.brand {
  display: inline-flex;
  align-items: center;
  gap: 11px;
  text-decoration: none;
  color: var(--hero-ink);
  font-size: .72rem;
  font-weight: 650;
  letter-spacing: .17em;
  text-transform: uppercase;
  white-space: nowrap;
}
.brand-mark {
  display: inline-grid;
  place-items: center;
  width: 33px;
  height: 33px;
  border-radius: 50%;
  border: 1px solid rgba(224, 160, 69, .65);
  background: rgba(224, 160, 69, .16);
  color: var(--amber-soft);
  font-family: var(--display);
  font-size: .86rem;
  font-weight: 600;
  letter-spacing: .02em;
}
.theme-day .brand-mark { color: #80531a; background: rgba(224, 160, 69, .20); }
.brand-mark.mini {
  width: 25px;
  height: 25px;
  font-size: .68rem;
  border-color: var(--line);
  background: rgba(224, 160, 69, .18);
  color: #80531a;
}
.nav { display: flex; align-items: center; gap: 26px; font-size: .82rem; }
.nav a {
  color: var(--hero-muted);
  text-decoration: none;
  padding-block: 6px;
  border-bottom: 1px solid transparent;
  transition: color .2s ease, border-color .2s ease;
}
.nav a:hover, .nav a:focus-visible { color: var(--hero-ink); border-color: currentColor; }
.header-cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 10px 17px;
  border-radius: 999px;
  background: var(--hero-cta-bg);
  color: var(--hero-cta-ink);
  font-size: .8rem;
  font-weight: 650;
  text-decoration: none;
  border: 1px solid transparent;
  transition: transform .2s ease, box-shadow .2s ease;
}
.header-cta:hover { transform: translateY(-1px); box-shadow: 0 10px 24px rgba(0, 0, 0, .18); }
.hero {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1.06fr) minmax(0, .94fr);
  gap: clamp(32px, 5vw, 64px);
  align-items: center;
  padding-block: clamp(36px, 5vw, 64px) clamp(68px, 9vw, 112px);
}
.hero-copy { min-width: 0; }
.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin: 0 0 22px;
  font-family: var(--mono);
  font-size: .68rem;
  letter-spacing: .18em;
  text-transform: uppercase;
  color: var(--hero-muted);
}
.kicker-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--amber);
  box-shadow: 0 0 0 4px rgba(224, 160, 69, .14);
}
.product-pill {
  display: inline-flex;
  align-items: center;
  margin: 0 0 18px;
  padding: 7px 13px;
  border: 1px solid var(--hero-line);
  border-radius: 999px;
  background: var(--chip-bg);
  color: var(--hero-muted);
  font-size: .76rem;
  letter-spacing: .04em;
}
h1 {
  margin: 0;
  font-family: var(--display);
  font-size: clamp(2.8rem, 5.8vw, 4.95rem);
  font-weight: 500;
  line-height: 1.0;
  letter-spacing: -.025em;
  text-wrap: balance;
}
.hero-lede {
  max-width: 44ch;
  margin: 24px 0 0;
  color: var(--hero-muted);
  font-size: 1.02rem;
  line-height: 1.7;
}
.chip-row { display: flex; flex-wrap: wrap; gap: 9px; margin-top: 24px; }
.chip {
  display: inline-flex;
  align-items: center;
  padding: 7px 12px;
  border-radius: 999px;
  border: 1px solid var(--hero-line);
  background: var(--chip-bg);
  color: var(--chip-ink);
  font-size: .76rem;
  font-weight: 550;
  line-height: 1.2;
}
.chip-eco {
  border-color: transparent;
  background: #d8ecc9;
  color: #204022;
  font-weight: 700;
}
.chip-claim {
  border-color: transparent;
  background: #f4dcb7;
  color: #5b3a12;
  font-weight: 700;
}
.hero-use {
  margin: 16px 0 0;
  color: var(--hero-muted);
  font-size: .82rem;
  letter-spacing: .01em;
}
.price-block { margin-top: 28px; display: flex; flex-direction: column; gap: 7px; }
.price {
  display: inline-block;
  font-family: var(--display);
  font-size: clamp(2rem, 4.2vw, 2.8rem);
  font-weight: 600;
  line-height: 1;
  letter-spacing: -.015em;
}
.price-note { color: var(--hero-muted); font-size: .8rem; }
.hero-actions { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 26px; }
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 48px;
  padding: 13px 23px;
  border-radius: 999px;
  border: 1px solid transparent;
  font-size: .9rem;
  font-weight: 650;
  line-height: 1.2;
  text-decoration: none;
  transition: transform .2s ease, box-shadow .2s ease, background .2s ease;
}
.btn:hover { transform: translateY(-2px); }
.btn-primary {
  background: var(--hero-cta-bg);
  color: var(--hero-cta-ink);
  box-shadow: 0 12px 28px rgba(224, 160, 69, .20);
}
.theme-day .btn-primary { box-shadow: 0 12px 28px rgba(13, 53, 44, .18); }
.btn-ghost {
  background: transparent;
  color: var(--hero-ghost-ink);
  border-color: var(--hero-ghost-line);
}
.btn-ghost:hover { background: rgba(255, 255, 255, .08); }
.theme-day .btn-ghost:hover { background: rgba(13, 53, 44, .05); }
.hero-visual { min-width: 0; }
.visual-stage {
  position: relative;
  padding: 16px;
  border-radius: 36px;
  background:
    radial-gradient(circle at 50% 34%, #215c4d 0%, #0f3a30 46%, #082019 100%);
  border: 1px solid rgba(255, 255, 255, .10);
  box-shadow: 0 34px 80px rgba(2, 14, 10, .35), inset 0 1px 0 rgba(255, 255, 255, .12);
  overflow: hidden;
}
.visual-svg { display: block; width: 100%; height: auto; }
.product-photo {
  display: block;
  width: 100%;
  max-height: 540px;
  object-fit: contain;
  border-radius: 24px;
  background: rgba(255, 255, 255, .04);
}
.brand-logo {
  display: block;
  width: auto;
  max-width: 152px;
  height: 38px;
  object-fit: contain;
  border-radius: 8px;
}
.floating-spec {
  position: absolute;
  inset-inline-start: 18px;
  bottom: 18px;
  min-width: 174px;
  padding: 13px 15px;
  border-radius: 18px;
  background: rgba(255, 253, 248, .95);
  color: var(--ink);
  box-shadow: 0 18px 40px rgba(0, 0, 0, .28);
  backdrop-filter: blur(8px);
}
.floating-spec dl { margin: 0; display: grid; gap: 7px; }
.floating-spec .stat {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 12px;
  align-items: baseline;
}
.floating-spec dt {
  font-family: var(--mono);
  font-size: .58rem;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: #6f7c74;
}
.floating-spec dd {
  margin: 0;
  text-align: end;
  font-size: .84rem;
  font-weight: 700;
  color: var(--ink);
}
.section { padding-block: clamp(64px, 8vw, 100px); }
.section-alt { background: var(--paper-deep); }
.section-head { max-width: 680px; margin-bottom: 38px; }
.section-head h2, .specs-intro h2, .use-case-head h2 {
  margin: 0;
  font-family: var(--display);
  font-size: clamp(2.05rem, 3.8vw, 3.05rem);
  font-weight: 500;
  line-height: 1.08;
  letter-spacing: -.02em;
  text-wrap: balance;
}
.section-head p, .section-note {
  margin: 15px 0 0;
  color: var(--muted);
  max-width: 54ch;
}
.section-kicker {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  font-family: var(--mono);
  font-size: .68rem;
  font-weight: 600;
  letter-spacing: .17em;
  text-transform: uppercase;
  color: #97631d;
}
.section-kicker.light { color: #f0c985; }
.feature-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}
.feature-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 27px 28px 24px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--card);
  box-shadow: 0 1px 0 rgba(255, 255, 255, .75) inset;
  transition: transform .25s ease, box-shadow .25s ease, border-color .25s ease;
}
.feature-card:hover {
  transform: translateY(-4px);
  border-color: rgba(224, 160, 69, .45);
  box-shadow: 0 20px 50px rgba(20, 55, 43, .10);
}
.feature-top { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 18px; }
.feature-index {
  font-family: var(--mono);
  font-size: .66rem;
  letter-spacing: .16em;
  color: #a16a25;
}
.feature-icon {
  display: inline-grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 15px;
  background: rgba(224, 160, 69, .15);
  color: #8b5b1c;
}
.feature-icon svg { width: 24px; height: 24px; }
.feature-card h3 {
  margin: 0;
  font-family: var(--display);
  font-size: clamp(1.28rem, 2vw, 1.6rem);
  font-weight: 500;
  line-height: 1.18;
  letter-spacing: -.01em;
}
.feature-card p { margin: 8px 0 0; color: var(--muted); font-size: .93rem; line-height: 1.68; }
.use-case-band {
  position: relative;
  overflow: hidden;
  padding-block: clamp(52px, 7vw, 74px);
  background:
    radial-gradient(680px 360px at 88% 8%, rgba(224, 160, 69, .18), transparent 65%),
    linear-gradient(135deg, #0b2c24 0%, #123f34 100%);
  color: var(--cream);
}
.use-case-band::after {
  content: "";
  position: absolute;
  inset: 0;
  background-image: radial-gradient(rgba(255, 255, 255, .07) 1px, transparent 1px);
  background-size: 24px 24px;
  opacity: .4;
  pointer-events: none;
}
.use-case-head {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: 32px;
}
.use-case-head h2 { color: var(--cream); }
.use-case-head p { max-width: 36ch; margin: 0; color: rgba(248, 241, 228, .68); font-size: .9rem; }
.use-case-grid {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
  margin-top: 36px;
  border-top: 1px solid rgba(248, 241, 228, .18);
}
.use-case-item {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 20px 22px 0 0;
  border-inline-end: 1px solid rgba(248, 241, 228, .12);
}
.use-case-item:last-child { border-inline-end: 0; padding-inline-end: 0; }
.use-case-num { font-family: var(--mono); font-size: .64rem; letter-spacing: .16em; color: #f0c985; }
.use-case-name { font-family: var(--display); font-size: clamp(1.14rem, 1.7vw, 1.45rem); line-height: 1.25; }
.specs-grid {
  display: grid;
  grid-template-columns: minmax(0, .78fr) minmax(0, 1.22fr);
  gap: clamp(32px, 5vw, 64px);
  align-items: start;
}
.specs-intro { padding-top: 8px; }
.spec-panel {
  margin: 0;
  padding: 10px 28px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--card);
  box-shadow: 0 16px 50px rgba(20, 55, 43, .06);
}
.spec-row {
  display: grid;
  grid-template-columns: minmax(0, .82fr) minmax(0, 1.18fr);
  gap: 18px;
  align-items: baseline;
  padding: 14px 0;
  border-bottom: 1px solid var(--line);
}
.spec-row:last-child { border-bottom: 0; }
.spec-row dt { color: var(--muted); font-size: .82rem; }
.spec-row dd { margin: 0; font-size: .93rem; font-weight: 650; }
.trust-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}
.trust-card {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 21px 20px;
  border: 1px solid var(--line);
  border-radius: 20px;
  background: var(--card);
}
.trust-icon {
  display: inline-grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 12px;
  background: rgba(20, 84, 70, .08);
  color: var(--forest-2);
}
.trust-icon svg { width: 21px; height: 21px; }
.trust-label { font-size: .88rem; font-weight: 600; line-height: 1.4; }
.quality-section { padding-top: 0; }
.quality-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 14px;
  margin-top: 22px;
}
.quality-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 18px 20px;
  border: 1px solid var(--line);
  border-radius: 18px;
  background: var(--card);
  font-size: .9rem;
  font-weight: 600;
  line-height: 1.5;
}
.quality-icon {
  display: inline-grid;
  place-items: center;
  width: 30px;
  height: 30px;
  flex: 0 0 auto;
  border-radius: 10px;
  background: rgba(20, 84, 70, .08);
  color: var(--forest-2);
}
.quality-icon svg { width: 17px; height: 17px; }
.inquiry-section { padding-top: 0; }
.inquiry-grid {
  display: grid;
  grid-template-columns: minmax(0, .8fr) minmax(0, 1.2fr);
  gap: clamp(28px, 5vw, 64px);
  align-items: start;
}
.inquiry-intro h2 {
  margin: 10px 0 14px;
  font-family: var(--display);
  font-size: clamp(2rem, 3.2vw, 2.8rem);
  font-weight: 500;
  line-height: 1.1;
  letter-spacing: -.015em;
  text-wrap: balance;
}
.inquiry-intro .section-note { max-width: 46ch; }
.inquiry-points {
  display: grid;
  gap: 9px;
  margin: 22px 0 0;
  padding: 0;
  list-style: none;
}
.inquiry-points li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  color: var(--ink-soft);
  font-size: .86rem;
  line-height: 1.55;
}
.inquiry-points li::before {
  content: "✓";
  flex: 0 0 auto;
  color: #97631d;
  font-weight: 700;
}
.inquiry-form {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 16px;
  margin: 0;
  padding: 26px;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: rgba(255, 253, 248, .8);
  box-shadow: 0 18px 50px rgba(20, 55, 43, .07);
}
.inquiry-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}
.inquiry-field.full { grid-column: 1 / -1; }
.inquiry-field > span {
  color: var(--ink-soft);
  font-size: .76rem;
  font-weight: 650;
  letter-spacing: .02em;
}
.inquiry-field input,
.inquiry-field textarea {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #fffefb;
  color: var(--ink);
  font: inherit;
  font-size: .9rem;
  line-height: 1.5;
  padding: 12px 13px;
}
.inquiry-field textarea { min-height: 96px; resize: vertical; }
.inquiry-field input::placeholder,
.inquiry-field textarea::placeholder { color: #97a198; opacity: 1; }
.inquiry-field input:focus,
.inquiry-field textarea:focus {
  outline: 2px solid rgba(217, 154, 63, .66);
  outline-offset: 1px;
  border-color: transparent;
}
.inquiry-submit { grid-column: 1 / -1; justify-self: start; }
.inquiry-privacy {
  grid-column: 1 / -1;
  margin: 0;
  color: var(--muted);
  font-size: .76rem;
  line-height: 1.6;
}
.inquiry-status {
  display: none;
  grid-column: 1 / -1;
  margin: 0;
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(20, 84, 70, .09);
  color: var(--forest);
  font-size: .86rem;
  line-height: 1.6;
}
.inquiry-status.is-visible { display: block; }
.inquiry-status.is-error {
  background: rgba(156, 53, 38, .10);
  color: #8c2e20;
}
.inquiry-status:focus { outline: none; }
.faq-section { padding-top: 0; }
.faq-grid {
  display: grid;
  grid-template-columns: minmax(0, .72fr) minmax(0, 1.28fr);
  gap: clamp(32px, 5vw, 64px);
  align-items: start;
}
.faq-grid .section-head { margin-bottom: 0; }
.faq-list { border-top: 1px solid var(--line); }
.faq-list details { border-bottom: 1px solid var(--line); padding: 18px 0; }
.faq-list summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  cursor: pointer;
  list-style: none;
  font-family: var(--display);
  font-size: clamp(1.1rem, 1.5vw, 1.28rem);
  font-weight: 500;
  line-height: 1.35;
}
.faq-list summary::-webkit-details-marker { display: none; }
.faq-list summary::after {
  content: "+";
  flex: 0 0 auto;
  font-family: var(--sans);
  font-size: 1.4rem;
  font-weight: 400;
  color: #97631d;
  line-height: 1;
}
.faq-list details[open] summary::after { content: "–"; }
.faq-list details p { margin: 12px 0 0; max-width: 68ch; color: var(--muted); font-size: .92rem; }
.final-cta { padding-block: 0 clamp(56px, 7vw, 84px); }
.cta-card {
  position: relative;
  overflow: hidden;
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, .9fr);
  gap: 32px;
  align-items: center;
  padding: clamp(32px, 5vw, 58px);
  border-radius: 34px;
  background:
    radial-gradient(620px 300px at 92% 12%, rgba(224, 160, 69, .22), transparent 64%),
    linear-gradient(135deg, #0b2c24 0%, #113c32 100%);
  color: var(--cream);
  box-shadow: 0 28px 70px rgba(7, 25, 19, .16);
}
.cta-copy h2 {
  margin: 0;
  font-family: var(--display);
  font-size: clamp(2rem, 3.5vw, 3rem);
  font-weight: 500;
  line-height: 1.08;
  letter-spacing: -.02em;
  text-wrap: balance;
}
.cta-copy p { margin: 16px 0 0; max-width: 44ch; color: rgba(248, 241, 228, .70); font-size: .93rem; }
.cta-price { display: flex; flex-direction: column; align-items: flex-end; gap: 9px; text-align: end; }
.cta-price .price { color: #f8e8c8; }
.cta-price .price-note { color: rgba(248, 241, 228, .64); }
.cta-price .btn { margin-top: 12px; }
.cta-price .btn-primary { background: #f0c277; color: #13251f; box-shadow: 0 14px 32px rgba(240, 194, 119, .22); }
.legal-section { padding-block: 0 clamp(48px, 6vw, 72px); }
.legal-card {
  display: grid;
  grid-template-columns: minmax(0, .58fr) minmax(0, 1.42fr);
  gap: clamp(24px, 4vw, 48px);
  padding: 30px 32px;
  border: 1px solid var(--line);
  border-radius: 24px;
  background: rgba(255, 253, 248, .64);
}
.legal-head h2 {
  margin: 0 0 8px;
  font-family: var(--display);
  font-size: 1.5rem;
  font-weight: 500;
}
.legal-head p { margin: 0; color: var(--muted); font-size: .82rem; }
.legal-lines { margin: 0; padding-inline-start: 18px; color: var(--muted); font-size: .82rem; line-height: 1.75; }
.legal-lines li { margin-bottom: 6px; }
.site-footer { border-top: 1px solid var(--line); padding-block: 26px 42px; }
.footer-inner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  color: var(--muted);
  font-size: .78rem;
}
.footer-brand { display: inline-flex; align-items: center; gap: 10px; }
.footer-meta { display: inline-flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.footer-meta a { color: var(--ink-soft); text-decoration: none; border-bottom: 1px solid var(--line); }
.footer-meta a:hover { border-color: currentColor; }
:focus-visible { outline: 2px solid #d99a3f; outline-offset: 3px; border-radius: 4px; }
html[lang="ja"] { --display: "Hiragino Mincho ProN", "Yu Mincho", "Noto Serif JP", "Iowan Old Style", Georgia, serif; }
html[lang="ja"] h1, html[lang="ja"] .section-head h2, html[lang="ja"] .specs-intro h2,
html[lang="ja"] .use-case-head h2, html[lang="ja"] .cta-copy h2, html[lang="ja"] .feature-card h3 { letter-spacing: 0; }
html[lang="ar"] {
  --display: "Noto Naskh Arabic", "Segoe UI", Tahoma, sans-serif;
  --sans: "Noto Sans Arabic", "Segoe UI", Tahoma, sans-serif;
}
html[lang="ar"] h1, html[lang="ar"] .section-head h2, html[lang="ar"] .specs-intro h2,
html[lang="ar"] .use-case-head h2, html[lang="ar"] .cta-copy h2, html[lang="ar"] .feature-card h3,
html[lang="ar"] .use-case-name, html[lang="ar"] .brand-name, html[lang="ar"] .hero-kicker,
html[lang="ar"] .section-kicker, html[lang="ar"] .feature-index, html[lang="ar"] .product-pill { letter-spacing: 0; }
html[dir="rtl"] .hero-lede, html[dir="rtl"] .hero-copy { text-align: start; }
html[dir="rtl"] .btn { letter-spacing: 0; }
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { transition-duration: .01ms !important; animation-duration: .01ms !important; }
}
@media (max-width: 980px) {
  .hero { grid-template-columns: minmax(0, 1fr); gap: 38px; }
  .hero-visual { max-width: 560px; }
  .feature-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .trust-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .specs-grid, .faq-grid { grid-template-columns: minmax(0, 1fr); gap: 28px; }
  .inquiry-grid { grid-template-columns: minmax(0, 1fr); gap: 28px; }
  .use-case-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0; }
  .use-case-item { padding: 18px 18px 18px 0; border-bottom: 1px solid rgba(248, 241, 228, .12); }
  .use-case-item:nth-child(2n) { border-inline-end: 0; }
  .cta-card { grid-template-columns: minmax(0, 1fr); }
  .cta-price { align-items: flex-start; text-align: start; }
  .legal-card { grid-template-columns: minmax(0, 1fr); }
}
@media (max-width: 720px) {
  .container { width: min(var(--maxw), calc(100% - 32px)); }
  .nav { display: none; }
  .brand-name { font-size: .64rem; letter-spacing: .12em; }
  h1 { font-size: clamp(2.55rem, 12vw, 3.6rem); }
  .feature-grid { grid-template-columns: minmax(0, 1fr); }
  .feature-card { padding: 22px; }
  .use-case-head { flex-direction: column; align-items: flex-start; gap: 14px; }
  .use-case-grid { grid-template-columns: minmax(0, 1fr); }
  .use-case-item { border-inline-end: 0; padding-inline-end: 0; }
  .spec-panel { padding: 6px 18px; }
  .spec-row { grid-template-columns: minmax(0, 1fr); gap: 2px; padding: 12px 0; }
  .trust-grid { grid-template-columns: minmax(0, 1fr); }
  .inquiry-form { grid-template-columns: minmax(0, 1fr); padding: 20px; }
  .inquiry-submit { width: 100%; justify-self: stretch; }
  .floating-spec { inset-inline-start: 12px; bottom: 12px; min-width: 154px; padding: 11px 12px; }
  .hero-actions .btn { flex: 1 1 180px; }
  .cta-price { align-items: stretch; }
  .cta-price .btn { width: 100%; }
  .legal-card { padding: 22px; }
  .faq-grid summary { align-items: flex-start; }
}
@media (max-width: 430px) {
  .site-header { gap: 10px; }
  .header-cta { padding: 9px 12px; font-size: .72rem; }
  .brand { gap: 8px; }
  .brand-mark { width: 29px; height: 29px; }
  .price-block { margin-top: 22px; }
  .chip { font-size: .7rem; padding: 6px 9px; }
  .floating-spec { position: static; margin-top: 12px; min-width: 0; }
}
"""

_FEATURE_ICONS: dict[str, str] = {
    "feed_schedule": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.2 2"/>',
    "app_control": '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M10 18h4"/><path d="M5.4 8.5a9 9 0 0 1 2.2-3.8M18.6 8.5a9 9 0 0 0-2.2-3.8"/>',
    "anti_jam": '<path d="M4 4h16l-5.5 7.2v5.6L9.5 19v-7.8L4 4Z"/><path d="M9.5 12h5"/>',
    "pet_safe_materials": '<path d="M5 7h14v3a7 7 0 0 1-14 0V7Z"/><path d="M5 10H3.5M19 10h1.5"/><path d="m9.5 11 2 2 4-4"/>',
    "easy_clean": '<path d="M12 3.2s5.3 5.6 5.3 9.4a5.3 5.3 0 0 1-10.6 0C6.7 8.8 12 3.2 12 3.2Z"/><path d="m9.5 13.2 1.8 1.8 3.4-3.6"/>',
    "dual_power": '<rect x="3" y="7" width="15" height="10" rx="2.5"/><path d="M21 10v4M7 10.5v3M11.5 10.5v3"/><path d="m14.5 4-3 5h3.5l-2 4"/>',
    "solar": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
    "ip": '<path d="M12 3s6 6.4 6 10.8A6 6 0 0 1 6 13.8C6 9.4 12 3 12 3Z"/><path d="M9 14c.6 1.6 1.9 2.5 3.7 2.7"/>',
    "usb_c": '<rect x="6" y="3" width="12" height="7" rx="2"/><path d="M9 10v3a3 3 0 0 0 3 3 3 3 0 0 0 3-3v-3M10 20h4"/>',
    "modes": '<circle cx="8" cy="8" r="2.4"/><circle cx="16" cy="8" r="2.4"/><circle cx="12" cy="16" r="2.4"/><path d="M8 2.5v1M16 2.5v1M12 20.5v1"/>',
    "battery": '<rect x="3" y="7" width="16" height="10" rx="2.5"/><path d="M21 10v4M6.5 10.5v3M10 10.5v3M13.5 10.5v3"/>',
    "brightness": '<circle cx="12" cy="12" r="3.6"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6"/>',
    "capacity": '<path d="M9 3h6l1 4H8l1-4Z"/><rect x="7" y="7" width="10" height="14" rx="3"/><path d="M9 13h6"/>',
    "leakproof": '<path d="M12 3 19 6v5.5c0 4.4-2.9 7.6-7 9.5-4.1-1.9-7-5.1-7-9.5V6l7-3Z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    "food_grade": '<path d="M7 3v8M4.5 3v4.5a2.5 2.5 0 0 0 5 0V3"/><path d="M7 11v10M16 3c-1.8 2-2.8 4.2-2.8 6.5 0 1.7.9 2.8 2.8 2.8V21"/>',
    "quiet": '<path d="M5 10v4h3l4 3V7l-4 3H5Z"/><path d="M16 9.5a3.5 3.5 0 0 1 0 5M18.5 7a7 7 0 0 1 0 10"/>',
    "portable": '<path d="M8 8V6.5A2.5 2.5 0 0 1 10.5 4h3A2.5 2.5 0 0 1 16 6.5V8"/><rect x="4" y="8" width="16" height="12" rx="3"/><path d="M8 13h8M8 16.5h5"/>',
    "generic": '<path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3Z"/><path d="m18.5 15 .8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2Z"/>',
}

_TRUST_ICONS: dict[str, str] = {
    "shield": '<path d="M12 3 19 6v5.5c0 4.4-2.9 7.6-7 9.5-4.1-1.9-7-5.1-7-9.5V6l7-3Z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    "return": '<path d="M4 10a8 8 0 0 1 14-4l2 2"/><path d="M20 4v4h-4"/><path d="M20 14a8 8 0 0 1-14 4l-2-2"/><path d="M4 20v-4h4"/>',
    "document": '<path d="M7 3h7l4 4v14H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M14 3v5h5M9 12h6M9 16h6"/>',
    "chat": '<path d="M20 12a7 7 0 0 1-7 7H7l-4 2 1.2-4.2A7 7 0 0 1 11 5h2a7 7 0 0 1 7 7Z"/><path d="M9 11h6M9 14h4"/>',
}


def _feature_icon(code: str) -> str:
    inner = _FEATURE_ICONS.get(code, _FEATURE_ICONS["generic"])
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{inner}</svg>"
    )


def _trust_icon(name: str) -> str:
    inner = _TRUST_ICONS.get(name, _TRUST_ICONS["chat"])
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
        f"{inner}</svg>"
    )


def _visual_svg(role: str) -> str:
    if role == "lighting_outdoor":
        return _LANTERN_SVG
    if role == "pet_feeder":
        return _PET_FEEDER_SVG
    if role in {"pet_water", "pet"}:
        return _PET_BOTTLE_SVG
    return _GENERIC_SVG


_LANTERN_SVG = """
<svg class="visual-svg" viewBox="0 0 560 620" aria-hidden="true" focusable="false">
  <defs>
    <radialGradient id="lamp-glow" cx="50%" cy="46%" r="52%">
      <stop offset="0" stop-color="#ffe8b6" stop-opacity=".98"/>
      <stop offset=".42" stop-color="#f2b45e" stop-opacity=".42"/>
      <stop offset="1" stop-color="#f2b45e" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="lamp-glass" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff6e2"/>
      <stop offset=".5" stop-color="#f5c778"/>
      <stop offset="1" stop-color="#d6872c"/>
    </linearGradient>
    <linearGradient id="lamp-metal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#62887b"/>
      <stop offset=".48" stop-color="#234f43"/>
      <stop offset="1" stop-color="#0c2a22"/>
    </linearGradient>
    <linearGradient id="lamp-floor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0a211b" stop-opacity=".15"/>
      <stop offset="1" stop-color="#05130e" stop-opacity=".96"/>
    </linearGradient>
  </defs>
  <circle cx="280" cy="290" r="252" fill="url(#lamp-glow)"/>
  <g fill="#f9e9cb" opacity=".72">
    <circle cx="92" cy="102" r="2.4"/>
    <circle cx="146" cy="72" r="1.7"/>
    <circle cx="452" cy="118" r="2.2"/>
    <circle cx="500" cy="186" r="1.5"/>
    <circle cx="432" cy="64" r="1.4"/>
    <circle cx="68" cy="214" r="1.6"/>
    <circle cx="166" cy="156" r="1.3"/>
    <circle cx="392" cy="58" r="1.8"/>
  </g>
  <g stroke="#f8d9a5" stroke-width="2.5" stroke-linecap="round" opacity=".2">
    <path d="M280 186v-46"/>
    <path d="M212 206l-28-28"/>
    <path d="M348 206l28-28"/>
    <path d="M178 278h-42"/>
    <path d="M382 278h42"/>
  </g>
  <path d="M20 508 Q 280 462 540 508 L 540 620 L 20 620 Z" fill="url(#lamp-floor)"/>
  <path d="M74 512 L 110 394 L 146 512 Z M128 512 L 176 356 L 224 512 Z M388 512 L 432 376 L 476 512 Z M448 512 L 496 418 L 540 512 Z" fill="#061610" opacity=".8"/>
  <g>
    <path d="M194 205 C 194 119 366 119 366 205" fill="none" stroke="#cda36c" stroke-width="11" stroke-linecap="round"/>
    <path d="M194 205 C 194 119 366 119 366 205" fill="none" stroke="#f6dcae" stroke-width="2.3" stroke-linecap="round" stroke-dasharray="2 15" opacity=".55"/>
    <circle cx="280" cy="163" r="19" fill="none" stroke="#cda36c" stroke-width="8"/>
    <circle cx="280" cy="163" r="8" fill="#f0c985" opacity=".8"/>
    <rect x="178" y="190" width="204" height="48" rx="19" fill="url(#lamp-metal)"/>
    <rect x="196" y="196" width="168" height="7" rx="3.5" fill="#fff2d8" opacity=".28"/>
    <rect x="207" y="230" width="146" height="196" rx="29" fill="url(#lamp-glass)" stroke="#f9e4bc" stroke-width="3"/>
    <rect x="207" y="230" width="146" height="196" rx="29" fill="none" stroke="#754817" stroke-opacity=".36" stroke-width="2"/>
    <path d="M231 240v176M329 240v176" stroke="#5f3d15" stroke-opacity=".32" stroke-width="3"/>
    <circle cx="280" cy="330" r="67" fill="#ffdf9f" opacity=".50"/>
    <path d="M280 246 C 252 292 252 348 280 386 C 308 348 308 292 280 246 Z" fill="#fff8e8" opacity=".96"/>
    <path d="M280 266 C 264 298 266 336 280 356 C 294 336 296 298 280 266 Z" fill="#ffd58d" opacity=".72"/>
    <rect x="184" y="418" width="192" height="48" rx="19" fill="url(#lamp-metal)"/>
    <rect x="208" y="432" width="144" height="7" rx="3.5" fill="#fff2d8" opacity=".20"/>
    <rect x="212" y="466" width="136" height="22" rx="11" fill="#082019"/>
    <rect x="242" y="494" width="76" height="11" rx="5.5" fill="#0a2a21"/>
    <path d="M261 406c2.5 4 7.5 4 10 0M287 406c2.5 4 7.5 4 10 0" stroke="#fff8e8" stroke-width="2.4" stroke-linecap="round" opacity=".7"/>
  </g>
  <ellipse cx="280" cy="540" rx="146" ry="19" fill="#000" opacity=".38"/>
</svg>
"""


_PET_BOTTLE_SVG = """
<svg class="visual-svg" viewBox="0 0 560 620" aria-hidden="true" focusable="false">
  <defs>
    <radialGradient id="pet-glow" cx="50%" cy="44%" r="52%">
      <stop offset="0" stop-color="#f7dcc0" stop-opacity=".95"/>
      <stop offset=".45" stop-color="#e0a045" stop-opacity=".36"/>
      <stop offset="1" stop-color="#e0a045" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="bottle-body" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fdf8ee"/>
      <stop offset=".55" stop-color="#f0d9b5"/>
      <stop offset="1" stop-color="#c9965a"/>
    </linearGradient>
    <linearGradient id="bottle-cap" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#3a7f6d"/>
      <stop offset="1" stop-color="#0f3a30"/>
    </linearGradient>
  </defs>
  <circle cx="280" cy="292" r="248" fill="url(#pet-glow)"/>
  <g fill="#f9e9cb" opacity=".7">
    <circle cx="98" cy="128" r="2.2"/><circle cx="466" cy="96" r="1.8"/><circle cx="500" cy="210" r="1.6"/><circle cx="58" cy="236" r="1.4"/>
  </g>
  <path d="M40 512 Q 280 468 520 512 L 520 620 L 40 620 Z" fill="#071a14" opacity=".72"/>
  <g>
    <path d="M226 156c0-22 18-40 40-40h28c22 0 40 18 40 40v16h-108v-16Z" fill="url(#bottle-cap)"/>
    <rect x="240" y="102" width="80" height="28" rx="14" fill="#0d352c"/>
    <path d="M254 102c0-26 62-26 62 0" fill="none" stroke="#cda36c" stroke-width="9" stroke-linecap="round"/>
    <rect x="214" y="166" width="132" height="38" rx="19" fill="#174e40"/>
    <rect x="180" y="196" width="200" height="286" rx="52" fill="url(#bottle-body)" stroke="#f9ecd6" stroke-width="3"/>
    <rect x="180" y="196" width="200" height="286" rx="52" fill="none" stroke="#7b4b1d" stroke-opacity=".35" stroke-width="2"/>
    <path d="M196 282c28-18 44 18 72 0s44 18 72 0 44 18 72 0" fill="none" stroke="#7a4c1f" stroke-opacity=".28" stroke-width="6" stroke-linecap="round"/>
    <path d="M196 360c28-18 44 18 72 0s44 18 72 0 44 18 72 0" fill="none" stroke="#7a4c1f" stroke-opacity=".22" stroke-width="6" stroke-linecap="round"/>
    <g fill="#0d352c" opacity=".88">
      <ellipse cx="280" cy="300" rx="21" ry="17"/>
      <circle cx="254" cy="268" r="12"/>
      <circle cx="280" cy="254" r="12"/>
      <circle cx="306" cy="268" r="12"/>
      <circle cx="244" cy="294" r="10"/>
      <circle cx="316" cy="294" r="10"/>
    </g>
    <circle cx="280" cy="332" r="34" fill="none" stroke="#e0a045" stroke-width="5" opacity=".65"/>
    <path d="M280 310c11 14 22 26 22 38a22 22 0 0 1-44 0c0-12 11-24 22-38Z" fill="#f3c87e" opacity=".95"/>
    <rect x="240" y="454" width="80" height="22" rx="11" fill="#cda36c" opacity=".65"/>
  </g>
  <ellipse cx="280" cy="522" rx="128" ry="18" fill="#000" opacity=".35"/>
</svg>
"""


_PET_FEEDER_SVG = """
<svg class="visual-svg" viewBox="0 0 560 620" aria-hidden="true" focusable="false">
  <defs>
    <radialGradient id="feeder-glow" cx="50%" cy="44%" r="54%">
      <stop offset="0" stop-color="#fbe8c8" stop-opacity=".98"/>
      <stop offset=".46" stop-color="#edc37c" stop-opacity=".38"/>
      <stop offset="1" stop-color="#e0a045" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="feeder-body" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fffdf7"/>
      <stop offset=".58" stop-color="#f4e5ca"/>
      <stop offset="1" stop-color="#d9b786"/>
    </linearGradient>
    <linearGradient id="feeder-teal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#377f6c"/>
      <stop offset="1" stop-color="#0e352b"/>
    </linearGradient>
    <linearGradient id="feeder-steel" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fffdf7"/>
      <stop offset=".55" stop-color="#d9ddd2"/>
      <stop offset="1" stop-color="#9ba99e"/>
    </linearGradient>
    <linearGradient id="feeder-floor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#0a211b" stop-opacity=".12"/>
      <stop offset="1" stop-color="#05130e" stop-opacity=".86"/>
    </linearGradient>
  </defs>
  <circle cx="280" cy="300" r="252" fill="url(#feeder-glow)"/>
  <g fill="none" stroke="#0f3a30" stroke-width="2" stroke-linecap="round" opacity=".18">
    <path d="M14 414c92-34 150-34 220-24s166 12 312-34"/>
    <path d="M24 438c98-26 156-24 232-12s154 6 282-28"/>
  </g>
  <g fill="#f7e6c6" opacity=".8">
    <circle cx="84" cy="150" r="2.4"/>
    <circle cx="476" cy="112" r="2"/>
    <circle cx="506" cy="270" r="1.6"/>
    <circle cx="72" cy="320" r="1.4"/>
  </g>
  <path d="M36 516 Q 280 470 524 516 L 524 620 L 36 620 Z" fill="url(#feeder-floor)"/>

  <!-- Wi-Fi arcs: a calm signal from the feeder to the phone -->
  <g fill="none" stroke="#c8872e" stroke-width="4" stroke-linecap="round" opacity=".62">
    <path d="M238 150c24-24 60-24 84 0"/>
    <path d="M220 128c36-38 84-38 120 0"/>
    <path d="M202 106c50-54 106-54 156 0"/>
  </g>
  <circle cx="280" cy="162" r="6" fill="#e0a045"/>

  <!-- Sitting cat silhouette, a quiet part of the nightly routine -->
  <g fill="#0c3027" opacity=".9">
    <path d="M118 510c-20-70 8-122 44-128 36 6 64 58 44 128h-88Z"/>
    <path d="M112 408c-17-13-19-33-17-48l27 18c8-5 17-8 27-8s19 3 27 8l27-18c2 15 0 35-17 48-6 34-24 50-37 50s-31-16-37-50Z"/>
    <path d="M134 424c5 0 9 5 9 10M176 424c-5 0-9 5-9 10" fill="none" stroke="#0c3027" stroke-width="4" stroke-linecap="round"/>
    <path d="M170 512c47-22 58-66 28-86" fill="none" stroke="#0c3027" stroke-width="16" stroke-linecap="round"/>
  </g>

  <!-- Feeder lid and hopper -->
  <g>
    <path d="M232 164c1-17 13-28 28-28h40c15 0 27 11 28 28" fill="none" stroke="#cda36c" stroke-width="10" stroke-linecap="round"/>
    <rect x="212" y="158" width="136" height="48" rx="22" fill="url(#feeder-teal)"/>
    <rect x="228" y="169" width="104" height="7" rx="3.5" fill="#fff2d8" opacity=".25"/>
    <rect x="196" y="196" width="168" height="276" rx="50" fill="url(#feeder-body)" stroke="#fff9ed" stroke-width="3"/>
    <rect x="196" y="196" width="168" height="276" rx="50" fill="none" stroke="#8e6028" stroke-opacity=".28" stroke-width="2"/>

    <!-- front kibble window -->
    <rect x="224" y="226" width="112" height="132" rx="27" fill="#fbf1dc" stroke="#d8b77e" stroke-width="2.5"/>
    <rect x="224" y="226" width="112" height="132" rx="27" fill="none" stroke="#6f4a1f" stroke-opacity=".18" stroke-width="1.2"/>
    <g fill="#9a612d">
      <circle cx="247" cy="268" r="8"/><circle cx="267" cy="254" r="7"/><circle cx="287" cy="270" r="8"/><circle cx="307" cy="256" r="7"/>
      <circle cx="249" cy="294" r="8"/><circle cx="270" cy="284" r="7"/><circle cx="291" cy="299" r="8"/><circle cx="314" cy="287" r="7"/>
      <circle cx="244" cy="322" r="8"/><circle cx="263" cy="312" r="8"/><circle cx="286" cy="327" r="8"/><circle cx="308" cy="314" r="7"/>
      <circle cx="252" cy="343" r="7"/><circle cx="278" cy="344" r="8"/><circle cx="301" cy="340" r="7"/>
    </g>
    <path d="M238 340c26-12 58-11 86 2" fill="none" stroke="#fff9ee" stroke-width="3" stroke-linecap="round" opacity=".55"/>
    <path d="M226 322h108" fill="none" stroke="#e6caa0" stroke-width="2" opacity=".75"/>

    <!-- paw mark -->
    <g fill="#c8872e" opacity=".9">
      <ellipse cx="280" cy="404" rx="17" ry="14"/>
      <circle cx="257" cy="386" r="8"/><circle cx="273" cy="377" r="8"/><circle cx="292" cy="378" r="8"/><circle cx="306" cy="391" r="7"/>
    </g>
    <rect x="228" y="430" width="104" height="30" rx="15" fill="url(#feeder-teal)"/>
    <circle cx="322" cy="246" r="5" fill="#d8f0db"/>
    <circle cx="322" cy="246" r="9" fill="none" stroke="#d8f0db" stroke-opacity=".35" stroke-width="2"/>
  </g>

  <!-- Stainless bowl and kibble -->
  <g>
    <ellipse cx="280" cy="510" rx="114" ry="28" fill="#000" opacity=".18"/>
    <path d="M166 482c0 25 51 48 114 48s114-23 114-48v18c0 26-51 47-114 47s-114-21-114-47v-18Z" fill="url(#feeder-teal)"/>
    <ellipse cx="280" cy="486" rx="114" ry="30" fill="url(#feeder-steel)" stroke="#fffaf0" stroke-width="2"/>
    <ellipse cx="280" cy="484" rx="92" ry="21" fill="#f8edd7"/>
    <g fill="#a46c35">
      <circle cx="236" cy="480" r="8"/><circle cx="257" cy="472" r="7"/><circle cx="278" cy="485" r="8"/><circle cx="300" cy="474" r="7"/>
      <circle cx="321" cy="485" r="8"/><circle cx="247" cy="492" r="7"/><circle cx="291" cy="498" r="7"/><circle cx="315" cy="498" r="6"/>
    </g>
    <ellipse cx="280" cy="484" rx="92" ry="21" fill="none" stroke="#e2c99f" stroke-width="1.5"/>
  </g>

  <!-- Phone schedule card -->
  <g transform="rotate(3 440 285)">
    <rect x="388" y="206" width="108" height="160" rx="20" fill="#fffdf7" stroke="#e3cba2" stroke-width="1.6"/>
    <rect x="388" y="206" width="108" height="160" rx="20" fill="none" stroke="#fff" stroke-opacity=".5" stroke-width="1"/>
    <rect x="421" y="218" width="42" height="7" rx="3.5" fill="#ead9bd"/>
    <text x="442" y="270" text-anchor="middle" font-family="'Helvetica Neue', Arial, sans-serif" font-size="29" font-weight="700" fill="#0f3a30">07:00</text>
    <text x="442" y="286" text-anchor="middle" font-family="'Helvetica Neue', Arial, sans-serif" font-size="7.5" letter-spacing="1.4" fill="#9b7f5a">BREAKFAST</text>
    <g>
      <rect x="406" y="303" width="72" height="24" rx="12" fill="#eef6ee"/>
      <circle cx="418" cy="315" r="4" fill="#3f9278"/>
      <rect x="428" y="312" width="34" height="5" rx="2.5" fill="#c8d9cc"/>
      <rect x="406" y="335" width="72" height="16" rx="8" fill="#f6eddd"/>
      <rect x="414" y="339" width="38" height="5" rx="2.5" fill="#d8c5a9"/>
    </g>
  </g>
  <g fill="#0f3a30" opacity=".72">
    <circle cx="442" cy="390" r="18"/>
    <path d="M435 390h14M442 383v14" stroke="#f5e4c6" stroke-width="2.4" stroke-linecap="round"/>
  </g>
  <ellipse cx="280" cy="570" rx="178" ry="20" fill="#000" opacity=".3"/>
</svg>
"""


_GENERIC_SVG = """
<svg class="visual-svg" viewBox="0 0 560 620" aria-hidden="true" focusable="false">
  <defs>
    <radialGradient id="gen-glow" cx="50%" cy="44%" r="52%">
      <stop offset="0" stop-color="#f7dcc0" stop-opacity=".92"/>
      <stop offset=".5" stop-color="#e0a045" stop-opacity=".28"/>
      <stop offset="1" stop-color="#e0a045" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="gen-block" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fdf8ee"/>
      <stop offset=".6" stop-color="#edd3a7"/>
      <stop offset="1" stop-color="#bc8747"/>
    </linearGradient>
  </defs>
  <circle cx="280" cy="286" r="246" fill="url(#gen-glow)"/>
  <g fill="none" stroke="#e0a045" stroke-opacity=".22" stroke-width="1.5">
    <circle cx="280" cy="286" r="206"/>
    <circle cx="280" cy="286" r="152"/>
    <circle cx="280" cy="286" r="94"/>
  </g>
  <g fill="#f9e9cb" opacity=".7">
    <circle cx="88" cy="120" r="2.2"/><circle cx="470" cy="152" r="1.8"/><circle cx="500" cy="252" r="1.4"/><circle cx="64" cy="248" r="1.6"/>
  </g>
  <g>
    <rect x="194" y="180" width="172" height="250" rx="42" fill="url(#gen-block)" stroke="#f9ecd6" stroke-width="3"/>
    <rect x="222" y="140" width="116" height="58" rx="22" fill="#0f3a30"/>
    <rect x="230" y="154" width="100" height="7" rx="3.5" fill="#fff2d8" opacity=".3"/>
    <circle cx="280" cy="274" r="42" fill="none" stroke="#8c5c21" stroke-opacity=".35" stroke-width="4"/>
    <path d="M280 244c14 18 27 32 27 46a27 27 0 0 1-54 0c0-14 13-28 27-46Z" fill="#e0a045" opacity=".88"/>
    <rect x="226" y="354" width="108" height="9" rx="4.5" fill="#7a4c1f" opacity=".3"/>
    <rect x="246" y="374" width="68" height="9" rx="4.5" fill="#7a4c1f" opacity=".24"/>
  </g>
  <g fill="#0d352c" opacity=".55">
    <circle cx="118" cy="438" r="10"/><circle cx="442" cy="122" r="7"/><circle cx="480" cy="392" r="5"/>
  </g>
  <ellipse cx="280" cy="540" rx="134" ry="18" fill="#000" opacity=".34"/>
</svg>
"""
