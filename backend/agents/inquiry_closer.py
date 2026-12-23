"""跨时区询盘与商务跟单 Agent。

职责：
1. 读取 buyer_inquiry；用户未填写时，自动生成一封高拟真目标国 B2B 采购询盘；
2. 解析数量、贸易术语、目的港、合规文件与账期信号；
3. 调用确定性贸易计算器，一次计算 100 / 500 / 1000 件阶梯 FOB/CIF、关税、物流、
   平台与支付手续费、单件净利和净利率；
4. 生成 quotation_sheet：买家意图与风险评级、双语回复邮件、阶梯报价明细表与付款/风控条款。
"""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import Any

from ..schemas import ArtifactFormat, ArtifactType, WorkflowPhase
from .base import BaseAgent, StreamItem
from .common import (
    fmt_cny,
    fmt_foreign,
    fmt_pct,
    get_business_tips,
    get_category_label,
    pricing_policy,
)
from .i18n import (
    CATEGORY_LABELS_LOCALIZED,
    COMMERCIAL_TERMS,
    LANGUAGE_META,
    PER_UNIT_LABELS,
    PORT_BY_COUNTRY,
    build_buyer_inquiry,
    build_reply_email,
    compliance_docs_hint,
    compliance_docs_line,
    format_local_quantity,
    format_money_code,
    language_for_country,
    localize_product_name,
    quantity_unit,
)
from ..tools.trade_calculator import get_market

TIER_QUANTITIES = (100, 500, 1000)

_CERT_PATTERNS: tuple[tuple[str, str], ...] = (
    ("FCC ID", r"FCC\s*ID"),
    ("Prop 65", r"(?:Proposition|Prop\.?)\s*65"),
    ("UN38.3", r"UN\s*38\.?3"),
    ("G-Mark", r"G-Mark"),
    ("CE", r"(?<![A-Za-z])CE(?![A-Za-z])"),
    ("UKCA", r"(?<![A-Za-z])UKCA(?![A-Za-z])"),
    ("FCC", r"(?<![A-Za-z])FCC(?![A-Za-z])"),
    ("WEEE", r"(?<![A-Za-z])WEEE(?![A-Za-z])"),
    ("LUCID", r"(?<![A-Za-z])LUCID(?![A-Za-z])"),
    ("PSE", r"(?<![A-Za-z])PSE(?![A-Za-z])"),
    ("RoHS", r"(?<![A-Za-z])RoHS(?![A-Za-z])"),
    ("REACH", r"(?<![A-Za-z])REACH(?![A-Za-z])"),
    ("RED", r"(?<![A-Za-z])RED(?![A-Za-z])"),
    ("UL", r"(?<![A-Za-z])UL(?![A-Za-z])"),
    ("ETL", r"(?<![A-Za-z])ETL(?![A-Za-z])"),
    ("CPSC", r"(?<![A-Za-z])CPSC(?![A-Za-z])"),
    ("FDA", r"(?<![A-Za-z])FDA(?![A-Za-z])"),
    ("ISED", r"(?<![A-Za-z])ISED(?![A-Za-z])"),
    ("RCM", r"(?<![A-Za-z])RCM(?![A-Za-z])"),
    ("IMDA", r"(?<![A-Za-z])IMDA(?![A-Za-z])"),
    ("ECAS", r"(?<![A-Za-z])ECAS(?![A-Za-z])"),
)

_TARGET_PRICE_PATTERNS: tuple[tuple[str, str], ...] = (
    (
        r"(?:target\s*price|price\s*target|target\s*(?:unit\s*)?price|target\s*at|budget(?:\s*of)?|目标价|Zielpreis|prix\s*cible|希望价格|价格目标)[^0-9]{0,24}(USD|US\$|EUR|GBP|JPY|CAD|AUD|AED|SGD|\$|€|£|¥)?\s*([0-9]{1,6}(?:[.,][0-9]{1,2})?)",
        "target",
    ),
    (
        r"(USD|US\$|EUR|GBP|JPY|CAD|AUD|AED|SGD|\$|€|£|¥)\s*([0-9]{1,6}(?:[.,][0-9]{1,2})?)\s*(?:per\s*(?:unit|piece|pc)|/\s*(?:unit|pc)|每件|单价)",
        "unit",
    ),
)

_CURRENCY_CODES = {
    "$": "USD",
    "US$": "USD",
    "€": "EUR",
    "£": "GBP",
    "¥": "JPY",
}

_LEAD_TIME_REQUEST_KEYWORDS = (
    "lead time",
    "production time",
    "delivery time",
    "production and delivery",
    "lieferzeit",
    "produktionszeit",
    "délai",
    "納期",
    "مدة التسليم",
    "交期",
    "生产周期",
)

_PAYMENT_REQUEST_KEYWORDS = (
    "payment terms",
    "payment conditions",
    "payment method",
    "how to pay",
    "zahlungsbedingungen",
    "zahlungsziel",
    "modalités de paiement",
    "支払条件",
    "شروط الدفع",
    "付款方式",
    "付款条件",
)

_PAYMENT_TERM_PATTERNS: tuple[tuple[str, str], ...] = (
    ("T/T", r"(?<![A-Za-z])T/T(?![A-Za-z])"),
    ("L/C", r"(?<![A-Za-z])L/C(?![A-Za-z])"),
    ("PayPal", r"PayPal"),
    ("Net 30", r"net\s*30"),
    ("Net 60", r"net\s*60"),
    ("30% deposit", r"30\s*%[^.\n]{0,18}(?:deposit|down\s*payment|anzahlung|acompte|dépôt)"),
)

_KNOWN_PORTS = tuple(sorted(set(PORT_BY_COUNTRY.values()), key=len, reverse=True))

_CREDIT_TERMS = (
    "credit",
    "net 30",
    "net30",
    "net 60",
    "deferred",
    "after delivery",
    "after arrival",
    "payment after",
    "pay after",
    "kredit",
    "zahlungsziel",
    "後払い",
    "掛け払い",
    "آجل",
    "بالأجل",
    "crédit",
    "paiement après",
)

_DOC_KEYWORDS = (
    "ce",
    "weee",
    "fcc",
    "pse",
    "g-mark",
    "compliance",
    "conformity",
    "certificate",
    "konformität",
    "konformitaet",
    "認証",
    "certificat",
    "شهادة",
    "مطابقة",
    "合规",
    "认证",
)


def _quote_block(text: str) -> str:
    lines = text.strip().splitlines()
    return "\n".join("> " + line if line.strip() else ">" for line in lines)


def _md_safe(value: Any) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def _code_block(text: str, language: str = "text") -> str:
    safe = text.strip().replace("```", "'''")
    return f"```{language}\n{safe}\n```"


def _contains_keyword(text: str, keyword: str) -> bool:
    """对英文关键词做词边界匹配，避免把 ce 误判成 price/service 中的子串。"""
    folded = text.casefold()
    target = keyword.casefold()
    if keyword.isascii():
        pattern = rf"(?<![a-z0-9]){re.escape(target)}(?![a-z0-9])"
        return re.search(pattern, folded) is not None
    return target in folded


def _extract_trade_term(text: str) -> tuple[str, bool]:
    match = re.search(r"\b(EXW|FCA|FOB|CIF|DAP|DDP)\b", text, flags=re.IGNORECASE)
    if match:
        return match.group(1).upper(), True
    return "CIF", False


def _parse_price_number(raw: str) -> float | None:
    value = raw.strip()
    try:
        if "," in value and "." in value:
            value = value.replace(",", "")
        elif "," in value:
            pieces = value.split(",")
            value = value.replace(",", "") if len(pieces[-1]) == 3 else value.replace(",", ".")
        parsed = float(value)
        return parsed if 0 < parsed < 1_000_000 else None
    except (TypeError, ValueError):
        return None


def _extract_target_price(text: str, default_currency: str = "USD") -> dict[str, Any] | None:
    for pattern, _kind in _TARGET_PRICE_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        raw_currency = (match.group(1) or "").strip()
        value = _parse_price_number(match.group(2))
        if value is None:
            continue
        currency = _CURRENCY_CODES.get(raw_currency, raw_currency or default_currency)
        return {
            "value": value,
            "currency": currency,
            "evidence": re.sub(r"\s+", " ", match.group(0)).strip()[:140],
        }
    return None


def _extract_certifications(text: str) -> list[str]:
    found: list[str] = []
    for label, pattern in _CERT_PATTERNS:
        if re.search(pattern, text):
            found.append(label)
    # FCC ID 与 FCC 同时出现时保留更具体的 FCC ID，避免回信遗漏关键字段。
    if "FCC ID" in found and "FCC" in found:
        found.remove("FCC")
    return found


def _extract_moq(text: str, requested_tiers: list[int]) -> dict[str, Any]:
    match = re.search(
        r"(?:MOQ|minimum\s+order(?:\s+quantity)?|mindestbestellmenge|quantité\s+minimale|"
        r"最小起订量|最低订购量|最少订购)[^0-9]{0,14}([0-9][0-9.,]*)",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        raw = match.group(1).replace(",", "").replace(".", "")
        if raw.isdigit():
            return {
                "value": int(raw),
                "explicit": True,
                "basis": "询盘明确提及 MOQ",
                "evidence": re.sub(r"\s+", " ", match.group(0)).strip()[:120],
            }
    if requested_tiers:
        return {
            "value": min(requested_tiers),
            "explicit": False,
            "basis": "未单独写 MOQ，按询盘最低阶梯推定",
            "evidence": f"requested tiers: {requested_tiers}",
        }
    return {"value": None, "explicit": False, "basis": "询盘未提及", "evidence": ""}


def _extract_lead_time(text: str) -> dict[str, Any]:
    lowered = text.casefold()
    requested = any(keyword.casefold() in lowered for keyword in _LEAD_TIME_REQUEST_KEYWORDS)
    value = None
    evidence = ""
    value_match = re.search(
        r"(\d{1,3}(?:\s*[-–—]\s*\d{1,3})?\s*(?:working\s+days?|business\s+days?|days?|weeks?|"
        r"Tage|Werktage|Wochen|jours|ouvrés|週間|日|أيام|أسابيع))",
        text,
        flags=re.IGNORECASE,
    )
    if value_match and requested:
        value = value_match.group(1)
        evidence = re.sub(r"\s+", " ", value_match.group(0)).strip()
    elif requested:
        for keyword in _LEAD_TIME_REQUEST_KEYWORDS:
            match = re.search(re.escape(keyword), text, flags=re.IGNORECASE)
            if match:
                evidence = re.sub(r"\s+", " ", match.group(0)).strip()
                break
    return {"requested": requested, "value": value, "evidence": evidence}


def _extract_payment_mentions(text: str) -> dict[str, Any]:
    lowered = text.casefold()
    requested = any(keyword.casefold() in lowered for keyword in _PAYMENT_REQUEST_KEYWORDS)
    terms = [
        label
        for label, pattern in _PAYMENT_TERM_PATTERNS
        if re.search(pattern, text, flags=re.IGNORECASE)
    ]
    return {"requested": requested or bool(terms), "terms": terms, "terms_explicit": bool(terms)}


def _extract_contact(text: str) -> dict[str, str]:
    company = ""
    contact = ""
    for pattern, group_index in (
        (r"(?:we are|we're|this is)\s+([A-Z][A-Za-z0-9&.,'’\- ]{2,70}?)(?:[,.;]|\s+(?:a|an|the)\b)", 1),
        (r"(?:wir sind|unser unternehmen ist)\s+([A-ZÄÖÜ][A-Za-zÄÖÜäöüß0-9&.,'’\- ]{2,70}?)(?:[,.;]|\s+(?:ein|eine|der|die)\b)", 1),
        (r"(?:nous sommes)\s+([A-ZÀ-ÖØ-Þ][A-Za-zÀ-ÖØ-öø-ÿ0-9&.,'’\- ]{2,70}?)(?:[,.;]|\s+(?:un|une|le|la)\b)", 1),
    ):
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            company = match.group(group_index).strip(" ,.;")
            break
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    closing = re.compile(
        r"^(?:best regards|kind regards|sincerely|mit freundlichen grüßen|bien cordialement|cordialement|"
        r"よろしくお願いいたします|مع التحية)",
        flags=re.IGNORECASE,
    )
    for index, line in enumerate(lines):
        if closing.match(line):
            tail = lines[index + 1 : index + 5]
            if tail:
                contact = tail[0]
                if not company and len(tail) >= 2 and re.search(
                    r"(GmbH|Co\.|Company|Ltd|LLC|Inc|SARL|S\.A\.|Corp)", tail[-1], flags=re.IGNORECASE
                ):
                    company = tail[-1]
            break
    if not contact:
        for line in lines:
            if re.search(r"(purchas|buyer|einkauf|achat|購買|المشتريات)", line, flags=re.IGNORECASE):
                contact = line[:80]
                break
    return {"contact_name": contact[:80], "company_name": company[:100]}


def _extract_port(text: str) -> tuple[str, bool]:
    lowered = text.casefold()
    for port in _KNOWN_PORTS:
        if port.casefold() in lowered:
            return port, True
    return "", False


def _find_tier_numbers(text: str) -> list[int]:
    found: set[int] = set()
    for match in re.finditer(r"(?<![\d.])(100|500|1[.,]?000)(?![\d.])", text):
        raw = match.group(1).replace(".", "").replace(",", "")
        try:
            value = int(raw)
        except ValueError:
            continue
        tail = text[match.end() : match.end() + 6].lower().lstrip()
        if tail.startswith(("ml", "毫升", "mah", "w", "v")):
            continue
        if value in TIER_QUANTITIES:
            found.add(value)
    return sorted(found)


def _format_tier_lines(language: str, tiers: list[dict[str, Any]], currency: str) -> str:
    unit = quantity_unit(language)
    per_unit = PER_UNIT_LABELS.get(language, PER_UNIT_LABELS["en"])
    lines: list[str] = []
    for tier in tiers:
        quantity = format_local_quantity(int(tier["quantity"]), language)
        fob = format_money_code(float(tier["fob_unit"]), currency, language)
        cif = format_money_code(float(tier["cif_unit"]), currency, language)
        lines.append(f"- {quantity} {unit}: FOB {fob} / CIF {cif} {per_unit}")
    return "\n".join(lines)


def _build_follow_up_plan(
    *,
    risk_label: str,
    requirements: dict[str, Any],
    incoterm: str,
    port: str,
    target_margin: float,
    floor_margin: float,
) -> list[dict[str, str]]:
    """生成可直接执行的 14 天跟单节奏；金额与底线仍来自工具/记忆，不写新价格。"""
    plan: list[dict[str, str]] = [
        {
            "stage": "T+0 首封回复",
            "timing": "收到询盘后立即",
            "action": (
                f"发送 {incoterm} {port} 三档报价与双语邮件；在邮件中逐项确认数量、目的港、"
                "所需合规文件、交期与付款方式；报价有效期 14 天。"
            ),
            "success_gate": "买家确认数量/贸易术语，或提出明确问题",
        },
    ]
    if requirements.get("mentions_credit_terms"):
        plan.append(
            {
                "stage": "T+0 风控先行",
                "timing": "发现账期信号后立即",
                "action": (
                    "不接受赊账、OA 或货到付款；要求 100% 前 T/T 或不可撤销即期 L/C，"
                    "并核验公司注册、收货地址、联系人与付款账户；必要时要求资信调查/信用保险。"
                ),
                "success_gate": "付款条件回到可接受范围且主体核验通过",
            }
        )
    target_price = requirements.get("target_price")
    if target_price:
        plan.append(
            {
                "stage": "T+1 目标价复核",
                "timing": "收到目标价后的 1 个工作日内",
                "action": (
                    f"将买家目标价 {target_price.get('currency')} {target_price.get('value')} "
                    f"代入同一计算器按同数量/同贸易术语反推净利率；低于 {fmt_pct(floor_margin)} 底线时"
                    f"给出还盘区间或替代方案；不得绕过工具直接让价，目标净利仍按 {fmt_pct(target_margin)} 复核。"
                ),
                "success_gate": "净利率不低于底线，或形成还盘方案",
            }
        )
    else:
        plan.append(
            {
                "stage": "T+1~2 婉转跟进",
                "timing": "第 2 个工作日仍无回复",
                "action": (
                    "简短跟进一次：重申 100 件档 CIF、可提供的合规文件与 14 天报价有效期，"
                    "询问是否需要样品/电话会议；不重复群发，不自行降价。"
                ),
                "success_gate": "获得回复或明确不推进的原因",
            }
        )
    plan.extend(
        [
            {
                "stage": "T+3~5 还盘窗口",
                "timing": "买家提出压价/比较竞品时",
                "action": (
                    f"要求买家给出目标价、数量与贸易术语；用同一计算器复核净利率，"
                    f"只接受不低于 {fmt_pct(floor_margin)} 底线的方案；必要时以包装/付款/交期换取价格，"
                    "不承诺无法兑现的时效。"
                ),
                "success_gate": "还盘后净利率仍达标",
            },
            {
                "stage": "T+5~7 样品与主体核验",
                "timing": "买家表达明确采购意向",
                "action": (
                    "核验公司注册、收货地址、联系人与付款账户；确认样品/打样费用与周期、"
                    "签样标准、合规文件清单与验货方式；首次合作坚持 30% T/T 定金、70% 发货前付清。"
                ),
                "success_gate": "主体核验通过，样品/文件要求确认",
            },
            {
                "stage": "T+10~14 PI 与排产",
                "timing": "条款与样品确认后",
                "action": (
                    "发送 PI/合同，确认 30% 定金到账后锁排产；复核包装、标签、"
                    "合规文件、出运计划与尾程安排；任何变更先更新 PI 与交期。"
                ),
                "success_gate": "定金到账、PI 双方确认、排产计划锁定",
            },
            {
                "stage": "T+14+ 首单履约",
                "timing": "出运前后",
                "action": (
                    "出运前提供单据与验货记录；到港前提醒清关与尾程；到货后 7 天内回访质量与销售反馈，"
                    "把实际退货率、交期与反馈写入长期记忆。"
                ),
                "success_gate": "按约出运、回款并形成复盘记录",
            },
        ]
    )
    if risk_label == "高":
        plan[0]["action"] += " 风险评级为高：先完成主体与付款方式核验，再发送正式 PI。"
    return plan


class InquiryCloserAgent(BaseAgent):
    agent_id = "inquiry_closer"
    agent_name = "询盘成交官"
    role = "跨时区 B2B 询盘、阶梯报价与商务条款"
    default_phase = WorkflowPhase.quotation

    async def run(self) -> AsyncIterator[StreamItem]:
        runtime = self.runtime
        request = runtime.request
        country = request.target_country
        language = language_for_country(country)
        language_name = LANGUAGE_META.get(language, LANGUAGE_META["en"])["name"]
        target_margin, floor_margin = pricing_policy(runtime.memory)
        target_product_name = localize_product_name(request.product_name, language)
        english_product_name = localize_product_name(request.product_name, "en")
        category_label = CATEGORY_LABELS_LOCALIZED.get(language, CATEGORY_LABELS_LOCALIZED["en"]).get(
            runtime.category, CATEGORY_LABELS_LOCALIZED.get(language, {}).get("general", runtime.category)
        )
        default_port = PORT_BY_COUNTRY.get(country, "Hamburg")
        auto_generated = not bool(request.buyer_inquiry)
        prior_review = runtime.facts.get("compliance_approval") or {}

        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"任务：为「{request.product_name}」出海{country}处理 B2B 询盘并生成 quotation_sheet。\n"
                    f"buyer_inquiry：{'用户已填写' if not auto_generated else '用户未填写，需自动生成'}；"
                    f"目标语言：{language}；目标净利率：{fmt_pct(target_margin)}；"
                    f"利润底线：{fmt_pct(floor_margin)}。\n"
                    "请说明：如何判断买家意图与交易风险、如何确定贸易术语/数量/交期、"
                    "以及为什么阶梯价、关税、物流、支付费率和净利率必须来自确定性计算器。"
                ),
                sandbox_text=(
                    f"读取询盘：{'用户已填写，直接读取原文并解析' if not auto_generated else '用户未填写，按目标国 B2B 场景自动生成'}；"
                    f"目标国默认主港 {default_port}，默认贸易术语 CIF。"
                    f"合规前置复核：{'已通过 ' + str(prior_review.get('version', '')) if prior_review else '暂无记录，报价前需确认'}。\n"
                    f"调用 calculate_cross_border_quote 一次计算 100/500/1000 件阶梯，"
                    f"渠道固定为 B2B询盘、支付通道按该渠道估算、目标净利率 {fmt_pct(target_margin)}；"
                    "FOB/CIF 单价、关税、头程+尾程物流、平台费、支付手续费、单件净利与净利率全部以工具出参为准，"
                    "不在回复邮件里自行估算或承诺价格。\n"
                    f"输出：买家意图与风险评级、{language_name} + English 双语回复邮件、阶梯报价明细表、"
                    "30% T/T 定金等付款与风控条款；如买家提及账期，风险评级自动上调并明确不接受赊账。"
                ),
                phase=WorkflowPhase.quotation,
            ),
        )

        # 1) 读取或生成询盘
        if request.buyer_inquiry:
            inquiry_text = request.buyer_inquiry.strip()
        else:
            quantities_label = " / ".join(
                format_local_quantity(quantity, language) for quantity in TIER_QUANTITIES
            )
            docs_hint = compliance_docs_hint(language, country)
            inquiry_text = build_buyer_inquiry(
                language=language,
                country=country,
                category_label=category_label,
                product_name=target_product_name,
                quantities_label=quantities_label,
                port=default_port,
                docs=docs_hint,
            )

        requested_tiers = _find_tier_numbers(inquiry_text)
        has_quantities = bool(requested_tiers)
        requested_incoterm, term_found = _extract_trade_term(inquiry_text)
        incoterm = requested_incoterm if requested_incoterm in {"FOB", "CIF"} else "CIF"
        parsed_port, port_found = _extract_port(inquiry_text)
        port = parsed_port or default_port
        credit_terms = any(_contains_keyword(inquiry_text, keyword) for keyword in _CREDIT_TERMS)
        asks_docs = any(_contains_keyword(inquiry_text, keyword) for keyword in _DOC_KEYWORDS)
        certifications = _extract_certifications(inquiry_text)
        asks_docs = asks_docs or bool(certifications)
        target_price_offer = _extract_target_price(
            inquiry_text,
            default_currency=get_market(country).currency,
        )
        moq_info = _extract_moq(inquiry_text, requested_tiers)
        lead_time_info = _extract_lead_time(inquiry_text)
        payment_info = _extract_payment_mentions(inquiry_text)
        contact_info = _extract_contact(inquiry_text)
        asks_samples = bool(
            re.search(r"(?:samples?|sample\s+order|muster|échantillon|サンプル|عينة)", inquiry_text, flags=re.IGNORECASE)
        )
        folded_inquiry = inquiry_text.casefold()
        asks_price = bool(target_price_offer) or any(
            keyword in folded_inquiry
            for keyword in (
                "price",
                "pricing",
                "quotation",
                "quote",
                "offer",
                "angebot",
                "preis",
                "devis",
                "prix",
                "見積",
                "报价",
                "سعر",
            )
        )
        buyer_requirements = {
            "requested_quantities": requested_tiers,
            "moq": moq_info,
            "target_price": target_price_offer,
            "incoterm": {
                "requested": requested_incoterm if term_found else None,
                "quoted": incoterm,
            },
            "port": {"requested": parsed_port or None, "quoted": port},
            "certifications": certifications,
            "asks_docs": asks_docs,
            "asks_price": asks_price,
            "asks_lead_time": lead_time_info["requested"],
            "requested_lead_time": lead_time_info["value"],
            "asks_payment_terms": payment_info["requested"],
            "payment_terms_mentioned": payment_info["terms"],
            "mentions_credit_terms": credit_terms,
            "asks_samples": asks_samples,
            "contact": contact_info,
        }

        if auto_generated:
            intent_label = "高（演示线索）"
            risk_label = "中"
            intent_points = [
                "用户未填写询盘，系统按目标国场景生成了一封含数量、CIF 目的港、合规文件与交期请求的演示询盘",
                "询盘明确询问 100 / 500 / 1,000 件阶梯与采购条件，采购意图清晰，但并非真实买家",
            ]
            risk_points = [
                "演示线索，未经过企业注册信息、收货地址或付款账户核验",
                "首次合作建议 30% T/T 定金，不接受赊账或货到付款",
            ]
            buyer_profile = f"目标国{get_category_label(runtime.category)}进口商 / 区域零售商（演示模拟）"
            source_label = "系统自动生成（用户未提供 buyer_inquiry）"
        else:
            if has_quantities and asks_docs:
                intent_label = "高"
            elif has_quantities or asks_docs or term_found or port_found:
                intent_label = "中"
            else:
                intent_label = "低"
            if credit_terms or (not has_quantities and not asks_docs):
                risk_label = "高"
            else:
                risk_label = "中"
            intent_points = []
            if has_quantities:
                intent_points.append(f"询盘提及 {', '.join(str(item) for item in requested_tiers)} 件等数量要求")
            else:
                intent_points.append("询盘未明确采购数量，需要先确认 MOQ 与目标数量")
            if asks_docs:
                if certifications:
                    intent_points.append(f"明确要求合规/认证文件：{', '.join(certifications)}")
                else:
                    intent_points.append("要求提供目标市场合规/认证文件")
            if term_found or port_found:
                requested_label = requested_incoterm if term_found else incoterm
                fallback_note = (
                    ""
                    if requested_label in {"FOB", "CIF"}
                    else f"；本单主报价按 {incoterm} 出具，并附 EXW/FOB/CIF/到门参考对照"
                )
                intent_points.append(f"贸易术语与目的港明确（{requested_label} / {port}）{fallback_note}")
            else:
                intent_points.append(f"未明确贸易术语/目的港，按 CIF {port} 回复并请买家确认")
            if target_price_offer:
                intent_points.append(
                    f"给出目标价 {target_price_offer['currency']} {target_price_offer['value']:g}"
                    f"（证据：“{target_price_offer['evidence']}”），需先用工具反算净利率后再决定是否还盘"
                )
            if lead_time_info["requested"]:
                requested_lead = lead_time_info.get("value") or "询问交期（未指定天数）"
                intent_points.append(f"关注交期：{requested_lead}")
            if payment_info["requested"]:
                terms_text = (
                    "、".join(payment_info["terms"])
                    if payment_info["terms"]
                    else "询问付款方式（未给出具体条件）"
                )
                intent_points.append(f"关注付款条件：{terms_text}")
            if asks_samples:
                intent_points.append("询问样品 / 打样机会")
            risk_points = ["首次合作，尚无历史交易记录，需核验买家公司、收货地址与付款账户"]
            if credit_terms:
                risk_points.append("询盘出现账期/赊销/货到付款信号，首次合作现金流与坏账风险偏高")
            if not asks_docs:
                risk_points.append("未明确合规文件要求，需在 PI 前按目标市场规则确认文件清单")
            if target_price_offer:
                risk_points.append("买家给出目标价/压价信号，不可直接接受；须先反算净利率并核对利润底线")
            profile_bits = []
            if contact_info.get("contact_name"):
                profile_bits.append(f"联系人 {contact_info['contact_name']}")
            if contact_info.get("company_name"):
                profile_bits.append(f"公司 {contact_info['company_name']}")
            buyer_profile = "以询盘原文为准" + ("；" + "；".join(profile_bits) if profile_bits else "") + "；企业身份与采购权限待核验"
            source_label = "用户提供"

        # 2) 确定性计算 100 / 500 / 1000 件阶梯
        event, detail = await self.call_tool(
            "calculate_cross_border_quote",
            {
                "cost_cny": request.cost_cny,
                "weight_kg": request.weight_kg,
                "target_country": country,
                "target_channel": "B2B询盘",
                "target_margin_rate": target_margin,
                "category": runtime.category,
                "quote_term": incoterm,
                "quantity": TIER_QUANTITIES[0],
                "price_includes_vat": False,
                "quantity_tiers": list(TIER_QUANTITIES),
            },
            message=(
                f"确定性报价 · B2B询盘 · {incoterm} {port} · 阶梯 100/500/1000 件 · "
                f"目标净利率 {fmt_pct(target_margin)}"
            ),
            phase=WorkflowPhase.quotation,
        )
        yield ("agent_event", event)
        if not detail.success:
            raise RuntimeError(f"B2B 阶梯报价计算失败：{detail.error}")
        calculator = detail.result
        tiers = list(calculator.get("tiered_quotes") or [])
        if len(tiers) != len(TIER_QUANTITIES):
            raise RuntimeError("阶梯报价结果数量不正确，未生成完整 100/500/1000 件报价")
        currency = str(tiers[0].get("currency") or calculator.get("market", {}).get("currency") or "USD")
        payment_provider = str(tiers[0].get("payment_provider") or "PayPal")

        target_tier_lines = _format_tier_lines(language, tiers, currency)
        english_tier_lines = _format_tier_lines("en", tiers, currency)
        target_docs_line = compliance_docs_line(language, country)
        english_docs_line = compliance_docs_line("en", country)
        target_email = build_reply_email(
            language=language,
            product_name=target_product_name,
            quantity_lines=target_tier_lines,
            docs_line=target_docs_line,
            port=port,
            incoterm=incoterm,
            contact_name=contact_info.get("contact_name", ""),
            company_name=contact_info.get("company_name", ""),
        )
        english_email = build_reply_email(
            language="en",
            product_name=english_product_name,
            quantity_lines=english_tier_lines,
            docs_line=english_docs_line,
            port=port,
            incoterm=incoterm,
            contact_name=contact_info.get("contact_name", ""),
            company_name=contact_info.get("company_name", ""),
        )

        tier_summaries = [
            {
                "quantity": int(tier["quantity"]),
                "volume_discount_rate": float(tier["volume_discount_rate"]),
                "fob_unit": float(tier["fob_unit"]),
                "cif_unit": float(tier["cif_unit"]),
                "exw_unit": tier.get("exw_unit"),
                "door_reference_unit": tier.get("door_reference_unit"),
                "fob_total": float(tier["fob_total"]),
                "cif_total": float(tier["cif_total"]),
                "gross_weight_kg": tier.get("gross_weight_kg"),
                "volumetric_weight_kg": tier.get("volumetric_weight_kg"),
                "chargeable_weight_kg": tier.get("chargeable_weight_kg"),
                "billing_basis": tier.get("billing_basis"),
                "package_dimensions_cm": tier.get("package_dimensions_cm"),
                "package_source": tier.get("package_source"),
                "packaging_factor": tier.get("packaging_factor"),
                "estimated_duty_rate": float(tier["estimated_duty_rate"]),
                "estimated_duty_total_cny": float(tier["estimated_duty_total_cny"]),
                "international_freight_unit_cny": tier.get("international_freight_unit_cny"),
                "logistics_total_cny": float(tier["logistics_total_cny"]),
                "platform_fee_total_cny": float(tier["platform_fee_total_cny"]),
                "payment_fee_total_cny": float(tier["payment_fee_total_cny"]),
                "payment_provider": tier.get("payment_provider"),
                "net_profit_unit_cny": float(tier["net_profit_unit_cny"]),
                "net_margin_rate": float(tier["net_margin_rate"]),
                "net_margin_percent": float(tier["net_margin_percent"]),
            }
            for tier in tiers
        ]

        follow_up_plan = _build_follow_up_plan(
            risk_label=risk_label,
            requirements=buyer_requirements,
            incoterm=incoterm,
            port=port,
            target_margin=target_margin,
            floor_margin=floor_margin,
        )
        summary = {
            "source": "InquiryCloserAgent",
            "currency": currency,
            "incoterm": incoterm,
            "port": port,
            "payment_provider": payment_provider,
            "quantity_tiers": list(TIER_QUANTITIES),
            "target_margin_rate": target_margin,
            "floor_margin_rate": floor_margin,
            "tiers": tier_summaries,
            "buyer_inquiry_auto_generated": auto_generated,
            "buyer_inquiry_source": source_label,
            "buyer_intent": intent_label,
            "risk_level": risk_label,
            "requested_incoterm": requested_incoterm if term_found else None,
            "quoted_incoterm": incoterm,
            "buyer_requirements": buyer_requirements,
            "follow_up_plan": follow_up_plan,
            "sensitivity": calculator.get("sensitivity"),
            "trade_terms": calculator.get("trade_terms"),
            "buyer_requests": {
                "requested_quantities": requested_tiers,
                "trade_term_found": term_found,
                "port_found": port_found,
                "requested_incoterm": requested_incoterm if term_found else None,
                "quoted_incoterm": incoterm,
                "asks_compliance_documents": asks_docs,
                "certifications": certifications,
                "target_price": target_price_offer,
                "asks_price": asks_price,
                "asks_lead_time": lead_time_info["requested"],
                "requested_lead_time": lead_time_info["value"],
                "asks_payment_terms": payment_info["requested"],
                "payment_terms_mentioned": payment_info["terms"],
                "mentions_credit_terms": credit_terms,
                "asks_samples": asks_samples,
            },
        }

        runtime.quote_result = {
            "calculator": calculator,
            "summary": summary,
            "inquiry_text": inquiry_text,
        }
        runtime.facts["inquiry"] = {
            "auto_generated": auto_generated,
            "source": source_label,
            "text": inquiry_text,
            "intent": intent_label,
            "risk": risk_label,
            "incoterm": incoterm,
            "port": port,
            "requested_tiers": requested_tiers,
            "requested_incoterm": requested_incoterm if term_found else None,
            "quoted_incoterm": incoterm,
            "asks_docs": asks_docs,
            "certifications": certifications,
            "target_price": target_price_offer,
            "buyer_requirements": buyer_requirements,
            "credit_terms": credit_terms,
        }
        runtime.facts["buyer_requirements"] = buyer_requirements
        runtime.facts["quotation"] = summary
        runtime.facts["quote_summary"] = summary
        runtime.facts["payment_provider"] = payment_provider
        runtime.facts["quotation_artifact_version"] = "v1"

        # 3) 第二段思考：用工具结果解释报价与风险
        first_tier = tier_summaries[0]
        yield (
            "agent_event",
            await self.think(
                prompt=(
                    f"阶梯报价已完成：{incoterm} {port}，支付通道 {payment_provider}。"
                    f"100 件 CIF {fmt_foreign(first_tier['cif_unit'], currency)}/件，"
                    f"单件净利 {fmt_cny(first_tier['net_profit_unit_cny'])}，净利率 {fmt_pct(first_tier['net_margin_rate'])}。\n"
                    "请用 3 句话给出售后跟进建议，并说明风险评级与付款条款之间的关系。"
                ),
                sandbox_text=(
                    f"报价结论：B2B 阶梯报价按目标净利率 {fmt_pct(target_margin)} 生成；"
                    f"100/500/1000 件 CIF 单价分别为 "
                    f"{fmt_foreign(tier_summaries[0]['cif_unit'], currency)} / "
                    f"{fmt_foreign(tier_summaries[1]['cif_unit'], currency)} / "
                    f"{fmt_foreign(tier_summaries[2]['cif_unit'], currency)}；"
                    f"B2B 支付通道按 {payment_provider} 估算，关税、物流、平台费与支付手续费均已计入。\n"
                    f"风险判断：{risk_label} 风险；买家意图 {intent_label}。"
                    + ("询盘为系统自动生成的演示线索，不应当作真实订单。" if auto_generated else "询盘由用户提供，仍需核验买家主体。")
                    + "\n跟进建议：先核验买家主体与收货地址，再发送 PI；坚持 30% T/T 定金 + 70% 发货前付清；"
                    "任何低于利润底线的还盘必须用同一工具复核后再决定。"
                ),
                phase=WorkflowPhase.quotation,
            ),
        )

        artifact = self.build_artifact(
            artifact_id="quotation_sheet",
            artifact_type=ArtifactType.quotation_sheet,
            title=f"海外 B2B 询盘报价单 · {country} · {request.product_name}",
            fmt=ArtifactFormat.markdown,
            content=self._render_quotation_sheet(
                inquiry_text=inquiry_text,
                source_label=source_label,
                auto_generated=auto_generated,
                buyer_profile=buyer_profile,
                intent_label=intent_label,
                risk_label=risk_label,
                intent_points=intent_points,
                risk_points=risk_points,
                target_product_name=target_product_name,
                english_product_name=english_product_name,
                language=language,
                language_name=language_name,
                category_label=category_label,
                incoterm=incoterm,
                port=port,
                currency=currency,
                payment_provider=payment_provider,
                target_margin=target_margin,
                floor_margin=floor_margin,
                tiers=tier_summaries,
                target_email=target_email,
                english_email=english_email,
                term_found=term_found,
                port_found=port_found,
                asks_docs=asks_docs,
                credit_terms=credit_terms,
                prior_review=prior_review,
                calculator=calculator,
                buyer_requirements=buyer_requirements,
                follow_up_plan=follow_up_plan,
                requested_incoterm=requested_incoterm if term_found else None,
                tier_details=tiers,
            ),
        )
        async for item in self.publish_artifact(
            artifact,
            phase=WorkflowPhase.quotation,
            message=(
                f"《海外 B2B 询盘报价单》已生成：100/500/1000 件阶梯，"
                f"{language_name} + English 双语回复邮件，买家意图 {intent_label}、风险 {risk_label}，"
                f"支付通道 {payment_provider}。"
            ),
        ):
            yield item

    # ------------------------------------------------------------------
    # 报价单渲染
    # ------------------------------------------------------------------
    def _render_quotation_sheet(
        self,
        *,
        inquiry_text: str,
        source_label: str,
        auto_generated: bool,
        buyer_profile: str,
        intent_label: str,
        risk_label: str,
        intent_points: list[str],
        risk_points: list[str],
        target_product_name: str,
        english_product_name: str,
        language: str,
        language_name: str,
        category_label: str,
        incoterm: str,
        port: str,
        currency: str,
        payment_provider: str,
        target_margin: float,
        floor_margin: float,
        tiers: list[dict[str, Any]],
        target_email: str,
        english_email: str,
        term_found: bool,
        port_found: bool,
        asks_docs: bool,
        credit_terms: bool,
        prior_review: dict[str, Any],
        calculator: dict[str, Any],
        buyer_requirements: dict[str, Any],
        follow_up_plan: list[dict[str, str]],
        requested_incoterm: str | None,
        tier_details: list[dict[str, Any]],
    ) -> str:
        request = self.runtime.request
        terms = COMMERCIAL_TERMS.get(language, COMMERCIAL_TERMS["en"])
        tier_note = str(calculator.get("tier_discount_note") or "")
        payment_provider_note = (
            f"支付手续费按 B2B询盘渠道的 {payment_provider} 费率估算；"
            "若最终采用 T/T 电汇，银行手续费另计；独立站渠道则按 Stripe 费率口径。"
        )

        price_rows = "\n".join(
            "| {qty} | {discount} | {fob} | {cif} | {fob_total} | {cif_total} | {margin} |".format(
                qty=f"{int(tier['quantity']):,}",
                discount=fmt_pct(tier["volume_discount_rate"], 0),
                fob=fmt_foreign(tier["fob_unit"], currency),
                cif=fmt_foreign(tier["cif_unit"], currency),
                fob_total=fmt_foreign(tier["fob_total"], currency),
                cif_total=fmt_foreign(tier["cif_total"], currency),
                margin=fmt_pct(tier["net_margin_rate"]),
            )
            for tier in tiers
        )
        cost_rows = "\n".join(
            "| {qty} | {duty_rate} | {duty_total} | {logistics} | {platform} | {payment} | {provider} | {profit} | {margin} |".format(
                qty=f"{int(tier['quantity']):,}",
                duty_rate=fmt_pct(tier["estimated_duty_rate"]),
                duty_total=fmt_cny(tier["estimated_duty_total_cny"]),
                logistics=fmt_cny(tier["logistics_total_cny"]),
                platform=fmt_cny(tier["platform_fee_total_cny"]),
                payment=fmt_cny(tier["payment_fee_total_cny"]),
                provider=tier.get("payment_provider") or payment_provider,
                profit=fmt_cny(tier["net_profit_unit_cny"]),
                margin=fmt_pct(tier["net_margin_rate"]),
            )
            for tier in tiers
        )

        if language == "en":
            email_section = (
                f"目标国语言为 English，目标语言版本与英文版本一致，以下为发送版（英文）。\n\n"
                f"### 3.1 回复邮件（English · 目标国语言 / English）\n\n"
                f"{_code_block(english_email, 'text')}\n"
            )
        else:
            email_section = (
                f"两封邮件使用同一组确定性报价与条款；目标语言版本用于直接发送，英文版本用于国际团队复核或转发。\n\n"
                f"### 3.1 回复邮件（{language_name} · 目标国语言）\n\n"
                f"{_code_block(target_email, 'text')}\n\n"
                f"### 3.2 Reply email（English）\n\n"
                f"{_code_block(english_email, 'text')}\n"
            )

        review_line = (
            f"前置合规复核：已通过（{prior_review.get('version', '—')}，"
            f"第 {prior_review.get('round', '—')} 轮）"
            if prior_review
            else "前置合规复核：未记录（本询盘报价前应确认合规复核已通过）"
        )

        # ---- Step 5：买家诉求、贸易术语、计费重、成本拆解、敏感性与跟进策略 ----
        req = buyer_requirements or {}
        moq = req.get("moq") or {}
        target_price = req.get("target_price")
        certs = req.get("certifications") or []
        requested_quantities = req.get("requested_quantities") or []
        contact = req.get("contact") or {}
        payment_mentions = req.get("payment_terms_mentioned") or []
        payment_text = "、".join(payment_mentions) if payment_mentions else "未指定具体方式"
        if req.get("mentions_credit_terms"):
            payment_text += "；出现账期/赊销信号"
        moq_value = moq.get("value")
        moq_text = (
            f"{int(moq_value):,} 件（{moq.get('basis')}）"
            if moq_value is not None
            else "未明确"
        )
        target_price_text = (
            f"{target_price.get('currency')} {float(target_price.get('value')):g}"
            f"（证据：“{target_price.get('evidence')}”）"
            if target_price
            else "未给出目标价"
        )
        lead_text = (
            f"{req.get('requested_lead_time')}（买家提出）"
            if req.get("requested_lead_time")
            else ("询问交期，未指定天数" if req.get("asks_lead_time") else "未明确")
        )
        requested_term = (req.get("incoterm") or {}).get("requested")
        requirement_rows = [
            (
                "采购数量 / MOQ",
                f"阶梯：{', '.join(f'{int(x):,}' for x in requested_quantities) or '未明确'}；MOQ：{moq_text}",
                f"按 {TIER_QUANTITIES[0]} 件起报，覆盖 100 / 500 / 1,000 件三档；更大数量用同一工具另算。",
            ),
            (
                "目标价 / 价格",
                target_price_text,
                (
                    "不直接接受目标价；用同一计算器按同数量/同贸易术语反推净利率，低于 "
                    f"{fmt_pct(floor_margin)} 底线时给还盘或替代方案。"
                    if target_price
                    else "已按目标净利率反推三档报价；若买家给目标价，先反算净利率再决定还盘。"
                ),
            ),
            (
                "贸易术语 / 目的港",
                f"买家提及：{requested_term or '未明确'}；目的港：{req.get('port', {}).get('requested') or '未明确'}",
                f"主报价按 {incoterm} {port} 出具；EXW / FOB / 目的港 CIF / 到门参考对照见 2.4，"
                "其他术语不替代主报价口径。",
            ),
            (
                "认证 / 合规文件",
                "、".join(certs) if certs else ("要求合规文件（未指定清单）" if asks_docs else "未明确"),
                f"按 {compliance_docs_hint('en', request.target_country)} 准备；正式 PI 前补齐证书/报告编号。",
            ),
            (
                "交期",
                lead_text,
                f"按目标语言邮件口径：{terms['lead_time']}；以定金到账、包装与合规文件确认为起算。",
            ),
            (
                "付款方式",
                payment_text,
                f"建议 {terms['payment_terms']}；首次合作不接受 OA / 货到付款。",
            ),
        ]
        if req.get("asks_samples"):
            requirement_rows.append(
                ("样品 / 打样", "买家询问样品或打样", "先确认样品费、打样周期与运费承担；样品费可按首单条件抵扣。")
            )
        requirement_table = "\n".join(
            f"| {_md_safe(a)} | {_md_safe(b)} | {_md_safe(c)} |"
            for a, b, c in requirement_rows
        )
        follow_up_table = "\n".join(
            f"| {_md_safe(item.get('stage', ''))} | {_md_safe(item.get('timing', ''))} | "
            f"{_md_safe(item.get('action', ''))} | {_md_safe(item.get('success_gate', ''))} |"
            for item in follow_up_plan
        )
        business_tip_rows = get_business_tips(request.target_country)
        business_tip_table = "\n".join(
            f"| {_md_safe(item.get('topic', ''))} | {_md_safe(item.get('tip', ''))} |"
            for item in business_tip_rows
        )
        shipping = (calculator.get("market") or {}).get("shipping") or {}
        fulfillment_rows = [
            (
                "样品 / 打样",
                "先确认样品费、打样周期、运费与签样标准；样品确认后再锁大货；"
                "样品费是否抵扣、打样修改次数写入 PI。",
                "不口头承诺免费打样/包邮；未签样不量产",
            ),
            (
                "交期 / 备货",
                f"交期按 `{terms['lead_time']}`，以定金到账、包装与合规文件确认为起算；"
                "为法定节假日、订舱与验货留缓冲；任何变更先更新 PI 与交期。",
                "不承诺未锁产能的交期；不接无缓冲急单",
            ),
            (
                "收款 / 交易安全",
                "首次合作坚持 30% T/T 定金、70% 发货前付清；核验公司注册、收货地址、联系人与付款账户"
                "（视频/电话回拨确认）；不接受个人账户或第三方代付。",
                "不接受 OA、赊账、货到付款；大额加信用保险/L/C",
            ),
            (
                "验货 / 单证",
                "量产前确认包装、标签与合规文件；出货前抽检并留照片/报告；核对提单、箱单、发票与目的港；"
                "证单不齐不发货，到港前提醒清关与尾程。",
                "不交付与 PI 不一致的规格；不伪造/借用证书",
            ),
            (
                "汇率 / 运费",
                f"报价有效期 `{terms['validity']}`；计费重 "
                f"{float(shipping.get('chargeable_weight_kg') or request.weight_kg):g}kg；"
                "箱规、数量或目的港变更须复算；旺季提前锁舱并根据需要锁汇。",
                "不以口头价成交；不吸收未锁定的汇率/运费大波动",
            ),
            (
                "素材 / 知识产权",
                "只使用自有或已授权素材、评价、字体与商标；买家提供品牌或私标时先确认授权与商标检索，"
                "不虚构用户评价或使用未授权名人/音乐。",
                "不侵权、不伪造评价、不借用认证标志",
            ),
        ]
        fulfillment_table = "\n".join(
            f"| {_md_safe(a)} | {_md_safe(b)} | {_md_safe(c)} |"
            for a, b, c in fulfillment_rows
        )

        def _term_value(value: Any) -> str:
            return fmt_foreign(float(value), currency) if value is not None else "—"

        trade_term_rows = "\n".join(
            f"| {int(tier.get('quantity', 0)):,} | {_term_value(tier.get('exw_unit'))} | "
            f"{_term_value(tier.get('fob_unit'))} | {_term_value(tier.get('cif_unit'))} | "
            f"{_term_value(tier.get('door_reference_unit'))} |"
            for tier in tier_details
        )
        dims = shipping.get("estimated_package_dimensions_cm") or []
        dims_text = " × ".join(f"{float(item):g}" for item in dims) if dims else "—"
        package_source = "实际箱规" if shipping.get("package_source") == "provided" else "品类包装体积系数"
        factor_text = (
            f"（系数 {float(shipping.get('packaging_factor')):g}）"
            if shipping.get("packaging_factor") is not None
            else ""
        )
        chargeable_lines = [
            f"- 实重 **{float(shipping.get('gross_weight_kg') or request.weight_kg):g} kg**；"
            f"估算箱规 **{dims_text} cm**；体积 **{float(shipping.get('package_volume_cm3') or 0):,.2f} cm³**；"
            f"体积重 **{float(shipping.get('volumetric_weight_kg') or 0):g} kg**；"
            f"**计费重 {float(shipping.get('chargeable_weight_kg') or request.weight_kg):g} kg**"
            f"（判定：`{shipping.get('billing_basis', '—')}`）。",
            f"- 箱规来源：{package_source}{factor_text}；体积重除数 {shipping.get('volumetric_divisor', 6000)} cm³/kg；"
            f"计费重按 {shipping.get('weight_rounding_step_kg', 0.5):g}kg 向上进位。",
            f"- 国际运费 = 基础运费 {fmt_cny(shipping.get('base_freight_cny', 0))} + "
            f"计费重 × {fmt_cny(shipping.get('per_kg_cny', 0))}/kg = **{fmt_cny(shipping.get('estimated_freight_cny', 0))}**。"
            + (" FOB 口径下国际运费与保险由买方承担。" if incoterm == "FOB" else ""),
        ]
        first_detail = tier_details[0] if tier_details else {}
        cost_stack = first_detail.get("unit_cost_stack") or calculator.get("unit_cost_stack") or {}
        cost_stack_rows = "\n".join(
            f"| {_md_safe(item.get('label', ''))} | {fmt_cny(item.get('amount_cny', 0))} | "
            f"{fmt_pct(item.get('share_of_net_revenue', 0))} |"
            for item in (cost_stack.get("items") or [])
        )
        sensitivity = first_detail.get("sensitivity") or calculator.get("sensitivity") or {}
        sensitivity_rows = "\n".join(
            f"| {_md_safe(item.get('driver', ''))} | {_md_safe(item.get('shock', ''))} | "
            f"{_md_safe(item.get('description', ''))} | {fmt_pct(item.get('net_margin_rate', 0))} | "
            f"{float(item.get('delta_margin_pp') or 0):+.2f} pp | {fmt_cny(item.get('net_profit_cny', 0))} |"
            for item in (sensitivity.get("scenarios") or [])
        )
        incoterm_note = (
            f"> 买家提及贸易术语 **{requested_incoterm}**；本单主报价按 **{incoterm} {port}** 出具，"
            "EXW / FOB / 目的港 CIF / 到门参考见 2.4。\n"
            if requested_incoterm and requested_incoterm != incoterm
            else ""
        )

        lines: list[str] = [
            f"# 海外 B2B 询盘报价单 · {request.target_country} · {request.product_name}",
            "",
            f"> 版本：**v1** ｜ 目标语言：**{language_name}** ｜ 渠道：**B2B询盘** ｜ "
            f"品类：{category_label} ｜ 贸易术语：**{incoterm} {port}** ｜ 币种：**{currency}**",
            f"> 报价口径：100 / 500 / 1,000 件阶梯；目标净利率 {fmt_pct(target_margin)}；"
            f"利润底线 {fmt_pct(floor_margin)}（来自长期记忆）；支付通道估算：{payment_provider}。",
            f"> {review_line}",
            incoterm_note.rstrip("\n") if incoterm_note else "",
            "",
            "## 1. 买家意图与风险评级",
            "",
            f"- **询盘来源**：{source_label}",
            f"- **买家画像**：{buyer_profile}",
            f"- **目标语言**：{language_name}（{language}）",
            f"- **采购意图**：**{intent_label}**",
            f"- **交易风险**：**{risk_label}**",
            "- **建议跟进**：先核验买家主体与收货地址 → 发送 PI → 确认合规文件与交期 → 再排产/打样。",
            "",
            "| 维度 | 评级 | 判断依据 |",
            "|---|---|---|",
            f"| 采购意图 | {intent_label} | {'；'.join(intent_points)} |",
            f"| 交易风险 | {risk_label} | {'；'.join(risk_points)} |",
            "",
            "### 询盘原文",
            "",
            _quote_block(inquiry_text),
            "",
        ]
        if auto_generated:
            lines.extend(
                [
                    "> 说明：用户未填写 `buyer_inquiry`，以上询盘由系统按目标国 B2B 场景自动生成，"
                    "用于演示报价与双语回复流程；它不是真实买家订单，报价前仍需核验真实买家身份。",
                    "",
                ]
            )

        lines.extend(
            [
                "### 1.1 买家核心诉求提取与响应",
                "",
                "从询盘原文中逐项提取买家真正要什么，并把本单可以承诺的范围写清楚；"
                "客户未指定的项目不替客户默认接受，也未给出的价格条件不擅自让步。",
                "",
                "| 买家诉求 | 询盘证据 / 解析 | 本单回应与边界 |",
                "|---|---|---|",
                requirement_table,
                "",
                "> 说明：以上“证据”来自 `buyer_inquiry` 原文（或自动生成询盘）；"
                "具体证书编号、签名与联系人仍须在正式 PI / 邮件中补全。",
                "",
            ]
        )

        lines.extend(
            [
                f"## 2. 结构化阶梯报价明细表（{incoterm} {port}）",
                "",
                f"金额口径：FOB/CIF 为 {currency}，关税、物流、平台/支付手续费与净利为人民币；"
                f"目标净利率 {fmt_pct(target_margin)}。",
                "",
                "### 2.1 阶梯单价与总额",
                "",
                "| 数量 | 批量折扣 | FOB 单价 | CIF 单价 | FOB 总额 | CIF 总额 | 净利率 |",
                "|---:|---:|---:|---:|---:|---:|---:|",
                price_rows,
                "",
                "### 2.2 成本、税费、物流、手续费与净利",
                "",
                "| 数量 | 关税税率 | 预估关税(总) | 国际头程+尾程物流(总) | 平台费(总) | 支付手续费(总) | 支付通道 | 单件净利 | 净利率 |",
                "|---:|---:|---:|---:|---:|---:|---|---:|---:|",
                cost_rows,
                "",
                f"- 物流口径：国际头程+尾程合计为 {fmt_cny(tiers[0]['logistics_total_cny'])}（100 件档）；"
                "B2B 渠道尾程为 0，DTC/独立站场景的尾程派送成本另计。",
                f"- 平台费按渠道 profile 计算；{payment_provider_note}",
                f"- {tier_note}",
                "- 预估关税按品类平均税率估算，不是 HS 编码级完税价格核定；正式报价前须复核。",
                "- 本表所有金额均来自本次 `calculate_cross_border_quote` 工具出参，没有在邮件或正文中另行口算价格。",
                "",
                "### 2.3 计费重与包装判定",
                "",
                *chargeable_lines,
                "- 箱规、体积重与计费重只影响物流成本与报价；不会改变买家已确认的贸易术语，也不会把演示包装假设写成供应商承诺。",
                "",
                "### 2.4 EXW / FOB / 目的港 CIF / 到门参考报价对比",
                "",
                f"币种：{currency}；本单主报价术语：**{incoterm} {port}**。以下四种口径按同一成本、"
                "同一阶梯折扣与同一目标净利率推导，供买家比较“到哪一段为止”。",
                "",
                "| 数量 | EXW 参考 | FOB 装运港 | CIF 目的港 | 到门参考（含预估关税 + 尾程） |",
                "|---:|---:|---:|---:|---:|",
                trade_term_rows,
                "",
                "- EXW 参考 = FOB 报价 − 国内操作费 − 出口单证费；到门参考 = CIF + 预估进口关税 + 尾程 + 清关系数（到岸税基 × 1.0%）。",
                "- 到门参考不含进口 VAT/GST，不是正式 DDP 报价；其他非主报价术语仅用于对比，不替代 2.1 的阶梯主报价口径。",
                "- 计费重判定会影响 CIF 与到门参考；若买家改港、改箱规或走海运整柜，应按实际货代报价重新计算。",
                "",
                "### 2.5 100 件档单位成本拆解（与净收入对账）",
                "",
                f"基准：100 件档不含 VAT/GST 的净收入 **{fmt_cny(cost_stack.get('net_revenue_cny', 0))}/件**；"
                "每项按占净收入的比例展示，最后一项为单件净利。",
                "",
                "| 成本项 | 金额（CNY/件） | 占净收入 |",
                "|---|---:|---:|",
                cost_stack_rows,
                "",
                f"- 对账结果：{'一致' if cost_stack.get('reconciles') else '存在舍入差异'}；"
                "B2B CIF 口径下关税与尾程由买方承担，FOB 口径下国际运费与保险由买方承担。",
                f"- {cost_stack.get('note', '')}",
                "",
                "### 2.6 汇率 / 运费敏感性（外币报价不变）",
                "",
                f"基准 100 件档净利率 **{fmt_pct(sensitivity.get('base_net_margin_rate', 0))}**；"
                "以下为单变量压力测试（非承诺），用于设置报价有效期、锁汇与货代确认节奏：",
                "",
                "| 变量 | 冲击 | 情景 | 净利率 | 净利率变动 | 单件净利 |",
                "|---|---|---|---:|---:|---:|",
                sensitivity_rows,
                "",
                f"- {sensitivity.get('basis', '')}",
                f"- {sensitivity.get('note', '')}",
                "",
                "## 3. 双语专业回复邮件",
                "",
                email_section,
                "",
            ]
        )

        lines.extend(
            [
                "## 4. 付款与风控条款",
                "",
                f"- **MOQ 与阶梯**：MOQ 为 {TIER_QUANTITIES[0]} 件；报价覆盖 100 / 500 / 1,000 件三档，"
                "更大数量需用同一计算器另行核算。",
                "- **建议付款条件**：30% T/T 定金，70% 发货前付清（或见提单副本后付清）；"
                "首次合作不接受赊账、OA 或货到付款。",
                "- **备选方案**：100% 前 T/T 可讨论优先排产；大额订单可接受不可撤销即期 L/C，"
                "开证及银行费用由买方承担。",
                f"- **交期**：{terms['lead_time']}；以收到定金和确认包装/合规文件后起算。",
                f"- **报价有效期**：{terms['validity']}；逾期需重新核价。",
                f"- **价格底线**：按目标净利率 {fmt_pct(target_margin)}、底线 {fmt_pct(floor_margin)} 报价；"
                "若买家给出目标价/还盘，必须用 `calculate_cross_border_quote` 按同一数量、贸易术语与渠道复核净利率后再决定，"
                "不得绕过工具直接让价。",
                f"- **合规与交付**：{compliance_docs_hint('en', request.target_country)} 等适用文件随货或在发货前提供；"
                "如买家要求额外认证、验厂或第三方验货，费用与周期另行确认。",
                "- **反欺诈**：核验买家公司注册信息、收货地址、联系人与付款账户；不接受向个人账户付款或第三方代付；"
                "大额订单建议使用可追踪的银行通道与清晰的 PI/合同。",
                "- **汇率与运费风险**：本报价基于演示汇率与运费快照；正式 PI 前按最新货代、汇率和收单费率复核，"
                "必要时设置报价有效期或调价条款。",
                "",
                "## 5. 后续跟进策略与行动清单",
                "",
                f"按买家意图 **{intent_label}**、交易风险 **{risk_label}** 给出 14 天跟单节奏；"
                "具体时间可按时区调整，任何价格变更必须先过同一计算器。",
                "",
                "| 阶段 | 触发时机 | 行动 | 推进条件 |",
                "|---|---|---|---|",
                follow_up_table,
                "",
                "### 5.1 首单履约与风控提醒",
                "",
                "| 风险点 | 首单动作 / 话术边界 | 红线 |",
                "|---|---|---|",
                fulfillment_table,
                "",
                "### 5.2 跨文化商务沟通提示",
                "",
                "| 环节 | 建议 |",
                "|---|---|",
                business_tip_table,
                "",
                "> 沟通提示属演示型经验清单，帮助减少“语言对了但节奏不对”的失误；"
                "不替代当地法律、税务或商会意见。",
                "",
                "> 跟单说明：如果买家提出账期、目标价或第三方代付，先回到主体核验与净利率复核；"
                "本报价单不替代正式合同、形式发票与律师/合规意见。",
                "",
                "## 6. 计算口径与假设",
                "",
                f"- 工具：`calculate_cross_border_quote`（B2B询盘，{incoterm}，quantity=100，quantity_tiers={list(TIER_QUANTITIES)}）。",
                f"- 目标市场：{request.target_country}（{request.target_country} 市场组）；出厂成本 ¥{request.cost_cny:,.2f}/件，"
                f"单件重量 {request.weight_kg} kg；目标净利率 {fmt_pct(target_margin)}，底线 {fmt_pct(floor_margin)}。",
                f"- 支付通道：{payment_provider}（B2B 渠道）；平台/支付/营销预留按渠道 profile 计入。",
                "- 数量阶梯仅对出厂成本应用演示批量折扣；其余固定成本与费率不因数量自动摊薄，"
                "正式首单前须替换为供应商真实阶梯价。",
                "- 关税为品类平均税率估算；头程运费按计费重量与市场基础运费估算；"
                "计费重取实重/体积重较大值并按 0.5kg 进位；保险、尾程与收单费率均为演示口径。",
                f"- 询盘解析：贸易术语 {'已明确' if term_found else '未明确（按 CIF 处理）'}；"
                f"目的港 {'已明确' if port_found else f'未明确（按 {port} 处理）'}；"
                f"合规文件 {'已要求' if asks_docs else '未明确'}；"
                f"账期信号 {'有' if credit_terms else '无'}。",
                "- 汇率、运费、关税与费率来源为演示快照；正式首单前以货代、海关、银行/收单机构与供应商最新数据复核。",
                "",
                "> 说明：本报价单中自动生成的买家询盘为演示用途，不代表真实采购承诺；"
                "英文与目标语言邮件均为待发送草稿，方括号中的签名/联系人信息需在发送前补全。",
                "",
            ]
        )
        return "\n".join(lines).strip() + "\n"
