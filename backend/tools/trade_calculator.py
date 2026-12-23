"""确定性跨境财务计算工具。

设计原则：
1. 所有金额、费率、汇率用 Decimal 计算，避免大模型心算与浮点误差；
2. 汇率、运费、关税、费率全部是“可解释的假设快照”，并在输出中逐项列明；
3. 同时支持“给定目标售价”与“给定目标净利率”两种反推模式；
4. 输出 FOB / CIF 报价、平台/支付手续费、关税、净利润率，供前端透明展示。

这是竞赛演示用的财务模型，不是正式报价单；真实交易请替换实时汇率、
货代报价、HS 编码对应的实际税率以及平台/收单机构的最新费率。
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from typing import Any

# ---------------------------------------------------------------------------
# 常量与演示数据（静态快照，可在 Step 2 接入实时数据源）
# ---------------------------------------------------------------------------

FX_REFERENCE_DATE = "2026-12-01"
FX_SOURCE = "内置演示汇率快照（静态）"
TARIFF_SOURCE = "内置平均关税演示规则库（静态，非 HS 级税率）"

CATEGORIES = (
    "general",
    "electronics",
    "smart_home",
    "beauty",
    "fashion",
    "pet",
    "outdoor",
    "toys",
)

_CATEGORY_ALIASES = {
    "general": "general",
    "通用": "general",
    "其他": "general",
    "other": "general",
    "electronics": "electronics",
    "electronic": "electronics",
    "consumer_electronics": "electronics",
    "电子": "electronics",
    "电子产品": "electronics",
    "消费电子": "electronics",
    "3c": "electronics",
    "smart_home": "smart_home",
    "smart home": "smart_home",
    "智能家居": "smart_home",
    "家居": "smart_home",
    "home": "smart_home",
    "beauty": "beauty",
    "cosmetics": "beauty",
    "cosmetic": "beauty",
    "美妆": "beauty",
    "护肤": "beauty",
    "化妆品": "beauty",
    "fashion": "fashion",
    "apparel": "fashion",
    "clothing": "fashion",
    "服饰": "fashion",
    "服装": "fashion",
    "时尚": "fashion",
    "pet": "pet",
    "pets": "pet",
    "宠物": "pet",
    "宠物用品": "pet",
    "outdoor": "outdoor",
    "camping": "outdoor",
    "户外": "outdoor",
    "露营": "outdoor",
    "toys": "toys",
    "toy": "toys",
    "玩具": "toys",
    "儿童玩具": "toys",
}

_CHANNEL_ALIASES = {
    "独立站": "独立站",
    "独立站/自建站": "独立站",
    "自建站": "独立站",
    "官网": "独立站",
    "dtc": "独立站",
    "independent_site": "独立站",
    "shopify": "独立站",
    "tiktok": "TikTok",
    "tiktok_shop": "TikTok",
    "tiktok shop": "TikTok",
    "tk": "TikTok",
    "抖音海外版": "TikTok",
    "b2b询盘": "B2B询盘",
    "b2b": "B2B询盘",
    "b2b_inquiry": "B2B询盘",
    "b2b inquiry": "B2B询盘",
    "询盘": "B2B询盘",
    "外贸询盘": "B2B询盘",
}


@dataclass(frozen=True)
class Market:
    name: str
    code: str
    market_group: str
    currency: str
    fx_cny_per_unit: Decimal
    freight_base_cny: Decimal
    freight_per_kg_cny: Decimal
    last_mile_cny: Decimal
    vat_rate: Decimal
    aliases: tuple[str, ...]


MARKETS: dict[str, Market] = {
    "美国": Market(
        name="美国",
        code="US",
        market_group="US",
        currency="USD",
        fx_cny_per_unit=Decimal("7.10"),
        freight_base_cny=Decimal("58"),
        freight_per_kg_cny=Decimal("42"),
        last_mile_cny=Decimal("31"),
        vat_rate=Decimal("0.00"),
        aliases=("United States", "United States of America", "USA", "US", "U.S.", "U.S.A.", "America"),
    ),
    "德国": Market(
        name="德国",
        code="DE",
        market_group="EU",
        currency="EUR",
        fx_cny_per_unit=Decimal("7.72"),
        freight_base_cny=Decimal("62"),
        freight_per_kg_cny=Decimal("45"),
        last_mile_cny=Decimal("26"),
        vat_rate=Decimal("0.19"),
        aliases=("Germany", "Deutschland", "DE", "GER"),
    ),
    "法国": Market(
        name="法国",
        code="FR",
        market_group="EU",
        currency="EUR",
        fx_cny_per_unit=Decimal("7.72"),
        freight_base_cny=Decimal("64"),
        freight_per_kg_cny=Decimal("46"),
        last_mile_cny=Decimal("27"),
        vat_rate=Decimal("0.20"),
        aliases=("France", "FR"),
    ),
    "英国": Market(
        name="英国",
        code="GB",
        market_group="UK",
        currency="GBP",
        fx_cny_per_unit=Decimal("9.02"),
        freight_base_cny=Decimal("60"),
        freight_per_kg_cny=Decimal("44"),
        last_mile_cny=Decimal("25"),
        vat_rate=Decimal("0.20"),
        aliases=("United Kingdom", "UK", "U.K.", "GB", "Great Britain", "Britain"),
    ),
    "日本": Market(
        name="日本",
        code="JP",
        market_group="JP",
        currency="JPY",
        fx_cny_per_unit=Decimal("0.0475"),
        freight_base_cny=Decimal("42"),
        freight_per_kg_cny=Decimal("28"),
        last_mile_cny=Decimal("20"),
        vat_rate=Decimal("0.10"),
        aliases=("Japan", "JP", "日本国"),
    ),
    "澳大利亚": Market(
        name="澳大利亚",
        code="AU",
        market_group="AU",
        currency="AUD",
        fx_cny_per_unit=Decimal("4.67"),
        freight_base_cny=Decimal("68"),
        freight_per_kg_cny=Decimal("48"),
        last_mile_cny=Decimal("32"),
        vat_rate=Decimal("0.10"),
        aliases=("Australia", "AU", "澳洲"),
    ),
    "加拿大": Market(
        name="加拿大",
        code="CA",
        market_group="CA",
        currency="CAD",
        fx_cny_per_unit=Decimal("5.18"),
        freight_base_cny=Decimal("66"),
        freight_per_kg_cny=Decimal("47"),
        last_mile_cny=Decimal("28"),
        vat_rate=Decimal("0.05"),
        aliases=("Canada", "CA"),
    ),
    "新加坡": Market(
        name="新加坡",
        code="SG",
        market_group="SG",
        currency="SGD",
        fx_cny_per_unit=Decimal("5.32"),
        freight_base_cny=Decimal("36"),
        freight_per_kg_cny=Decimal("24"),
        last_mile_cny=Decimal("18"),
        vat_rate=Decimal("0.09"),
        aliases=("Singapore", "SG"),
    ),
    "阿联酋": Market(
        name="阿联酋",
        code="AE",
        market_group="AE",
        currency="AED",
        fx_cny_per_unit=Decimal("1.93"),
        freight_base_cny=Decimal("66"),
        freight_per_kg_cny=Decimal("43"),
        last_mile_cny=Decimal("25"),
        vat_rate=Decimal("0.05"),
        aliases=("United Arab Emirates", "UAE", "U.A.E.", "AE", "阿拉伯联合酋长国"),
    ),
}

SUPPORTED_COUNTRIES = tuple(MARKETS.keys())

_MARKET_ALIAS_LOOKUP: dict[str, str] = {}
for _market in MARKETS.values():
    for _alias in (_market.name, _market.code, *_market.aliases):
        _MARKET_ALIAS_LOOKUP[_alias.strip().lower()] = _market.name

_GENERAL_DUTY: dict[str, Decimal] = {
    "美国": Decimal("0.035"),
    "德国": Decimal("0.042"),
    "法国": Decimal("0.042"),
    "英国": Decimal("0.035"),
    "日本": Decimal("0.030"),
    "澳大利亚": Decimal("0.050"),
    "加拿大": Decimal("0.050"),
    "新加坡": Decimal("0.000"),
    "阿联酋": Decimal("0.050"),
}

_DUTY_OVERRIDES: dict[str, dict[str, Decimal]] = {
    "美国": {
        "electronics": Decimal("0.025"),
        "smart_home": Decimal("0.030"),
        "beauty": Decimal("0.030"),
        "fashion": Decimal("0.145"),
        "pet": Decimal("0.030"),
        "outdoor": Decimal("0.050"),
        "toys": Decimal("0.000"),
    },
    "德国": {
        "electronics": Decimal("0.000"),
        "smart_home": Decimal("0.027"),
        "beauty": Decimal("0.040"),
        "fashion": Decimal("0.120"),
        "pet": Decimal("0.040"),
        "outdoor": Decimal("0.047"),
        "toys": Decimal("0.000"),
    },
    "法国": {
        "electronics": Decimal("0.000"),
        "smart_home": Decimal("0.027"),
        "beauty": Decimal("0.040"),
        "fashion": Decimal("0.120"),
        "pet": Decimal("0.040"),
        "outdoor": Decimal("0.047"),
        "toys": Decimal("0.000"),
    },
    "英国": {
        "electronics": Decimal("0.000"),
        "smart_home": Decimal("0.035"),
        "beauty": Decimal("0.040"),
        "fashion": Decimal("0.120"),
        "pet": Decimal("0.035"),
        "outdoor": Decimal("0.047"),
        "toys": Decimal("0.000"),
    },
    "日本": {
        "electronics": Decimal("0.000"),
        "smart_home": Decimal("0.030"),
        "beauty": Decimal("0.055"),
        "fashion": Decimal("0.095"),
        "pet": Decimal("0.030"),
        "outdoor": Decimal("0.047"),
        "toys": Decimal("0.000"),
    },
    "澳大利亚": {
        "fashion": Decimal("0.100"),
    },
    "加拿大": {
        "electronics": Decimal("0.000"),
        "smart_home": Decimal("0.060"),
        "beauty": Decimal("0.065"),
        "fashion": Decimal("0.180"),
        "pet": Decimal("0.065"),
        "outdoor": Decimal("0.065"),
        "toys": Decimal("0.000"),
    },
    "新加坡": {},
    "阿联酋": {
        "electronics": Decimal("0.050"),
        "smart_home": Decimal("0.050"),
        "beauty": Decimal("0.050"),
        "fashion": Decimal("0.050"),
        "pet": Decimal("0.050"),
        "outdoor": Decimal("0.050"),
        "toys": Decimal("0.050"),
    },
}


@dataclass(frozen=True)
class ChannelProfile:
    name: str
    platform_rate: Decimal
    payment_rate: Decimal
    fixed_payment_fee_usd: Decimal
    marketing_rate: Decimal
    default_target_margin: Decimal
    uses_last_mile: bool


CHANNEL_PROFILES: dict[str, ChannelProfile] = {
    "独立站": ChannelProfile(
        name="独立站",
        platform_rate=Decimal("0.000"),
        payment_rate=Decimal("0.029"),          # Stripe 参考：2.9% + USD 0.30
        fixed_payment_fee_usd=Decimal("0.30"),
        marketing_rate=Decimal("0.120"),
        default_target_margin=Decimal("0.300"),
        uses_last_mile=True,
    ),
    "TikTok": ChannelProfile(
        name="TikTok",
        platform_rate=Decimal("0.060"),
        payment_rate=Decimal("0.029"),          # 支付通道参考
        fixed_payment_fee_usd=Decimal("0.30"),
        marketing_rate=Decimal("0.080"),
        default_target_margin=Decimal("0.280"),
        uses_last_mile=True,
    ),
    "B2B询盘": ChannelProfile(
        name="B2B询盘",
        platform_rate=Decimal("0.000"),
        payment_rate=Decimal("0.044"),          # PayPal 跨境收款参考：4.4% + USD 0.30
        fixed_payment_fee_usd=Decimal("0.30"),
        marketing_rate=Decimal("0.015"),
        default_target_margin=Decimal("0.180"),
        uses_last_mile=False,
    ),
}

# 出口参考报价的默认毛利（仅用于 DTC 场景展示“批发参考基价”）
REFERENCE_EXPORT_MARGIN = Decimal("0.150")
INSURANCE_RATE = Decimal("0.003")
DOMESTIC_HANDLING_RATE = Decimal("0.015")
DOMESTIC_HANDLING_MIN = Decimal("4.00")
EXPORT_DOC_RATE = Decimal("0.005")
EXPORT_DOC_MIN = Decimal("3.00")
CHARGEABLE_WEIGHT_STEP = Decimal("0.5")
CURRENCY_DECIMALS = {"JPY": 0}

# 物流与包装假设（演示口径，可被后续真实箱规/货代数据替换）
# 体积重 = 长 × 宽 × 高 ÷ 6000（cm³/kg）；未提供箱规时按品类包装体积系数
# （体积重/实重）估算，再与实重比较取大值，按 0.5kg 向上进位为计费重。
VOLUMETRIC_DIVISOR = Decimal("6000")
PACKAGING_VOLUME_FACTORS: dict[str, Decimal] = {
    "general": Decimal("1.20"),
    "electronics": Decimal("1.25"),
    "smart_home": Decimal("1.35"),
    "beauty": Decimal("1.10"),
    "fashion": Decimal("1.30"),
    "pet": Decimal("1.60"),
    "outdoor": Decimal("1.05"),
    "toys": Decimal("1.55"),
}
PACKAGE_ASPECT_RATIO = (Decimal("1.35"), Decimal("1.10"), Decimal("1.00"))
DOOR_CLEARANCE_RATE = Decimal("0.010")

# 数量阶梯的“出厂成本批量折扣”演示假设（用于多阶梯报价）。
# 它不是供应商真实报价；正式谈判前应以供应商/工厂的阶梯报价替换。
VOLUME_DISCOUNT_TIERS: tuple[tuple[int, Decimal], ...] = (
    (1000, Decimal("0.060")),
    (500, Decimal("0.040")),
    (100, Decimal("0.020")),
)

# 便于外部调用的默认费率数据
DEFAULT_TARGET_MARGIN = Decimal("0.300")
DEFAULT_QUOTE_TERM = "CIF"


# ---------------------------------------------------------------------------
# 规范化与校验
# ---------------------------------------------------------------------------


def normalize_country(value: Any) -> str:
    """把中文名 / 英文名 / ISO 代码统一为规范中文国名。"""
    if value is None:
        raise ValueError(f"target_country 不能为空；支持：{', '.join(SUPPORTED_COUNTRIES)}")
    text = str(value).strip()
    if not text:
        raise ValueError(f"target_country 不能为空；支持：{', '.join(SUPPORTED_COUNTRIES)}")
    canonical = _MARKET_ALIAS_LOOKUP.get(text.lower())
    if canonical is None:
        raise ValueError(
            f"暂不支持的目标国家：{text}。当前支持：{', '.join(SUPPORTED_COUNTRIES)}"
        )
    return canonical


def normalize_channel(value: Any) -> str:
    if value is None:
        raise ValueError("target_channel 不能为空，支持：独立站 / TikTok / B2B询盘")
    if hasattr(value, "value"):
        value = value.value
    text = str(value).strip()
    canonical = _CHANNEL_ALIASES.get(text.lower())
    if canonical is None:
        raise ValueError("target_channel 仅支持：独立站 / TikTok / B2B询盘")
    return canonical


def normalize_category(value: Any) -> str:
    if value is None:
        return "general"
    if hasattr(value, "value"):
        value = value.value
    key = str(value).strip().lower().replace("-", "_")
    if key in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[key]
    if key.replace(" ", "_") in _CATEGORY_ALIASES:
        return _CATEGORY_ALIASES[key.replace(" ", "_")]
    return "general"


def get_market(target_country: str) -> Market:
    return MARKETS[normalize_country(target_country)]


def get_channel_profile(target_channel: str) -> ChannelProfile:
    return CHANNEL_PROFILES[normalize_channel(target_channel)]


def get_duty_rate(market: Market, category: str) -> Decimal:
    return _DUTY_OVERRIDES.get(market.name, {}).get(category, _GENERAL_DUTY[market.name])


# ---------------------------------------------------------------------------
# 数值工具
# ---------------------------------------------------------------------------


def _as_decimal(value: Any, field_name: str) -> Decimal:
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, bool):
        raise ValueError(f"{field_name} 必须是数值，不能是布尔值")
    else:
        try:
            dec = Decimal(str(value).strip())
        except (InvalidOperation, ValueError, AttributeError) as exc:
            raise ValueError(f"{field_name} 必须是有效数值") from exc
    if not dec.is_finite():
        raise ValueError(f"{field_name} 必须是有限数值")
    return dec


def _as_positive_decimal(value: Any, field_name: str) -> Decimal:
    dec = _as_decimal(value, field_name)
    if dec <= 0:
        raise ValueError(f"{field_name} 必须大于 0")
    return dec


def _as_margin(value: Any, field_name: str) -> Decimal:
    dec = _as_decimal(value, field_name)
    if dec < 0 or dec >= 1:
        raise ValueError(f"{field_name} 必须在 [0, 1) 之间（例如 0.3 表示 30%）")
    return dec


def _round_to(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def _ceil_to(value: Decimal, places: int) -> Decimal:
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_CEILING)


def _money(value: Decimal, places: int = 2) -> float:
    return float(_round_to(value, places))


def _rate_value(value: Decimal) -> float:
    return float(_round_to(value, 4))


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _volume_discount_rate(quantity: int) -> Decimal:
    """演示用数量折扣：对出厂成本的应用比例，用于生成多阶梯报价。"""
    for threshold, rate in VOLUME_DISCOUNT_TIERS:
        if quantity >= threshold:
            return rate
    return Decimal("0")


def _normalize_quantity_tiers(value: Any) -> list[int]:
    if value is None:
        return []
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError("quantity_tiers 必须是正整数数组，例如 [100, 500, 1000]")
    tiers: list[int] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int):
            raise ValueError("quantity_tiers 中的每一项都必须是正整数")
        if item < 1 or item > 1_000_000:
            raise ValueError("quantity_tiers 取值必须在 1 到 1,000,000 之间")
        tiers.append(item)
    unique_tiers = sorted(set(tiers))
    if len(unique_tiers) > 10:
        raise ValueError("quantity_tiers 最多支持 10 个阶梯")
    return unique_tiers


def _normalise_package_dimensions(value: Any) -> tuple[Decimal, Decimal, Decimal] | None:
    """校验可选箱规（长 × 宽 × 高，cm）。"""
    if value is None:
        return None
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence) or len(value) != 3:
        raise ValueError("package_dimensions_cm 必须是 [长, 宽, 高]（cm）三个正数")
    dimensions: list[Decimal] = []
    for item in value:
        dimension = _as_positive_decimal(item, "package_dimensions_cm")
        if dimension > Decimal("500"):
            raise ValueError("package_dimensions_cm 单项不能超过 500cm")
        dimensions.append(dimension)
    return dimensions[0], dimensions[1], dimensions[2]


def _estimate_packaging(
    weight: Decimal,
    category: str,
    package_dimensions: tuple[Decimal, Decimal, Decimal] | None,
) -> tuple[Decimal, dict[str, Any]]:
    """估算箱规、体积重与计费重；未提供实际箱规时使用品类包装体积系数。"""
    factor = PACKAGING_VOLUME_FACTORS.get(category, Decimal("1.20"))
    if package_dimensions is not None:
        length, width, height = package_dimensions
        package_source = "provided"
        packaging_factor: Decimal | None = None
    else:
        target_volume = weight * factor * VOLUMETRIC_DIVISOR
        ratio_product = PACKAGE_ASPECT_RATIO[0] * PACKAGE_ASPECT_RATIO[1] * PACKAGE_ASPECT_RATIO[2]
        base = (float(target_volume / ratio_product)) ** (1.0 / 3.0)
        length = _round_to(Decimal(str(base)) * PACKAGE_ASPECT_RATIO[0], 1)
        width = _round_to(Decimal(str(base)) * PACKAGE_ASPECT_RATIO[1], 1)
        height = _round_to(Decimal(str(base)) * PACKAGE_ASPECT_RATIO[2], 1)
        package_source = "category_factor"
        packaging_factor = factor

    volume = length * width * height
    volumetric_weight = volume / VOLUMETRIC_DIVISOR
    billable_basis = max(weight, volumetric_weight)
    billed_steps = (billable_basis / CHARGEABLE_WEIGHT_STEP).to_integral_value(rounding=ROUND_CEILING)
    chargeable_weight = max(CHARGEABLE_WEIGHT_STEP, billed_steps * CHARGEABLE_WEIGHT_STEP)
    billing_basis = "volumetric" if volumetric_weight > weight else "actual_weight"
    info = {
        "gross_weight_kg": float(weight),
        "estimated_package_dimensions_cm": [float(length), float(width), float(height)],
        "package_source": package_source,
        "packaging_factor": float(packaging_factor) if packaging_factor is not None else None,
        "package_volume_cm3": _money(volume, 2),
        "volumetric_divisor": int(VOLUMETRIC_DIVISOR),
        "volumetric_weight_kg": float(_round_to(volumetric_weight, 3)),
        "chargeable_weight_kg": float(chargeable_weight),
        "billing_basis": billing_basis,
        "weight_rounding_step_kg": float(CHARGEABLE_WEIGHT_STEP),
        "note": (
            "计费重取实重与体积重的较大值，并按 0.5kg 向上进位；"
            "未提供箱规时按品类包装体积系数估算，仅用于演示与初步核价。"
        ),
    }
    return chargeable_weight, info


def _trade_term_unit(result: dict[str, Any], code: str) -> float | None:
    for item in (result.get("trade_terms") or {}).get("items") or []:
        if str(item.get("code") or "").upper() == code.upper():
            return item.get("unit_foreign")
    return None


def _tier_total(value: Any, quantity: int) -> float:
    try:
        unit_value = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        unit_value = Decimal("0")
    return _money(unit_value * quantity)


def _build_tier_summary(
    tier_result: dict[str, Any],
    *,
    quantity: int,
    volume_discount_rate: Decimal,
    payment_provider: str,
) -> dict[str, Any]:
    """把一次单阶梯完整计算结果压缩为 InquiryCloser 可直接引用的阶梯报价行。"""
    quotes = tier_result.get("quotes") or {}
    pricing = tier_result.get("pricing") or {}
    fees = tier_result.get("revenue_and_fees") or {}
    cost = tier_result.get("cost_breakdown_cny") or {}
    duty = (tier_result.get("market") or {}).get("duty") or {}
    shipping = (tier_result.get("market") or {}).get("shipping") or {}
    currency = str(quotes.get("currency") or "")
    net_margin_rate = fees.get("net_margin_rate") or 0.0
    freight_total = _tier_total(cost.get("international_freight"), quantity)
    last_mile_total = _tier_total(cost.get("last_mile_fulfillment"), quantity)
    return {
        "quantity": quantity,
        "volume_discount_rate": _rate_value(volume_discount_rate),
        "adjusted_cost_cny": cost.get("exw_cost"),
        "currency": currency,
        "incoterm": quotes.get("incoterm"),
        "price_basis": pricing.get("price_basis"),
        "quote_scope": quotes.get("scope"),
        "quoted_unit_price_foreign": pricing.get("unit_price_foreign"),
        "fob_unit": quotes.get("fob_unit"),
        "cif_unit": quotes.get("cif_unit"),
        "exw_unit": _trade_term_unit(tier_result, "EXW"),
        "door_reference_unit": _trade_term_unit(tier_result, "DOOR"),
        "fob_total": quotes.get("fob_total"),
        "cif_total": quotes.get("cif_total"),
        "gross_weight_kg": shipping.get("gross_weight_kg"),
        "volumetric_weight_kg": shipping.get("volumetric_weight_kg"),
        "chargeable_weight_kg": shipping.get("chargeable_weight_kg"),
        "billing_basis": shipping.get("billing_basis"),
        "package_dimensions_cm": shipping.get("estimated_package_dimensions_cm"),
        "package_source": shipping.get("package_source"),
        "packaging_factor": shipping.get("packaging_factor"),
        "volumetric_divisor": shipping.get("volumetric_divisor"),
        "estimated_duty_rate": duty.get("rate"),
        "estimated_duty_unit_cny": cost.get("duty"),
        "estimated_duty_total_cny": _tier_total(cost.get("duty"), quantity),
        "duty_paid_by": duty.get("paid_by"),
        "international_freight_unit_cny": cost.get("international_freight"),
        "international_freight_total_cny": freight_total,
        "last_mile_unit_cny": cost.get("last_mile_fulfillment"),
        "last_mile_total_cny": last_mile_total,
        "logistics_total_cny": _money(
            Decimal(str(freight_total)) + Decimal(str(last_mile_total))
        ),
        "payment_provider": payment_provider,
        "platform_fee_unit_cny": fees.get("platform_fee_cny"),
        "platform_fee_total_cny": _tier_total(fees.get("platform_fee_cny"), quantity),
        "payment_fee_unit_cny": fees.get("payment_fee_cny"),
        "payment_fee_total_cny": _tier_total(fees.get("payment_fee_cny"), quantity),
        "total_fees_unit_cny": fees.get("total_fees_cny"),
        "total_fees_total_cny": _tier_total(fees.get("total_fees_cny"), quantity),
        "gross_revenue_total_cny": _tier_total(fees.get("gross_revenue_cny"), quantity),
        "net_revenue_total_cny": _tier_total(fees.get("net_revenue_cny"), quantity),
        "net_profit_unit_cny": fees.get("net_profit_cny"),
        "net_profit_total_cny": fees.get("net_profit_total_cny"),
        "net_margin_rate": net_margin_rate,
        "net_margin_percent": _rate_value(Decimal(str(net_margin_rate)) * Decimal("100")),
        "unit_cost_stack": tier_result.get("unit_cost_stack"),
        "sensitivity": tier_result.get("sensitivity"),
    }


# ---------------------------------------------------------------------------
# 计算主函数
# ---------------------------------------------------------------------------


def calculate_cross_border_quote(
    cost_cny: float,
    weight_kg: float,
    target_country: str,
    target_channel: str = "独立站",
    target_price_foreign: float | None = None,
    target_margin_rate: float | None = None,
    category: str = "general",
    quote_term: str | None = None,
    quantity: int = 1,
    price_includes_vat: bool = False,
    quantity_tiers: Sequence[int] | None = None,
    package_dimensions_cm: Sequence[float] | None = None,
) -> dict[str, Any]:
    """计算跨境首单的 FOB/CIF 报价与净利润率（确定性、可审计）。

    参数：
        cost_cny: 工厂出厂成本（RMB/件）
        weight_kg: 单件毛重（kg）
        target_country: 目标国家（如“美国”“德国”）
        target_channel: 独立站 / TikTok / B2B询盘
        target_price_foreign: 目标售价（外币）；DTC 为终端零售价，B2B 为期价
        target_margin_rate: 目标净利润率（0-1）；target_price_foreign 优先
        category: 品类标签，用于平均关税
        quote_term: B2B 贸易术语，FOB 或 CIF；默认 CIF
        quantity: 数量，用于生成总价（默认 1）
        price_includes_vat: 传入价格是否为含 VAT/GST 的终端价；DTC 建议 True
        quantity_tiers: 可选的数量阶梯，例如 [100, 500, 1000]；会按演示批量折扣
            对公司出厂成本做阶梯调整，并在 tiered_quotes 中返回阶梯 FOB/CIF、
            预估关税、头程+尾程物流、平台/支付手续费、单件净利与净利率。
        package_dimensions_cm: 可选实际箱规 [长, 宽, 高]（cm）；缺省时按品类包装
            体积系数估算体积重，计费重取实重/体积重较大值并按 0.5kg 进位。
    """

    # ---- 输入校验与规范化 -------------------------------------------------
    exw = _as_positive_decimal(cost_cny, "cost_cny")
    weight = _as_positive_decimal(weight_kg, "weight_kg")
    market = get_market(target_country)
    channel = normalize_channel(target_channel)
    profile = CHANNEL_PROFILES[channel]
    category = normalize_category(category)

    if isinstance(quantity, bool) or not isinstance(quantity, int):
        try:
            quantity = int(quantity)
        except (TypeError, ValueError) as exc:
            raise ValueError("quantity 必须是正整数") from exc
    if quantity < 1 or quantity > 1_000_000:
        raise ValueError("quantity 必须在 1 到 1,000,000 之间")

    tier_quantities = _normalize_quantity_tiers(quantity_tiers)
    package_dimensions = _normalise_package_dimensions(package_dimensions_cm)

    requested_margin: Decimal | None = None
    if target_margin_rate is not None:
        requested_margin = _as_margin(target_margin_rate, "target_margin_rate")

    requested_price: Decimal | None = None
    if target_price_foreign is not None:
        requested_price = _as_positive_decimal(target_price_foreign, "target_price_foreign")

    if not isinstance(price_includes_vat, bool):
        raise ValueError("price_includes_vat 必须是布尔值")

    term: str | None = None
    if channel == "B2B询盘":
        term = (quote_term or DEFAULT_QUOTE_TERM).strip().upper()
        if term not in {"FOB", "CIF"}:
            raise ValueError("quote_term 仅支持 FOB 或 CIF")
    elif quote_term is not None:
        # DTC 场景不需要贸易术语，忽略即可，但在输出中明确为 None。
        term = None

    # ---- 成本、运费、关税基础 ---------------------------------------------
    domestic_handling = max(DOMESTIC_HANDLING_MIN, exw * DOMESTIC_HANDLING_RATE)
    export_documentation = max(EXPORT_DOC_MIN, exw * EXPORT_DOC_RATE)
    fob_cost = exw + domestic_handling + export_documentation

    chargeable_weight, shipping_info = _estimate_packaging(weight, category, package_dimensions)
    freight = market.freight_base_cny + market.freight_per_kg_cny * chargeable_weight
    insurance = (fob_cost + freight) * INSURANCE_RATE
    cif_cost = fob_cost + freight + insurance

    duty_rate = get_duty_rate(market, category)
    last_mile = market.last_mile_cny if profile.uses_last_mile else Decimal("0")
    usd_cny = MARKETS["美国"].fx_cny_per_unit
    fixed_payment_fee_cny = profile.fixed_payment_fee_usd * usd_cny
    fee_rate_total = profile.platform_rate + profile.payment_rate + profile.marketing_rate
    payment_provider = "PayPal" if channel == "B2B询盘" else "Stripe"
    vat_factor = (Decimal("1") + market.vat_rate) if price_includes_vat else Decimal("1")
    currency_decimals = CURRENCY_DECIMALS.get(market.currency, 2)

    # 卖方固定成本（不含比例费率和固定支付费）
    if channel == "B2B询盘":
        # B2B：FOB 下卖方只承担货值/国内费用；CIF 下额外承担运费与保险。
        # 进口关税与尾程由买方承担，不计入卖方净利。
        seller_fixed_costs = fob_cost + ((freight + insurance) if term == "CIF" else Decimal("0"))
        duty_cost = Decimal("0")
        duty_paid_by = "buyer"
        duty_in_margin = False
    else:
        # DTC：卖方是进口责任主体，承担 CIF 成本 + 关税 + 尾程。
        duty_cost = cif_cost * duty_rate
        seller_fixed_costs = cif_cost + duty_cost + last_mile
        duty_paid_by = "seller"
        duty_in_margin = True

    # ---- 定价：给定目标售价，或按目标净利率反推 ---------------------------
    input_mode: str
    price_basis: str
    effective_target_margin: Decimal | None = None

    if requested_price is not None:
        input_mode = "target_price"
        unit_price_foreign = _round_to(requested_price, currency_decimals)
        if unit_price_foreign <= 0:
            raise ValueError("目标售价过小，按币种精度取整后为 0")
        price_basis = "retail_consumer_price" if channel != "B2B询盘" else f"{term.lower()}_quote"
    else:
        if requested_margin is not None:
            input_mode = "target_margin"
            effective_target_margin = requested_margin
        else:
            input_mode = "default_margin"
            effective_target_margin = profile.default_target_margin

        # profit = net_revenue - fixed_costs - fixed_fee - gross*fee_rate_total
        # net_revenue = gross / vat_factor
        # 令 profit / net_revenue = margin，解得所需的净收入：
        denominator = Decimal("1") - effective_target_margin - vat_factor * fee_rate_total
        if denominator <= 0:
            raise ValueError(
                f"目标净利率 {effective_target_margin:.2%} 在该市场/渠道下不可达："
                "扣减平台、支付与营销费率后没有剩余利润空间。"
            )
        required_net_revenue = (seller_fixed_costs + fixed_payment_fee_cny) / denominator
        gross_price_cny = required_net_revenue * vat_factor
        unit_price_foreign = _round_to(gross_price_cny / market.fx_cny_per_unit, currency_decimals)
        if unit_price_foreign <= 0:
            raise ValueError("按目标净利率反推的价格过小，请检查输入成本与费率")
        price_basis = (
            "retail_consumer_price" if channel != "B2B询盘" else f"{term.lower()}_quote"
        )

    # ---- 以取整后的价格重新计算，保证输出与对外报价一致 --------------------
    unit_price_cny = unit_price_foreign * market.fx_cny_per_unit
    gross_revenue_cny = unit_price_cny
    net_revenue_cny = gross_revenue_cny / vat_factor
    vat_amount_cny = gross_revenue_cny - net_revenue_cny

    platform_fee_cny = gross_revenue_cny * profile.platform_rate
    payment_fee_variable_cny = gross_revenue_cny * profile.payment_rate
    payment_fee_cny = payment_fee_variable_cny + fixed_payment_fee_cny
    marketing_reserve_cny = gross_revenue_cny * profile.marketing_rate
    total_fees_cny = platform_fee_cny + payment_fee_cny + marketing_reserve_cny

    net_profit_cny = net_revenue_cny - seller_fixed_costs - total_fees_cny
    net_margin_rate = net_profit_cny / net_revenue_cny if net_revenue_cny > 0 else Decimal("0")
    if not net_margin_rate.is_finite():
        net_margin_rate = Decimal("0")

    # ---- 单位成本拆解（以不含 VAT/GST 的净收入为 100%，逐项可与净利对账） ----
    cost_lines: list[tuple[str, str, Decimal]] = [
        ("exw", "出厂成本", exw),
        ("domestic_handling", "国内操作费", domestic_handling),
        ("export_documentation", "出口单证费", export_documentation),
    ]
    if channel == "B2B询盘":
        if term == "CIF":
            cost_lines.extend(
                [
                    ("international_freight", "国际运费", freight),
                    ("insurance", "保险", insurance),
                ]
            )
    else:
        cost_lines.extend(
            [
                ("international_freight", "国际运费", freight),
                ("insurance", "保险", insurance),
                ("duty", "预估进口关税", duty_cost),
                ("last_mile", "尾程履约", last_mile),
            ]
        )
    cost_lines.extend(
        [
            ("platform_fee", "平台费", platform_fee_cny),
            ("payment_fee", "支付手续费", payment_fee_cny),
            ("marketing_reserve", "营销预留", marketing_reserve_cny),
            ("net_profit", "单件净利", net_profit_cny),
        ]
    )
    cost_sum = sum((amount for _, _, amount in cost_lines), Decimal("0"))
    unit_cost_stack = {
        "basis": "net_revenue_cny",
        "currency": "CNY",
        "net_revenue_cny": _money(net_revenue_cny),
        "items": [
            {
                "key": key,
                "label": label,
                "amount_cny": _money(amount),
                "share_of_net_revenue": _rate_value(amount / net_revenue_cny)
                if net_revenue_cny > 0
                else 0.0,
                "share_percent": _rate_value(amount / net_revenue_cny * Decimal("100"))
                if net_revenue_cny > 0
                else 0.0,
            }
            for key, label, amount in cost_lines
        ],
        "reconciles": abs(cost_sum - net_revenue_cny) <= Decimal("0.05"),
        "note": (
            "以不含 VAT/GST 的净收入为 100%；B2B 口径下进口关税与尾程由买方承担，"
            "FOB 口径下国际运费与保险由买方承担，故不进入卖方成本拆解。"
        ),
    }

    # ---- 汇率 / 运费敏感性（外币报价不变的单变量压力测试） ----
    def _sensitivity_case(
        *,
        driver: str,
        shock: str,
        description: str,
        fx_rate: Decimal,
        freight_value: Decimal,
        note: str = "",
    ) -> dict[str, Any]:
        gross_scenario = unit_price_foreign * fx_rate
        net_revenue_scenario = gross_scenario / vat_factor
        fees_scenario = gross_scenario * fee_rate_total + fixed_payment_fee_cny
        insurance_scenario = (fob_cost + freight_value) * INSURANCE_RATE
        cif_scenario = fob_cost + freight_value + insurance_scenario
        if channel == "B2B询盘":
            seller_scenario = fob_cost + (
                (freight_value + insurance_scenario) if term == "CIF" else Decimal("0")
            )
        else:
            duty_scenario = cif_scenario * duty_rate
            seller_scenario = cif_scenario + duty_scenario + last_mile
        profit_scenario = net_revenue_scenario - seller_scenario - fees_scenario
        margin_scenario = (
            profit_scenario / net_revenue_scenario if net_revenue_scenario > 0 else Decimal("0")
        )
        return {
            "driver": driver,
            "shock": shock,
            "description": description,
            "fx_rate_cny_per_unit": float(_round_to(fx_rate, 4)),
            "freight_cny": _money(freight_value),
            "net_margin_rate": _rate_value(margin_scenario),
            "net_margin_percent": _rate_value(margin_scenario * Decimal("100")),
            "delta_margin_pp": _rate_value((margin_scenario - net_margin_rate) * Decimal("100")),
            "net_profit_cny": _money(profit_scenario),
            "note": note,
        }

    fx_base = market.fx_cny_per_unit
    sensitivity_cases = [
        _sensitivity_case(
            driver="FX",
            shock="-3%",
            description="人民币升值 3%（1 外币兑人民币 -3%），外币报价不变",
            fx_rate=fx_base * Decimal("0.97"),
            freight_value=freight,
        ),
        _sensitivity_case(
            driver="FX",
            shock="+3%",
            description="人民币贬值 3%（1 外币兑人民币 +3%），外币报价不变",
            fx_rate=fx_base * Decimal("1.03"),
            freight_value=freight,
        ),
        _sensitivity_case(
            driver="Freight",
            shock="-10%",
            description="国际运费 -10%，其余不变",
            fx_rate=fx_base,
            freight_value=freight * Decimal("0.90"),
            note="FOB 口径下海运费由买方承担，卖方净利不变。" if channel == "B2B询盘" and term == "FOB" else "",
        ),
        _sensitivity_case(
            driver="Freight",
            shock="+10%",
            description="国际运费 +10%，其余不变",
            fx_rate=fx_base,
            freight_value=freight * Decimal("1.10"),
            note="FOB 口径下海运费由买方承担，卖方净利不变。" if channel == "B2B询盘" and term == "FOB" else "",
        ),
        _sensitivity_case(
            driver="Stress",
            shock="FX -3% / Freight +10%",
            description="人民币升值 3% 且国际运费 +10% 的组合压力",
            fx_rate=fx_base * Decimal("0.97"),
            freight_value=freight * Decimal("1.10"),
            note="组合压力下若需维持目标净利率，应按新汇率/运费重新反推报价。",
        ),
    ]
    sensitivity = {
        "basis": (
            "当前外币报价不变的单变量压力测试；运费变动会同步影响保险与 DTC 口径关税，"
            "汇率变动会改变人民币计价的净收入与比例费用。以上为近似值，不是承诺。"
        ),
        "base_net_margin_rate": _rate_value(net_margin_rate),
        "base_net_margin_percent": _rate_value(net_margin_rate * Decimal("100")),
        "scenarios": sensitivity_cases,
        "note": (
            "若需要在波动后维持目标净利率，请用同一工具按新汇率/运费重新反推报价；"
            "正式 PI 前建议锁定货代与汇率并设置报价有效期。"
        ),
    }

    # ---- FOB / CIF 报价 ----------------------------------------------------
    reference_export_margin: Decimal | None = None
    if channel == "B2B询盘":
        quote_cny = gross_revenue_cny
        if term == "CIF":
            cif_quote_cny = quote_cny
            fob_quote_cny = quote_cny - freight - insurance
        else:
            fob_quote_cny = quote_cny
            cif_quote_cny = quote_cny + freight + insurance
    else:
        reference_export_margin = REFERENCE_EXPORT_MARGIN
        fob_quote_cny = fob_cost / (Decimal("1") - REFERENCE_EXPORT_MARGIN)
        cif_quote_cny = fob_quote_cny + freight + insurance

    fob_unit_foreign = _round_to(fob_quote_cny / market.fx_cny_per_unit, currency_decimals)
    cif_unit_foreign = _round_to(cif_quote_cny / market.fx_cny_per_unit, currency_decimals)

    # ---- 关税口径 ----------------------------------------------------------
    if channel == "B2B询盘":
        # 买家按 CIF 价格缴纳进口关税
        duty_basis_amount_cny = cif_quote_cny
        buyer_duty_cny = duty_basis_amount_cny * duty_rate
        duty_amount_output_cny = buyer_duty_cny
        duty_amount_foreign = _round_to(buyer_duty_cny / market.fx_cny_per_unit, currency_decimals)
        duty_basis = "quoted_cif"
    else:
        duty_basis_amount_cny = cif_cost
        duty_amount_output_cny = duty_cost
        duty_amount_foreign = _round_to(duty_cost / market.fx_cny_per_unit, currency_decimals)
        duty_basis = "cif_cost"

    # ---- 盈亏平衡价 --------------------------------------------------------
    break_even_denominator = Decimal("1") - vat_factor * fee_rate_total
    if break_even_denominator <= 0:
        break_even_foreign = Decimal("0")
        break_even_cny = Decimal("0")
    else:
        break_even_net_revenue = (
            seller_fixed_costs + fixed_payment_fee_cny
        ) / break_even_denominator
        break_even_gross_cny = break_even_net_revenue * vat_factor
        break_even_foreign = _ceil_to(
            break_even_gross_cny / market.fx_cny_per_unit, currency_decimals
        )
        break_even_cny = _round_to(break_even_gross_cny, 2)

    # ---- 贸易术语阶梯：EXW / FOB / 目的港 CIF / 到门参考 --------------------
    exw_quote_cny = fob_quote_cny - domestic_handling - export_documentation
    door_duty_cny = cif_quote_cny * duty_rate
    door_clearance_cny = (cif_quote_cny + door_duty_cny) * DOOR_CLEARANCE_RATE
    door_last_mile_cny = market.last_mile_cny
    door_quote_cny = cif_quote_cny + door_duty_cny + door_last_mile_cny + door_clearance_cny
    term_specs = [
        (
            "EXW",
            "EXW 工厂交货",
            "EXW (ex works)",
            exw_quote_cny,
            "出厂货值 + 出口毛利参考（扣除国内操作与出口单证费）",
            "不含出口报关、国内拖车与头程运费。",
        ),
        (
            "FOB",
            "FOB 装运港",
            "FOB (named port of shipment)",
            fob_quote_cny,
            "EXW 参考 + 国内操作费 + 出口单证费",
            "不含国际运费与保险；由买方安排主运。",
        ),
        (
            "CIF",
            "CIF 目的港",
            "CIF (named port of destination)",
            cif_quote_cny,
            "FOB + 国际运费 + 保险",
            "不含进口关税、进口 VAT/GST 与清关杂费。",
        ),
        (
            "DOOR",
            "到门参考（DDP 参考）",
            "Door reference (DDP-like)",
            door_quote_cny,
            "CIF + 预估进口关税 + 尾程履约 + 清关系数（1.0%）",
            "不含进口 VAT/GST；按 CIF 报价加总估算，不改变卖方净利口径。",
        ),
    ]
    trade_term_items: list[dict[str, Any]] = []
    previous_foreign = Decimal("0")
    previous_cny = Decimal("0")
    for code, name_zh, name_en, unit_cny, includes, note in term_specs:
        unit_foreign = _round_to(unit_cny / market.fx_cny_per_unit, currency_decimals)
        trade_term_items.append(
            {
                "code": code,
                "name_zh": name_zh,
                "name_en": name_en,
                "unit_foreign": _money(unit_foreign, currency_decimals),
                "unit_cny": _money(unit_cny),
                "delta_previous_foreign": _money(unit_foreign - previous_foreign, currency_decimals),
                "delta_previous_cny": _money(unit_cny - previous_cny),
                "includes": includes,
                "note": note,
                "is_quoted_term": bool(channel == "B2B询盘" and term == code),
            }
        )
        previous_foreign = unit_foreign
        previous_cny = unit_cny
    trade_terms = {
        "currency": market.currency,
        "scope": "buyer_quote" if channel == "B2B询盘" else "reference_wholesale",
        "quoted_term": term if channel == "B2B询盘" else None,
        "basis": (
            "EXW / FOB / 目的港 CIF 由同一报价基准逐段加总推导；到门参考另加预估进口关税、"
            "尾程与清关费（到岸税基 × 1.0%），不含进口 VAT/GST，属于参考口径而非正式 DDP 报价。"
        ),
        "door_reference_build": {
            "duty_rate": _rate_value(duty_rate),
            "duty_cny": _money(door_duty_cny),
            "last_mile_cny": _money(door_last_mile_cny),
            "clearance_rate": _rate_value(DOOR_CLEARANCE_RATE),
            "clearance_cny": _money(door_clearance_cny),
        },
        "items": trade_term_items,
    }

    # ---- 买家进口估算（用于 B2B 询盘谈判） ---------------------------------
    buyer_import_estimate: dict[str, Any] | None = None
    if channel == "B2B询盘":
        cif_unit_cny = cif_quote_cny
        buyer_landed_before_tax = cif_unit_cny + buyer_duty_cny
        buyer_import_estimate = {
            "currency": market.currency,
            "cif_unit": _money(cif_quote_cny / market.fx_cny_per_unit, currency_decimals),
            "duty_rate": _rate_value(duty_rate),
            "duty_unit_foreign": _money(buyer_duty_cny / market.fx_cny_per_unit, currency_decimals),
            "cif_plus_duty_unit_foreign": _money(
                buyer_landed_before_tax / market.fx_cny_per_unit, currency_decimals
            ),
            "door_reference_unit_foreign": next(
                (
                    item["unit_foreign"]
                    for item in trade_term_items
                    if item.get("code") == "DOOR"
                ),
                None,
            ),
            "note": "按报价 CIF 金额估算关税，未计进口 VAT/GST 与清关杂费；关税通常由进口方承担。",
        }

    # ---- 组装可审计输出 ----------------------------------------------------
    delivery_note = (
        "当前 FOB/CIF 为按 15% 出口毛利生成的批发参考报价；"
        "净利率按所选渠道的终端销售价独立测算。"
        if channel != "B2B询盘"
        else f"当前 FOB/CIF 以 {term} 贸易术语报价；净利率按 {term} 报价测算。"
    )
    if channel == "B2B询盘":
        margin_note = (
            "B2B 口径：进口关税按 CIF 报价估算、由买方承担，未从卖方净利中扣除；"
            "尾程履约与平台佣金通常不适用。"
        )
    else:
        margin_note = (
            "DTC 口径：卖方承担国际运费、保险、关税与尾程履约，并计入平台费、"
            "支付手续费与营销预留。"
        )
    vat_note = (
        f"传入价格按含 {market.vat_rate:.0%} VAT/GST 的终端价处理，"
        "已从收入中剔除增值税部分。"
        if price_includes_vat
        else "传入价格按不含 VAT/GST 口径处理；若为含税终端价，请将 price_includes_vat 设为 true。"
    )
    if market.name == "美国":
        vat_note += " 美国未设联邦 VAT；州/地方销售税未纳入本模型。"

    assumptions = [
        "FOB 成本 = 出厂成本 + 国内操作费（1.5%，最低 ¥4）+ 出口单证费（0.5%，最低 ¥3）。",
        (
            f"国际运费 = 市场基础运费 + 计费重量 × 每公斤费率；计费重 = max(实重 {float(weight):g}kg, "
            f"体积重 {shipping_info['volumetric_weight_kg']:g}kg) 按 0.5kg 向上进位 → "
            f"{shipping_info['chargeable_weight_kg']:g}kg（判定：{shipping_info['billing_basis']}）。"
            "体积重按箱规长×宽×高÷6000 估算，未提供箱规时使用品类包装体积系数；"
            "保险按（FOB 成本 + 国际运费）× 0.3% 估算。"
        ),
        (
            f"平台费率 {profile.platform_rate:.1%} / {payment_provider} 支付费率 {profile.payment_rate:.1%} + "
            f"固定 USD {profile.fixed_payment_fee_usd}/单 / 营销预留 {profile.marketing_rate:.1%}；"
            "固定支付费按 USD/CNY 参考汇率折算为人民币。"
        ),
        "关税按品类平均税率估算，不是 HS 编码级完税价格核定结果。",
        (
            "贸易术语阶梯：EXW = FOB 报价 − 国内操作费 − 出口单证费；到门参考 = CIF + 预估进口关税 + "
            "尾程 + 清关系数（到岸税基 × 1.0%）；到门参考不含进口 VAT/GST，属于参考口径而非正式 DDP 报价。"
        ),
        (
            "汇率/运费敏感性为外币报价不变的单变量压力测试；运费变动同步影响保险与 DTC 口径关税，"
            "汇率变动改变人民币计价的净收入与比例费用，均为近似值。"
        ),
        "FOB/CIF 报价不含进口国 VAT/GST 与清关杂费；DTC 卖方进口时的 VAT/GST 处理可能因税制而异。",
        f"汇率快照日期：{FX_REFERENCE_DATE}（{FX_SOURCE}）；运费、关税、费率均为演示用途，正式报价前须以货代、海关与收单机构最新数据复核。",
    ]

    notes = [margin_note, delivery_note, vat_note]

    result: dict[str, Any] = {
        "tool": "calculate_cross_border_quote",
        "generated_at": _now_iso(),
        "inputs": {
            "cost_cny": float(exw),
            "weight_kg": float(weight),
            "target_country": market.name,
            "target_channel": channel,
            "target_price_foreign": (
                _money(requested_price, currency_decimals) if requested_price is not None else None
            ),
            "target_margin_rate": (
                _rate_value(requested_margin) if requested_margin is not None else None
            ),
            "category": category,
            "quote_term": term,
            "quantity": quantity,
            "price_includes_vat": price_includes_vat,
            "quantity_tiers": tier_quantities or None,
            "package_dimensions_cm": [float(item) for item in package_dimensions]
            if package_dimensions is not None
            else None,
        },
        "market": {
            "country": market.name,
            "country_code": market.code,
            "market_group": market.market_group,
            "currency": market.currency,
            "fx_rate_cny_per_unit": float(market.fx_cny_per_unit),
            "fx_reference_date": FX_REFERENCE_DATE,
            "fx_source": FX_SOURCE,
            "vat_rate": _rate_value(market.vat_rate),
            "price_includes_vat": price_includes_vat,
            "shipping": {
                **shipping_info,
                "base_freight_cny": _money(market.freight_base_cny),
                "per_kg_cny": _money(market.freight_per_kg_cny),
                "estimated_freight_cny": _money(freight),
            },
            "duty": {
                "category": category,
                "rate": _rate_value(duty_rate),
                "basis": duty_basis,
                "basis_amount_cny": _money(duty_basis_amount_cny),
                "amount_cny": _money(duty_amount_output_cny),
                "amount_foreign": _money(duty_amount_foreign, currency_decimals),
                "paid_by": duty_paid_by,
                "included_in_net_margin": duty_in_margin,
                "source": TARIFF_SOURCE,
            },
        },
        "cost_breakdown_cny": {
            "exw_cost": _money(exw),
            "domestic_handling": _money(domestic_handling),
            "export_documentation": _money(export_documentation),
            "fob_cost": _money(fob_cost),
            "international_freight": _money(freight),
            "insurance": _money(insurance),
            "cif_cost": _money(cif_cost),
            "duty": _money(duty_amount_output_cny),
            "duty_included_in_seller_fixed_costs": duty_in_margin,
            "last_mile_fulfillment": _money(last_mile),
            "seller_fixed_costs": _money(seller_fixed_costs),
        },
        "revenue_and_fees": {
            "currency": market.currency,
            "unit_price_foreign": _money(unit_price_foreign, currency_decimals),
            "gross_revenue_cny": _money(gross_revenue_cny),
            "vat_rate": _rate_value(market.vat_rate),
            "vat_amount_cny": _money(vat_amount_cny),
            "net_revenue_cny": _money(net_revenue_cny),
            "fee_profile": {
                "platform_rate": _rate_value(profile.platform_rate),
                "payment_provider": payment_provider,
                "payment_rate": _rate_value(profile.payment_rate),
                "fixed_payment_fee_usd": float(profile.fixed_payment_fee_usd),
                "fixed_payment_fee_cny": _money(fixed_payment_fee_cny),
                "marketing_rate": _rate_value(profile.marketing_rate),
                "fee_rate_total": _rate_value(fee_rate_total),
            },
            "platform_fee_cny": _money(platform_fee_cny),
            "payment_fee_variable_cny": _money(payment_fee_variable_cny),
            "payment_fixed_fee_cny": _money(fixed_payment_fee_cny),
            "payment_fee_cny": _money(payment_fee_cny),
            "marketing_reserve_cny": _money(marketing_reserve_cny),
            "total_fees_cny": _money(total_fees_cny),
            "net_profit_cny": _money(net_profit_cny),
            "net_profit_total_cny": _money(net_profit_cny * quantity),
            "net_margin_rate": _rate_value(net_margin_rate),
        },
        "pricing": {
            "input_mode": input_mode,
            "price_basis": price_basis,
            "currency": market.currency,
            "unit_price_foreign": _money(unit_price_foreign, currency_decimals),
            "unit_price_cny": _money(unit_price_cny),
            "target_margin_rate": _rate_value(effective_target_margin)
            if effective_target_margin is not None
            else None,
            "requested_target_margin_rate": _rate_value(requested_margin)
            if requested_margin is not None
            else None,
        },
        "quotes": {
            "currency": market.currency,
            "incoterm": term,
            "scope": "buyer_quote" if channel == "B2B询盘" else "reference_wholesale",
            "fob_unit": _money(fob_unit_foreign, currency_decimals),
            "cif_unit": _money(cif_unit_foreign, currency_decimals),
            "fob_quote_cny": _money(fob_quote_cny),
            "cif_quote_cny": _money(cif_quote_cny),
            "fob_total": _money(fob_unit_foreign * quantity, currency_decimals),
            "cif_total": _money(cif_unit_foreign * quantity, currency_decimals),
            "quantity": quantity,
            "reference_export_margin_rate": _rate_value(reference_export_margin)
            if reference_export_margin is not None
            else None,
            "exw_unit": trade_term_items[0]["unit_foreign"],
            "door_reference_unit": trade_term_items[-1]["unit_foreign"],
        },
        "break_even": {
            "unit_price_foreign": _money(break_even_foreign, currency_decimals),
            "unit_price_cny": _money(break_even_cny),
            "currency": market.currency,
            "price_basis": price_basis,
        },
        "buyer_import_estimate": buyer_import_estimate,
        "trade_terms": trade_terms,
        "unit_cost_stack": unit_cost_stack,
        "sensitivity": sensitivity,
        "assumptions": assumptions,
        "notes": notes,
    }

    if tier_quantities:
        tiered_quotes: list[dict[str, Any]] = []
        for tier_quantity in tier_quantities:
            discount = _volume_discount_rate(tier_quantity)
            adjusted_cost = exw * (Decimal("1") - discount)
            tier_result = calculate_cross_border_quote(
                cost_cny=adjusted_cost,
                weight_kg=weight,
                target_country=market.name,
                target_channel=channel,
                target_price_foreign=target_price_foreign,
                target_margin_rate=target_margin_rate,
                category=category,
                quote_term=term,
                quantity=tier_quantity,
                price_includes_vat=price_includes_vat,
                package_dimensions_cm=package_dimensions_cm,
            )
            tiered_quotes.append(
                _build_tier_summary(
                    tier_result,
                    quantity=tier_quantity,
                    volume_discount_rate=discount,
                    payment_provider=payment_provider,
                )
            )
        result["tiered_quotes"] = tiered_quotes
        result["tier_discount_note"] = (
            "阶梯报价对出厂成本应用演示批量折扣（≥100 件 2%、≥500 件 4%、≥1000 件 6%）；"
            "其余固定成本与费率不因数量自动摊薄，正式报价须替换为供应商真实阶梯价。"
        )
        result["assumptions"].append(result["tier_discount_note"])
    else:
        result["tiered_quotes"] = []

    return result
