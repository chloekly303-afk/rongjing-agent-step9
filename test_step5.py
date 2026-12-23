#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 5 深度优化验收脚本。

覆盖：
1. 报价计算器：体积重/计费重、EXW/FOB/CIF/到门参考、单位成本拆解、汇率/运费敏感性；
2. 询盘解析：价格、MOQ、认证、交期、付款、贸易术语、联系人；
3. 场景 A/B 全流程：新报价单、独立站质量区与本地询盘表单、营销包修订对照/多语种卖点、
   市场雷达机会与买家画像、记忆复盘的新增字段与标签；
4. 自定义买手询盘（目标价 + 账期 + DDP + 样品）的边界路径；
5. 合规官产品×国家专项审查、定位上下文与保留并强化的话术。
6. 营销包 v2 新增：5 平台社媒、4 渠道短视频、关键词词库、冷启动触达/开发信、平台广告审核；
7. 每条踩坑/策略的 reuse_advice、个人化双语邮件（称谓/条款/交期/合规/行动/落款）；
8. 跨市场与新品端到端：法国美妆（fr）与日本电子（ja）完整五类产物/报价/记忆。

默认自行启动临时 uvicorn 与临时记忆文件，不会污染真实记忆库。

用法：
    .\\.venv\\Scripts\\python.exe test_step5.py
    .\\.venv\\Scripts\\python.exe test_step5.py --timeout 180 --report step5_report.json
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import httpx

from backend.agents.common import get_business_tips
from backend.agents.i18n import build_quality_items
from backend.agents.inquiry_closer import (
    _build_follow_up_plan,
    _extract_certifications,
    _extract_contact,
    _extract_lead_time,
    _extract_moq,
    _extract_payment_mentions,
    _extract_target_price,
    _extract_trade_term,
    _find_tier_numbers,
)
from backend.tools.trade_calculator import calculate_cross_border_quote
from test_pipeline import CheckBook, read_sse_workflow, wait_for_health
from test_step4 import (
    ROOT,
    SCENARIO_A_PAYLOAD,
    SCENARIO_B_PAYLOAD,
    SEED_PATH,
    _agent_events,
    _artifact_map,
    _completion_of,
    _start_server,
    _stop_server,
)


def _assert_calculator(checks: CheckBook) -> None:
    print("\n" + "=" * 78)
    print("计算器 · 体积重 / 贸易术语 / 成本拆解 / 敏感性")
    print("=" * 78)
    a = calculate_cross_border_quote(
        cost_cny=45,
        weight_kg=0.45,
        target_country="德国",
        target_channel="独立站",
        target_margin_rate=0.3,
        category="outdoor",
        quantity=1,
        price_includes_vat=True,
    )
    b = calculate_cross_border_quote(
        cost_cny=110,
        weight_kg=1.35,
        target_country="美国",
        target_channel="独立站",
        target_margin_rate=0.3,
        category="pet",
        quantity=1,
        price_includes_vat=True,
    )
    checks.check(abs(a["pricing"]["unit_price_foreign"] - 50.57) < 0.02, "计算器 · A 独立站锚点保持 EUR 50.57", str(a["pricing"]["unit_price_foreign"]))
    checks.check(abs(b["pricing"]["unit_price_foreign"] - 82.41) < 0.02, "计算器 · B 独立站锚点按体积重升为 USD 82.41", str(b["pricing"]["unit_price_foreign"]))

    a_ship = a["market"]["shipping"]
    checks.check(
        abs(a_ship["volumetric_weight_kg"] - 0.469) < 0.01
        and a_ship["chargeable_weight_kg"] == 0.5
        and a_ship["billing_basis"] == "volumetric"
        and a_ship["package_source"] == "category_factor",
        "计算器 · A 体积重 0.469kg → 计费重 0.5kg（户外系数 1.05）",
        str(a_ship),
    )
    b_ship = b["market"]["shipping"]
    checks.check(
        abs(b_ship["volumetric_weight_kg"] - 2.157) < 0.01
        and b_ship["chargeable_weight_kg"] == 2.5
        and b_ship["billing_basis"] == "volumetric"
        and b_ship["estimated_freight_cny"] == 163.0,
        "计算器 · B 体积重 2.157kg → 计费重 2.5kg，运费 ¥163（宠物系数 1.6）",
        str(b_ship),
    )
    codes = [item["code"] for item in a["trade_terms"]["items"]]
    checks.check(codes == ["EXW", "FOB", "CIF", "DOOR"], "计算器 · 贸易术语顺序为 EXW/FOB/CIF/到门参考", str(codes))
    a_terms = {item["code"]: item for item in a["trade_terms"]["items"]}
    checks.check(
        a_terms["EXW"]["unit_foreign"] < a_terms["FOB"]["unit_foreign"] < a_terms["CIF"]["unit_foreign"] < a_terms["DOOR"]["unit_foreign"],
        "计算器 · A 四档贸易术语严格递增",
        str({key: a_terms[key]["unit_foreign"] for key in a_terms}),
    )
    checks.check(
        a["trade_terms"]["items"][2]["is_quoted_term"] is False
        and a["trade_terms"]["scope"] == "reference_wholesale",
        "计算器 · 独立站 DTC 的贸易术语为参考口径，不伪装成主报价术语",
    )
    b_terms = {item["code"]: item for item in b["trade_terms"]["items"]}
    checks.check(
        b_terms["EXW"]["unit_foreign"] == 18.4
        and b_terms["FOB"]["unit_foreign"] == 19.39
        and b_terms["CIF"]["unit_foreign"] == 42.46
        and b_terms["DOOR"]["unit_foreign"] == 48.54,
        "计算器 · B 贸易术语参考 18.40 / 19.39 / 42.46 / 48.54 USD",
        str({key: b_terms[key]["unit_foreign"] for key in b_terms}),
    )
    stack = b["unit_cost_stack"]
    checks.check(
        stack["reconciles"] is True and abs(stack["net_revenue_cny"] - 82.41 * 7.1) < 0.02,
        "计算器 · B 单位成本拆解与净收入（US$82.41 × 7.10 ≈ ¥585.11）对账一致",
        str(stack.get("net_revenue_cny")),
    )
    checks.check(
        any(item["key"] == "international_freight" and item["amount_cny"] == 163.0 for item in stack["items"]),
        "计算器 · 拆解表明确列出国际运费 ¥163",
    )
    scenarios = b["sensitivity"]["scenarios"]
    lookup = {(item["driver"], item["shock"]): item for item in scenarios}
    checks.check(len(scenarios) == 5 and ("Stress", "FX -3% / Freight +10%") in lookup, "计算器 · 敏感性含 5 个情景与组合压力")
    checks.check(
        lookup[("Freight", "+10%")]["net_margin_rate"] < 0.3
        and lookup[("Freight", "+10%")]["delta_margin_pp"] < 0,
        "计算器 · 运费 +10% 会压缩零售净利，并给出 pp 变动",
        str(lookup[("Freight", "+10%")]),
    )
    checks.check(
        lookup[("FX", "-3%")]["net_margin_rate"] < 0.3,
        "计算器 · 人民币升值 3% 会压缩外币报价下的净利率",
    )
    fob = calculate_cross_border_quote(
        cost_cny=110,
        weight_kg=1.35,
        target_country="美国",
        target_channel="B2B询盘",
        target_margin_rate=0.3,
        category="pet",
        quantity=100,
        quote_term="FOB",
        quantity_tiers=[100, 500, 1000],
    )
    fob_lookup = {(item["driver"], item["shock"]): item for item in fob["sensitivity"]["scenarios"]}
    checks.check(
        abs(fob_lookup[("Freight", "+10%")]["delta_margin_pp"]) < 1e-9
        and abs(fob_lookup[("Freight", "-10%")]["delta_margin_pp"]) < 1e-9,
        "计算器 · B2B FOB 下海运费由买方承担，卖方净利率对运费不敏感",
    )
    tier100 = fob["tiered_quotes"][0]
    checks.check(
        tier100["quantity"] == 100
        and tier100["chargeable_weight_kg"] == 2.5
        and tier100["unit_cost_stack"]["reconciles"] is True
        and "sensitivity" in tier100,
        "计算器 · 100 件阶梯行携带计费重、成本拆解与敏感性",
    )
    custom = calculate_cross_border_quote(
        cost_cny=110,
        weight_kg=1.35,
        target_country="美国",
        target_channel="独立站",
        target_margin_rate=0.3,
        category="pet",
        package_dimensions_cm=[30, 20, 15],
    )
    custom_ship = custom["market"]["shipping"]
    checks.check(
        custom_ship["package_source"] == "provided"
        and custom_ship["packaging_factor"] is None
        and abs(custom_ship["volumetric_weight_kg"] - 1.5) < 1e-9
        and custom_ship["chargeable_weight_kg"] == 1.5,
        "计算器 · 可传入实际箱规覆盖品类系数（30×20×15 → 体积重 1.5kg）",
        str(custom_ship),
    )
    try:
        calculate_cross_border_quote(
            cost_cny=110,
            weight_kg=1.35,
            target_country="美国",
            category="pet",
            package_dimensions_cm=[10, 20],
        )
        invalid_ok = False
    except ValueError:
        invalid_ok = True
    checks.check(invalid_ok, "计算器 · 非法箱规返回明确 ValueError，不是静默错算")


def _assert_inquiry_helpers(checks: CheckBook) -> None:
    print("\n" + "=" * 78)
    print("询盘解析 · 目标价 / MOQ / 认证 / 交期 / 付款 / 文化提示")
    print("=" * 78)
    text = """
    Hello,

    We are Harbor & Pine, a pet retailer in the United States. We want to source the Smart Wireless Pet Feeder:
    - MOQ: 300 units; also quote 100, 500 and 1,000 units
    - Target price: USD 50 per unit
    - DDP Los Angeles delivery preferred
    - Lead time: 30 days
    - Payment terms: net 30
    - Please include FCC Part 15 documentation, California Proposition 65 assessment and migration test reports
    - Samples for QA would be appreciated.

    Best regards,
    Jordan Lee
    Harbor & Pine
    """
    tiers = _find_tier_numbers(text)
    checks.check(tiers == [100, 500, 1000], "询盘 · 识别 100/500/1000 三档", str(tiers))
    target = _extract_target_price(text)
    checks.check(
        target is not None and target["value"] == 50 and target["currency"] == "USD",
        "询盘 · 提取目标价 USD 50",
        str(target),
    )
    moq = _extract_moq(text, tiers)
    checks.check(moq["value"] == 300 and moq["explicit"] is True, "询盘 · MOQ 优先取显式 300 而不是最低阶梯", str(moq))
    certs = _extract_certifications(text)
    checks.check("FCC" in certs and "Prop 65" in certs, "询盘 · 识别 FCC 与 Prop 65", str(certs))
    lead = _extract_lead_time(text)
    checks.check(lead["requested"] and lead["value"] == "30 days", "询盘 · 交期 30 days", str(lead))
    payment = _extract_payment_mentions(text)
    checks.check(payment["requested"] and "Net 30" in payment["terms"], "询盘 · 付款方式 Net 30", str(payment))
    term, term_found = _extract_trade_term(text)
    checks.check(term == "DDP" and term_found, "询盘 · 识别买家提及 DDP", f"{term}/{term_found}")
    contact = _extract_contact(text)
    checks.check(
        contact["company_name"] == "Harbor & Pine" and contact["contact_name"] == "Jordan Lee",
        "询盘 · 提取联系人与公司",
        str(contact),
    )
    plan = _build_follow_up_plan(
        risk_label="高",
        requirements={
            "target_price": target,
            "mentions_credit_terms": True,
            "asks_samples": True,
        },
        incoterm="CIF",
        port="Los Angeles",
        target_margin=0.3,
        floor_margin=0.18,
    )
    plan_text = " ".join(item["stage"] + " " + item["action"] for item in plan)
    checks.check("目标价复核" in plan_text and "USD 50" in plan_text, "跟单 · 目标价进入 T+1 复核计划")
    checks.check("风控先行" in plan_text and "前 T/T" in plan_text, "跟单 · 账期信号触发首轮风控动作")
    checks.check("样品" in plan_text and "签样" in plan_text, "跟单 · 样品/签样进入履约计划")
    checks.check("不直接接受目标价" in plan_text or "净利率" in plan_text, "跟单 · 计划明确不使用口头让价")

    de_quality = build_quality_items(
        ["EU_CE_EMC_LVD_ROHS", "EU_RED", "EU_REACH_OUTDOOR", "EU_BATTERIES"],
        "de",
        flags=["battery", "electronics", "outdoor"],
    )
    de_codes = [item["code"] for item in de_quality]
    checks.check(
        de_codes == ["EU_CE_EMC_LVD_ROHS", "EU_REACH_OUTDOOR", "EU_BATTERIES"],
        "质量区 · 无无线模块的德国露营灯不误列 RED",
        str(de_codes),
    )
    de_wireless = build_quality_items(
        ["EU_CE_EMC_LVD_ROHS", "EU_RED", "EU_REACH_OUTDOOR", "EU_BATTERIES"],
        "de",
        flags=["battery", "electronics", "wireless"],
    )
    checks.check("EU_RED" in [item["code"] for item in de_wireless], "质量区 · 带无线模块时才列 RED")
    us_quality = build_quality_items(
        ["US_FCC_PART_15", "US_PET_CONTACT_MATERIALS", "US_CALIFORNIA_PROP65", "US_CPSC_GENERAL_SAFETY", "US_UL_ETL_SAFETY"],
        "en",
    )
    us_codes = [item["code"] for item in us_quality]
    checks.check(
        us_codes == ["US_CPSC_GENERAL_SAFETY", "US_UL_ETL_SAFETY"],
        "质量区 · 不提前替代 FCC / 宠物接触材料 / Prop 65 必填披露",
        str(us_codes),
    )
    checks.check(
        "2–3 个工作日" in " ".join(item["tip"] for item in get_business_tips("德国"))
        and "1–2 个工作日" in " ".join(item["tip"] for item in get_business_tips("美国")),
        "商务提示 · 德国/美国跟进节奏有差异且可解释",
    )


def _check_marketing_extras(
    checks: CheckBook,
    label: str,
    mk: str,
    target_markers: tuple[str, ...],
) -> None:
    checks.check(
        all(
            heading in mk
            for heading in (
                "## 10. 分平台社媒文案与标签组",
                "## 11. 分渠道短视频脚本（目标语言）",
                "## 12. 关键词词库：核心 / 长尾 / 否定",
                "## 13. 首单冷启动获客与触达话术",
                "## 14. 平台广告 / 内容审核关注点（法规之外的第二道闸）",
            )
        ),
        f"{label} 营销包 · 分平台/分渠道/关键词/冷启动/平台规则五新节完整",
    )
    checks.check(
        all(platform in mk for platform in ("### TikTok", "### Instagram", "### LinkedIn", "### X", "### Pinterest")),
        f"{label} 营销包 · 五平台专属社媒文案与标签组",
    )
    checks.check(
        "TikTok · 15s" in mk and "Instagram Reels · 20s" in mk
        and "YouTube Shorts · 25–30s" in mk and "独立站首屏 Silent Loop" in mk,
        f"{label} 营销包 · 四条渠道化短视频脚本（钩子/画面/卖点/CTA）",
    )
    checks.check(
        all(token in mk for token in ("核心词", "长尾词", "搜索 / 投放修饰词", "否定词 / 规避词", "风险词管理")),
        f"{label} 营销包 · 关键词词库（核心/长尾/否定与风险词）",
    )
    checks.check(
        all(
            token in mk
            for token in (
                "多渠道触达路径与跟进要点",
                "首封外贸开发信（目标语言）",
                "LinkedIn / 行业社群触达消息",
                "达人 / 联盟合作邀约开场",
                "第 2 个工作日跟进话术",
            )
        ),
        f"{label} 营销包 · 冷启动多渠道路径与开发信/社媒/达人/跟进话术",
    )
    checks.check(
        "平台广告 / 内容审核关注点" in mk
        and all(token in mk for token in ("夸张 / 绝对化宣传", "认证 / 资质 / 声明规范", "对比与贬低表述")),
        f"{label} 营销包 · 平台广告审核关注点",
    )
    checks.check(
        all(marker in mk for marker in target_markers),
        f"{label} 营销包 · 触达话术为目标语言且带入产品/市场事实",
        str([marker for marker in target_markers if marker not in mk]),
    )


def _check_artifacts_a(checks: CheckBook, artifacts: dict[tuple[str, str], dict[str, Any]]) -> None:
    quote = str(artifacts.get(("quotation_sheet", "v1"), {}).get("content") or "")
    html_v2 = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
    mk_v2 = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
    radar = str(artifacts.get(("market_radar", "v1"), {}).get("content") or "")
    memory = str(artifacts.get(("memory_insight", "v1"), {}).get("content") or "")
    checks.check(
        all(heading in quote for heading in ("### 1.1 买家核心诉求提取与响应", "### 2.3 计费重与包装判定", "### 2.4 EXW / FOB / 目的港 CIF / 到门参考报价对比", "### 2.5 100 件档单位成本拆解", "### 2.6 汇率 / 运费敏感性", "### 5.1 首单履约与风控提醒", "### 5.2 跨文化商务沟通提示")),
        "A 报价单 · 七类新增细化区块完整",
    )
    checks.check(
        "计费重 0.5 kg" in quote and "EUR 16.00" in quote and "EUR 32.88" in quote,
        "A 报价单 · 计费重 0.5kg、EXW €16.00、到门 €32.88 来自工具",
    )
    checks.check(
        "对账结果：一致" in quote and "FX" in quote and "Freight" in quote and "Stress" in quote,
        "A 报价单 · 单位成本对账与五情景敏感性可见",
    )
    checks.check(
        "CE" in quote and "WEEE" in quote and "LUCID" in quote and "MOQ：100 件" in quote,
        "A 报价单 · 提取 CE/WEEE/LUCID 与推算 MOQ",
    )
    checks.check(
        "quality-section" in html_v2 and "inquiry-form" in html_v2 and 'id="inquiry"' in html_v2 and 'href="#inquiry"' in html_v2,
        "A 独立站 v2 · 质量/合规区、询盘表单与 CTA 锚点完整",
    )
    checks.check(
        'id="inquiry-name"' in html_v2
        and 'id="inquiry-email"' in html_v2
        and 'id="inquiry-quantity"' in html_v2
        and 'id="inquiry-message"' in html_v2
        and "checkValidity" in html_v2
        and "data-success=" in html_v2,
        "A 独立站 v2 · 本地表单含姓名/邮箱/数量/留言、校验与成功反馈",
    )
    checks.check(
        "CE-Konformität" in html_v2 and "REACH" in html_v2 and "Batterien" in html_v2,
        "A 独立站 v2 · 质量区列出 CE/REACH/电池支柱",
    )
    checks.check(
        "v1 → v2 修订对照" in mk_v2
        and "多语种关键词与卖点提炼" in mk_v2
        and "| 序号 | English | Deutsch | Français | 日本語 | العربية |" in mk_v2
        and "渠道内容矩阵" in mk_v2,
        "A 营销包 v2 · 修订对照、五语卖点词表与渠道矩阵完整",
    )
    checks.check(
        "100% Eco-Friendly" not in mk_v2
        and "ABS_GREEN_100" in mk_v2
        and "v1 问题" in mk_v2,
        "A 营销包 v2 · 复述修订时不重引违规片段，改用规则编号",
    )
    _check_marketing_extras(
        checks,
        "A",
        mk_v2,
        ("Erstbestell-Partnerschaften", "für Händler in Deutschland", "Guten Tag Einkaufsteam"),
    )
    checks.check(
        "Guten Tag Einkaufsteam (Nordhafen Outdoor GmbH)," in quote
        and "Bitte bestätigen Sie Zielmenge" in quote
        and "Zahlung: 30 % T/T Anzahlung" in quote
        and "Gültigkeit: 14 Tage" in quote,
        "A 邮件 · 清晰称谓、条款摘要、行动指引与落款结构",
    )
    checks.check(
        "切入机会雷达" in radar and "潜在买家画像与首轮验证" in radar and "跨文化商务沟通提示" in radar
        and "首单 30 天打法建议" in radar and "到门参考" in radar and "敏感性" in radar,
        "A 市场雷达 · 机会/买家/沟通/30 天打法/贸易术语/敏感性齐全",
    )
    checks.check(
        "平台广告 / 内容审核关注点" in radar and "认证 / 资质 / 声明规范" in radar,
        "A 市场雷达 · 平台广告审核关注点与法规并行",
    )
    checks.check(
        "首单履约" in memory
        and "跨文化沟通与首单履约提醒" in memory
        and "计费重与包装" in memory
        and "贸易术语参考" in memory
        and "目标价" in memory,
        "A 记忆复盘 · 吸收计费重、贸易术语、买家诉求与履约沟通提醒",
    )


def _check_artifacts_b(checks: CheckBook, artifacts: dict[tuple[str, str], dict[str, Any]]) -> None:
    quote = str(artifacts.get(("quotation_sheet", "v1"), {}).get("content") or "")
    html_v2 = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
    mk_v2 = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
    radar = str(artifacts.get(("market_radar", "v1"), {}).get("content") or "")
    checks.check(
        "计费重 2.5 kg" in quote and "USD 61.69" in quote and "USD 38.61" in quote and "USD 68.54" in quote,
        "B 报价单 · 体积重计费后 100 件 CIF 61.69 / FOB 38.61 / 到门 68.54",
    )
    checks.check(
        "USD 61.69" in quote and "USD 61.21" in quote and "USD 60.72" in quote,
        "B 报价单 · 100/500/1000 三档 CIF 均来自工具",
    )
    checks.check(
        "FCC ID" in quote and "Prop 65" in quote and "Maya Chen" in quote and "Northstar Pet Supply" in quote,
        "B 报价单 · 提取买家认证、联系人与公司",
    )
    checks.check(
        "quality-section" in html_v2 and "inquiry-form" in html_v2 and "data-success=" in html_v2 and "checkValidity" in html_v2,
        "B 独立站 v2 · 质量区与本地询盘表单可用",
    )
    checks.check(
        "CPSC general product safety" in html_v2 and "UL / ETL" in html_v2,
        "B 独立站 v2 · 质量区列出 CPSC 与 UL/ETL",
    )
    checks.check(
        "v1 → v2 修订对照" in mk_v2 and "CERT_MISUSE" in mk_v2 and "FDA Approved" not in mk_v2,
        "B 营销包 v2 · 用 CERT_MISUSE 规则号说明修订，不复述 FDA Approved",
    )
    _check_marketing_extras(
        checks,
        "B",
        mk_v2,
        ("first-order partnerships", "for retailers in the United States", "Purchasing Team"),
    )
    checks.check(
        "Hello Maya Chen (Northstar Pet Supply Co)," in quote
        and "Please reply with your confirmation" in quote
        and "Payment: 30% T/T deposit" in quote
        and "Validity: 14 days" in quote,
        "B 邮件 · 清晰称谓、条款摘要、行动指引与落款结构",
    )
    checks.check(
        "切入机会雷达" in radar and "潜在买家画像与首轮验证" in radar and "首单 30 天打法建议" in radar,
        "B 市场雷达 · 机会、买家画像与 30 天打法结构完整",
    )
    checks.check(
        "平台广告 / 内容审核关注点" in radar and "认证 / 资质 / 声明规范" in radar,
        "B 市场雷达 · 平台广告审核关注点与法规并行",
    )


def _check_debate_messages(checks: CheckBook, agent_events: list[dict[str, Any]], label: str) -> None:
    rejects = [event for event in agent_events if event.get("action_type") == "debate_reject"]
    passes = [event for event in agent_events if event.get("action_type") == "debate_pass"]
    reject_message = str(rejects[0].get("message") or "") if rejects else ""
    pass_message = str(passes[0].get("message") or "") if passes else ""
    checks.check(
        "定位上下文" in reject_message and "产品 × 国家专项审查" in reject_message and "整改要求" in reject_message,
        f"{label} 驳回 · 含定位上下文、产品专项与整改要求",
    )
    checks.check(
        "保留并强化" in pass_message and "产品 × 国家专项审查" in pass_message and "上一轮" in pass_message,
        f"{label} 通过 · 明确修复确认、保留强化与产品专项",
    )
    checks.check(
        "质量/合规区已覆盖" in pass_message,
        f"{label} 通过 · 产品专项确认质量/合规区覆盖",
    )
    checks.check(
        "必填披露" in reject_message and ("缺失披露" in reject_message or "缺失" in reject_message),
        f"{label} 驳回 · 保留必填披露计数语义",
    )


def _check_custom_inquiry(checks: CheckBook, client: httpx.Client, base_url: str, timeout: float) -> None:
    print("\n" + "=" * 78)
    print("自定义买手询盘 · 目标价 / 账期 / DDP / 样品")
    print("=" * 78)
    payload = copy.deepcopy(SCENARIO_B_PAYLOAD)
    payload["buyer_inquiry"] = """
Subject: Wholesale inquiry — pet feeder, target price and DDP terms

Hello,

We are Harbor & Pine, a pet retailer in the United States. We want to source the Smart Wireless Pet Feeder:
- MOQ: 300 units; also quote 100, 500 and 1,000 units
- Target price: USD 50 per unit
- DDP Los Angeles delivery preferred
- Lead time: 30 days
- Payment terms: net 30
- Please include FCC Part 15 documentation, California Proposition 65 assessment and migration test reports
- Samples for QA would be appreciated.

Best regards,
Jordan Lee
Harbor & Pine
"""
    status, events, _body = read_sse_workflow(client, base_url, payload, timeout_seconds=timeout)
    completion = _completion_of(events)
    artifacts = _artifact_map(events)
    quote = str(artifacts.get(("quotation_sheet", "v1"), {}).get("content") or "")
    summary = completion.get("quote_summary") or {}
    checks.check(status == 200 and completion.get("status") == "completed", "自定义询盘 · 全流程跑完，未被目标价/账期阻断", str(completion.get("status")))
    checks.check("USD 50" in quote and "MOQ：300 件" in quote, "自定义询盘 · 目标价与显式 MOQ 写入报价单")
    checks.check("T+1 目标价复核" in quote and "T+0 风控先行" in quote, "自定义询盘 · 目标价复核与账期风控进入跟进计划")
    checks.check("买家提及贸易术语 **DDP**" in quote and "主报价按 **CIF" in quote, "自定义询盘 · DDP 请求被保留并明确主报价回退 CIF")
    checks.check("samples" in quote.lower() or "样品 / 打样" in quote, "自定义询盘 · 样品诉求进入报价/履约提醒")
    checks.check(summary.get("risk_level") == "高", "自定义询盘 · 账期信号触发高风险评级", str(summary.get("risk_level")))
    checks.check(
        summary.get("requested_incoterm") == "DDP" and summary.get("quoted_incoterm") == "CIF",
        "自定义询盘 · 摘要区分 requested DDP 与 quoted CIF",
        str({key: summary.get(key) for key in ("requested_incoterm", "quoted_incoterm")}),
    )
    required = summary.get("buyer_requirements") or {}
    checks.check(
        (required.get("target_price") or {}).get("value") == 50
        and (required.get("moq") or {}).get("value") == 300
        and "Net 30" in (required.get("payment_terms_mentioned") or [])
        and required.get("asks_samples") is True,
        "自定义询盘 · buyer_requirements 结构化保留价格/MOQ/付款/样品",
        str(required),
    )


def _check_market_variants(checks: CheckBook, client: httpx.Client, base_url: str, timeout: float) -> dict[str, dict[str, Any]]:
    print("\n" + "=" * 78)
    print("跨市场 / 新产品类 · 法国美妆 + 日本电子")
    print("=" * 78)
    payload_c: dict[str, Any] = {
        "product_name": "植物精华修护面霜",
        "product_desc": "植物精华修护面霜：含神经酰胺、角鲨烷与植物鞘脂，50ml；日常保湿与舒缓，适合干性与敏感肌。无香精、无酒精。",
        "cost_cny": 68,
        "weight_kg": 0.18,
        "target_country": "法国",
        "target_channel": "独立站",
        "buyer_inquiry": (
            "Objet : Demande de devis – crème réparatrice à l'extrait végétal\n\n"
            "Bonjour,\n\n"
            "Nous sommes Maison Verde SAS, détaillant beauté à Lyon. Nous souhaitons référencer votre crème "
            "pour 100 / 500 / 1 000 unités, CIF Le Havre. Merci de confirmer le MOQ, le prix, le délai et "
            "les documents de conformité UE.\n\n"
            "Contact : Camille Laurent\n\n"
            "Cordialement,\nCamille Laurent\nMaison Verde SAS"
        ),
        "demo_mode": True,
    }
    payload_d: dict[str, Any] = {
        "product_name": "便携式蓝牙音箱",
        "product_desc": "便携式蓝牙音箱：蓝牙 5.3、IPX6 防水、12 小时续航、USB-C 充电、重 320g；适合居家、旅行与桌面。",
        "cost_cny": 85,
        "weight_kg": 0.5,
        "target_country": "日本",
        "target_channel": "独立站",
        "demo_mode": True,
    }
    specs = [
        (
            "C",
            "法国美妆",
            payload_c,
            "fr",
            "EUR",
            "CIF Le Havre",
            "Bonjour Camille Laurent (Maison Verde SAS),",
            ("Nous fabriquons", "distributeurs"),
            "植物精华修护面霜",
            "法国",
            "beauty",
        ),
        (
            "D",
            "日本电子",
            payload_d,
            "ja",
            "JPY",
            "CIF Yokohama",
            "購買担当 様",
            ("初回注文", "販売代理店"),
            "便携式蓝牙音箱",
            "日本",
            "electronics",
        ),
    ]
    report: dict[str, dict[str, Any]] = {}
    for label, title, payload, lang, currency, port, salutation, markers, product_name, country, category in specs:
        status, events, _body = read_sse_workflow(client, base_url, payload, timeout_seconds=timeout)
        completion = _completion_of(events)
        artifacts = _artifact_map(events)
        quote = str(artifacts.get(("quotation_sheet", "v1"), {}).get("content") or "")
        html_v2 = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
        mk_v2 = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
        checks.check(
            status == 200 and completion.get("status") == "completed",
            f"{label} {title} · 全流程 completed",
            str(completion.get("status")),
        )
        checks.check(
            not [event for event in events if event.get("event") == "error"],
            f"{label} {title} · 无 SSE error",
        )
        checks.check(
            {key[0] for key in artifacts} >= {"market_radar", "landing_page", "marketing_pack", "quotation_sheet", "memory_insight"}
            and ("landing_page", "v2") in artifacts and ("marketing_pack", "v2") in artifacts,
            f"{label} {title} · 五类产物与 v2 修订完整",
            str(sorted(key[0] for key in artifacts)),
        )
        checks.check(
            f'lang="{lang}"' in html_v2 and "quality-section" in html_v2
            and "inquiry-form" in html_v2 and "data-success=" in html_v2 and "checkValidity" in html_v2,
            f"{label} {title} · 目标语言独立站与本地表单/质量区",
        )
        checks.check(
            port in quote and currency in quote and salutation in quote
            and ("1営業日以内" in quote if lang == "ja" else "sous un jour ouvré" in quote),
            f"{label} {title} · 报价单与个人化邮件（目的港/币种/称谓/行动指引）",
        )
        _check_marketing_extras(checks, f"{label} {title}", mk_v2, markers)
        checks.check(
            "分平台社媒文案与标签组" in mk_v2 and "首单冷启动获客与触达话术" in mk_v2
            and "平台广告 / 内容审核关注点" in mk_v2,
            f"{label} {title} · 多平台/冷启动/平台规则在目标语言营销包中可用",
        )
        memory = client.get(f"{base_url}/api/memory", timeout=20.0).json()
        last = (memory.get("interaction_history") or [{}])[-1]
        checks.check(
            last.get("product_name") == product_name and last.get("market") == country
            and last.get("category") == category
            and bool(last.get("tags")) and bool(last.get("follow_up_first_action")),
            f"{label} {title} · 记忆 episode 记录新品/目标市场与跟进要点",
            str({"category": last.get("category"), "expected": category}),
        )
        checks.check(
            all(
                str(item.get("reuse_advice") or "").strip()
                for item in (memory.get("pitfalls") or []) + (memory.get("winning_strategies") or [])
            ),
            f"{label} {title} · 每条踩坑/策略都有 reuse_advice",
        )
        report[label] = {
            "status": completion.get("status"),
            "product": product_name,
            "country": country,
            "currency": currency,
            "rejections": completion.get("rejection_count"),
            "artifacts": sorted(key[0] for key in artifacts),
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Step 5 深度优化验收（自动启动临时 uvicorn）")
    parser.add_argument("--timeout", type=float, default=180.0, help="单次 SSE 超时秒数")
    parser.add_argument("--report", default=None, help="可选：将验收摘要写入 JSON 报告")
    args = parser.parse_args()

    checks = CheckBook()
    _assert_calculator(checks)
    _assert_inquiry_helpers(checks)

    report: dict[str, Any] = {"scenario_a": {}, "scenario_b": {}, "custom_inquiry": {}, "market_variants": {}}
    with tempfile.TemporaryDirectory(prefix="ofo_step5_main_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        proc: Any = None
        log_handle: Any = None
        client = httpx.Client(trust_env=False, follow_redirects=True)
        try:
            proc, base_url, log_handle = _start_server(memory_file, log_path)
            health = wait_for_health(client, base_url, proc, log_path)
            if not health:
                print("服务启动失败，日志：", log_path)
                return 2
            print(f"服务就绪：{base_url}")

            # ---- 场景 A ----
            print("\n" + "=" * 78)
            print("场景 A · 德国露营灯（新报价单/HTML/营销包/记忆）")
            print("=" * 78)
            status, events, _body = read_sse_workflow(client, base_url, SCENARIO_A_PAYLOAD, timeout_seconds=args.timeout)
            completion = _completion_of(events)
            agent_events = _agent_events(events)
            artifacts = _artifact_map(events)
            checks.check(status == 200 and completion.get("status") == "completed", "A 全流程 · completed", str(completion.get("status")))
            checks.check(not [event for event in events if event.get("event") == "error"], "A 全流程 · 无 SSE error")
            _check_artifacts_a(checks, artifacts)
            _check_debate_messages(checks, agent_events, "A")
            memory_a = client.get(f"{base_url}/api/memory", timeout=20.0).json()
            last_a = (memory_a.get("interaction_history") or [{}])[-1]
            checks.check(
                last_a.get("tags") and isinstance(last_a.get("buyer_requirements"), dict)
                and last_a.get("follow_up_first_action")
                and last_a.get("recommended_quote", {}).get("shipment", {}).get("chargeable_weight_kg") == 0.5,
                "A 记忆 · episode 带标签、买家诉求、首轮跟进与计费重",
                str({key: last_a.get(key) for key in ("tags", "follow_up_first_action")}),
            )
            checks.check(
                any(str(item.get("category")) == "首单履约" and "首单履约" in (item.get("tags") or []) for item in (memory_a.get("winning_strategies") or [])),
                "A 记忆 · 新增首单履约策略并带分类/标签",
            )
            report["scenario_a"] = {"history": len(memory_a.get("interaction_history") or []), "strategies": len(memory_a.get("winning_strategies") or [])}

            # ---- 场景 B ----
            print("\n" + "=" * 78)
            print("场景 B · 美国宠物喂食器（新报价单/HTML/营销包/记忆）")
            print("=" * 78)
            status, events, _body = read_sse_workflow(client, base_url, SCENARIO_B_PAYLOAD, timeout_seconds=args.timeout)
            completion = _completion_of(events)
            agent_events = _agent_events(events)
            artifacts = _artifact_map(events)
            checks.check(status == 200 and completion.get("status") == "completed", "B 全流程 · completed", str(completion.get("status")))
            checks.check(not [event for event in events if event.get("event") == "error"], "B 全流程 · 无 SSE error")
            _check_artifacts_b(checks, artifacts)
            _check_debate_messages(checks, agent_events, "B")
            memory_b = client.get(f"{base_url}/api/memory", timeout=20.0).json()
            last_b = (memory_b.get("interaction_history") or [{}])[-1]
            checks.check(
                last_b.get("product_name") == SCENARIO_B_PAYLOAD["product_name"]
                and last_b.get("recommended_quote", {}).get("shipment", {}).get("chargeable_weight_kg") == 2.5,
                "B 记忆 · episode 记录本轮产品与 2.5kg 计费重",
            )
            checks.check(
                len(memory_b.get("winning_strategies") or []) >= 7
                and len(memory_b.get("pitfalls") or []) >= 9,
                "B 运行后 · 记忆持续积累（≥7 策略、≥9 踩坑）",
                str({key: len(memory_b.get(key) or []) for key in ("winning_strategies", "pitfalls")}),
            )
            checks.check(
                any(entry.get("market") == "美国" and "履约" in str(entry.get("category")) for entry in (memory_b.get("winning_strategies") or [])),
                "B 记忆 · 美国首单履约策略独立沉淀",
            )
            checks.check(
                all(
                    str(item.get("reuse_advice") or "").strip()
                    for item in (memory_b.get("pitfalls") or []) + (memory_b.get("winning_strategies") or [])
                ),
                "A/B 记忆 · 每条踩坑与策略都有独立 reuse_advice",
                str(
                    [
                        item.get("id")
                        for item in (memory_b.get("pitfalls") or []) + (memory_b.get("winning_strategies") or [])
                        if not str(item.get("reuse_advice") or "").strip()
                    ]
                ),
            )
            report["scenario_b"] = {"history": len(memory_b.get("interaction_history") or []), "strategies": len(memory_b.get("winning_strategies") or [])}

            # ---- 自定义买手询盘 ----
            _check_custom_inquiry(checks, client, base_url, args.timeout)
            report["custom_inquiry"] = {"completed": True}
            report["market_variants"] = _check_market_variants(checks, client, base_url, args.timeout)
        finally:
            _stop_server(proc, log_handle)
            client.close()

    report["checks_total"] = len(checks.results)
    report["checks_passed"] = len(checks.results) - len(checks.failures)
    report["failures"] = [name for _, name, _ in checks.failures]

    print("\n" + "=" * 78)
    if checks.failures:
        print(f"Step 5 验收未通过：{len(checks.failures)} 项失败 / {len(checks.results)} 项检查")
        for _, name, detail in checks.failures:
            print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 5 验收通过：{len(checks.results)} 项检查全部通过")
    if args.report:
        report_path = Path(args.report)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"验收报告已写入：{report_path}")
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
