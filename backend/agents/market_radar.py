"""市场雷达 Agent。

职责：
1. 读取长期记忆里的市场偏好、定价纪律、历史踩坑；
2. 调用合规规则库，结合产品上下文锁定准入要求与页面必填披露；
3. 调用确定性贸易计算器，给出目标渠道 FOB/CIF、独立站零售价建议与利润底线；
4. 生成 MarketRadar 报告，并把本轮确定性事实写入 runtime.facts 供后续 Agent 复用。
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from ..schemas import (
    ArtifactFormat,
    ArtifactType,
    WorkflowPhase,
)
from ..tools.compliance_rules import PLATFORM_REVIEW_GUIDE
from .base import BaseAgent, StreamItem
from .common import (
    clip_text,
    fmt_cny,
    fmt_foreign,
    fmt_pct,
    get_business_tips,
    get_persona,
    get_playbook,
    pricing_policy,
)
from .i18n import language_for_country

_SEVERITY_LABELS = {"critical": "关键", "high": "高", "medium": "中", "low": "低"}


def _md_cell(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


_CATEGORY_DEMAND_NOTES: dict[str, str] = {
    "general": "通用消费品的需求验证必须落到具体场景、价格接受度与退货反馈，不能只凭“看起来有市场”下判断。",
    "electronics": "电子类先验证兼容性、使用门槛与售后成本；参数、认证和真实场景证据比形容词更能降低退货。",
    "smart_home": "智能家居关注安装难度、App 稳定性与长期售后；先做小样本真实家庭测试，再决定是否放量。",
    "beauty": "美妆个护关注成分、肤质适配与合规宣称；不使用医疗功效或绝对化安全承诺，先验证复购与退货。",
    "fashion": "服饰配件关注尺码、材质、退换率与搭配场景；用真实尺码表、面料信息和穿搭内容降低退货。",
    "pet": "宠物用品关注材质安全、清洁便利与日常可靠性；喂食器还需验证防卡粮、断电续航和多宠家庭场景。",
    "outdoor": "户外露营有季节性与应急场景；用防护等级、续航、真实户外场景内容驱动，先小批量验证季节性库存。",
    "toys": "玩具关注年龄分级、材料安全与家长信任；先验证安全测试文件与真实场景，不做未经证实的教育效果承诺。",
}

_BUYER_SEGMENTS_BY_CHANNEL: dict[str, list[dict[str, str]]] = {
    "独立站": [
        {
            "segment": "核心 DTC 首购人群",
            "priority": "1",
            "needs": "场景共鸣、可理解的价格与退换政策、可信的产品证据",
            "qualification": "用本地语言落地页、FAQ 与合规披露完成首轮验证；记录跳出点、加购与询盘问题",
        },
        {
            "segment": "垂直电商 / 平台店铺",
            "priority": "2",
            "needs": "稳定供货、可授权的素材、包装规格与合规文件",
            "qualification": "先提供小批量试单与素材包，确认对方渠道、退货处理与结算方式",
        },
        {
            "segment": "区域进口商 / 分销商",
            "priority": "3",
            "needs": "MOQ、CIF/到门价、交期、认证文件与稳定补货",
            "qualification": "通过 B2B 询盘核验主体、目标数量、目的港与付款条件；用小批量试单建立交易记录",
        },
    ],
    "TikTok": [
        {
            "segment": "场景驱动的短视频首购用户",
            "priority": "1",
            "needs": "3 秒内看懂的使用场景、可信演示与清晰购买路径",
            "qualification": "每条视频只验证一个卖点；看 3 秒留存、完播与主页/商品页点击，不以播放量代替转化",
        },
        {
            "segment": "垂类内容创作者 / 联盟达人",
            "priority": "2",
            "needs": "可演示的素材、明确的佣金/合作方式与售后边界",
            "qualification": "先做小规模寄样或佣金合作，约定披露义务与内容使用授权",
        },
        {
            "segment": "DTC 品牌 / 区域零售商",
            "priority": "3",
            "needs": "验证过的内容素材、稳定供货与合规文件",
            "qualification": "用短视频数据与试销结果作为谈判证据，再进入报价与 B2B 条款",
        },
    ],
    "B2B询盘": [
        {
            "segment": "目标国进口商 / 批发商",
            "priority": "1",
            "needs": "阶梯价、CIF/到门口径、稳定供货、认证与交期",
            "qualification": "核验公司注册、目标数量、目的港、付款条件与历史采购记录",
        },
        {
            "segment": "区域专业连锁 / 垂直零售商",
            "priority": "2",
            "needs": "小批量试单、可授权素材、合规文件与退货处理",
            "qualification": "以样品/试单验证动销，再讨论年度返点与账期",
        },
        {
            "segment": "DTC 品牌买手 / 线上渠道",
            "priority": "3",
            "needs": "差异化卖点、内容素材与可控的 MOQ",
            "qualification": "确认品牌调性、包装/私标要求与目标售价，再决定是否提供定制报价",
        },
    ],
}


def _quote_args(
    *,
    cost_cny: float,
    weight_kg: float,
    target_country: str,
    target_channel: str,
    target_margin_rate: float,
    category: str,
    price_includes_vat: bool,
) -> dict[str, Any]:
    return {
        "cost_cny": cost_cny,
        "weight_kg": weight_kg,
        "target_country": target_country,
        "target_channel": target_channel,
        "target_margin_rate": target_margin_rate,
        "category": category,
        "quote_term": "CIF",
        "quantity": 1,
        "price_includes_vat": price_includes_vat,
    }


class MarketRadarAgent(BaseAgent):
    agent_id = "market_radar"
    agent_name = "市场雷达"
    role = "目标市场、合规与价格带研究员"
    default_phase = WorkflowPhase.radar

    async def run(self) -> AsyncIterator[StreamItem]:
        runtime = self.runtime
        request = runtime.request
        target_margin, floor_margin = pricing_policy(runtime.memory)
        playbook = get_playbook(request.target_country)
        persona = get_persona(runtime.category, runtime.product_context)
        language = language_for_country(request.target_country)
        product_context = runtime.product_context
        memory_context = runtime.memory.context_summary()
        memory_stats = runtime.memory.stats()

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"任务：为「{request.product_name}」出海{request.target_country}做首单市场雷达。\n"
                    f"目标渠道：{runtime.channel}；出厂成本 ¥{request.cost_cny}/件；重量 {request.weight_kg}kg；"
                    f"品类：{runtime.category}。\n"
                    f"长期记忆摘要：\n{memory_context}\n\n"
                    "请说明：1) 你读取了哪些历史经验；2) 合规检索重点；3) 价格带与利润底线怎么算；"
                    "4) 本轮会为后续 Agent 留下哪些可复用事实。"
                ),
                sandbox_text=(
                    f"读取长期记忆：优先市场偏好、定价纪律（目标净利率 {fmt_pct(target_margin)} / "
                    f"底线 {fmt_pct(floor_margin)}）、以及历史踩坑：\n"
                    f"{clip_text(memory_context, 320)}\n\n"
                    f"先按「{request.target_country} + {runtime.category} + 产品特征」调用合规规则库，"
                    f"避免只把产品当成普通用品而漏掉电子/无线/电池/宠物接触材料/包装等跨品类要求；"
                    f"再用贸易计算器分别反推「{runtime.channel}」目标报价、独立站目标零售价与保底零售价。\n"
                    f"竞品价格带不编造外部数据，而是用成本、物流、关税、平台/支付费率和目标净利反推的"
                    f"可解释参考带；后续 {persona['persona']} 的本地化与询盘报价都以此为准。\n"
                    "会写入共享事实：合规快照、目标渠道报价、独立站锚点价/底价、目标与底线净利率、"
                    "语言与市场打法，供本地化、合规官、询盘官与记忆官复用。"
                ),
                phase=WorkflowPhase.radar,
            ),
        )

        # 1) 合规规则检索（产品上下文会触发电子/电池/无线等跨品类轨道）
        compliance_event, compliance_detail = await self.call_tool(
            "lookup_compliance_rules",
            {
                "target_country": request.target_country,
                "category": runtime.category,
                "product_context": product_context,
            },
            message=(
                f"调用合规规则库：{request.target_country} · {runtime.category} · "
                f"产品特征上下文 {clip_text(product_context, 80)}"
            ),
            phase=WorkflowPhase.radar,
        )
        yield ("agent_event", compliance_event)
        if not compliance_detail.success:
            raise RuntimeError(f"合规规则检索失败：{compliance_detail.error}")
        compliance = compliance_detail.result

        # 2) 目标渠道报价与独立站价格带，全部来自确定性计算器
        quote_calls: list[tuple[str, dict[str, Any]]] = [
            (
                "目标渠道报价",
                _quote_args(
                    cost_cny=request.cost_cny,
                    weight_kg=request.weight_kg,
                    target_country=request.target_country,
                    target_channel=runtime.channel,
                    target_margin_rate=target_margin,
                    category=runtime.category,
                    price_includes_vat=runtime.channel != "B2B询盘",
                ),
            ),
            (
                "目标渠道保底价",
                _quote_args(
                    cost_cny=request.cost_cny,
                    weight_kg=request.weight_kg,
                    target_country=request.target_country,
                    target_channel=runtime.channel,
                    target_margin_rate=floor_margin,
                    category=runtime.category,
                    price_includes_vat=runtime.channel != "B2B询盘",
                ),
            ),
        ]
        results: list[dict[str, Any]] = []
        for label, arguments in quote_calls:
            event, detail = await self.call_tool(
                "calculate_cross_border_quote",
                arguments,
                message=(
                    f"确定性报价 · {label}：渠道 {arguments['target_channel']}，"
                    f"目标净利率 {fmt_pct(arguments['target_margin_rate'])}，品类 {runtime.category}"
                ),
                phase=WorkflowPhase.radar,
            )
            yield ("agent_event", event)
            if not detail.success:
                raise RuntimeError(f"贸易计算器执行失败：{detail.error}")
            results.append(detail.result)

        primary_quote, primary_floor = results

        if runtime.channel == "独立站":
            retail_anchor, retail_floor = primary_quote, primary_floor
        else:
            retail_anchor = None
            retail_floor = None
            for label, margin, slot in (
                ("独立站目标零售价", target_margin, "anchor"),
                ("独立站保底零售价", floor_margin, "floor"),
            ):
                event, detail = await self.call_tool(
                    "calculate_cross_border_quote",
                    _quote_args(
                        cost_cny=request.cost_cny,
                        weight_kg=request.weight_kg,
                        target_country=request.target_country,
                        target_channel="独立站",
                        target_margin_rate=margin,
                        category=runtime.category,
                        price_includes_vat=True,
                    ),
                    message=f"确定性报价 · {label}：独立站，目标净利率 {fmt_pct(margin)}",
                    phase=WorkflowPhase.radar,
                )
                yield ("agent_event", event)
                if not detail.success:
                    raise RuntimeError(f"贸易计算器执行失败：{detail.error}")
                if slot == "anchor":
                    retail_anchor = detail.result
                else:
                    retail_floor = detail.result
            assert retail_anchor is not None and retail_floor is not None

        currency = str(retail_anchor["market"]["currency"])
        anchor_price = float(retail_anchor["pricing"]["unit_price_foreign"])
        floor_price = float(retail_floor["pricing"]["unit_price_foreign"])
        anchor_margin = float(retail_anchor["revenue_and_fees"]["net_margin_rate"])
        floor_margin_actual = float(retail_floor["revenue_and_fees"]["net_margin_rate"])
        break_even_price = float(retail_anchor["break_even"]["unit_price_foreign"])

        # 3) 把确定性事实写入共享 runtime，后续 Agent 只能复用不能另算
        runtime.facts.update(
            {
                "language": language,
                "market_playbook": playbook,
                "category_persona": persona,
                "compliance_snapshot": compliance,
                "primary_quote": primary_quote,
                "primary_floor": primary_floor,
                "retail_anchor": retail_anchor,
                "retail_floor": retail_floor,
                "target_margin": target_margin,
                "floor_margin": floor_margin,
                "price_band": {
                    "currency": currency,
                    "low": floor_price,
                    "high": anchor_price,
                    "recommended": anchor_price,
                    "break_even": break_even_price,
                    "floor_margin": floor_margin_actual,
                    "anchor_margin": anchor_margin,
                },
                "memory_context": memory_context,
                "memory_stats": memory_stats,
                "business_tips": get_business_tips(request.target_country),
                "category_demand_note": _CATEGORY_DEMAND_NOTES.get(
                    runtime.category, _CATEGORY_DEMAND_NOTES["general"]
                ),
            }
        )

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"市场雷达已完成检索与计算。目标国：{request.target_country}，渠道：{runtime.channel}。\n"
                    f"主要合规项：{', '.join(item['code'] for item in compliance.get('requirements', [])[:8])}。\n"
                    f"独立站参考价格带：{fmt_foreign(floor_price, currency)} – {fmt_foreign(anchor_price, currency)}；"
                    f"保本价 {fmt_foreign(break_even_price, currency)}；"
                    f"目标净利率 {fmt_pct(target_margin)} / 底线 {fmt_pct(floor_margin)}。\n"
                    "请用 4 句话总结市场判断，并说明为什么这个价格带与利润底线可以交给本地化与询盘 Agent 使用。"
                ),
                sandbox_text=(
                    f"判断一：{playbook.get('market_note', '')}\n"
                    f"判断二：{request.target_country} 的 {runtime.category} 品类被工具标记为 "
                    f"{', '.join(compliance.get('applicable_categories', [])) or runtime.category}，"
                    f"并识别到产品特征 {', '.join(compliance.get('product_flags', [])) or '无'}；"
                    f"合规清单共 {len(compliance.get('requirements', []))} 项、必填披露 "
                    f"{len(compliance.get('required_disclosures', []))} 项，已作为后续本地化与复核的唯一依据。\n"
                    f"判断三：独立站建议挂牌 {fmt_foreign(anchor_price, currency)}（目标净利 {fmt_pct(anchor_margin)}），"
                    f"促销底线不低于 {fmt_foreign(floor_price, currency)}（底线净利 {fmt_pct(floor_margin_actual)}），"
                    f"保本价 {fmt_foreign(break_even_price, currency)}；价格带不是抓取的竞品价，"
                    "而是可追溯到 FOB/CIF、头程、关税、平台费、支付费与营销预留的反推结果。\n"
                    f"判断四：后续本地化页面以 {fmt_foreign(anchor_price, currency)} 为价格锚点并植入完整披露；"
                    f"询盘 Agent 以目标净利率 {fmt_pct(target_margin)} 做 100/500/1000 件阶梯报价，"
                    f"任何低于保底价的还盘都应触发风险提示。"
                ),
                phase=WorkflowPhase.radar,
            ),
        )

        artifact = self.build_artifact(
            artifact_id="market_radar",
            artifact_type=ArtifactType.market_radar,
            title=f"市场雷达 · {request.target_country} · {request.product_name}",
            fmt=ArtifactFormat.markdown,
            content=self._render_report(
                target_margin=target_margin,
                floor_margin=floor_margin,
                playbook=playbook,
                persona=persona,
                compliance=compliance,
                primary_quote=primary_quote,
                primary_floor=primary_floor,
                retail_anchor=retail_anchor,
                retail_floor=retail_floor,
                memory_context=memory_context,
            ),
        )
        async for item in self.publish_artifact(
            artifact,
            phase=WorkflowPhase.radar,
            message=(
                f"《市场雷达》已生成：{request.target_country}合规要求 {len(compliance.get('requirements', []))} 项，"
                f"独立站价格带 {fmt_foreign(floor_price, currency)}–{fmt_foreign(anchor_price, currency)}，"
                f"建议净利底线 {fmt_pct(floor_margin)}。"
            ),
        ):
            yield item

    # ------------------------------------------------------------------
    # 报告渲染
    # ------------------------------------------------------------------
    def _render_report(
        self,
        *,
        target_margin: float,
        floor_margin: float,
        playbook: dict[str, Any],
        persona: dict[str, str],
        compliance: dict[str, Any],
        primary_quote: dict[str, Any],
        primary_floor: dict[str, Any],
        retail_anchor: dict[str, Any],
        retail_floor: dict[str, Any],
        memory_context: str,
    ) -> str:
        request = self.runtime.request
        currency = str(retail_anchor["market"]["currency"])
        anchor_price = float(retail_anchor["pricing"]["unit_price_foreign"])
        floor_price = float(retail_floor["pricing"]["unit_price_foreign"])
        break_even = float(retail_anchor["break_even"]["unit_price_foreign"])
        anchor_margin = float(retail_anchor["revenue_and_fees"]["net_margin_rate"])
        floor_margin_actual = float(retail_floor["revenue_and_fees"]["net_margin_rate"])
        payout = primary_quote["revenue_and_fees"]["fee_profile"]["payment_provider"]

        critical_count = sum(
            1 for item in compliance.get("requirements", []) if item.get("severity") == "critical"
        )
        high_count = sum(
            1 for item in compliance.get("requirements", []) if item.get("severity") == "high"
        )
        language = language_for_country(request.target_country)
        shipping = retail_anchor["market"]["shipping"]
        trade_items = (retail_anchor.get("trade_terms") or {}).get("items") or []
        trade_by_code = {str(item.get("code")): item for item in trade_items}
        sensitivity = retail_anchor.get("sensitivity") or {}
        sensitivity_lookup = {
            (str(item.get("driver")), str(item.get("shock"))): item
            for item in (sensitivity.get("scenarios") or [])
        }
        freight_up = sensitivity_lookup.get(("Freight", "+10%"), {})
        fx_down = sensitivity_lookup.get(("FX", "-3%"), {})
        stress_case = sensitivity_lookup.get(("Stress", "FX -3% / Freight +10%"), {})
        cushion = anchor_price - break_even
        cushion_rate = (cushion / anchor_price * 100) if anchor_price else 0.0
        net_profit_anchor = float(retail_anchor["revenue_and_fees"].get("net_profit_cny") or 0)
        net_revenue_anchor = float(retail_anchor["revenue_and_fees"].get("net_revenue_cny") or 0)
        freight_share = (
            float(shipping.get("estimated_freight_cny") or 0) / net_revenue_anchor * 100
            if net_revenue_anchor
            else 0.0
        )
        billing_basis_label = "体积重" if shipping.get("billing_basis") == "volumetric" else "实重"
        buyer_segments = _BUYER_SEGMENTS_BY_CHANNEL.get(
            self.runtime.channel, _BUYER_SEGMENTS_BY_CHANNEL["独立站"]
        )
        category_note = _CATEGORY_DEMAND_NOTES.get(self.runtime.category, _CATEGORY_DEMAND_NOTES["general"])
        business_tips = get_business_tips(request.target_country)
        opportunity_rows = [
            (
                "价格空间",
                f"建议挂牌 {fmt_foreign(anchor_price, currency)} / 保本 {fmt_foreign(break_even, currency)} / "
                f"缓冲 {fmt_foreign(cushion, currency)}（占锚点 {cushion_rate:.1f}%）",
                "先用锚点验证接受度；促销/还盘不得跌破底线",
            ),
            (
                "单件利润",
                f"净利 {fmt_cny(net_profit_anchor)}/件；净利率 {fmt_pct(anchor_margin)}（目标 {fmt_pct(target_margin)}）",
                "把真实退货、拒付、营销与尾程替换后再判断是否放量",
            ),
            (
                "物流结构",
                f"实重 {float(shipping.get('gross_weight_kg') or 0):g}kg / 体积重 {float(shipping.get('volumetric_weight_kg') or 0):g}kg / "
                f"计费重 {float(shipping.get('chargeable_weight_kg') or 0):g}kg（{billing_basis_label}）；"
                f"国际运费占净收入 {freight_share:.1f}%",
                f"运费 +10% → 净利率 {fmt_pct(freight_up.get('net_margin_rate'))}；"
                f"汇率 -3% → {fmt_pct(fx_down.get('net_margin_rate'))}；"
                f"组合压力 → {fmt_pct(stress_case.get('net_margin_rate'))}",
            ),
            (
                "合规门槛",
                f"{critical_count} 项关键 + {high_count} 项高风险；{len(compliance.get('required_disclosures') or [])} 项页面必填披露",
                "先把红线变成页面可见披露与可验证说明，再投放与报价",
            ),
            (
                "验证重点",
                category_note,
                "用真实询盘、退货、回款与素材数据校准，不引用无法追溯的外部规模数字",
            ),
        ]
        buyer_segment_rows = [
            (
                str(item.get("priority", "")),
                item.get("segment", ""),
                item.get("needs", ""),
                item.get("qualification", ""),
            )
            for item in buyer_segments
        ]
        first_order_rows = [
            (
                "第 1 周",
                "小批量上架与合规打底",
                f"用 {fmt_foreign(anchor_price, currency)} 锚点上线本地化页；补齐 {len(compliance.get('required_disclosures') or [])} 项必填披露；"
                "准备 3 条场景素材与 FAQ 证据",
                "拿到首批真实询盘/试订单，并记录价格异议与页面问题",
            ),
            (
                "第 2 周",
                "询盘与试单",
                "按买家画像优先接触 5–10 家目标买家；用同一报价工具发送 100/500/1000 阶梯；收集样品、认证与包装要求",
                "至少形成 1 个可继续推进的询盘或试单；不以未验证的“行业均值”作承诺",
            ),
            (
                "第 3 周",
                "还盘与成本复核",
                f"对目标价/压价统一用工具反推；低于 {fmt_pct(floor_margin)} 底线不接；复盘退货、物流、支付与交期反馈",
                "还盘后净利率 ≥ 底线；退货/拒付/尾程假设得到真实数据校准",
            ),
            (
                "第 4 周",
                "小批量放大或停止",
                "用真实获客成本、退货率、回款与交期数据复盘；达到门槛才追加库存，未达标回到素材、选品或报价",
                "不把一次性试单当稳定需求；形成下一轮记忆与报价底稿",
            ),
        ]

        lines: list[str] = [
            f"# 市场雷达 · {request.target_country} · {request.product_name}",
            "",
            f"> 目标渠道：**{self.runtime.channel}** ｜ 品类：**{self.runtime.category}** ｜ "
            f"目标语言：`{language}` ｜ 目标净利率 {fmt_pct(target_margin)} ｜ 利润底线 {fmt_pct(floor_margin)}",
            "> 竞品/价格带与合规清单均来自本轮确定性工具结果；未编造外部抓取数据。",
            "",
            "## 1. 目标市场画像",
            "",
            f"- **目标市场**：{request.target_country}（市场组：{compliance.get('market_group', '—')}；"
            f"市场组用于规则检索）",
            f"- **目标人群**：{persona['persona']}",
            f"- **核心痛点**：{persona['pain']}",
            f"- **本地化钩子**：{persona['hook']}",
            f"- **市场判断**：{playbook.get('market_note', '')}",
            f"- **内容角度**：{playbook.get('content_angle', '')}",
            f"- **首单动作**：{'；'.join(playbook.get('entry_moves', []))}",
            f"- **语言与版式**：{language}（本地货币 {currency}）",
            "",
            "### 1.1 切入机会雷达",
            "",
            "| 维度 | 确定性事实 | 机会判断 |",
            "|---|---|---|",
            *[
                f"| {title} | {fact} | {judgement} |"
                for title, fact, judgement in opportunity_rows
            ],
            "",
            f"- **优先机会**：{persona['hook']}。先以 {fmt_foreign(anchor_price, currency)} 锚点验证价格接受度，"
            "再根据真实退货、回款与询盘数据决定加购与放量。",
            f"- **本轮验证假设**：{category_note}",
            "",
            "### 1.2 潜在买家画像与首轮验证",
            "",
            "| 优先级 | 潜在买家 / 渠道 | 他们在意什么 | 首轮验证动作 |",
            "|---|---|---|---|",
            *[
                f"| {priority} | {segment} | {needs} | {qualification} |"
                for priority, segment, needs, qualification in buyer_segment_rows
            ],
            "",
            "> 以上为按目标渠道拆分的可验证假设，不是外部抓取的市场规模数据；"
            "首轮动作以真实询盘、试单和售后数据为准。",
            "",
            "### 1.3 跨文化商务沟通提示",
            "",
            "| 环节 | 建议动作 |",
            "|---|---|",
            *[f"| {_md_cell(item.get('topic', ''))} | {_md_cell(item.get('tip', ''))} |" for item in business_tips],
            "",
            "> 沟通提示是演示型经验清单，帮助新手减少“语言对了但节奏不对”的失误；"
            "不替代当地法律、税务或商会意见。",
            "",
            "### 从长期记忆继承的经验",
            "",
            f"{memory_context}",
            "",
            "### 产品特征与适用轨道",
            "",
            f"- 产品上下文：{clip_text(self.runtime.product_context, 220)}",
            f"- 识别标签：{', '.join(compliance.get('product_flags', [])) or '未识别到特定标签'}",
            f"- 适用品类轨道：{', '.join(compliance.get('applicable_categories', [])) or self.runtime.category}",
            f"- 本地化文化提示：{compliance.get('cultural_guide', '—')}",
            "",
            "## 2. 核心合规清单",
            "",
            f"共检索到 **{len(compliance.get('requirements', []))}** 项要求，"
            f"其中关键 {critical_count} 项、高风险 {high_count} 项；"
            f"页面必须披露 **{len(compliance.get('required_disclosures', []))}** 项。",
            "",
        ]

        requirements = compliance.get("requirements", [])
        ordered = sorted(
            requirements,
            key=lambda item: {"critical": 0, "high": 1, "medium": 2, "low": 3}.get(
                item.get("severity", ""), 9
            ),
        )
        red_lines = [
            f"- **{item.get('title', '')}**（{_SEVERITY_LABELS.get(item.get('severity', ''), item.get('severity', ''))}，"
            f"`{item.get('code', '')}`）：{clip_text(item.get('required_action', ''), 170)}"
            for item in ordered
            if item.get("severity") in {"critical", "high"}
        ]
        if red_lines:
            lines.extend(
                [
                    "### 本轮关键合规红线（先解决，再放量）",
                    "",
                    *red_lines[:8],
                    "",
                    "> 以上红线的完整适用条件与依据见下方逐项清单；"
                    "页面必须披露项与合规官复核结果才是上线前的最终闸门。",
                    "",
                ]
            )
        for index, item in enumerate(ordered, start=1):
            severity = _SEVERITY_LABELS.get(item.get("severity", ""), item.get("severity", ""))
            lines.extend(
                [
                    f"**{index}. {item.get('title', '')}**（{severity}）`{item.get('code', '')}`",
                    f"- 适用：{item.get('scope', '')}",
                    f"- 动作：{clip_text(item.get('required_action', ''), 220)}",
                    f"- 依据：{item.get('source', '')}",
                    "",
                ]
            )

        disclosures = compliance.get("required_disclosures", [])
        if disclosures:
            lines.append("### 必须披露清单（本地化与复核共用）")
            lines.append("")
            for item in disclosures:
                lines.append(
                    f"- [ ] **{item.get('label', '')}**（{_SEVERITY_LABELS.get(item.get('severity', ''), '')}）"
                    f" — {clip_text(item.get('description', ''), 160)}；依据：{item.get('source', '') or '—'}"
                )
            lines.append("")
        else:
            lines.append("本轮没有额外必填的页面披露项。")
            lines.append("")

        lines.extend(
            [
                "### 平台广告 / 内容审核关注点（与法规并行）",
                "",
                "| 主题 | 常见平台 | 审核关注点 | 预防动作 |",
                "|---|---|---|---|",
                *[
                    f"| {_md_cell(item.get('theme', ''))} | {_md_cell(item.get('platforms', ''))} | "
                    f"{_md_cell(item.get('check', ''))} | {_md_cell(item.get('action', ''))} |"
                    for item in PLATFORM_REVIEW_GUIDE
                ],
                "",
                "> 平台审核通过 ≠ 法规合规；平台政策以官方最新版本为准。"
                "本表是投放前的自查提示，不替代平台审核、律师或目标市场专业意见。",
                "",
            ]
        )

        primary_channel = self.runtime.channel

        def _quote_row(label: str, result: dict[str, Any], mode: str) -> str:
            if mode == "retail":
                price = fmt_foreign(result["pricing"]["unit_price_foreign"], currency)
                margin = fmt_pct(result["revenue_and_fees"]["net_margin_rate"])
                fob = fmt_foreign(result["quotes"]["fob_unit"], currency)
                cif = fmt_foreign(result["quotes"]["cif_unit"], currency)
                return (
                    f"| {label} | 独立站 | {price} | {fob} | {cif} | {margin} |"
                )
            fob = fmt_foreign(result["quotes"]["fob_unit"], currency)
            cif = fmt_foreign(result["quotes"]["cif_unit"], currency)
            margin = fmt_pct(result["revenue_and_fees"]["net_margin_rate"])
            return (
                f"| {label} | {primary_channel} | {cif} | {fob} | {cif} | {margin} |"
            )

        lines.extend(
            [
                "## 3. 竞品 / 价格带分析",
                "",
                f"由于本轮没有外部竞品抓取工具，这里的“竞品价格带”是**可审计的成本反推参考带**："
                f"由出厂成本 ¥{request.cost_cny}/件、实重 {float(shipping.get('gross_weight_kg') or 0):g}kg / "
                f"计费重 {float(shipping.get('chargeable_weight_kg') or 0):g}kg、头程运费、"
                f"预估关税、平台/支付费率（支付通道 {payout}）与目标净利率反推。",
                "",
                "| 方案 | 渠道 | 参考售价/报价 | FOB 参考 | CIF 参考 | 净利率 |",
                "|---|---|---:|---:|---:|---:|",
                _quote_row(f"建议挂牌（目标净利 {fmt_pct(target_margin)}）", retail_anchor, "retail"),
                _quote_row(f"促销底线（净利 {fmt_pct(floor_margin)}）", retail_floor, "retail"),
                _quote_row("目标渠道目标方案", primary_quote, "primary"),
                _quote_row("目标渠道保底方案", primary_floor, "primary"),
                "",
                f"- **价格带（独立站）**：{fmt_foreign(floor_price, currency)} – {fmt_foreign(anchor_price, currency)}；"
                f"建议挂牌价 **{fmt_foreign(anchor_price, currency)}**。",
                f"- **保本价**：{fmt_foreign(break_even, currency)}（低于该价格接单将侵蚀利润）。",
                f"- **目标渠道（{primary_channel}）**："
                f"FOB {fmt_foreign(primary_quote['quotes']['fob_unit'], currency)} / "
                f"CIF {fmt_foreign(primary_quote['quotes']['cif_unit'], currency)}；"
                f"目标净利率 {fmt_pct(primary_quote['revenue_and_fees']['net_margin_rate'])}。",
                f"- **支付通道**：{payout}；平台费率 "
                f"{fmt_pct(retail_anchor['revenue_and_fees']['fee_profile']['platform_rate'])}，"
                f"支付费率 {fmt_pct(retail_anchor['revenue_and_fees']['fee_profile']['payment_rate'])}，"
                f"营销预留 {fmt_pct(retail_anchor['revenue_and_fees']['fee_profile']['marketing_rate'])}。",
                "",
                "### 3.1 计费重与贸易术语",
                "",
                f"- **计费重**：实重 {float(shipping.get('gross_weight_kg') or 0):g}kg；"
                f"体积重 {float(shipping.get('volumetric_weight_kg') or 0):g}kg；"
                f"计费重 **{float(shipping.get('chargeable_weight_kg') or 0):g}kg**（按 {billing_basis_label} 判定，0.5kg 向上进位）。"
                f"估算箱规 {shipping.get('estimated_package_dimensions_cm') or '—'} cm；"
                f"国际运费占净收入 **{freight_share:.1f}%**。",
                f"- **独立站参考口径的贸易术语**："
                f"EXW {fmt_foreign(trade_by_code.get('EXW', {}).get('unit_foreign', 0), currency)} → "
                f"FOB {fmt_foreign(trade_by_code.get('FOB', {}).get('unit_foreign', 0), currency)} → "
                f"CIF 目的港 {fmt_foreign(trade_by_code.get('CIF', {}).get('unit_foreign', 0), currency)} → "
                f"到门参考 {fmt_foreign(trade_by_code.get('DOOR', {}).get('unit_foreign', 0), currency)}。",
                "- 到门参考 = CIF + 预估进口关税 + 尾程 + 清关系数（到岸税基 × 1.0%），不含进口 VAT/GST，"
                "不是正式 DDP 报价；EXW/FOB 等口径只用于买家对比，不替代主报价。",
                f"- **目标渠道（{primary_channel}）报价**：贸易术语 "
                f"{primary_quote['quotes'].get('incoterm') or '—'}；"
                f"FOB {fmt_foreign(primary_quote['quotes']['fob_unit'], currency)} / "
                f"CIF {fmt_foreign(primary_quote['quotes']['cif_unit'], currency)} / "
                f"到门参考 {fmt_foreign(primary_quote['quotes'].get('door_reference_unit') or 0, currency)}。",
                "",
                "### 3.2 汇率 / 运费敏感性（独立站锚点，外币报价不变）",
                "",
                "| 变量 | 冲击 | 情景 | 净利率 | 变动 |",
                "|---|---|---|---:|---:|",
                *[
                    f"| {item.get('driver', '')} | {item.get('shock', '')} | {item.get('description', '')} | "
                    f"{fmt_pct(item.get('net_margin_rate', 0))} | {float(item.get('delta_margin_pp') or 0):+.2f} pp |"
                    for item in (sensitivity.get("scenarios") or [])
                ],
                "",
                f"- {sensitivity.get('basis', '')}",
                f"- {sensitivity.get('note', '')}",
                "",
                "## 4. 建议利润底线",
                "",
                f"- **建议利润底线：{fmt_pct(floor_margin)} 净利率**；独立站底价 "
                f"**{fmt_foreign(floor_price, currency)}**（底线净利 {fmt_pct(floor_margin_actual)}）。",
                f"- **目标利润**：{fmt_pct(target_margin)} 净利率；独立站目标挂牌价 "
                f"**{fmt_foreign(anchor_price, currency)}**（目标净利 {fmt_pct(anchor_margin)}）。",
                f"- **执行纪律**：{self.runtime.memory.snapshot().get('market_preferences', {}).get('pricing_policy', {}).get('cutoff_rule', '')}",
                f"- **报价红线**：促销/谈判不得低于 {fmt_foreign(floor_price, currency)}；"
                f"若买家目标价低于底价，必须触发还盘而不是直接让价。",
                f"- **风险提示**：{clip_text((retail_anchor.get('assumptions') or [''])[0], 180)}",
                "",
                "## 5. 首单 30 天打法建议",
                "",
                "| 时间 | 目标 | 动作 | 成功门槛 |",
                "|---|---|---|---|",
                *[
                    f"| {week} | {goal} | {action} | {gate} |"
                    for week, goal, action, gate in first_order_rows
                ],
                "",
                "**验证门槛（用真实数据替换，不引用无法追溯的外部基准）**：",
                "",
                "- 可承受获客成本 CAC ≤ 单件净利 × 安全系数（建议先取 0.5–0.7，由现金流决定）；"
                "投放前先确认落地页、报价与售后边界。",
                "- 退货、拒付与尾程计入后，净利率仍 ≥ 底线；低于底线时先改素材、报价、包装或渠道，不盲目放量。",
                "- B2B 试单：主体核验通过 + 30% T/T 定金到账后再锁排产；首次合作不接受 OA、赊账或货到付款。",
                "- 首单结束后把实际退货率、获客成本、交期、询盘异议与回款记录写回长期记忆，再决定是否扩量。",
                "",
                "**不建议在首单做**：未验证素材就大额投放；为了抢单突破底线；把一次性试单当稳定需求；"
                "在证书/测试未到位时承诺合规或医疗/环保功效。",
                "",
                "## 6. 交给后续 Agent 的确定性事实",
                "",
                f"- 合规快照：{len(requirements)} 项要求、{len(disclosures)} 项必填披露；"
                f"关键项 {critical_count} 项。",
                f"- 独立站价格锚点：{fmt_foreign(anchor_price, currency)}；保底价：{fmt_foreign(floor_price, currency)}。",
                f"- 目标渠道报价：FOB {fmt_foreign(primary_quote['quotes']['fob_unit'], currency)} / "
                f"CIF {fmt_foreign(primary_quote['quotes']['cif_unit'], currency)}。",
                f"- 单位经济：出厂成本 {fmt_cny(request.cost_cny)}，建议零售净利 {fmt_cny(retail_anchor['revenue_and_fees']['net_profit_cny'])}/件。",
                f"- 计费重：实重 {float(shipping.get('gross_weight_kg') or 0):g}kg / "
                f"体积重 {float(shipping.get('volumetric_weight_kg') or 0):g}kg / "
                f"计费重 **{float(shipping.get('chargeable_weight_kg') or 0):g}kg**（{billing_basis_label}）；"
                f"估算箱规 {shipping.get('estimated_package_dimensions_cm') or '—'} cm。",
                f"- 贸易术语：EXW {fmt_foreign(trade_by_code.get('EXW', {}).get('unit_foreign', 0), currency)} / "
                f"FOB {fmt_foreign(trade_by_code.get('FOB', {}).get('unit_foreign', 0), currency)} / "
                f"CIF 目的港 {fmt_foreign(trade_by_code.get('CIF', {}).get('unit_foreign', 0), currency)} / "
                f"到门参考 {fmt_foreign(trade_by_code.get('DOOR', {}).get('unit_foreign', 0), currency)}。",
                f"- 敏感性：运费 +10% → 净利率 {fmt_pct(freight_up.get('net_margin_rate'))}；"
                f"汇率 -3% → {fmt_pct(fx_down.get('net_margin_rate'))}；"
                f"组合压力 → {fmt_pct(stress_case.get('net_margin_rate'))}。",
                f"- 优先买家画像：{buyer_segments[0].get('segment', '')}；"
                f"首轮验证动作见 1.2。",
                "",
                "> 说明：以上为演示型确定性估算，正式首单前须以货代、海关、收单机构与供应商最新报价复核。",
                "",
            ]
        )
        return "\n".join(lines).strip() + "\n"
