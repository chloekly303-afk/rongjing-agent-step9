"""目标国准入与合规规则库工具（Step 2 扩展版）。

覆盖 9 个目标市场（美国、德国、法国、英国、日本、澳大利亚、加拿大、新加坡、阿联酋）：
- 准入要求：CE/UKCA/FCC/UL/PSE/RCM/IMDA/G-Mark/ECAS/TDRA、WEEE、包装 EPR、
  GPSR 负责人、德国 Impressum、电池/无线/玩具/化妆品等品类专项；
- 宣称红线：绝对化 100%、绝对化环保（Green Claims）、医疗功效、零风险、排名/最低价、
  认证误用等，并给出市场组法规依据；
- 产品上下文：从名称/描述识别电子、电池、无线、宠物等特征，自动扩展适用品类轨道；
- 页面必填披露：EU 负责人、LUCID/VerpackG、WEEE、德国 Impressum、G-Mark/ECAS，
  以及美国 FCC Part 15、宠物接触材料与加州 Prop 65 等。

规则库为竞赛演示用静态整理，不构成法律意见；正式销售前需由目标市场专业机构按具体
SKU / HS 编码复核。
"""

from __future__ import annotations

import html as html_lib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from .trade_calculator import MARKETS, normalize_category, normalize_country

DISCLAIMER = (
    "规则库为演示用静态整理，不构成法律意见；认证、注册、税费与标签要求会随品类、"
    "HS 编码、销售渠道和目标国法规变化，请在正式销售前由当地专业机构复核。"
)
CHECKED_NOTE = "规则库检索命中项按“通用要求 + 品类专项”合并，建议逐项落实并保留证据。"

# 常见广告 / 内容平台审核关注点（演示型 checklist，不是平台政策原文）。
# 提醒运营者：法规通过 ≠ 平台过审；投放前仍须以各平台最新官方政策为准。
PLATFORM_REVIEW_GUIDE: list[dict[str, str]] = [
    {
        "theme": "夸张 / 绝对化宣传",
        "platforms": "TikTok · Meta · Google · LinkedIn",
        "check": "最高级、100%、零风险、保证有效、无依据的“最好/No.1”等表述最容易被拒；标题、封面、口播、字幕与落地页需同一口径。",
        "action": "改成可验证参数、测试条件与适用范围；用本工具的 scan_marketing_text 复检后再投放。",
    },
    {
        "theme": "认证 / 资质 / 声明规范",
        "platforms": "全平台",
        "check": "“FDA Approved”“CE 认证”“FCC certified”“UL listed”等必须有真实证书/测试报告与准确范围；不得借用、拼接或夸大认证。",
        "action": "只写已实际取得的法规/标准/编号与责任主体；没有证据时写“文件待补录”，不要用官方批准作卖点。",
    },
    {
        "theme": "对比与贬低表述",
        "platforms": "Meta · Google · TikTok",
        "check": "竞品对比需要有同口径、可验证依据；不得贬低竞品、虚构排名或使用无法证明的“平价替代/优于所有”。",
        "action": "优先讲自身参数与适用条件；必须对比时给测试条件、来源与日期，避免“vs 竞品”的绝对化标题。",
    },
    {
        "theme": "价格 / 促销 / 稀缺性",
        "platforms": "全平台",
        "check": "划线价、折扣、包邮、限时限量、库存与到货时间必须真实可验证；虚假倒计时、虚假稀缺和隐藏费用会被拒。",
        "action": "广告、落地页与购物车保持同价同条款；MOQ、运费、VAT/GST 与报价有效期写清楚，促销只写可兑现内容。",
    },
    {
        "theme": "健康 / 宠物 / 安全宣称",
        "platforms": "TikTok · Meta · Google",
        "check": "治疗、预防、医疗功效、绝对安全、100% 无毒、对宠物/儿童“零风险”等高风险宣称；宠物接触材料与食盆不能暗示医疗功效。",
        "action": "用材料、测试报告、使用条件与安全警示替代；涉及健康/医疗的表述先让目标市场专业机构复核。",
    },
    {
        "theme": "UGC / 达人 / AI 素材",
        "platforms": "TikTok · Instagram · Meta",
        "check": "必须标明付费合作/广告关系；用户评价需真实、可追溯；AI 生成画面/配音、音乐与肖像素材需有授权并按平台要求标注。",
        "action": "保存达人授权、素材来源与评价证据；不虚构“真实用户”评价，不用未授权音乐/名人形象，不用 AI 伪造使用证据。",
    },
    {
        "theme": "广告与落地页一致性",
        "platforms": "Google · Meta · TikTok",
        "check": "广告承诺的卖点、价格、认证、包邮/退换、库存与 landing_page 必须一致；表单最终提交前要展示隐私与用途说明。",
        "action": "用同一套产品事实与合规披露；落地页表单只做本地反馈时不宣称已发送，投放前核对每个 CTA 落点。",
    },
    {
        "theme": "地区法规不能靠平台过审替代",
        "platforms": "全平台",
        "check": "平台审核通过不等于满足欧盟 GPSR/EPR/WEEE、德国 Impressum、美国 FCC/Prop 65/宠物接触材料等法律义务。",
        "action": "先按本工具的目标国规则清单补齐证据与披露，再做素材与投放；保留审核记录与版本。",
    },
]

# 营销包会经过 scan_marketing_text 复检；为避免把“反面示例”本身写进对外文案，
# 在营销包中使用去风险化的同义描述，规则细节仍保留在完整清单与合规报告中。
PLATFORM_REVIEW_GUIDE_SAFE: list[dict[str, str]] = [
    {
        "theme": "夸张 / 绝对化宣传",
        "platforms": "TikTok · Meta · Google · LinkedIn",
        "check": "最高级、绝对化百分比、保证性效果、无依据的排名或价格优势说法；标题、封面、口播、字幕与落地页需同一口径。",
        "action": "改成可验证参数、测试条件与适用范围；用本工具的 scan_marketing_text 复检后再投放。",
    },
    {
        "theme": "认证 / 资质 / 声明规范",
        "platforms": "全平台",
        "check": "官方批准、认证标志或检测称号必须有真实证书/报告与准确范围；不得借用、拼接或夸大资质。",
        "action": "只写已实际取得的法规/标准/编号与责任主体；没有证据时标为待补录，不把官方批准当卖点。",
    },
    {
        "theme": "对比与贬低表述",
        "platforms": "Meta · Google · TikTok",
        "check": "竞品对比需同口径、可验证；不得贬低竞品、虚构排名或使用无法证明的“平价替代/优于所有”。",
        "action": "优先讲自身参数与适用条件；必须对比时给测试条件、来源与日期，避免绝对化标题。",
    },
    {
        "theme": "价格 / 促销 / 稀缺性",
        "platforms": "全平台",
        "check": "划线价、折扣、包邮、限时限量、库存与到货时间必须真实可验证；虚假倒计时、虚假稀缺和隐藏费用会被拒。",
        "action": "广告、落地页与购物车保持同价同条款；MOQ、运费、VAT/GST 与报价有效期写清楚，促销只写可兑现内容。",
    },
    {
        "theme": "健康 / 宠物 / 安全宣称",
        "platforms": "TikTok · Meta · Google",
        "check": "医疗功效、疾病预防、绝对安全、无毒承诺与对宠物/儿童的风险承诺等高风险宣称；宠物接触材料与食盆不能暗示医疗功效。",
        "action": "用材料、测试报告、使用条件与安全警示替代；涉及健康的表述先让目标市场专业机构复核。",
    },
    {
        "theme": "UGC / 达人 / AI 素材",
        "platforms": "TikTok · Instagram · Meta",
        "check": "必须标明付费合作/广告关系；用户评价需真实、可追溯；AI 生成画面/配音、音乐与肖像素材需有授权并按平台要求标注。",
        "action": "保存达人授权、素材来源与评价证据；不虚构“真实用户”评价，不用未授权音乐/名人形象，不用 AI 伪造使用证据。",
    },
    {
        "theme": "广告与落地页一致性",
        "platforms": "Google · Meta · TikTok",
        "check": "广告承诺的卖点、价格、认证、包邮/退换、库存与 landing_page 必须一致；表单最终提交前要展示隐私与用途说明。",
        "action": "用同一套产品事实与合规披露；落地页表单只做本地反馈时不宣称已发送，投放前核对每个 CTA 落点。",
    },
    {
        "theme": "地区法规不能靠平台过审替代",
        "platforms": "全平台",
        "check": "平台审核通过不等于满足欧盟 GPSR/EPR/WEEE、德国 Impressum、美国 FCC/Prop 65/宠物接触材料等法律义务。",
        "action": "先按本工具的目标国规则清单补齐证据与披露，再做素材与投放；保留审核记录与版本。",
    },
]


# ---------------------------------------------------------------------------
# 规则数据
# ---------------------------------------------------------------------------


def _rule(code: str, title: str, scope: str, action: str, severity: str, source: str) -> dict[str, str]:
    return {
        "code": code,
        "title": title,
        "scope": scope,
        "required_action": action,
        "severity": severity,
        "source": source,
    }


_BASE_RULES: dict[str, list[dict[str, str]]] = {
    "EU": [
        _rule(
            "EU_GPSR_RESPONSIBLE_PERSON",
            "GPSR 欧盟负责人",
            "在欧盟向消费者销售的大多数消费品（含在线销售）",
            "指定欧盟境内负责人/经济运营商，在商品页面或包装展示名称、地址和电子联系方式；保留技术文件与风险评估记录。",
            "critical",
            "Regulation (EU) 2023/988 (GPSR), Art. 16 & 19",
        ),
        _rule(
            "EU_EPR_PACKAGING",
            "包装法 EPR 注册与申报",
            "在欧盟成员国投放带包装的消费品",
            "完成销售覆盖国的包装 EPR 注册与用量申报（如德国 VerpackG/LUCID、法国 AGEC/Triman），履行回收费用，并在页面提供分类回收信息。",
            "high",
            "EU Directive 94/62/EC; Germany VerpackG/LUCID; France AGEC/Triman",
        ),
        _rule(
            "EU_UCPD_CLAIMS",
            "误导性商业行为与宣称证据",
            "面向欧盟消费者的广告、详情页、社交媒体与 KOL 内容",
            "不做无法举证的绝对化、比较性、环保或健康宣称；价格、折扣与稀缺性信息需真实、完整，不遗漏关键条件。",
            "high",
            "Directive 2005/29/EC (Unfair Commercial Practices Directive)",
        ),
        _rule(
            "EU_GREEN_CLAIMS",
            "绿色/环保宣称可验证性（反漂绿）",
            "面向欧盟消费者的环境、气候、可降解、回收等宣称",
            "环保/气候宣称须基于可验证的全生命周期证据，限定范围与条件；不得使用“100% Eco-Friendly”“气候中和”等无证据的绝对化绿色宣称；适用时遵守 Directive (EU) 2024/825 与 UCPD。",
            "high",
            "Directive 2005/29/EC (UCPD) as amended by Directive (EU) 2024/825; Green Claims Directive proposal",
        ),
    ],
    "US": [
        _rule(
            "US_FTC_SUBSTANTIATION",
            "FTC 广告宣称证据",
            "面向美国消费者的广告与营销内容",
            "性能、比较性、环保与安全宣称须有可靠证据并可追溯；避免绝对化表述与误导性省略。",
            "high",
            "FTC Act §5; FTC Policy Statement Regarding Advertising Substantiation",
        ),
        _rule(
            "US_CPSC_GENERAL_SAFETY",
            "消费品安全基本义务",
            "美国消费品（特殊儿童产品另有额外要求）",
            "确保产品无不合理危险，能够追溯批次；建立缺陷报告与召回流程，保留测试与供应商合规记录。",
            "high",
            "Consumer Product Safety Act (CPSA); CPSC regulations",
        ),
        _rule(
            "US_FTC_GREEN_GUIDES",
            "环保宣称：FTC Green Guides",
            "面向美国消费者的环保、可回收、可降解等宣称",
            "环保宣称须有可靠证据并限定适用范围，避免“环保”“绿色”等笼统表述；回收/可降解宣称须符合 FTC Green Guides 的具体要求。",
            "high",
            "FTC Guides for the Use of Environmental Marketing Claims (16 CFR Part 260)",
        ),
    ],
    "UK": [
        _rule(
            "UK_GPSR_2005",
            "英国通用产品安全与追溯",
            "在英国销售的消费品",
            "确保产品安全并保留追溯信息；建立生产者/进口商责任、风险沟通与召回流程。",
            "high",
            "General Product Safety Regulations 2005 (as amended)",
        ),
        _rule(
            "UK_CONSUMER_CLAIMS",
            "消费者保护与广告宣称",
            "英国广告、详情页与社交内容",
            "不得进行误导性宣传；比较、价格与环保宣称需有清晰依据；符合 CAP 广告规范。",
            "high",
            "Consumer Protection from Unfair Trading Regulations 2008; CAP Code",
        ),
    ],
    "JP": [
        _rule(
            "JP_UCP",
            "景品表示法：优良误认 / 有利误认",
            "面向日本消费者的商品与广告表示",
            "对品质、性能、产地与价格进行真实、可验证的表示；不得作出显著优于实际或误导消费者的表示。",
            "high",
            "景品表示法（不当景品類及び不当表示防止法）",
        ),
        _rule(
            "JP_CONSUMER_SAFETY",
            "消费生活用制品安全",
            "日本境内销售的消费品",
            "确认产品安全性、标识与事故报告义务；按品类核对适用的安全法规与自愿标准。",
            "high",
            "消費生活用製品安全法; 関連製品安全法令",
        ),
    ],
    "AU": [
        _rule(
            "AU_ACL_CLAIMS",
            "ACL 禁止误导或欺骗性行为",
            "面向澳大利亚消费者的广告与销售页面",
            "所有性能、比较、环保与价格宣称须有合理依据；不得作出虚假或误导性陈述。",
            "high",
            "Competition and Consumer Act 2010, Schedule 2 (Australian Consumer Law)",
        ),
        _rule(
            "AU_PRODUCT_SAFETY",
            "消费者产品安全与强制标准",
            "澳大利亚消费品",
            "核对适用的强制安全标准与禁令，建立缺陷通知与召回机制。",
            "high",
            "Australian Consumer Law; ACCC product safety",
        ),
    ],
    "CA": [
        _rule(
            "CA_COMPETITION_CLAIMS",
            "竞争法：误导性广告",
            "面向加拿大消费者的广告与营销",
            "所有宣称须真实、可验证；比较性广告需有充分依据并说明比较基础。",
            "high",
            "Competition Act; Competition Bureau guides",
        ),
        _rule(
            "CA_CCPSA",
            "加拿大消费品安全法",
            "加拿大消费品",
            "确保产品安全、可追溯并履行缺陷报告与召回义务；保留测试与检验记录。",
            "high",
            "Canada Consumer Product Safety Act (CCPSA)",
        ),
    ],
    "SG": [
        _rule(
            "SG_CPFTA",
            "消费者公平交易与虚假陈述",
            "面向新加坡消费者的广告与销售",
            "不得使用不公平做法或虚假、误导性陈述；价格与促销条件须清楚披露。",
            "high",
            "Consumer Protection (Fair Trading) Act (CPFTA)",
        ),
        _rule(
            "SG_PRODUCT_SAFETY",
            "消费品安全与受控商品",
            "新加坡消费品",
            "核对受控商品安全注册要求、标签与供应商追溯；建立缺陷处理机制。",
            "high",
            "Consumer Protection (Safety Requirements) Regulations; Enterprise Singapore",
        ),
    ],
    "AE": [
        _rule(
            "AE_CONSUMER_PROTECTION_CLAIMS",
            "阿联酋消费者保护与广告宣称",
            "面向阿联酋消费者的广告、电商页面与社媒内容",
            "遵守 UAE Federal Decree-Law No. 15 of 2020 等消费者保护规定；宣称必须真实、可验证，价格与促销条件清晰，不使用绝对化或误导性比较。",
            "high",
            "UAE Federal Decree-Law No. 15 of 2020 (Consumer Protection); UAE advertising standards",
        ),
        _rule(
            "AE_ARABIC_LABELLING",
            "阿拉伯语标签与在线信息",
            "在阿联酋销售的商品与电商页面",
            "准备阿拉伯语（或阿拉伯语 + 英语）产品标签和关键信息；电商页面适配 RTL；与 GSO/ESMA 标签要求保持一致。",
            "high",
            "UAE labeling requirements; GSO standards; MoIAT/ESMA guidance",
        ),
        _rule(
            "AE_CULTURAL_RESPECT",
            "当地文化与宗教敏感度",
            "视觉、文案、网红内容与促销",
            "尊重伊斯兰文化与当地习俗：避免酒精、猪肉、赌博、不雅或过度暴露视觉；斋月期间调整内容节奏；不做未经认证的清真（Halal）宣称或宗教背书。",
            "high",
            "UAE cultural and advertising guidance (industry practice)",
        ),
    ],
}

_CATEGORY_RULES: dict[str, dict[str, list[dict[str, str]]]] = {
    "EU": {
        "electronics": [
            _rule(
                "EU_CE_EMC_LVD_ROHS",
                "CE 合规：EMC / LVD / RoHS",
                "电子电器产品",
                "完成适用指令的符合性评估，建立技术文件与 EU Declaration of Conformity，正确加贴 CE 标志。",
                "critical",
                "EMC Directive 2014/30/EU; Low Voltage Directive 2014/35/EU; RoHS Directive 2011/65/EU",
            ),
            _rule(
                "EU_RED",
                "无线设备 RED 合规",
                "含蓝牙、Wi-Fi 或其他无线功能的设备",
                "按无线电设备指令完成测试与符合性评估，准备 DoC、说明书与必要的频谱/安全文件。",
                "high",
                "Radio Equipment Directive 2014/53/EU",
            ),
            _rule(
                "EU_WEEE",
                "WEEE 注册与回收",
                "EEE 电子电气设备",
                "完成 WEEE 生产者注册与申报，展示 WEEE / 分类回收标识并履行回收责任。",
                "high",
                "Directive 2012/19/EU (WEEE)",
            ),
            _rule(
                "EU_BATTERIES",
                "电池法规合规",
                "含电池或随附电池销售的产品",
                "核对 Reg. (EU) 2023/1542 的电池标识、碳足迹、可拆卸性与回收义务，确认投放时间表。",
                "medium",
                "Regulation (EU) 2023/1542 (Batteries)",
            ),
        ],
        "smart_home": [
            _rule(
                "EU_CE_EMC_ROHS",
                "CE / EMC / RoHS 合规",
                "智能家居电子设备",
                "完成 EMC 与 RoHS 符合性评估并建立技术文件；加贴 CE 标志。",
                "critical",
                "EMC Directive 2014/30/EU; RoHS Directive 2011/65/EU",
            ),
            _rule(
                "EU_RED_WIRELESS",
                "无线连接 RED 合规",
                "含 Wi-Fi / 蓝牙 / Zigbee 等无线模块的智能家居设备",
                "完成 RED 合规评估、DoC 与使用说明；核对无线频谱与网络安全相关要求。",
                "high",
                "Radio Equipment Directive 2014/53/EU",
            ),
            _rule(
                "EU_WEEE_SMART_HOME",
                "WEEE 与电池回收",
                "智能家居电子电气设备",
                "完成 WEEE 生产者注册、标识与召回/回收责任；含电池时核对电池法规。",
                "high",
                "Directive 2012/19/EU; Regulation (EU) 2023/1542",
            ),
            _rule(
                "EU_CRA_UPCOMING",
                "网络弹性法案（CRA）准备",
                "带数字元素的产品",
                "关注 Regulation (EU) 2024/2847 的适用时间表，提前准备安全更新、漏洞披露与生命周期支持文档。",
                "medium",
                "Regulation (EU) 2024/2847 (Cyber Resilience Act)",
            ),
        ],
        "beauty": [
            _rule(
                "EU_COSMETICS",
                "EU 化妆品法规合规",
                "化妆品与个人护理产品",
                "指定 EU 责任人，完成 CPNP 通报，建立产品安全报告（CPSR）、GMP 与成分限制核对，并满足标签与宣称要求。",
                "critical",
                "Regulation (EC) No 1223/2009",
            ),
        ],
        "toys": [
            _rule(
                "EU_TOYS",
                "玩具安全指令与 EN 71",
                "14 岁以下儿童玩具",
                "完成 CE 符合性评估、EN 71 等适用标准测试、技术文件与 DoC；提供清晰的安全警告和年龄标识。",
                "critical",
                "Toy Safety Directive 2009/48/EC; EN 71 series",
            ),
            _rule(
                "EU_TOYS_CHEMICAL",
                "玩具化学物质限制",
                "儿童玩具及可接触部件",
                "核对 REACH 与玩具指令附件中的限制物质（如邻苯二甲酸酯、重金属迁移），保留测试报告。",
                "high",
                "REACH Regulation (EC) No 1907/2006; Toy Safety Directive 2009/48/EC",
            ),
        ],
        "fashion": [
            _rule(
                "EU_TEXTILE_LABELLING",
                "纺织品成分标识",
                "服装、家纺及纺织制品",
                "按 Reg. (EU) No 1007/2011 使用规范纤维名称并标注真实成分；保留供应链成分证明。",
                "high",
                "Regulation (EU) No 1007/2011",
            ),
            _rule(
                "EU_REACH_TEXTILE",
                "REACH 限制物质",
                "纺织、鞋革及配件",
                "核对 REACH Annex XVII 限制物质（如偶氮染料、重金属、邻苯二甲酸酯等）并保留检测记录。",
                "high",
                "Regulation (EC) No 1907/2006 (REACH)",
            ),
        ],
        "pet": [
            _rule(
                "EU_PET_ACCESSORIES",
                "宠物用品 GPSR 与包装 EPR",
                "宠物日用配件（非食品、非兽药）",
                "适用 GPSR 安全与追溯要求；包装履行 EPR；含电子或电池的配件另核对 CE/WEEE/电池法规。",
                "high",
                "Regulation (EU) 2023/988; Directive 94/62/EC",
            ),
            _rule(
                "EU_PET_FOOD_CONDITIONAL",
                "宠物食品/零食的饲料法规",
                "可食用宠物零食、咀嚼物或饲料",
                "核对 Reg. (EC) No 767/2009 等饲料安全、标签与动物副产品规则；必要时完成相关注册与检测。",
                "high",
                "Regulation (EC) No 767/2009; Regulation (EC) No 1069/2009",
            ),
        ],
        "outdoor": [
            _rule(
                "EU_REACH_OUTDOOR",
                "REACH 与材料限制",
                "户外装备、露营用品",
                "核对 REACH Annex XVII 对纺织、塑料、橡胶与金属部件的限制；保留材料声明与测试记录。",
                "high",
                "Regulation (EC) No 1907/2006 (REACH)",
            ),
            _rule(
                "EU_OUTDOOR_ELECTRONICS",
                "户外电子/电池配件合规",
                "含照明、充电或电池功能的户外产品",
                "如含电子/无线/电池功能，分别核对 CE、RED、WEEE 与电池法规要求。",
                "medium",
                "Directives 2014/30/EU, 2014/53/EU, 2012/19/EU; Reg. (EU) 2023/1542",
            ),
        ],
    },
    "US": {
        "electronics": [
            _rule(
                "US_FCC_PART_15",
                "FCC Part 15 合规",
                "含数字电路或无线功能的设备",
                "评估 unintentional radiator 与（如有）intentional radiator 要求；准备测试报告、FCC 标识与必要授权。",
                "critical",
                "47 CFR Part 15 (FCC)",
            ),
            _rule(
                "US_UL_ETL_SAFETY",
                "UL / ETL / CSA 电气安全认证（渠道与保险要求）",
                "在美国销售的有线电子电气产品",
                "UL 不是联邦强制性要求，但大型零售商、渠道与保险方常要求 UL/ETL/CSA 等 NRTL 认证；确认渠道要求，准备测试报告、授权标签与工厂检查。",
                "medium",
                "OSHA NRTL Program; UL/CSA standards; retailer sourcing requirements",
            ),
            _rule(
                "US_CALIFORNIA_PROP65",
                "加州 Proposition 65",
                "在加州销售并可能暴露于列明化学物质的消费品",
                "评估暴露风险与豁免；按要求提供清晰警告，并保留供应商与测试证据。",
                "medium",
                "California Safe Drinking Water and Toxic Enforcement Act (Prop 65)",
            ),
        ],
        "smart_home": [
            _rule(
                "US_FCC_RF",
                "FCC Part 15 与无线设备要求",
                "含无线连接功能的智能家居设备",
                "完成适用的 FCC 认证/测试与标识；核对天线、射频暴露与用户说明要求。",
                "critical",
                "47 CFR Part 15",
            ),
            _rule(
                "US_SMART_HOME_SAFETY",
                "CPSC 安全与电池风险",
                "智能家居硬件",
                "核对 CPSA 安全义务、电池/充电器安全与缺陷报告流程；保留测试记录。",
                "high",
                "Consumer Product Safety Act; CPSC rules",
            ),
            _rule(
                "US_SMART_HOME_UL",
                "UL / ETL / CSA 电气安全（渠道与保险要求）",
                "智能家居硬件",
                "UL 并非联邦强制，但大型零售渠道与保险方常要求 NRTL 认证；核对 UL/ETL/CSA 与电池安全测试。",
                "medium",
                "OSHA NRTL Program; UL/CSA standards; retailer sourcing requirements",
            ),
        ],
        "beauty": [
            _rule(
                "US_FDA_MOCRA",
                "FDA 化妆品 MoCRA 合规",
                "化妆品与个人护理产品",
                "完成生产/加工设施注册与产品 listing（适用时），建立安全性实证、不良事件报告与标签；核对色素与禁用成分。",
                "critical",
                "FD&C Act; Modernization of Cosmetics Regulation Act of 2022 (MoCRA)",
            ),
        ],
        "toys": [
            _rule(
                "US_CPSIA_TOYS",
                "CPSIA / ASTM F963 儿童玩具",
                "12 岁以下儿童玩具",
                "由 CPSC 认可实验室完成测试，出具儿童产品证书（CPC），加贴追踪标签，并满足 ASTM F963 与铅/邻苯二甲酸酯限制。",
                "critical",
                "CPSIA; 16 CFR Part 1250; ASTM F963",
            ),
            _rule(
                "US_BUTTON_BATTERY",
                "纽扣电池安全",
                "含纽扣/硬币电池的消费品",
                "满足 Reese's Law 的电池仓固定、警告标签与测试要求（适用时）。",
                "high",
                "Reese's Law; 16 CFR Part 1263",
            ),
        ],
        "fashion": [
            _rule(
                "US_FTC_TEXTILE",
                "纺织品成分与护理标签",
                "服装、家纺等纺织产品",
                "按 FTC Textile Act & Rules 标注纤维成分、原产国与护理信息；确保标注真实并与检测相符。",
                "high",
                "FTC Textile Act and Rules",
            ),
            _rule(
                "US_FASHION_PROP65",
                "加州 Prop 65（服饰配件）",
                "在加州销售的服饰与配件",
                "评估染料、金属与塑料部件的列明化学物质暴露，必要时提供警告。",
                "medium",
                "California Proposition 65",
            ),
        ],
        "pet": [
            _rule(
                "US_PET_PRODUCTS_CONDITIONAL",
                "宠物食品/药品与消费品的分界",
                "宠物配件、零食或药用产品",
                "普通宠物配件按 CPSA；可食用宠物食品/零食按 FDA CVM 与州饲料法；宣称治疗用途可能触发药品要求。",
                "high",
                "FDA CVM; state feed laws; CPSA",
            ),
            _rule(
                "US_PET_CONTACT_MATERIALS",
                "宠物接触材料与可清洁性",
                "与宠物口鼻、唾液或食物接触的喂食器/饮水器部件",
                "核对与宠物口鼻或食物接触部件的材料安全：优先使用食品级 PP、304 不锈钢等适用材料，"
                "保留 BPA/邻苯二甲酸酯/迁移测试与清洁耐久说明；不得以“FDA 批准”替代材料证据，"
                "并避免未经证实的抗菌、医疗或零风险宣称。",
                "high",
                "CPSA; FDA CVM pet food/feed contact guidance; 21 CFR food-contact material principles",
            ),
        ],
        "outdoor": [
            _rule(
                "US_OUTDOOR_SAFETY",
                "户外产品安全与 Prop 65",
                "户外装备与露营用品",
                "核对 CPSA 安全义务、燃烧/结构安全风险与加州 Prop 65；保留测试和材料声明。",
                "high",
                "Consumer Product Safety Act; California Proposition 65",
            ),
        ],
    },
    "UK": {
        "electronics": [
            _rule(
                "UK_ELECTRICAL_SAFETY",
                "电气安全与 UKCA / CE 认可",
                "电子电器产品",
                "核对 UKCA 标志或 CE 认可规则、适用安全法规，并保留技术文件与符合性声明。",
                "critical",
                "Electrical Equipment (Safety) Regulations 2016; UKCA / CE recognition rules",
            ),
            _rule(
                "UK_RADIO_EQUIPMENT",
                "无线设备合规",
                "含无线功能的设备",
                "满足 Radio Equipment Regulations 2017；准备测试报告、DoC 与使用说明。",
                "high",
                "Radio Equipment Regulations 2017",
            ),
            _rule(
                "UK_WEEE_BATTERIES",
                "UK WEEE 与电池责任",
                "电子电气设备与含电池产品",
                "核对学生 WEEE 生产者义务与电池法规责任，完成注册、标识与申报。",
                "high",
                "Waste Electrical and Electronic Equipment Regulations 2013; Batteries Regulations",
            ),
        ],
        "smart_home": [
            _rule(
                "UK_SMART_HOME_ELECTRICAL",
                "电气安全、无线与 WEEE",
                "智能家居设备",
                "核对 UKCA/CE 认可、电气安全、无线电与 WEEE 要求；保留技术文件。",
                "critical",
                "Electrical Equipment (Safety) Regulations 2016; Radio Equipment Regulations 2017; WEEE Regulations 2013",
            ),
        ],
        "beauty": [
            _rule(
                "UK_COSMETICS",
                "英国化妆品法规",
                "化妆品与个人护理产品",
                "指定英国负责人，完成 SCPN 通报与产品安全报告，满足成分限制、标签与宣称要求。",
                "critical",
                "Cosmetic Products Regulation (UK retained law)",
            ),
        ],
        "toys": [
            _rule(
                "UK_TOYS",
                "玩具安全法规",
                "14 岁以下儿童玩具",
                "完成 UKCA/CE 认可评估、EN 71 等适用测试与技术文件；提供安全警告与年龄标识。",
                "critical",
                "Toy Safety Regulations 2011 (as amended); UKCA / CE recognition rules",
            ),
        ],
        "fashion": [
            _rule(
                "UK_TEXTILE_REACH",
                "纺织品标识与 UK REACH",
                "服装及纺织制品",
                "核对纤维成分标识与 UK REACH 限制物质；保留供应链声明与测试记录。",
                "high",
                "Textile Products (Labelling and Fibre Composition) Regulations 2012; UK REACH",
            ),
        ],
        "pet": [
            _rule(
                "UK_PET_CONDITIONAL",
                "宠物食品/零食与配件",
                "宠物用品",
                "非食用配件适用 GPSR；可食用宠物食品/零食需符合英国宠物饲料与动物副产品规则。",
                "high",
                "General Product Safety Regulations 2005; UK pet food / animal by-product rules",
            ),
        ],
        "outdoor": [
            _rule(
                "UK_OUTDOOR_PRODUCT_SAFETY",
                "户外装备安全与 UK REACH",
                "户外与露营用品",
                "核对适用产品安全法规、UK REACH 材料限制及含电池/电子的额外合规义务。",
                "high",
                "General Product Safety Regulations 2005; UK REACH",
            ),
        ],
    },
    "JP": {
        "electronics": [
            _rule(
                "JP_PSE",
                "電気用品安全法（DENAN / PSE）",
                "指定电气用品",
                "确认产品是否属于 PSE 对象；由合格事业者完成适合性检查并加贴 PSE 标志，保留记录。",
                "critical",
                "電気用品安全法（DENAN）",
            ),
            _rule(
                "JP_RADIO",
                "電波法技术适合证明",
                "含无线功能的设备",
                "完成技适认证与技术适合证明标识；保留测试报告。",
                "high",
                "電波法",
            ),
        ],
        "smart_home": [
            _rule(
                "JP_SMART_HOME_TECH",
                "PSE、电波法与网络安全",
                "智能家居设备",
                "核对 PSE 与无线技术适合证明；关注物联网设备安全指引与消费者事故报告义务。",
                "high",
                "電気用品安全法; 電波法; 総務省 IoT セキュリティガイドライン",
            ),
        ],
        "beauty": [
            _rule(
                "JP_COSMETICS",
                "医薬品医療機器等法（化妆品）",
                "化妆品与准药品",
                "核对化妆品/准药品分类、成分限制、制造贩卖许可与表示要求；功效宣称不得越界。",
                "critical",
                "医薬品、医療機器等の品質、有効性及び安全性の確保等に関する法律（薬機法）",
            ),
        ],
        "toys": [
            _rule(
                "JP_TOYS",
                "玩具安全与标识",
                "儿童玩具",
                "核对《消费生活用制品安全法》、玩具安全标准与标识；食品接触部件另核对食品卫生法。",
                "high",
                "消費生活用製品安全法; 食品衛生法; 玩具関連安全基準",
            ),
        ],
        "fashion": [
            _rule(
                "JP_TEXTILE_LABEL",
                "家庭用品品质表示法",
                "服装与纺织制品",
                "按法定要求标示纤维成分、洗涤方式与表示者信息；确保表示真实。",
                "high",
                "家庭用品品質表示法",
            ),
        ],
        "pet": [
            _rule(
                "JP_PET_CONDITIONAL",
                "宠物食品/用品分界",
                "宠物用品",
                "非食用用品按消费品安全要求；可食用宠物食品/零食适用宠物饲料安全与表示规范。",
                "high",
                "愛玩動物用飼料の安全性の確保及び品質の適正化に関する法律",
            ),
        ],
        "outdoor": [
            _rule(
                "JP_OUTDOOR_SAFETY",
                "户外用品安全与电池/无线合规",
                "户外装备与露营用品",
                "核对消费品安全、锋利/燃烧风险与标识；含电子、电池或无线功能的另核对 PSE/电波法。",
                "high",
                "消費生活用製品安全法; 電気用品安全法; 電波法",
            ),
        ],
    },
    "AU": {
        "electronics": [
            _rule(
                "AU_ELECTRICAL_RCM",
                "RCM 与电气安全",
                "电子电器产品",
                "完成适用电气安全与 EMC 合规并在产品上使用 RCM；核对 EESS 登记与供应商要求。",
                "critical",
                "AS/NZS 4417; Electrical Equipment Safety System (EESS); RCM",
            ),
            _rule(
                "AU_BUTTON_BATTERY",
                "纽扣电池强制安全标准",
                "含纽扣/硬币电池的消费品",
                "满足纽扣电池的固定、警告标签与测试要求；核对供应链合规。",
                "high",
                "ACL mandatory standards for button batteries",
            ),
        ],
        "smart_home": [
            _rule(
                "AU_SMART_HOME_RCM",
                "RCM、无线电与电池安全",
                "智能家居设备",
                "核对 RCM/EMC/无线电合规、电源适配器安全与纽扣电池/锂电池要求；保留测试报告。",
                "high",
                "ACL; AS/NZS 4417; ACMA EMC/radio requirements",
            ),
        ],
        "beauty": [
            _rule(
                "AU_BEAUTY_AICIS_TGA",
                "化妆品成分与治疗用品边界",
                "化妆品与个人护理产品",
                "核对 AICIS 工业化学品申报义务；若作出治疗性宣称，可能触发 TGA 治疗用品要求。",
                "high",
                "Industrial Chemicals Act 2019 (AICIS); Therapeutic Goods Act 1989",
            ),
        ],
        "toys": [
            _rule(
                "AU_TOYS",
                "儿童玩具强制安全标准",
                "儿童玩具",
                "满足适用的 ACL 强制安全标准（如 AS/NZS ISO 8124 相关部分）与纽扣电池要求；保留测试与追溯。",
                "critical",
                "Australian Consumer Law mandatory standards; AS/NZS ISO 8124",
            ),
        ],
        "fashion": [
            _rule(
                "AU_FASHION_ACL",
                "服饰标签与 ACL 宣称",
                "服装及配件",
                "确保纤维成分、护理与原产国信息真实可查；所有性能与环保宣称须有依据。",
                "high",
                "Australian Consumer Law; ACCC guidance on clothing labelling",
            ),
        ],
        "pet": [
            _rule(
                "AU_PET_CONDITIONAL",
                "宠物食品与用品",
                "宠物用品与宠物食品",
                "非食用用品适用 ACL 产品安全；可食用宠物食品需符合相关标准与州/领地要求。",
                "high",
                "Australian Consumer Law; Australian pet food standards",
            ),
        ],
        "outdoor": [
            _rule(
                "AU_OUTDOOR_SAFETY",
                "户外装备安全与电池",
                "户外与露营用品",
                "核对 ACL 安全与宣称义务；含电子、电池或无线功能的另核对 RCM 与相关强制标准。",
                "high",
                "Australian Consumer Law; RCM requirements",
            ),
        ],
    },
    "CA": {
        "electronics": [
            _rule(
                "CA_ISED_RADIO",
                "ISED 无线认证",
                "含无线功能的设备",
                "完成 ISED 认证并取得 IC 标识/认证编号；准备测试报告与技术文件。",
                "critical",
                "Radiocommunication Act; ISED RSS standards",
            ),
            _rule(
                "CA_ELECTRICAL_SAFETY",
                "省级电气安全认证",
                "电子电器产品",
                "核对目标省份要求的电气产品认证（如 cUL/CSA 标志）；保留测试记录。",
                "high",
                "Provincial electrical safety codes; CSA/cUL certification",
            ),
        ],
        "smart_home": [
            _rule(
                "CA_SMART_HOME",
                "无线、电气安全与电池",
                "智能家居设备",
                "核对 ISED 无线认证、省级电气安全与电池/充电器安全；保留测试和追溯记录。",
                "high",
                "ISED RSS standards; provincial electrical safety codes; CCPSA",
            ),
        ],
        "beauty": [
            _rule(
                "CA_COSMETICS",
                "加拿大化妆品法规",
                "化妆品与个人护理产品",
                "完成化妆品通知（Cosmetics Notification）并满足成分限制、标签与广告宣称要求。",
                "critical",
                "Food and Drugs Act; Cosmetics Regulations",
            ),
        ],
        "toys": [
            _rule(
                "CA_TOYS",
                "玩具法规与双语标签",
                "儿童玩具",
                "满足 Toys Regulations 的机械、化学与电气安全要求；提供英法双语标签与安全信息。",
                "critical",
                "Toys Regulations (CCPSA); Consumer Packaging and Labelling Act",
            ),
        ],
        "fashion": [
            _rule(
                "CA_TEXTILE_LABEL",
                "纺织品标签与英法双语",
                "服装及纺织制品",
                "按 Textile Labelling Act / Regulations 标注纤维成分、加拿大进口商信息，并提供英法双语内容。",
                "high",
                "Textile Labelling Act; Consumer Packaging and Labelling Act",
            ),
        ],
        "pet": [
            _rule(
                "CA_PET_CONDITIONAL",
                "宠物食品与用品",
                "宠物用品与宠物食品",
                "非食用用品受 CCPSA 约束；宠物食品需符合 CFIA 宠物食品标签与安全要求。",
                "high",
                "Canada Consumer Product Safety Act; CFIA pet food rules",
            ),
        ],
        "outdoor": [
            _rule(
                "CA_OUTDOOR_SAFETY",
                "户外装备安全与双语信息",
                "户外与露营用品",
                "核对 CCPSA 安全、标签与追溯要求；含电子/无线/电池的另核对 ISED 与省级要求。",
                "high",
                "Canada Consumer Product Safety Act; ISED RSS standards",
            ),
        ],
    },
    "SG": {
        "electronics": [
            _rule(
                "SG_IMDA_EQUIPMENT",
                "IMDA 设备注册",
                "电信与无线设备",
                "核对 IMDA 设备注册要求、技术规范与标签；保留测试报告。",
                "critical",
                "Telecommunications Act; IMDA equipment registration",
            ),
            _rule(
                "SG_CONTROLLED_GOODS",
                "受控商品安全注册",
                "受 CPSR 管制的家用电器",
                "核对 Consumer Protection (Safety Requirements) Regulations 的注册、安全标志与供应商要求。",
                "high",
                "Consumer Protection (Safety Requirements) Regulations; Enterprise Singapore",
            ),
        ],
        "smart_home": [
            _rule(
                "SG_SMART_HOME",
                "IMDA、受控商品与电池",
                "智能家居设备",
                "核对无线设备注册、受控电器安全标志与电池/充电器风险；保留测试记录。",
                "high",
                "IMDA equipment registration; CPSR; Consumer Protection (Fair Trading) Act",
            ),
        ],
        "beauty": [
            _rule(
                "SG_COSMETICS",
                "新加坡化妆品通知",
                "化妆品与个人护理产品",
                "按 HSA/Asean Cosmetic Directive 要求完成产品通知，核对成分限制、标签与宣称。",
                "high",
                "Health Products Act; ASEAN Cosmetic Directive",
            ),
        ],
        "toys": [
            _rule(
                "SG_TOYS",
                "玩具安全与消费品保护",
                "儿童玩具",
                "核对适用的玩具安全标准、标签与消费品保护要求；含电池/电子的另核对受控商品规则。",
                "high",
                "Consumer Protection (Safety Requirements) Regulations; product safety standards",
            ),
        ],
        "fashion": [
            _rule(
                "SG_FASHION",
                "服饰宣称与标签",
                "服装及配件",
                "确保纤维成分、原产国与性能宣称真实；不得作出误导性环境或比较宣称。",
                "medium",
                "Consumer Protection (Fair Trading) Act",
            ),
        ],
        "pet": [
            _rule(
                "SG_PET_CONDITIONAL",
                "宠物食品与用品",
                "宠物用品与宠物食品",
                "非食用用品按消费品安全要求；可食用宠物食品需符合 SFA 的宠物食品要求。",
                "high",
                "Singapore Food Agency pet food requirements; CPFTA",
            ),
        ],
        "outdoor": [
            _rule(
                "SG_OUTDOOR",
                "户外用品安全与宣称",
                "户外与露营用品",
                "核对消费品安全、电池/电子适用要求与广告宣称依据。",
                "medium",
                "Consumer Protection (Safety Requirements) Regulations; CPFTA",
            ),
        ],
    },
    "AE": {
        "electronics": [
            _rule(
                "AE_G_MARK_ELECTRONICS",
                "GCC G-Mark 符合性标志",
                "受 GCC 低压电气设备与电磁兼容技术法规管制的产品",
                "确认适用的 GCC Technical Regulations，取得 G-Mark 符合性标志并保留符合性声明、技术文件、测试报告与阿拉伯语标签。",
                "high",
                "GCC Technical Regulations (GSO); GCC G-Mark scheme",
            ),
            _rule(
                "AE_TDRA_WIRELESS",
                "TDRA 无线设备型式认可",
                "含 Wi-Fi、蓝牙、蜂窝等无线功能的设备",
                "向阿联酋 TDRA 核对并完成无线设备型式认可/注册，保留证书与标签。",
                "high",
                "UAE TDRA telecommunications equipment approval",
            ),
            _rule(
                "AE_ECAS_PRODUCT_REGISTRATION",
                "ECAS / EQM 产品注册与认证",
                "受阿联酋 MoIAT/ESMA 管制的产品",
                "核对 ECAS（Emirates Conformity Assessment Scheme）与 EQM（Emirates Quality Mark）要求，保留证书、测试报告与追溯文件。",
                "high",
                "MoIAT/ESMA ECAS & EQM schemes",
            ),
        ],
        "smart_home": [
            _rule(
                "AE_G_MARK_SMART_HOME",
                "GCC G-Mark、TDRA 与 ECAS",
                "智能家居设备",
                "核对 GCC G-Mark、TDRA 无线型式认可与 ECAS/EQM 注册；准备阿拉伯语标签与合规文件。",
                "high",
                "GCC Technical Regulations; UAE TDRA; MoIAT/ESMA ECAS",
            ),
        ],
        "toys": [
            _rule(
                "AE_G_MARK_TOYS",
                "GCC G-Mark 与玩具安全",
                "14 岁以下儿童玩具",
                "核对 GCC Toy Safety Technical Regulation、G-Mark、年龄警示与测试报告；保留追溯资料。",
                "high",
                "GCC Toy Safety Technical Regulation; GSO / G-Mark",
            ),
        ],
        "beauty": [
            _rule(
                "AE_COSMETICS_REGISTRATION",
                "阿联酋化妆品注册与标签",
                "化妆品与个人护理产品",
                "核对 MoHAP/ESMA 化妆品注册、成分限制、阿拉伯语标签与宣称要求；保留安全性资料。",
                "high",
                "UAE Ministry of Health and Prevention (MoHAP) cosmetics rules; GSO standards",
            ),
        ],
        "fashion": [
            _rule(
                "AE_TEXTILE_LABELLING",
                "纺织品标签与阿拉伯语信息",
                "服装、家纺与纺织制品",
                "核对 GSO 纺织品标签、纤维成分与阿拉伯语/双语标签要求；保留成分与测试证据。",
                "high",
                "GSO textile labelling standards; UAE labelling requirements",
            ),
        ],
        "pet": [
            _rule(
                "AE_PET_PRODUCTS",
                "宠物食品与用品许可",
                "宠物用品与宠物食品",
                "宠物用品按消费品安全要求；宠物食品/零食需核对 MOCCAE 进口与产品登记要求；食品接触材料另核对相应标准。",
                "high",
                "UAE MOCCAE pet food import requirements; GSO standards",
            ),
        ],
        "outdoor": [
            _rule(
                "AE_OUTDOOR_SAFETY",
                "户外用品安全、电池与电子合规",
                "户外与露营用品",
                "核对消费品安全、电池/充电器安全与 GSO 标签；含电子/无线功能的另核对 G-Mark、TDRA 与 ECAS。",
                "high",
                "GSO standards; UAE consumer safety requirements; G-Mark / TDRA / ECAS",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# 页面必须披露项（营销扫描会检查）
# ---------------------------------------------------------------------------

_REQUIRED_DISCLOSURES: dict[str, list[dict[str, Any]]] = {
    "EU": [
        {
            "code": "EU_GPSR_REP_DISCLOSURE",
            "label": "欧盟授权代表",
            "description": "GPSR 要求在线销售页面可查到欧盟负责人名称、地址和联系方式。",
            "severity": "high",
            "suggested_text": "由品牌方在上线前补录名称、地址与邮箱",
            "source": "Regulation (EU) 2023/988 (GPSR), Art. 16 & 19",
            "markers": [
                "欧盟授权代表",
                "欧盟负责人",
                "EU responsible person",
                "EU authorised representative",
                "EU authorized representative",
                "EU REP",
                "EU-Bevollmächtigter",
                "EU-Verantwortlicher",
                "Bevollmächtigter in der EU",
                "représentant UE",
            ],
        },
        {
            "code": "EU_EPR_PACKAGING_DISCLOSURE",
            "label": "包装法 EPR 注册号",
            "description": "德国/法国包装 EPR 注册与申报信息需可查；页面应提供回收分类提示。",
            "severity": "high",
            "suggested_text": "由品牌方在上线前补录注册号",
            "source": "EU Directive 94/62/EC; Germany VerpackG/LUCID; France AGEC/Triman",
            "markers": [
                "包装法 EPR 注册号",
                "包装法EPR注册号",
                "EPR 注册号",
                "EPR注册号",
                "LUCID",
                "Triman",
                "VerpackG",
                "Verpackungsregister",
            ],
        },
    ],
}

_EU_WEEE_DISCLOSURE: dict[str, Any] = {
    "code": "EU_WEEE_DISCLOSURE",
    "label": "WEEE 注册号",
    "description": "电子电气设备需展示 WEEE 标识并完成生产者注册/申报。",
    "severity": "high",
    "suggested_text": "由品牌方在上线前补录注册号",
    "source": "Directive 2012/19/EU (WEEE); Germany ElektroG",
    "markers": [
        "WEEE 注册号",
        "WEEE注册号",
        "WEEE-Reg.-Nr",
        "WEEE registration",
        "WEEE",
        "ElektroG",
    ],
}

_DE_IMPRESSUM_DISCLOSURE: dict[str, Any] = {
    "code": "DE_IMPRESSUM_DISCLOSURE",
    "label": "德国 Impressum（运营商信息）",
    "description": "德国在线销售页面需提供 Impressum/Anbieterkennzeichnung：运营商名称、地址、邮箱及电话等法定信息。",
    "severity": "high",
    "suggested_text": "由品牌方在上线前补录公司名称、地址、邮箱与电话",
    "source": "Germany Digital Services Act (DDG) §5 / former TMG §5; Impressumspflicht",
    "markers": [
        "Impressum",
        "Anbieterkennzeichnung",
        "Angaben gemäß § 5 DDG",
        "Angaben gemaess § 5 DDG",
    ],
}

_AE_G_MARK_DISCLOSURE: dict[str, Any] = {
    "code": "AE_G_MARK_DISCLOSURE",
    "label": "G-Mark / ECAS 合规信息",
    "description": "受 GCC/阿联酋管制的电气、无线或玩具产品应在页面/标签中提供 G-Mark、ECAS/EQM 等合规信息。",
    "severity": "high",
    "suggested_text": "由品牌方在上线前补录 G-Mark / ECAS / EQM 证书或注册编号",
    "source": "GCC G-Mark; MoIAT/ESMA ECAS/EQM; UAE TDRA (wireless)",
    "markers": ["G-Mark", "GCC", "ECAS", "EQM"],
}

_US_FCC_DISCLOSURE: dict[str, Any] = {
    "code": "US_FCC_DISCLOSURE",
    "label": "FCC Part 15 合规声明",
    "description": "含无线或有数字电路的设备需在页面或随附文件提供 FCC Part 15 合规声明与责任方信息；适用时展示 FCC ID，并保留测试报告。",
    "severity": "high",
    "suggested_text": "由品牌方在上线前补录 FCC ID、责任方与 FCC Part 15 compliance statement",
    "source": "47 CFR Part 15 (FCC)",
    "markers": [
        "FCC Part 15",
        "FCC Part 15 compliance statement",
        "FCC Compliance Statement",
        "FCC compliance statement",
        "FCC Statement",
        "FCC statement",
        "FCC ID",
        "47 CFR Part 15",
        "FCC 合规声明",
        "FCC 认证",
    ],
}

_US_PET_CONTACT_DISCLOSURE: dict[str, Any] = {
    "code": "US_PET_CONTACT_DISCLOSURE",
    "label": "宠物接触材料安全声明",
    "description": "与宠物口鼻或食物接触的部件需说明材料、清洁方式并保留 BPA/迁移测试记录；不得将整机宣称为 FDA 批准。",
    "severity": "high",
    "suggested_text": "由品牌方在上线前补录材料清单（如 304 不锈钢食盆、BPA-free 粮桶）、BPA/迁移测试报告与清洁说明",
    "source": "CPSA; FDA CVM pet food/feed contact guidance; supplier material & migration test reports",
    "markers": [
        "Pet-contact material safety",
        "宠物接触材料安全声明",
    ],
}

_US_PROP65_DISCLOSURE: dict[str, Any] = {
    "code": "US_PROP65_DISCLOSURE",
    "label": "加州 Proposition 65 提示",
    "description": "在加州销售且可能暴露于列明化学物质的消费品需评估暴露风险；适用时提供清晰警告，并保留供应商声明与测试证据。",
    "severity": "medium",
    "suggested_text": "由品牌方根据材料与测试结果决定是否展示 California Proposition 65 警告或豁免评估说明",
    "source": "California Safe Drinking Water and Toxic Enforcement Act (Proposition 65)",
    "markers": [
        "California Proposition 65",
        "Proposition 65",
        "Prop 65",
        "Prop. 65",
        "WARNING: This product can expose you to chemicals",
    ],
}


# ---------------------------------------------------------------------------
# 营销文案扫描
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _ClaimRule:
    code: str
    label: str
    pattern: str
    severity: str
    reason: str
    suggestion: str
    allow_material_context: bool = False


_CLAIM_RULES: tuple[_ClaimRule, ...] = (
    _ClaimRule(
        code="ABS_GREEN_100",
        label="100% 绝对化环保宣称",
        pattern=(
            r"100\s*%\s*(?:"
            r"eco[-\s]?friendly|environmentally\s+friendly|umweltfreundlich|öko[-\s]?freundlich|"
            r"écologique|環境に優しい|صديق(?:ة)?\s+للبيئة|环保|绿色"
            r")"
        ),
        severity="high",
        reason="“100% 环保/绿色”是无法普遍验证的绝对化环境宣称，容易被认定为漂绿或误导性商业行为。",
        suggestion="删除百分比绝对化表述，改为可验证的认证、材料说明或限定条件（例如具体的回收含量与测试标准）。",
    ),
    _ClaimRule(
        code="ABS_100",
        label="绝对化 100% 承诺",
        pattern=r"100\s*%",
        severity="high",
        reason="无法覆盖所有使用条件，容易被认定为误导性绝对化宣称。",
        suggestion="改为可验证的参数或条件化表述，例如“在标准测试条件下通过 X 小时防漏测试”。",
        allow_material_context=True,
    ),
    _ClaimRule(
        code="ABSOLUTE_RANK",
        label="绝对化排名/低价宣称",
        pattern=(
            r"(?:全球|全网|行业|世界|全国)最低价|史上最低价|最低价|"
            r"(?:全球|世界|行业|全国)第一|排名第一|销量第一|"
            r"No\.?\s*1\b|#1\b|best\s+in\s+the\s+world|world'?s\s+best|number\s+one"
        ),
        severity="high",
        reason="排名、最低价等比较性宣称需要明确比较范围与可靠证据，孤立使用易构成误导。",
        suggestion="删除绝对化排名/最低价，改为可验证的比较条件或具体测试数据。",
    ),
    _ClaimRule(
        code="ZERO_RISK",
        label="零风险承诺",
        pattern=r"零风险|无风险|risk[-\s]?free|zero\s+risk|risikofrei|risikolos|sans\s+risque|リスクなし|بدون\s+مخاطر",
        severity="high",
        reason="“零风险”无法被普遍验证，且可能淡化消费者应知的风险。",
        suggestion="改为清楚的试用/退换条款，并披露适用条件。",
    ),
    _ClaimRule(
        code="MEDICAL_CLAIM",
        label="医疗功效宣称",
        pattern=(
            r"治愈|根治|药到病除|抗癌|治疗(?:效果)?|"
            r"\bcures?\b|\btreats?\b|clinically\s+proven|"
            r"\bheilt\b|\bheilung\b|klinisch\s+bewiesen|"
            r"\bguérit\b|\bguérison\b|治す|治療|治癒|يشفي|علاج"
        ),
        severity="critical",
        reason="医疗功效宣称通常需要药品/医疗器械许可与临床证据，普通消费品不得使用。",
        suggestion="删除治疗/治愈类表述；如确有医疗用途，先完成相应注册与许可。",
    ),
    _ClaimRule(
        code="GREEN_CLAIM",
        label="未经证实的环保宣称",
        pattern=(
            r"碳中和|零碳|100\s*%\s*(?:可降解|环保|绿色)|"
            r"eco[-\s]?friendly|environmentally\s+friendly|carbon[-\s]?neutral|climate[-\s]?neutral|biodegradable|"
            r"umweltfreundlich|klimaneutral|biologisch\s+abbaubar|écologique|"
            r"環境に優しい|サステナブル|صديق(?:ة)?\s+للبيئة|كربوني?\s*محايد"
        ),
        severity="high",
        reason="环保/碳中和宣称需要生命周期依据与清晰限定，否则有“漂绿”风险。",
        suggestion="补充具体认证、测试方法或限定条件，避免笼统的环保承诺。",
    ),
    _ClaimRule(
        code="GUARANTEE",
        label="效果保证表述",
        pattern=r"保证(?:效果|有效|见效|正品)|guarantee(?:d)?\s+(?:results?|effect)|money[-\s]?back\s+guarantee",
        severity="medium",
        reason="效果类保证容易被理解为无条件承诺；应说明适用条件与售后路径。",
        suggestion="改为可执行的服务条款（如退换条件、响应时效与争议处理方式）。",
    ),
    _ClaimRule(
        code="PERMANENT",
        label="永久/永不承诺",
        pattern=r"永久(?:防水|有效|耐用)?|永不(?:损坏|失效)|never\s+(?:breaks?|fails?)|forever",
        severity="medium",
        reason="永久性承诺缺少边界与测试条件，可能引发售后争议。",
        suggestion="给出设计寿命、测试条件与保修范围。",
    ),
    _ClaimRule(
        code="CERT_MISUSE",
        label="认证/监管批准表述风险",
        pattern=r"FDA\s*(?:认证|批准|approved|cleared)|CE\s*认证|CE\s*certified|100\s*%\s*safe",
        severity="high",
        reason="FDA 不对一般消费品提供“批准”；CE 属于符合性声明而非单一证书；需要准确表述。",
        suggestion="改为准确的合规声明（适用法规、标准、注册号或检测报告编号），不要虚构认证。",
    ),
)

_MATERIAL_TAIL_RE = re.compile(
    r"^\s*(?:棉|纯棉|羊毛|羊绒|亚麻|麻|真丝|桑蚕丝|涤纶|聚酯纤维|锦纶|氨纶|粘胶纤维|莱赛尔|"
    r"cotton|wool|cashmere|linen|silk|polyester|nylon|spandex|elastane|viscose|lyocell)",
    re.IGNORECASE,
)

# 违规宣称的法规依据（按市场组别），供合规官的驳回意见直接引用。
_CLAIM_REGULATIONS: dict[str, dict[str, str]] = {
    "EU": {
        "ALL": "Directive 2005/29/EC（UCPD，禁止误导性商业行为）",
        "ABS_GREEN_100": "Directive 2005/29/EC（UCPD）及 Directive (EU) 2024/825（绿色宣称须可验证、具体）",
        "GREEN_CLAIM": "Directive 2005/29/EC（UCPD）及 Directive (EU) 2024/825（反漂绿/绿色宣称可验证性）",
        "MEDICAL_CLAIM": "Directive 2005/29/EC 及成员国药品/医疗器械广告法规（如德国 HWG）",
        "CERT_MISUSE": "Regulation (EC) No 765/2008 等 CE 标志规则；UCPD",
    },
    "US": {
        "ALL": "FTC Act §5（禁止不公平或欺骗性行为）",
        "ABS_GREEN_100": "FTC Act §5 及 FTC Guides for the Use of Environmental Marketing Claims (16 CFR Part 260)",
        "GREEN_CLAIM": "FTC Guides for the Use of Environmental Marketing Claims (16 CFR Part 260)",
        "MEDICAL_CLAIM": "FTC Health Claims; FD&C Act",
        "CERT_MISUSE": "FCC/UL/FDA 等适用法规与认证规则；FTC Act §5",
    },
    "UK": {
        "ALL": "Consumer Protection from Unfair Trading Regulations 2008; CAP Code",
        "GREEN_CLAIM": "Consumer Protection from Unfair Trading Regulations 2008; CMA Green Claims Code",
    },
    "JP": {
        "ALL": "景品表示法（不当景品類及び不当表示防止法）",
        "ABS_GREEN_100": "景品表示法及环境省环境表示指南",
        "GREEN_CLAIM": "景品表示法及环境省环境表示指南",
        "MEDICAL_CLAIM": "薬機法（医薬品医療機器等法）",
        "CERT_MISUSE": "電気用品安全法/電波法等适用认证制度",
    },
    "AU": {
        "ALL": "Australian Consumer Law (ACL); ACCC advertising guidance",
        "GREEN_CLAIM": "Australian Consumer Law (ACL); ACCC green marketing guidance",
    },
    "CA": {
        "ALL": "Competition Act; Competition Bureau guides",
        "GREEN_CLAIM": "Competition Act; Competition Bureau environmental claims guidance",
    },
    "SG": {
        "ALL": "Consumer Protection (Fair Trading) Act (CPFTA)",
    },
    "AE": {
        "ALL": "UAE Federal Decree-Law No. 15 of 2020（消费者保护）及阿联酋广告规范",
        "ABS_GREEN_100": "UAE 消费者保护与广告规范；GSO 环境/标签标准",
        "GREEN_CLAIM": "UAE 消费者保护与广告规范；GSO 环境/标签标准",
        "MEDICAL_CLAIM": "UAE MOHAP 药品/医疗器械与健康宣称规则",
        "CERT_MISUSE": "G-Mark / ECAS / TDRA 等阿联酋与 GCC 合规制度",
    },
}

_ATTR_RE = re.compile(
    r"""\b(?:alt|title|aria-label|content|placeholder)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.IGNORECASE | re.DOTALL,
)


def _claim_regulation(rule_code: str, group: str) -> str:
    group_rules = _CLAIM_REGULATIONS.get(group, {})
    return (
        group_rules.get(rule_code)
        or group_rules.get("ALL")
        or "目标市场广告真实性与消费者保护规则"
    )


def _visible_text(text: str) -> str:
    """提取 HTML 可见文本，并同时纳入 alt/title/meta content 等属性文本。"""
    cleaned = re.sub(r"<script\b[^>]*>.*?</script>", " ", text, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", " ", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<!--.*?-->", " ", cleaned, flags=re.DOTALL)
    attribute_text = [
        match.group(1) or match.group(2) or "" for match in _ATTR_RE.finditer(cleaned)
    ]
    body = re.sub(r"<[^>]+>", " ", cleaned)
    combined = " ".join([body, *attribute_text])
    combined = html_lib.unescape(combined)
    return re.sub(r"[ \t\r\f\v]+", " ", combined).strip()


def _market_group(country: str) -> str:
    return MARKETS[country].market_group


# ---- 产品上下文识别：把“太阳能露营灯”等产品特征映射为跨品类合规轨道 ----

_FLAG_KEYWORDS_ZH: dict[str, tuple[str, ...]] = {
    "electronics": (
        "电子",
        "电路",
        "灯",
        "充电",
        "电池",
        "太阳能",
        "电源",
        "充电宝",
        "音箱",
        "耳机",
        "相机",
        "充电器",
    ),
    "battery": ("电池", "充电", "太阳能", "充电宝", "锂电池"),
    "wireless": ("蓝牙", "无线", "射频", "wifi", "WiFi"),
    "pet": ("宠物", "猫砂", "猫粮", "狗粮", "牵引绳", "狗绳"),
    "beauty": ("美妆", "护肤", "香水", "面膜", "精华", "彩妆", "美容"),
    "fashion": ("服装", "服饰", "鞋", "背包", "手提包", "帽子"),
    "toys": ("玩具", "积木", "拼图", "儿童", "婴儿"),
    "outdoor": ("户外", "露营", "徒步", "登山", "帐篷"),
    "smart_home": ("智能家居", "香薰", "家居", "扫地", "智能灯"),
}

_FLAG_KEYWORDS_EN: dict[str, tuple[str, ...]] = {
    "electronics": (
        "electronic",
        "electronics",
        "led",
        "lamp",
        "light",
        "charger",
        "usb",
        "pcb",
        "circuit",
        "solar",
        "battery",
        "power bank",
        "adapter",
        "headphone",
        "speaker",
        "camera",
    ),
    "battery": ("battery", "rechargeable", "solar", "power bank", "li-ion"),
    "wireless": ("bluetooth", "wifi", "wireless", "nfc", "zigbee", "rf"),
    "pet": ("pet", "pets", "dog", "cat"),
    "beauty": ("cosmetic", "cosmetics", "skincare", "beauty", "serum"),
    "fashion": ("apparel", "clothing", "fashion", "shoes", "handbag"),
    "toys": ("toy", "toys", "kids", "baby", "puzzle"),
    "outdoor": ("outdoor", "camping", "hiking", "tent"),
    "smart_home": ("smart home", "aroma diffuser", "diffuser", "home appliance"),
}

_FLAG_EN_REGEX: dict[str, re.Pattern[str]] = {
    flag: re.compile(
        r"\b(?:" + "|".join(re.escape(keyword) for keyword in keywords) + r")\b",
        re.IGNORECASE,
    )
    for flag, keywords in _FLAG_KEYWORDS_EN.items()
}

_CATEGORY_FLAG_MAP: dict[str, set[str]] = {
    "electronics": {"electronics", "battery", "wireless"},
    "smart_home": {"smart_home"},
    "pet": {"pet"},
    "beauty": {"beauty"},
    "fashion": {"fashion"},
    "toys": {"toys"},
    "outdoor": {"outdoor"},
}


def detect_product_flags(product_context: str = "") -> set[str]:
    """从产品名称/描述中识别电子、电池、无线、品类等合规相关标签。"""
    text = product_context or ""
    lowered = text.lower()
    flags: set[str] = set()
    if not text.strip():
        return flags
    for flag, keywords in _FLAG_KEYWORDS_ZH.items():
        if any(keyword in text for keyword in keywords):
            flags.add(flag)
    for flag, pattern in _FLAG_EN_REGEX.items():
        if pattern.search(lowered):
            flags.add(flag)
    return flags


def _applicable_categories(category: str, flags: set[str]) -> list[str]:
    categories: list[str] = []
    if category != "general":
        categories.append(category)
    for candidate, required_flags in _CATEGORY_FLAG_MAP.items():
        if flags & required_flags and candidate not in categories:
            categories.append(candidate)
    return categories


# ---- 本地文化与营销禁忌（规则库的“文化层”） ----

_CULTURAL_GUIDES: dict[str, str] = {
    "德国": (
        "德语市场偏好直接、克制、以证据为中心的沟通：突出参数、防护等级、材料与耐用性，谨慎使用最高级和情绪化形容词；"
        "重视 Impressum、Widerrufsrecht、价格透明与 GDPR 数据保护；避免无法证实的环保宣称、未经授权的用户评价与极端符号。"
    ),
    "法国": (
        "法语市场重视清晰的法规信息、Triman 分类标识与环保宣称的可验证性；表达可以更有设计感，但必须准确、具体，"
        "避免未证实的最高级与绿色漂洗；尊重当地语言质量与售后服务预期。"
    ),
    "美国": (
        "美国市场偏好生活方式与场景共鸣，但所有性能、比较、环保与健康宣称都必须可证实；重视退货政策、真实评价与多样性；"
        "避免未经授权的名人/音乐/商标、医疗功效与没有依据的“最好/No.1”表达。"
    ),
    "英国": (
        "英国消费者重视幽默感与诚实清楚的说明；广告不得误导，价格与比较需有依据，售后与消费者权利要被明确告知。"
    ),
    "日本": (
        "日本市场重视礼貌、细致、安全与长期售后；文案应准确、克制、使用自然的敬语，避免没有依据的 No.1/最上級表示；"
        "规格、使用说明与包装信息要完整，重视产品细节与可靠的服务承诺。"
    ),
    "澳大利亚": (
        "澳大利亚市场直接、轻松，重视公平与消费者保障；所有宣称必须有依据，清晰披露适配条件、退换与保修条款。"
    ),
    "加拿大": (
        "加拿大市场需要尊重英法双语与地区差异；信息清晰、合规、避免夸张；法语内容要有同等质量，遵守省级消费者保护规则。"
    ),
    "新加坡": (
        "新加坡市场偏好高效、清晰、专业的信息；英语为主，重视安全、售后与区域配送透明度。"
    ),
    "阿联酋": (
        "阿联酋及中东市场需要阿拉伯语/英语双语与 RTL 版式；尊重伊斯兰文化，避免酒精、猪肉、赌博或不雅视觉；"
        "家庭、沙漠与户外场景有共鸣；斋月期间调整投放节奏；清真宣称须有认证，电子/无线/玩具产品需核对 G-Mark、ECAS 与 TDRA。"
    ),
}


def _required_disclosures_for(
    country: str,
    group: str,
    category: str,
    flags: set[str],
) -> list[dict[str, Any]]:
    items = [*_REQUIRED_DISCLOSURES.get(group, [])]
    categories = set(_applicable_categories(category, flags))

    if group == "EU" and categories & {"electronics", "smart_home"}:
        items.append(_EU_WEEE_DISCLOSURE)
    if country == "德国":
        items.append(_DE_IMPRESSUM_DISCLOSURE)
    if group == "AE" and categories & {"electronics", "smart_home", "toys"}:
        items.append(_AE_G_MARK_DISCLOSURE)
    if group == "US" and categories & {"electronics", "smart_home"}:
        items.append(_US_FCC_DISCLOSURE)
    if group == "US" and "pet" in categories:
        items.append(_US_PET_CONTACT_DISCLOSURE)
    if group == "US" and categories & {"electronics", "smart_home", "pet"}:
        items.append(_US_PROP65_DISCLOSURE)

    deduped: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for item in items:
        code = str(item.get("code", ""))
        if code in seen_codes:
            continue
        seen_codes.add(code)
        deduped.append(item)
    return deduped


def _public_disclosure(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "code": item["code"],
        "label": item["label"],
        "description": item["description"],
        "severity": item["severity"],
        "suggested_text": item["suggested_text"],
        "source": item.get("source", ""),
    }


# ---------------------------------------------------------------------------
# 对外工具函数
# ---------------------------------------------------------------------------


def lookup_compliance_rules(
    target_country: str,
    category: str = "general",
    product_context: str = "",
) -> dict[str, Any]:
    """检索目标市场通用要求 + 品类/产品特征专项要求 + 页面必须披露项。"""
    country = normalize_country(target_country)
    category = normalize_category(category)
    group = _market_group(country)
    flags = detect_product_flags(product_context)
    applicable_categories = _applicable_categories(category, flags)

    requirements: list[dict[str, str]] = []
    seen_codes: set[str] = set()
    for item in _BASE_RULES.get(group, []):
        if item["code"] in seen_codes:
            continue
        seen_codes.add(item["code"])
        requirements.append(dict(item))

    for applied_category in applicable_categories:
        for item in _CATEGORY_RULES.get(group, {}).get(applied_category, []):
            if item["code"] in seen_codes:
                continue
            seen_codes.add(item["code"])
            requirements.append(dict(item))

    cultural_guide = _CULTURAL_GUIDES.get(country, "")
    if cultural_guide:
        culture_code = f"{group}_CULTURAL_GUIDE"
        requirements.append(
            _rule(
                culture_code,
                "文化与营销禁忌",
                "本地化文案、视觉、KOL 内容与投放节奏",
                cultural_guide,
                "medium",
                "市场文化与广告规范整理（演示）",
            )
        )

    required_disclosures = [
        _public_disclosure(item)
        for item in _required_disclosures_for(country, group, category, flags)
    ]

    return {
        "tool": "lookup_compliance_rules",
        "target_country": country,
        "market_group": group,
        "category": category,
        "product_flags": sorted(flags),
        "applicable_categories": applicable_categories,
        "cultural_guide": cultural_guide,
        "requirements": requirements,
        "required_disclosures": required_disclosures,
        "platform_review_guide": [dict(item) for item in PLATFORM_REVIEW_GUIDE],
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "summary": (
            f"{country}·{category} 命中 {len(requirements)} 项准入/合规要求，"
            f"其中 {sum(1 for item in requirements if item['severity'] == 'critical')} 项为关键要求；"
            f"页面必须披露项 {len(required_disclosures)} 项；"
            f"产品上下文标签：{', '.join(sorted(flags)) or '无'}。"
        ),
        "note": CHECKED_NOTE,
        "disclaimer": DISCLAIMER,
    }


def scan_marketing_text(
    text: str,
    target_country: str,
    category: str = "general",
    product_context: str = "",
) -> dict[str, Any]:
    """扫描营销文案文本与 HTML 属性中的高风险宣称、缺失披露及法规依据。"""
    if not isinstance(text, str):
        raise ValueError("text 必须是字符串")
    country = normalize_country(target_country)
    category = normalize_category(category)
    group = _market_group(country)
    flags = detect_product_flags(product_context)
    applicable_categories = _applicable_categories(category, flags)
    visible = _visible_text(text)

    candidates: list[dict[str, Any]] = []
    for order, rule in enumerate(_CLAIM_RULES):
        for match in re.finditer(rule.pattern, visible, flags=re.IGNORECASE):
            matched = match.group(0).strip()
            if not matched:
                continue
            if rule.allow_material_context:
                tail = visible[match.end() : match.end() + 14]
                if _MATERIAL_TAIL_RE.search(tail):
                    # “100% 棉/羊毛”等合法成分标识不按绝对化承诺拦截。
                    continue
            candidates.append(
                {
                    "rule": rule,
                    "start": match.start(),
                    "end": match.end(),
                    "matched": matched,
                    "order": order,
                }
            )

    # 去掉重叠命中：例如 “100% Eco-Friendly” 只保留最具体的命中原句，
    # 不再同时拆成 100% 与 Eco-Friendly 两条重复违规。
    severity_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    candidates.sort(
        key=lambda item: (
            -(item["end"] - item["start"]),
            severity_rank.get(item["rule"].severity, 9),
            item["order"],
            item["start"],
        )
    )
    selected: list[dict[str, Any]] = []
    for candidate in candidates:
        overlaps = any(
            not (candidate["end"] <= kept["start"] or candidate["start"] >= kept["end"])
            for kept in selected
        )
        if overlaps:
            continue
        selected.append(candidate)
    selected.sort(key=lambda item: (item["start"], item["order"]))

    violations: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for candidate in selected:
        rule = candidate["rule"]
        matched = candidate["matched"]
        dedupe_key = (rule.code, matched.lower())
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        violations.append(
            {
                "rule_id": rule.code,
                "label": rule.label,
                "severity": rule.severity,
                "matched_text": matched[:120],
                "position": candidate["start"],
                "context": re.sub(
                    r"\s+",
                    " ",
                    visible[
                        max(0, candidate["start"] - 48) : min(
                            len(visible), candidate["end"] + 48
                        )
                    ],
                ).strip(),
                "reason": rule.reason,
                "suggestion": rule.suggestion,
                "regulation": _claim_regulation(rule.code, group),
            }
        )

    visible_lower = visible.lower()
    missing: list[dict[str, Any]] = []
    for item in _required_disclosures_for(country, group, category, flags):
        if any(marker.lower() in visible_lower for marker in item["markers"]):
            continue
        missing.append(
            {
                "code": item["code"],
                "label": item["label"],
                "severity": item["severity"],
                "description": item["description"],
                "suggestion": f"在页面/营销包中补充“{item['label']}”：{item['suggested_text']}",
                "source": item.get("source", ""),
            }
        )

    blocking_violations = [
        item for item in violations if item["severity"] in {"high", "critical"}
    ]
    blocking_total = len(blocking_violations) + len(missing)
    if blocking_total:
        risk_level = "block"
    elif violations:
        risk_level = "review"
    else:
        risk_level = "low"

    if blocking_total:
        summary = (
            f"发现 {len(violations)} 项宣称风险（其中 {len(blocking_violations)} 项为阻断项）"
            f"与 {len(missing)} 项缺失披露，风险等级 {risk_level}。"
        )
    elif violations:
        summary = f"未发现阻断性风险；有 {len(violations)} 项中风险提示，建议优化，风险等级 {risk_level}。"
    else:
        summary = "未发现高风险宣称，必填披露均已出现，风险等级 low。"

    return {
        "tool": "scan_marketing_text",
        "target_country": country,
        "market_group": group,
        "category": category,
        "product_flags": sorted(flags),
        "applicable_categories": applicable_categories,
        "visible_text_chars": len(visible),
        "violations": violations,
        "missing_disclosures": missing,
        "risk_level": risk_level,
        "has_blocking_issues": bool(blocking_total),
        "summary": summary,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 轻量品类推断（供编排器在调用工具前确定品类）
# ---------------------------------------------------------------------------

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "pet",
        (
            "宠物",
            "猫砂",
            "猫粮",
            "狗粮",
            "牵引绳",
            "狗绳",
            "喂食器",
            "pet ",
            "pets ",
            "dog ",
            "cat ",
        ),
    ),
    (
        "beauty",
        (
            "美妆",
            "护肤",
            "香水",
            "面膜",
            "精华",
            "彩妆",
            "美容",
            "洗发",
            "身体乳",
            "cosmetic",
            "skincare",
            "beauty",
        ),
    ),
    (
        "toys",
        ("玩具", "积木", "拼图", "儿童", "婴儿", "益智", "toy", "kids", "baby"),
    ),
    (
        "outdoor",
        ("户外", "露营", "徒步", "骑行", "钓鱼", "登山", "帐篷", "outdoor", "camping", "hiking"),
    ),
    (
        "smart_home",
        ("智能家居", "智能灯", "台灯", "香薰", "收纳", "家居", "扫地", "智能插座", "smart home", "lamp"),
    ),
    (
        "electronics",
        (
            "电子",
            "蓝牙",
            "耳机",
            "音箱",
            "充电",
            "移动电源",
            "传感器",
            "相机",
            "芯片",
            "usb",
            "bluetooth",
            "charger",
            "power bank",
        ),
    ),
    (
        "fashion",
        (
            "服装",
            "服饰",
            "鞋",
            "背包",
            "手提包",
            "女包",
            "男包",
            "帽子",
            "apparel",
            "clothing",
            "fashion",
            "shoe",
            "bag ",
        ),
    ),
)


def infer_category(product_text: str) -> str:
    """依据产品名称/描述做确定性品类推断，未命中时返回 general。"""
    text = (product_text or "").lower()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return category
    return "general"


# ---------------------------------------------------------------------------
# 平台广告 / 内容审核红线（进入合规官 gate）
# ---------------------------------------------------------------------------
# 与「法规规则」并行：这些是常见广告/内容平台审核红线，命中 high/critical
# 会直接触发 debate_reject；平台官方政策仍以各平台最新版本为准。

PLATFORM_REDLINE_RULES: tuple[dict[str, Any], ...] = (
    {
        "code": "PLATFORM_ABSOLUTE_100",
        "label": "平台审核：绝对化百分比 / 保证性宣传",
        "pattern": r"100\s*%",
        "severity": "high",
        "platforms": "TikTok / Meta / Google / LinkedIn",
        "regulation": "平台广告与内容审核常见红线（绝对化/保证性宣传；演示型规则）",
        "reason": "平台通常要求宣传可被证据支持；绝对化百分比或保证性承诺容易在广告审核与落地页一致性检查中被拒。",
        "suggestion": "删除百分比式绝对承诺，改为可验证参数、测试条件与适用范围；保留具体认证/检测报告编号。",
        "allow_material_context": True,
    },
    {
        "code": "PLATFORM_CERT_AUTHORITY",
        "label": "平台审核：认证 / 监管批准声明",
        "pattern": r"FDA\s*(?:认证|批准|approved|cleared)|CE\s*(?:认证|certified)|FCC\s*(?:认证|certified)|UL\s*(?:认证|certified)| clinically\s+proven|医生推荐|专家推荐|dermatologist\s+recommended",
        "severity": "high",
        "platforms": "TikTok / Meta / Google / LinkedIn",
        "regulation": "平台广告与内容审核常见红线（认证/资质声明；演示型规则）",
        "reason": "认证、批准或专业推荐声明需要真实证据与准确范围；借用、夸大或拼接资质会触发平台拒登并带来法规风险。",
        "suggestion": "只写实际取得的法规/标准/编号与责任主体；没有证据时标为待补录，不使用官方批准、医生推荐或认证捷径。",
    },
    {
        "code": "PLATFORM_SCARCITY_URGENCY",
        "label": "平台审核：虚假稀缺 / 限时施压",
        "pattern": r"限时(?:促销|优惠|折扣|抢购|特价)|仅剩\s*\d+\s*(?:件|个|单|席)|最后\s*\d+\s*小时|last chance|flash sale|only \d+ left|limited time offer|today only|24h sale",
        "severity": "high",
        "platforms": "TikTok / Meta / Google",
        "regulation": "平台广告与内容审核常见红线（促销/稀缺真实性；演示型规则）",
        "reason": "倒计时、仅剩数量、今日限定等稀缺表达必须有真实库存与活动依据；虚假紧迫感属于常见拒登原因。",
        "suggestion": "只写可兑现的价格、库存与活动期限；给出来源与有效期，没有证据就删除限时/仅剩表述。",
    },
    {
        "code": "PLATFORM_MEDICAL_ENDORSEMENT",
        "label": "平台审核：医疗功效 / 前后对比 / 专业背书",
        "pattern": r"before[ -]?and[ -]?after|使用前后对比|治愈|根治|药到病除|抗癌|治疗(?:效果)?|cures?|treats?|临床验证|临床证明|as seen on TV|guaranteed\s+(?:results?|effect)",
        "severity": "critical",
        "platforms": "TikTok / Meta / Google",
        "regulation": "平台广告与内容审核常见红线（健康/医疗/效果背书；演示型规则）",
        "reason": "医疗功效、前后对比、保证效果与未经证实专业背书属于高风险健康/效果宣称，平台通常要求资质与证据，普通消费品不得作出此类承诺。",
        "suggestion": "删除医疗功效、效果保证与前后对比；改用材料、使用条件、测试数据与安全警示；确有医疗用途时先完成目标市场注册许可。",
    },
    {
        "code": "PLATFORM_UNVERIFIED_COMPARISON",
        "label": "平台审核：无依据对比 / 贬低竞品",
        "pattern": r"better than\s+[A-Za-zÀ-ÿ]|优于同类(?:产品)?|胜过同类|outperforms?\s+(?:all|every)|beats?\s+(?:all|every)",
        "severity": "high",
        "platforms": "Meta / Google / TikTok",
        "regulation": "平台广告与内容审核常见红线（比较性宣称；演示型规则）",
        "reason": "比较性表述需要同口径、可验证的证据；无法证明的“更好/优于同类”或贬低竞品容易被拒。",
        "suggestion": "优先讲自身参数与适用场景；必须对比时给出同口径测试条件、来源与日期，避免绝对化或贬低对手。",
    },
    {
        "code": "PLATFORM_UGC_UNVERIFIED",
        "label": "平台审核：未验证好评 / 虚构口碑",
        "pattern": r"100\s*%\s*(?:positive\s+reviews?|好评)|零差评|真实用户一致好评|everyone\s+loves|guaranteed\s+5[-\s]?star",
        "severity": "high",
        "platforms": "TikTok / Instagram / Meta",
        "regulation": "平台广告与内容审核常见红线（用户评价/口碑真实性；演示型规则）",
        "reason": "“零差评/一致好评/保证五星”等口碑承诺难以举证，且可能涉及虚构评价或未披露的付费合作。",
        "suggestion": "使用可追溯的真实评价并取得授权；付费合作/达人内容明确标注广告关系；不虚构或夸大评分。",
    },
)


def scan_platform_redlines(text: str, target_country: str = "", category: str = "general") -> dict[str, Any]:
    """扫描广告/内容平台红线；返回独立于法规宣称清单的 `platform_risks`。

    该结果由合规官并入 `debate_reject` 门禁：high/critical 项阻断放行，
    修复后需重新扫描通过；低风险/提示类内容不影响放行。
    """

    visible = _visible_text(text or "")
    risks: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for rule in PLATFORM_REDLINE_RULES:
        for match in re.finditer(rule["pattern"], visible, flags=re.IGNORECASE):
            matched = match.group(0).strip()
            if not matched:
                continue
            if rule.get("allow_material_context"):
                tail = visible[match.end() : match.end() + 14]
                if _MATERIAL_TAIL_RE.search(tail):
                    continue
            key = (rule["code"], matched.lower())
            if key in seen:
                continue
            seen.add(key)
            start, end = match.start(), match.end()
            risks.append(
                {
                    "rule_id": rule["code"],
                    "label": rule["label"],
                    "severity": rule["severity"],
                    "matched_text": matched[:120],
                    "position": start,
                    "context": re.sub(
                        r"\s+",
                        " ",
                        visible[max(0, start - 48) : min(len(visible), end + 48)],
                    ).strip(),
                    "platforms": rule["platforms"],
                    "regulation": rule["regulation"],
                    "reason": rule["reason"],
                    "suggestion": rule["suggestion"],
                }
            )
    return {
        "tool": "scan_platform_redlines",
        "target_country": target_country,
        "category": category,
        "platform_risks": risks,
        "blocking_count": sum(1 for item in risks if item["severity"] in {"high", "critical"}),
        "summary": f"平台审核门禁扫描：命中 {len(risks)} 项（阻断 {sum(1 for item in risks if item['severity'] in {'high', 'critical'})} 项）。",
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "平台广告/内容审核常见红线（演示型规则）；平台政策以官方最新版本为准，平台过审不等于法规合规。",
    }
