"""Agent 共享的知识、格式化与长期记忆读取工具。

这里只放无副作用的纯函数与静态策略知识，避免具体 Agent 之间互相 import 形成环。
"""

from __future__ import annotations

import re
from typing import Any

from ..memory.long_term_memory import LongTermMemory

# ---------------------------------------------------------------------------
# 市场 / 品类 / 渠道知识
# ---------------------------------------------------------------------------

DEFAULT_PLAYBOOK: dict[str, Any] = {
    "market_note": "先核对准入、税费与渠道规则，再做本地化与定价。",
    "entry_moves": [
        "用确定性工具锁定 FOB/CIF、净利率与建议零售价，再确定内容承诺",
        "先小批量试销，验证复购与退货率再放大",
        "把合规披露放在首单路径旁边，而不是隐藏页",
    ],
    "content_angle": "用可验证的使用条件与透明成本替代空泛形容词",
}

MARKET_PLAYBOOK: dict[str, dict[str, Any]] = {
    "美国": {
        "market_note": "渠道成熟、比价透明；DTC 更看生活方式、真实评价与退换政策，B2B 买家更关注交期、认证与稳定补货。",
        "entry_moves": [
            "用生活场景与真实使用结果建立情感连接",
            "核对 FCC、CPSC、UL/ETL（渠道）与 Prop 65 等适用要求",
            "先用小批量试销验证退货率与复购",
        ],
        "content_angle": "生活方式场景 + 可验证的性能证据，避免空泛口号",
    },
    "德国": {
        "market_note": "对认证、包装法、数据透明与参数严谨高度敏感；德语沟通直接、克制，证据链比口号重要。",
        "entry_moves": [
            "准备 GPSR 欧盟负责人、VerpackG/LUCID 与 WEEE（如适用）",
            "用精确参数、防护等级、材料与测试条件建立信任",
            "在页面清晰放置 Impressum 与价格/售后信息",
        ],
        "content_angle": "参数、防护等级、耐用性与合规证据优先",
    },
    "法国": {
        "market_note": "本地化审美、法语质量与环保披露同样重要；Triman 分类标识与包装 EPR 需提前规划。",
        "entry_moves": [
            "核对 GPSR、包装 EPR、Triman 与 WEEE（如适用）",
            "用法语场景描述与可查证据搭建信任",
            "首单先小批量，验证退货与客服问题",
        ],
        "content_angle": "用法语场景与材料、环保证据替代夸张修辞",
    },
    "英国": {
        "market_note": "英语市场本地化成本低；UKCA/CE 认可、UK WEEE 与消费者广告规范值得提前核对。",
        "entry_moves": [
            "核对适用产品安全、无线与 WEEE 要求",
            "用清晰的售后条款降低首单犹豫",
            "先测小批量履约时效，再扩大投放",
        ],
        "content_angle": "以对比式证据与诚实的适用说明建立信任",
    },
    "日本": {
        "market_note": "对细节、说明书、标识与售后敏感；重视礼貌、准确与长期可靠性，B2B 决策链较谨慎。",
        "entry_moves": [
            "准备自然的日语说明与图示",
            "核对 PSE、電波法（如适用）等要求",
            "用小批量、完整测试记录与清晰售后降低首单风险",
        ],
        "content_angle": "参数化、图示化、少夸张，强调安全与售后服务",
    },
    "澳大利亚": {
        "market_note": "ACL 消费者保障严格；电压/插头、RCM、纽扣电池等要求需提前核对。",
        "entry_moves": [
            "核对 RCM、强制标准与纽扣电池要求",
            "清楚披露适配条件与售后保障",
            "利用相对集中的市场做快速试销",
        ],
        "content_angle": "把适用条件与保障条款写明白，提高信任密度",
    },
    "加拿大": {
        "market_note": "英法双语标签与 ISED/省级电气要求需要提前准备，跨境履约需考虑季节波动。",
        "entry_moves": [
            "准备英法双语标签与包装信息",
            "核对 ISED 无线认证与省级电气要求",
            "把交期与季节因素纳入试销计划",
        ],
        "content_angle": "双语信息与明确条款降低沟通成本",
    },
    "新加坡": {
        "market_note": "英语环境、物流半径短；适合作为区域试销与复购验证市场。",
        "entry_moves": [
            "利用短物流周期快速验证复购",
            "核对 IMDA、受控商品安全等要求",
            "以区域总部视角准备英文资料与售后",
        ],
        "content_angle": "用短周期试销数据快速迭代内容",
    },
    "阿联酋": {
        "market_note": "中东市场重视信任、双语能力与本地文化；家庭、沙漠与户外场景有共鸣，耐热与可靠性是常见关注点。",
        "entry_moves": [
            "准备阿拉伯语/英语双语与 RTL 页面",
            "核对 G-Mark、ECAS/EQM 与 TDRA（无线）要求",
            "尊重当地习俗与斋月节奏；清真宣称须有认证",
        ],
        "content_angle": "用家庭/沙漠/户外场景展示可靠性与合规信息",
    },
}

CHANNEL_PLAYBOOK: dict[str, list[str]] = {
    "独立站": [
        "首屏只讲一个可验证的结果，避免堆砌形容词",
        "用 FOB/CIF 与成本拆解回答“为什么是这个价”",
        "把退换政策、合规披露与售后说明放在首单路径旁边",
    ],
    "TikTok": [
        "前 3 秒给使用场景与结果，不要先讲品牌",
        "一条视频只验证一个卖点，字幕标注测试条件",
        "评论区置顶下单/试单方式，主页承接完整信任内容",
    ],
    "B2B询盘": [
        "回复中给出阶梯价与净利率，避免只报一个数字",
        "先确认数量、目的港与贸易术语，再进入报价",
        "买家目标价先换算成净利率，再决定是否还盘",
    ],
}

CATEGORY_LABELS: dict[str, str] = {
    "general": "通用消费品",
    "electronics": "消费电子",
    "smart_home": "智能家居",
    "beauty": "美妆个护",
    "fashion": "服饰配件",
    "pet": "宠物用品",
    "outdoor": "户外露营",
    "toys": "玩具",
}

CATEGORY_PERSONAS: dict[str, dict[str, str]] = {
    "general": {
        "persona": "注重交付确定性与透明成本的首单买家",
        "pain": "第一次合作的不确定感：质量、交期与隐性费用",
        "hook": "用小批量试销与透明报价降低首单试错",
        "keywords": "透明报价、小批量试销、首单风险",
    },
    "pet": {
        "persona": "把宠物当作家人的城市养宠人，以及关注复购的宠物用品零售商",
        "pain": "外出饮水不便、倾洒弄脏包袋、清洁与材质安全",
        "hook": "遛狗、自驾或露营途中随时喝到干净水",
        "keywords": "宠物出行、便携饮水、易清洁、防漏锁扣",
    },
    "pet_feeder": {
        "persona": "把宠物当家人的北美城市养宠人，以及做 DTC 与区域分销的宠物用品买手",
        "pain": "上班加班担心宠物错过饭点，多宠家庭抢食、粮桶清洁与材质安全难验证，断电断网更让人不放心",
        "hook": "即使加班、出差或周末短途，也能把每一餐安排得更有条理，并把宠物接触材料讲清楚",
        "keywords": "定时喂食、APP 远程、宠物接触材料、易清洁、断电续航",
    },
    "electronics": {
        "persona": "看重续航、兼容性与售后的数码用户与专业采购商",
        "pain": "参数看不懂、续航虚标、接口不兼容与售后无门",
        "hook": "在通勤、差旅或户外场景中稳定完成一件事",
        "keywords": "续航、兼容、便携、售后",
    },
    "smart_home": {
        "persona": "愿意用自动化换时间的都市家庭与智能家居集成商",
        "pain": "配网复杂、设备不稳定、数据与隐私边界不清",
        "hook": "下班回家前，让家先一步准备好",
        "keywords": "自动联动、配网简单、隐私、稳定连接",
    },
    "beauty": {
        "persona": "关注成分、肤感与真实使用反馈的个护消费者与美妆买手",
        "pain": "成分不明、用法复杂、效果被夸大",
        "hook": "在真实晨间/夜间流程中完成一个明确步骤",
        "keywords": "成分透明、肤感、使用步骤、真实反馈",
    },
    "fashion": {
        "persona": "关注版型、材质与场景搭配的服饰买手与独立零售商",
        "pain": "尺码不稳、面料与描述不符、补货周期长",
        "hook": "一套能通勤也能周末的稳定搭配",
        "keywords": "版型、面料、尺码、补货",
    },
    "outdoor": {
        "persona": "周末露营、徒步与自驾爱好者，以及户外用品零售商",
        "pain": "重量、耐用性与收纳体积难以兼顾，参数虚标",
        "hook": "在真实野外条件下少带一件、多用一次",
        "keywords": "轻量、耐用、收纳、测试条件",
    },
    "toys": {
        "persona": "关注安全、耐玩与教育价值的家长和礼品零售商",
        "pain": "安全认证不清、零件易损、玩法单一",
        "hook": "让孩子在真实玩法中反复使用，而不是玩一次就闲置",
        "keywords": "安全、耐玩、玩法、适龄",
    },
}

PRICE_BASIS_LABELS: dict[str, str] = {
    "retail_consumer_price": "零售终端价",
    "cif_quote": "CIF 报价",
    "fob_quote": "FOB 报价",
}


# ---------------------------------------------------------------------------
# 通用格式化与长期记忆读取
# ---------------------------------------------------------------------------


def clip_text(text: Any, limit: int) -> str:
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(0, limit - 1)].rstrip() + "…"


def fmt_pct(value: Any, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{float(value) * 100:.{digits}f}%"


def fmt_foreign(value: Any, currency: str) -> str:
    if value is None:
        return "—"
    decimals = 0 if currency == "JPY" else 2
    return f"{currency} {float(value):,.{decimals}f}"


def fmt_cny(value: Any) -> str:
    if value is None:
        return "—"
    return f"¥{float(value):,.2f}"


def price_basis_label(value: str | None) -> str:
    return PRICE_BASIS_LABELS.get(str(value or ""), str(value or "—"))


def previous_version(version: str) -> str:
    match = re.fullmatch(r"v(\d+)", version)
    if not match:
        return "v1"
    number = int(match.group(1))
    return f"v{max(1, number - 1)}"


def pricing_policy(memory: LongTermMemory) -> tuple[float, float]:
    """从长期记忆读取目标净利率与底线，并做安全范围兜底。"""
    data = memory.snapshot()
    preferences = data.get("market_preferences") or {}
    policy = preferences.get("pricing_policy") if isinstance(preferences, dict) else {}
    if not isinstance(policy, dict):
        policy = {}

    def _coerce(value: Any, default: float) -> float:
        try:
            candidate = float(value)
        except (TypeError, ValueError):
            return default
        return candidate if 0.0 < candidate < 1.0 else default

    target = _coerce(policy.get("target_net_margin"), 0.30)
    floor = _coerce(policy.get("floor_net_margin"), 0.18)
    target = min(max(target, 0.05), 0.65)
    floor = min(max(floor, 0.0), target - 0.01)
    return target, floor


def get_playbook(country: str) -> dict[str, Any]:
    return MARKET_PLAYBOOK.get(country, DEFAULT_PLAYBOOK)


def get_persona(category: str, product_context: str = "") -> dict[str, str]:
    context = (product_context or "").lower()
    if category == "pet" and any(
        keyword in context for keyword in ("喂食", "feeder", "futterautomat", "給餌", "مغذي")
    ):
        return CATEGORY_PERSONAS["pet_feeder"]
    return CATEGORY_PERSONAS.get(category, CATEGORY_PERSONAS["general"])


def get_category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category, "通用消费品")


# 跨文化商务沟通提示：区别于合规/营销禁忌，聚焦“怎么写邮件、怎么报价、怎么跟进”。
# 属演示型经验清单，不替代当地法律、商会或合作伙伴的业务意见。
BUSINESS_COMMUNICATION_TIPS: dict[str, list[dict[str, str]]] = {
    "德国": [
        {
            "topic": "邮件风格与开场",
            "tip": "直接、克制、以证据为中心：先给结论与型号/数量，再附参数、测试报告与条款；避免夸张、情绪化形容和未确认的口头承诺。",
        },
        {
            "topic": "报价与谈判",
            "tip": "报价尽量书面化、条目完整（Incoterm、有效期、付款、交期、MOQ）；以总成本与可验证证据还盘，不频繁改口；调价要说明原因。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "首封后约 2–3 个工作日跟进一次，每次带新增价值（样品、文件或排期）；决策偏审慎，重视交付确定性与售后责任，避免高压催单。",
        },
    ],
    "美国": [
        {
            "topic": "邮件风格与开场",
            "tip": "友好、简洁、结果先行：用名字称呼对方，邮件短段落 + 明确下一步；可用电话/视频提高响应速度，避免过度正式的长篇铺垫。",
        },
        {
            "topic": "报价与谈判",
            "tip": "透明列阶梯与不含项，明确报价有效期；面对目标价先反算净利率，再给还盘或组合方案，不轻诺“最低价”。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 1–2 个工作日跟进一次；用样品、退货政策、认证/测试报告与交期回答疑虑；注意时区与假日排期。",
        },
    ],
    "法国": [
        {
            "topic": "邮件风格与开场",
            "tip": "正式但重视关系，法语质量与礼貌很重要；先确认对方公司与需求，再给清晰条款，避免纯模板开场。",
        },
        {
            "topic": "报价与谈判",
            "tip": "报价应含清晰的法务/税务信息和有效期；以设计、材质与合规证据说明价值；对压价保持耐心，不轻易破底价。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 2–4 个工作日跟进一次；关注售后、语言质量与 Triman/分类信息；商务节奏较慢，避免催促和强推。",
        },
    ],
    "英国": [
        {
            "topic": "邮件风格与开场",
            "tip": "礼貌、清晰、略带轻松；先确认需求与数量，再给简洁报价；避免夸张与太硬的推销。",
        },
        {
            "topic": "报价与谈判",
            "tip": "书面写明价格、VAT/运费/交期责任与有效期；比较需有依据；还盘时给选项，而不是只说“不能降”。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 2–3 个工作日跟进一次；关注消费者权利、退货/保修与交付透明度。",
        },
    ],
    "日本": [
        {
            "topic": "邮件风格与开场",
            "tip": "正式、礼貌、细致；使用敬语与准确型号，重要事项书面确认；避免强势催促或含糊承诺。",
        },
        {
            "topic": "报价与谈判",
            "tip": "报价附上规格、包装、交期、付款与售后细节；对细节问题耐心逐项确认；价格调整需有清楚理由。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 3–5 个工作日跟进一次；决策链偏长，重视长期合作、品质稳定与售后；确认样品与量产标准后再推进。",
        },
    ],
    "澳大利亚": [
        {
            "topic": "邮件风格与开场",
            "tip": "直接、轻松、少层级；开门见山说明来意，用清晰英文沟通；避免过度包装。",
        },
        {
            "topic": "报价与谈判",
            "tip": "报价透明，明确运费、时效与退换；还盘围绕总价值与可验证证据。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 2–3 个工作日跟进一次；关注合规、公平交易、保修与配送承诺。",
        },
    ],
    "加拿大": [
        {
            "topic": "邮件风格与开场",
            "tip": "清晰、尊重，注意英/法双语与地区差异；先确认目标省份与语言，避免只给英文材料。",
        },
        {
            "topic": "报价与谈判",
            "tip": "用双语或双方确认的语言给出报价、条款与有效期；明确关税/税费与交付责任。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 2–3 个工作日跟进一次；魁北克等法语市场需要同等质量的法语页面与文件。",
        },
    ],
    "新加坡": [
        {
            "topic": "邮件风格与开场",
            "tip": "高效、专业、简洁；用英文清晰列要点与下一步；WhatsApp/邮件均可，但重要条款落书面。",
        },
        {
            "topic": "报价与谈判",
            "tip": "列明 CIF/到门口径、交货期、保修与付款方式；报价响应要快，变更要写清楚。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 2–3 个工作日跟进一次；关注区域物流、安全、售后与付款可靠性。",
        },
    ],
    "阿联酋": [
        {
            "topic": "邮件风格与开场",
            "tip": "尊重、关系导向，重视信任与身份；用阿拉伯语/英语双语，先介绍公司、资质与履约能力；避免强势催单。",
        },
        {
            "topic": "报价与谈判",
            "tip": "报价清楚列明币种、贸易术语、交期与认证；注意 G-Mark/ECAS/TDRA 等要求；谈判节奏较耐心，价格承诺要守。",
        },
        {
            "topic": "跟进节奏与决策",
            "tip": "约 3–5 个工作日跟进一次，避开周五/周六及祷告时段；斋月期间放慢节奏并调整内容；决策链可能较长。",
        },
    ],
}


def get_business_tips(country: str) -> list[dict[str, str]]:
    return BUSINESS_COMMUNICATION_TIPS.get(
        country,
        [
            {
                "topic": "邮件风格与开场",
                "tip": "用清晰、礼貌的目标语言说明来意，先确认需求与数量，再给书面条款；避免夸张与未验证承诺。",
            },
            {
                "topic": "报价与谈判",
                "tip": "报价写清 Incoterm、有效期、付款与交期；面对目标价先反算净利率，再决定还盘或替代方案。",
            },
            {
                "topic": "跟进节奏与决策",
                "tip": "首次回复后约 2–3 个工作日跟进一次，每次带新增价值；尊重对方时区与本地工作日。",
            },
        ],
    )
