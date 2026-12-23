# -*- coding: utf-8 -*-
"""Build the defense script (Markdown + DOCX) for 融境智航."""
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent.parent
OUT_MD = ROOT / "docs" / "答辩稿_融境智航.md"
OUT_DOCX = ROOT / "docs" / "答辩稿_融境智航.docx"

DEEP = "0B3A2E"
DEEP2 = "12473A"
AMBER = "B8782E"
AMBER_LIGHT = "E8B36B"
CREAM = "F8F3E9"
INK = "22332B"
MUTED = "5E6B63"
LINE = "D8D2C2"

def r(text, **kw):
    return {"text": text, **kw}

# ---------------------------------------------------------------------------
# Content
# ---------------------------------------------------------------------------
BLOCKS = []
def h2(t): BLOCKS.append(("h2", t))
def h3(t): BLOCKS.append(("h3", t))
def p(t): BLOCKS.append(("p", t))
def speech(t): BLOCKS.append(("speech", t))
def action(t): BLOCKS.append(("action", t))
def bullets(items): BLOCKS.append(("bullets", items))
def table(headers, rows, widths): BLOCKS.append(("table", headers, rows, widths))
def callout(title, text): BLOCKS.append(("callout", title, text))
def qa(q, a): BLOCKS.append(("qa", q, a))
def pagebreak(): BLOCKS.append(("pagebreak",))
def small(t): BLOCKS.append(("small", t))

# --- using guide -----------------------------------------------------------
h2("使用说明｜把 7 分钟讲成一条线")
p("默认使用下面的 7 分钟完整版。时间被压到 3 分钟时，直接切到「三分钟压缩版」；现场操作不熟时，先看「现场操作卡」。逐字稿负责建立节奏，不必逐字背；标记为【操作】的内容是手上的动作，不是口播。")
table(
    ["环节", "时间", "这一段的唯一目标"],
    [
        ["开场与定位", "0:00–0:30", "让评委记住一句话：这不是文案工具，是 AI 首单工作台。"],
        ["问题", "0:30–1:20", "四道坎：合规返工、报价失真、本地化流于翻译、经验留不住。"],
        ["方案", "1:20–2:10", "五个 Agent 如何接力；数字交给工具，合规交给规则，记忆写回真实文件。"],
        ["现场走查", "2:10–5:30", "用美国宠物喂食器一张订单，走完五页：过程、输入、内容、成交、记忆。"],
        ["可信证据", "5:30–6:15", "四层证据与关键数字；不是自证，是可复跑的测试。"],
        ["边界与收束", "6:15–7:00", "诚实说明边界，落回“一个人也拥有团队级首单能力”。"],
    ],
    [2.2, 1.7, 10.8],
)
callout("全场只记四件事", "真辩论：v1 被独立合规官真实打回，v2 复检通过才放行。\\n真算账：计费重、四档术语、成本拆解与净利率全部来自确定性工具。\\n真记忆：驳回、报价、履约与沟通提醒写回真实记忆文件，下一轮先读再用。\\n真闭环：Step 9 把每个判断接入证据、风险、人工审批与商业记忆——5 Agent / 7 真实任务、6 项阻断审批，未批 409，批完仅本地放行。")
p("如果只能讲一句话：融境智航把合规审查前置到内容生产链，把报价做成可复算的账，再把一次首单沉淀成下一单的先手。")
p("演示底线：不宣称实时市场数据；不把规则库说成法律意见；不宣称已经接入真实物流、税率、认证数据库；不把未实机验证的 Docker 镜像说成已验证。")

# --- 01 opening ------------------------------------------------------------
h2("01 · 开场｜30 秒")
speech("各位评委老师好。我们的作品是《融境智航——全球跨境 OPC 智能决策与执行平台》，英文名 RongJing Agent · Global Cross-Border OPC Decision & Execution Platform。")
speech("它不是又一个帮你写文案的 AI，而是给跨境一人公司的一支 AI 首单团队——从市场判断、跨文化本地化、合规审查、B2B 报价，到真实留资和长期记忆，五个 Agent 在同一条可审计的链路上接力。今天我想证明一件事：一次首单，不只留下几份文档，还留下下一单可以复用的经验。")
speech("接下来，我会跑一个美国宠物喂食器的场景：初稿会被合规官打回，修订后才放行报价；每一笔价格，都能在计算明细里对上。")
speech("Step 9 还多问三个问题：这个结论的证据在哪、有效期到什么时候？谁批准了它？如果错了，能不能追到源头并改掉？所以今天还会看到 24 条离线证据、5 因素评分、7 次真实任务、6 项阻断审批，以及记忆为什么被本轮引用。")

# --- 02 problem ------------------------------------------------------------
h2("02 · 问题｜约 50 秒")
speech("跨境 OPC 最缺的，不是灵感，而是兜底。")
speech("第一是合规。先写文案再补合规，很容易在绝对化宣称、认证误用和强制披露上返工；而平台审核和法规还是两套闸门。第二是报价。只算货值、不看体积重、关税、支付费与尾程，首单的利润很容易被物流和费率吃掉。第三是本地化。语言换了，但场景、证据、合规披露和转化路径没有换，那不叫本地化。第四是记忆。每一次驳回、还盘和受挫，最后只留在聊天记录里，下一轮又从零开始。")
speech("这四件事，通常需要市场、内容、合规、商务四个人。OPC 只有一个人。所以我们的选择不是让 AI 替代人，而是把人从重复检索、生成和计算里解放出来，让人的判断集中在目标、约束和最后拍板上。")

# --- 03 solution -----------------------------------------------------------
h2("03 · 方案｜约 50 秒")
p("五个 Agent 不是五个聊天机器人，而是五个职责边界：市场雷达、本地化工作室、合规批判官、询盘成交官、记忆复盘官。它们共享同一套 runtime、规则、工具与记忆。")
table(
    ["棒次", "Agent", "它负责回答的问题", "核心产出"],
    [
        ["01", "市场雷达", "这个市场能不能做、从哪里切？", "目标国画像、切入机会、买家画像、合规红线、30 天打法、跨文化沟通提示"],
        ["02", "本地化工作室", "对外说什么、怎么说、在哪里说？", "独立站 v1→v2、五语营销包、五平台文案、四渠道脚本、关键词、冷启动话术"],
        ["03", "合规批判官", "哪里会被打回？依据是什么？", "真实扫描 landing + marketing，生成定位上下文、规则依据与修复建议；v2 复检后才放行"],
        ["04", "询盘成交官", "这单怎么算、怎么报、怎么跟？", "买家诉求、计费重、四档贸易术语、成本拆解、敏感性、双语邮件、14 天跟进、履约风控"],
        ["05", "记忆复盘官", "这一单留下了什么？", "本轮复盘、品牌基因、报价策略卡、首单履约卡、逐条 reuse_advice、下一轮 playbook"],
    ],
    [1.0, 2.35, 3.55, 7.8],
)
speech("我们坚持三条原则：第一，数字交给工具。价格、净利率、计费重、贸易术语、成本拆解和敏感性，全部来自确定性计算器，模型只允许引用。第二，合规交给独立规则。合规官不能既当运动员又当裁判，它扫描 v1、给出驳回，v2 重新扫描通过才放行；同时看平台广告红线，因为法规过了，不代表平台能过。第三，记忆写回真实文件。不是总结一句“这次学到了”，而是带着标签、证据、复用建议，写回可读、可重置、可备用的长期账本。")
speech("整个过程人始终在场：人给目标、约束和最后判断；Agent 接力交付；重要节点可以停、可以改输入重跑；跑完之后，经验回到一个人手里。")

# --- 04 live walkthrough ----------------------------------------------------
h2("04 · 现场走查｜约 3 分 20 秒")
p("建议默认演示 B 场景：美国宠物喂食器。它的合规驳回更完整，体积重计费更有说服力，也更容易把「法规 + 平台」双闸讲清楚。A 场景作为对照口播。")
action("打开工作台，确认顶部是「高保真沙箱模式」。在快捷操作里切到「B · 美国 · 喂食器」，点击「一键载入 Demo」。")

h3("4.1 工作台与输入（0:00–0:40）")
speech("先看工作台。这里不是聊天窗口，而是五个 Agent 的工位：左边是实时协同与合规辩论时间线，中间会滚动事件和工具调用，右边是结果速览和商机雷达；顶部是全局启动、停止与重置。五页之间的切换只换视图，不中断 SSE。")
action("切到「任务与素材」页：展示产品名称、成本 ¥110、重量 1.35kg、美国 / 独立站、买家询盘；指出「输入完整度」和九市场提示；素材区可上传 Logo 与产品图。")
speech("任务与素材页是输入边界：产品、成本、重量、市场、渠道、买家询盘和素材，决定后面所有 Agent 的假设。这里不拦人，只告诉你缺什么、会受什么影响；上传的 Logo / 产品图会真正挂到独立站和营销物料。")
action("回到「协同工作台」，点击「启动多 Agent 协同」。")

h3("4.2 合规打回（0:40–1:20）")
speech("一次完整运行是 33 个事件、10 次工具调用、1 次合规打回、2 轮复核、5 类产物。看时间线：市场雷达先读目标国与规则，本地化工作室写出 v1；这时候合规批判官把它真实打回了。")
speech("第一版的问题有两类：一类是违规宣称——FDA Approved 属于认证/监管批准误用；一类是必须补的披露——FCC Part 15、宠物接触材料、Prop 65。平台广告红线也在同一张门禁里命中。每一条都有定位上下文、规则依据和修改建议，不是一句“有风险”。")
speech("v2 不是模型嘴上说改好了，而是重新扫描：landing 和 marketing 都重新扫，平台红线清零、无高/关键风险，才给出通过意见，并说明哪些表达可以保留、哪些必须强化。修订对照不会复述被驳回的原文，避免复检时再次命中。")
action("在时间线滚动到驳回卡与通过卡，让评委看清缺失披露、平台门禁和产品专项。")

h3("4.3 独立站与营销（1:20–2:05）")
speech("切到「独立站与营销」。这一页是内容出口：v1 保留真实的问题，v2 是修订版；支持桌面 / 移动预览。v2 里能看到质量与合规保障区、规格、场景、FAQ、以及 07 节的真实询盘表单。")
action("在 v2 独立站的 07 表单里填写姓名、邮箱、数量、留言并提交；看到本地化的「已保存」反馈。随后打开「营销物料」，展示 v1→v2 对照、五平台文案、四渠道短视频脚本、关键词词库、冷启动开发信与平台审核关注点。")
speech("这不是一个“假表单”：提交后经 postMessage 交给父页面，写入本地线索；回头在成交页能看到这条记录，并导出 CSV / JSON。营销包也不是只有几句文案——它包含五平台贴文与标签、四条分渠道短视频脚本、核心 / 长尾 / 否定关键词、六条冷启动触达路径，以及平台广告审核关注点。")
speech("这里顺便说一个细节：CTA 统一成询盘语义，不再用“立即加购”；因为对 OPC 的首单，先把询盘接住，比假装已经有支付和库存更可信。")

h3("4.4 报价与线索（2:05–2:50）")
speech("切到「报价与线索」。四个 KPI：独立站锚点 $82.41、100 件 CIF $61.69、到门参考 $68.54、B2B 净利率 30%。")
speech("先看 2.3 节：实重 1.35kg，按宠物包装系数估箱规，体积重 2.157kg；两者取大并按 0.5kg 进位，计费重 2.5kg；国际运费 ¥163。再看 2.4 节：EXW $37.63、FOB $38.61、CIF $61.69、到门 $68.54；同一成本、同一阶梯折扣、同一净利目标推导，让买家看清“到哪一段为止”。到门参考不是 DDP，不含进口 VAT/GST，这些都是明确边界。")
speech("2.5 节做单位成本拆解，100% 对账；敏感性覆盖汇率 ±3%、运费 ±10% 和组合压力；邮件、报价单和记忆都只引用工具出参。页面下方还有 14 天跟进、首单 8 步 SOP，以及刚刚提交的那条线索；可以导出 CSV / JSON。")
action("点一下线索导出，然后切到「长期记忆」。")

h3("4.5 长期记忆（2:50–3:20）")
speech("最后一页是「长期记忆」。上半部分是本轮复盘沉淀；下半部分是长期账本：品牌基因、市场偏好、踩坑、已验证策略和历史复盘。每条踩坑、每条策略都有独立的 reuse_advice——不是“下次注意”，而是下一轮具体先做什么、不要做什么。")
speech("这一轮新增的，不只是“违规会被打回”：还有 FCC、Prop 65、宠物接触材料、体积重 2.5kg 的报价教训，以及首单履约策略。它们写回真实 memory_db.json；种子是 1 条历史 / 3 条踩坑 / 3 条策略，可以一键重置。顶栏的「重置当前任务」只清当前结果，不动记忆；两个动作分开。")
action("回到工作台，打开「亮点速览」，展示可复制全文 / 30 秒稿；如时间允许，点顶栏「重置当前任务」清空本轮、恢复待命，但不清长期记忆。")
speech("如果只演示 90 秒：看驳回、看 v2、看报价、看记忆，这条链就完整了。A 德国露营灯作为对照：€50.57 锚点、€27.91 CIF、€32.88 到门、29.99% 净利率，计费重 0.5kg；同样是 33 事件 / 10 工具 / 1 次打回 / 2 轮复核 / 5 类产物。")

# --- 05 evidence -----------------------------------------------------------
h2("05 · 可信证据｜约 45 秒")
speech("我们准备了四层证据。")
bullets([
    "**数字可复算**：报价、计费重、贸易术语、成本拆解、敏感性与净利率全部来自确定性工具；正文和邮件只引用工具出参。",
    "**合规可复核**：v1 的违规有规则依据与定位上下文；v2 重新扫描通过才放行；平台广告红线与法规披露在同一门禁里。",
    "**记忆可验证**：写入真实 memory_db.json，带标签、证据来源和 reuse_advice；种子 1 / 3 / 3 可重置，损坏可自动备份。",
    "**流程可复跑**：浏览器回归 68 + 36 + 26 + 17 项，覆盖五页路由、跨页 SSE、真实留资导出、390px 五页与隐私扫描；后端回归 125 + 45 + 182 + 113 项，覆盖报价、规则、记忆、线索、素材、鉴权与部署静态检查。所有浏览器套件均检查 console / pageerror / 失败响应为空。",
])
table(
    ["指标", "A · 德国露营灯", "B · 美国宠物喂食器"],
    [
        ["独立站锚点", "EUR 50.57", "USD 82.41"],
        ["100 件 CIF", "EUR 27.91", "USD 61.69"],
        ["100 件到门参考", "EUR 32.88", "USD 68.54"],
        ["B2B 净利率", "29.99%", "30.00%"],
        ["计费重", "0.5kg（实重 0.45 / 体积重 0.469）", "2.5kg（实重 1.35 / 体积重 2.157）"],
        ["核心驳回", "100% Eco-Friendly；缺 WEEE / Impressum", "FDA Approved；缺 FCC Part 15 / 宠物接触材料 / Prop 65"],
        ["跨市场回归", "C 法国美妆（fr）", "D 日本电子（ja）"],
    ],
    [2.6, 5.7, 6.4],
)
p("另外两个跨市场 / 新品回归：法国美妆（fr / EUR / beauty，CIF Le Havre）与日本电子（ja / JPY / electronics，CIF Yokohama）均完整跑通，产出五类产物、目标语言营销包、独立站、个人化邮件与记忆。")
p("我们没有说过头：市场数据是演示快照与静态规则，不是实时行情；合规规则是演示规则，不构成法律意见；报价中的汇率、运费、关税需要真实货代与目标国税率复核；数字和认证不交给模型编。")

# --- 06 value & close -------------------------------------------------------
h2("06 · 价值、边界与收束｜约 45 秒")
speech("融境智航的价值，可以概括成一句话：让一个人，也拥有团队级的首单能力。")
speech("少踩坑——把合规审查前置，不要等广告被拒、页面被下架才返工；算清账——报价前先知道计费重、费用结构和净利底线；留下资产——一次运行沉淀五类产物和一套可复用的记忆，下一单先读经验再行动。")
speech("我们也清楚边界：真实汇率、物流、关税与认证数据库还需要接入；真实 LLM 需要 Key；Docker 在本机没有 CLI，目前只做静态检查；公网账号体系、HTTPS、监控与备份还需要部署补全。但工作流、数据结构、接口和测试已经落地；接入真实数据源时，不需要推翻整条链。")
speech("下一步，我们会优先接物流 / 税率 / 认证数据，再扩展 CRM、邮件与行业规则包；同时把“人在场”做得更明确：哪里必须人确认，哪里可以自动放行，留痕可审计。")
speech("最后，用三句话收束：真辩论，不是模型自说自话；真算账，不让 LLM 编数字；真记忆，一次首单留下下一单的先手。融境智航，让每一个 OPC，都有一支自己的首单团队。谢谢。")

pagebreak()

# --- 07 3-minute version ----------------------------------------------------
h2("07 · 三分钟压缩版｜可直接照读")
p("适用场景：答辩时间紧、评委要求“只讲重点”，或需要在展位快速介绍。建议配合 B 场景的静态结果，不必重新跑完整流程。")
table(
    ["时间", "说什么（口播要点）", "手上动作"],
    [
        ["0:00–0:20", "定位：给跨境一人公司的 AI 首单工作台；不是文案工具，是一条可审计的首单链。", "工作台全景"],
        ["0:20–0:50", "四道坎：合规返工、报价失真、本地化≠翻译、经验留不住；五个 Agent 分工，人给目标与边界。", "五 Agent 团队条"],
        ["0:50–2:00", "B 场景：v1 被合规官真实打回（FDA Approved + FCC / 宠物材料 / Prop 65 + 平台门禁）→ v2 复检通过 → 报价 $82.41 / CIF $61.69 / 计费重 2.5kg → 07 表单留资 → CSV 导出。", "工作台→studio→deals"],
        ["2:00–2:35", "证据：数字来自工具、规则来自扫描、记忆写回真实文件；68/36/26/17 + 125/45/182/113，390px 无溢出，错误为空。", "关键数字卡"],
        ["2:35–3:00", "边界与收束：真实数据源仍待接入、规则不构成法律意见；真辩论、真算账、真记忆；让每一个 OPC 都有一支自己的首单团队。", "亮点速览"],
    ],
    [1.55, 9.9, 3.25],
)
p("三分钟口播参考：")
speech("各位老师好，融境智航是给跨境 OPC 的 AI 首单工作台。它解决四个问题：合规容易返工、报价容易失真、本地化容易停在翻译、经验留不住。我们的做法是让五个 Agent 在同一条链上接力：市场雷达定方向，本地化写 v1，合规官独立扫描打回，v2 复检通过后，报价与成交官算账、做邮件，最后记忆官把教训写回长期账本。")
speech("以美国宠物喂食器为例：初稿的 FDA Approved 被认定认证误用，FCC Part 15、宠物接触材料和 Prop 65 缺失，平台广告红线也被拦截；v2 全部修复后才放行。报价上，实重 1.35kg、体积重 2.157kg，按 2.5kg 计费；100 件 CIF $61.69，独立站锚点 $82.41，净利率 30%。独立站表单提交后真实保存为本地线索，可以导出 CSV / JSON。所有价格、计费重、成本拆解都来自确定性工具；合规结论来自规则扫描；记忆写回真实文件。")
speech("当前边界也说清楚：汇率、运费、关税和认证库仍是演示数据，真实交易需专业复核；但流程、接口和测试已经落地。真辩论、真算账、真记忆——让每一个 OPC，都有一支自己的首单团队。谢谢。")

# --- 08 operation card ------------------------------------------------------
h2("08 · 现场操作卡")
h3("演示前 5 分钟检查")
bullets([
    "确认服务与页面：打开 `http://127.0.0.1:8000/`，`/api/health` 返回 200；页面显示「高保真沙箱模式」。",
    "浏览器缩放 90–100%；关掉与演示无关的标签页；本地字体与 vendor 都是离线资源，不必依赖外网。",
    "演示前把长期记忆重置到种子 1 / 3 / 3；确认当前任务处于「待命」，快捷场景在 A。",
    "准备好 B 场景的报价数字：$82.41 / $61.69 / $68.54 / 30.00% / 计费重 2.5kg；把 43–62 号截图作为备用。",
    "如遇到现场网络或投影问题：改用本地截图 + 三分钟压缩版；不修改真实数据，不临时重置他人记忆。",
])
table(
    ["步骤", "页面", "操作", "应看到", "备用"],
    [
        ["1", "协同工作台", "切 B · 美国 · 喂食器 → 一键载入 Demo", "输入被 B 场景填充；时间线尚未运行", "先展示五 Agent 与快捷操作"],
        ["2", "任务与素材", "展示产品 / 成本 / 重量 / 询盘 / 输入完整度 / 素材区", "输入边界清晰；可上传 Logo / 产品图", "只讲输入完整度"],
        ["3", "协同工作台", "点「启动多 Agent 协同」", "时间线滚动；状态变为协同运行中", "切页不中断 SSE"],
        ["4", "协同工作台", "滚动到驳回卡 / 通过卡", "FDA Approved、FCC / 宠物材料 / Prop 65、平台门禁；v2 通过", "截图 60 / 59"],
        ["5", "独立站与营销", "切 v2；看质量区 / 07 表单；填表提交；看营销 v1→v2", "已保存；线索 +1；五平台文案、四渠道脚本、关键词", "截图 45 / 54–56"],
        ["6", "报价与线索", "看 2.3 / 2.4 / 2.5、邮件、线索；导出 CSV / JSON", "$82.41 / $61.69 / $68.54；2.5kg；线索列表", "截图 61 / 38"],
        ["7", "长期记忆", "看本轮复盘、账本、reuse_advice", "新增 B 的教训与策略；种子 1/3/3 可重置", "截图 57 / 62"],
        ["8", "协同工作台", "打开亮点速览；可选：重置当前任务", "全文 / 30 秒稿可复制；只清当前任务，不清记忆", "截图 56"],
    ],
    [0.75, 2.25, 5.6, 5.3, 2.0],
)
h3("90 秒极简演示路径")
p("工作台（B 场景已运行）→ 驳回卡 → 独立站 v2 → 报价 2.3 / 2.4 → 线索 → 长期记忆。口头只讲三句：合规官真实打回、计费重改变报价、经验写回下一单。")
h3("不要做的事")
bullets([
    "不要把演示型规则说成法律意见，不要把演示快照说成实时市场数据；",
    "不要说已经接入真实物流 / 税率 / 认证机构，或宣称某个认证已获批；",
    "不要把 Dockerfile 的静态检查说成已经 build / run 通过；",
    "不要在评委面前清空长期记忆（除非是专门演示重置）；不要展示真实 API Key、邮箱或上传的个人信息。",
])

pagebreak()

# --- 09 Q&A -----------------------------------------------------------------
h2("09 · 高频追问与参考回答")

qa("Q1　和 ChatGPT、普通文案或报价工具最大的区别？", "ChatGPT 是一次问答；我们把工具、规则、独立审查与记忆组织成流程。价格从计算器来，合规结论从规则扫描来；v1 被真实打回、v2 复检通过才放行；每次运行写回长期记忆。它不只帮你写，还帮你查、帮你算、把坑记下来。")
qa("Q2　五个 Agent 是不是把问题拆复杂了？", "不是五个聊天机器人，而是五个职责边界：市场雷达负责假设，本地化负责生产，合规批判官独立审查，询盘成交官算账与报价，记忆复盘官沉淀。尤其合规审查必须独立——不能既写又审。底层是同一 runtime、同一套工具和记忆。")
qa("Q3　合规判断是模型说了算吗？规则准吗？", "合规结论来自独立规则库和确定性扫描，不由 LLM 自由发挥；每条违规有规则依据、定位上下文和修改建议。规则是演示型静态规则并带免责声明，不构成法律意见；真实交易需目标市场专业机构复核。我们做的是把明显风险与必填披露前移，而不是替代律师。")
qa("Q4　汇率、运费、关税都会变，报价为什么可信？", "数字来自确定性计算器，正文 / 邮件 / 记忆只引用工具出参；当前汇率、费率、关税是演示快照、可配置。真实报价前需按实际货代、HS 编码、目的国税率复核；系统会提示改港、改箱规、走整柜要重算；到门参考不是 DDP，不含进口 VAT/GST。")
qa("Q5　为什么 B 场景计费重是 2.5kg？", "实重 1.35kg；按宠物用品包装系数估箱规 27.8×22.6×20.6cm，体积 12,942.57cm³；体积重 2.157kg；与实重取大并按 0.5kg 进位，得到 2.5kg。这是明确假设，真实箱规可覆盖，不是拍脑袋。")
qa("Q6　本地化会不会只是翻译？", "语言只是第一层。我们同时换场景、证据、合规披露、转化路径与商务习惯：五语独立站 / 营销 / 邮件，九市场准入提示、跨文化沟通提示、平台广告红线；质量区、规格、FAQ 与真实询盘表单都在独立站里。v1→v2 对照保留规则编号与修改依据，不复述被驳回原文。")
qa("Q7　没有 API Key 也能演示？沙箱是不是假数据？", "沙箱仍执行同一套工具、规则、扫描与记忆写回，只是把 LLM 的思考 / 表达层换成确定性模板；所以 A/B 的数字、驳回、v2 与产物都可复现。真实 LLM 模式共用同一流程与产物契约，配置 Key 即可切换；默认沙箱是为了让演示可重复、不依赖外部服务。")
qa("Q8　数据隐私和安全怎么做？", "默认本地运行：记忆、线索、上传素材都写本地文件；没有外部追踪或 CDN；导出在浏览器本地生成；上传校验 MIME 与文件魔数、限制 4MB、随机命名、拒绝 SVG；独立站 iframe 使用 sandbox；Markdown 经 DOMPurify；可选 Basic Auth 保护全站，健康检查公开；运行数据不打进交付包。公网场景仍需账号体系、权限、备份与审计。")
qa("Q9　为什么拆成五页，而不是单页 Tab？", "OPC 的工作顺序是：看过程 → 改输入 → 看内容 → 谈价和线索 → 复盘。单页把五件事挤在一起，只能靠小字和弹窗；五页让每页只回答一个问题。Hash 路由切页时 SSE 不中断，运行状态与产物跨页同步，深链可直达。")
qa("Q10　谁会用？商业价值在哪里？", "客户是跨境一人公司 / 超级个体：有产品，但没有完整的市场、合规、内容与商务支持。价值是把首单前最贵的试错做成可复用底稿：少踩合规坑、算清首单账、拿到可上线的内容、有线索跟进入口、把经验留成下一单的先手。可先做工具订阅或按次报告，再延伸到行业规则包与物流、认证、CRM 接口。")
qa("Q11　怎么证明不是“只做了一个漂亮页面”？", "Step 9 新增后端 83 项、浏览器 47 项：覆盖证据、市场评分、合规证据链、5 Agent / 7 任务调度、审批阻断与本地放行、故障注入重试、暂停 / 重连、任务版本、文档安全、记忆编辑归档删除审批、1440–360 响应式与键盘；另有历史回归 68 + 36 + 26 + 17 项与后端 125 + 45 + 182 + 113 项。统一验收 scripts/verify_release.py 会真实标 PASS / FAIL / NOT RUN；Docker、真实 LLM、公网、外部平台发布明确未运行。")
qa("Q12　模型会乱编认证编号或价格吗？", "价格只从工具出参进入报价单、邮件与记忆；合规结论只来自规则库与扫描；正文不生成认证编号，只保留需补录的占位；规则和价格带都有演示声明。")
qa("Q13　断线、重复启动、错误输入怎么办？", "SSE 有状态保护与 watchdog；错误输入会被校正提示或返回 422；运行中重复启动被禁用，可手动停止；「重置当前任务」与「重置长期记忆」分开；本地字体与 vendor 均在本地，离线也能完整演示。")
qa("Q14　现在还有什么没做到？", "真实数据源（汇率、物流、关税、认证库）还没接入，当前是确定性演示快照与静态规则；真实 LLM 需要 Key，本环境没有做线上实测；Docker 在本机无 CLI，只做了静态检查；审批仅为本地单用户，无正式多账号 / SSO；公网账号体系、HTTPS、持久化、监控与备份需要部署补全。下一步优先接物流 / 税率 / 认证数据，再扩 CRM、邮件与行业规则包。")
qa("Q15　如果只记住一个设计选择？", "独立合规官必须能打回主流程，而不是生产完再补一句免责声明；v2 又不复述 v1 被驳回的原文，避免复检再次命中。这个“先打回、再复检、后放行”的闭环，是我们最想被记住的设计。")

# --- 10: Step 9 upgrade ------------------------------------------------------
pagebreak()
h2("10 · Step 9 升级速答（8 分钟走查用）")
bullets([
    "**一句话**：从“五位 Agent 接力生成”，升级为“五位 Agent 在同一套证据、风险、审批与记忆账本上协作”。",
    "**证据闭环**：24 条离线证据（全部 is_live=false），过期汇率会触发提醒与 data_freshness_ack；市场评分 5 因素逐项给 raw / score / max / rationale；合规证据链展示 v1 驳回 → v2 修复 → 复检通过，规则表带来源、检查时间与人工状态。",
    "**协作闭环**：RunTrace 记录 5 个 Agent / 7 次真实执行（本地化 ×2、合规 ×2）；每次任务有输入引用、输出引用、工具调用、耗时、尝试、错误 / 重试 / 人工接管；点击 Agent 节点可深读。",
    "**风险控制闭环**：6 项阻断审批（合规 / 税费 / 数据时效 / 付款 / 发布 / 邮件）；未批准放行 409；全部批准后只做本地放行（external_publish=false）；不连接外部建站 / 广告 / SMTP。",
    "**商业记忆闭环**：每条记忆可追溯来源、可信状态、有效期与“本轮为什么引用”；编辑保留来源与 edited_at；归档可恢复；删除必须审批，通过后才删。",
    "**其他**：14 项专业任务字段、资料上传（待人工核验，不等于认证）、任务版本 v1→v2、本地化对照、营销中心 6 视图、v3 人工修订草稿、原料 / 账期 / 数量敏感性、暂停 / 继续、SSE 首请求自动重连、360–1440 响应式与键盘可访问性。",
])
qa("Q16　审批是不是点一下就过了？", "不是。未全部批准时 POST /api/runs/{id}/release 返回 409；逐项通过才可本地放行，且返回 released_local + external_publish=false；审批人、备注、时间与依据证据落盘 approvals.json / runs.json。若驳回一项，门禁立即恢复为不可放行。")
qa("Q17　证据和评分是不是编的？", "证据是 24 条离线登记 / 演示快照，全部 is_live=false，带来源链接、有效期、适用范围与 caveat；过期汇率会触发提醒与人工确认。评分是公开公式的演示启发式（25/20/20/15/20），逐项给原始输入、分值与理由，并明确不是市场调研或法律意见。")
qa("Q18　v3 人工修订会不会绕过合规？", "不会。v3 只作为本地人工修订草稿，明确显示“待重新合规扫描”，不会自动重新通过合规或对外发布；v1 / v2 的原合规结论保持不变。要对外发布仍需重新走合规与审批。")
qa("Q19　Agent 失败、断线、暂停怎么办？", "QA 可通过 debug_fail_agent 注入一次可恢复失败：真实记录失败尝试、agent_error / agent_retry、attempt 2 成功，事件 33→35、任务 8 次，正常场景不受影响。SSE 首请求尚未收到事件时会自动重连一次；暂停时事件消费被缓冲、事件数冻结，继续后按序完成 33 事件。")

# --- appendix: one page -----------------------------------------------------
h2("附录 · 一页速记")
p("**作品**：融境智航——全球跨境 OPC 智能决策与执行平台（RongJing Agent · Global Cross-Border OPC Decision & Execution Platform）。")
p("**一句话**：给跨境一人公司的 AI 首单工作台——把合规、算账、本地化与记忆，做成一条可审计、可复现的链。")
p("**三句话**：真辩论——独立合规官真实扫描打回，v2 复检通过才放行；真算账——计费重、四档术语、成本拆解、敏感性全来自工具；真记忆——写回真实文件，每条踩坑 / 策略带 reuse_advice。")
p("**五页**：`#/workbench` 协同工作台 · `#/setup` 任务与素材 · `#/studio` 独立站与营销 · `#/deals` 报价与线索 · `#/memory` 长期记忆。")
p("**一次完整运行**：33 events / 10 tools / 1 reject / 2 rounds / 5 artifact types。")
p("**两个场景**：A 德国露营灯——€50.57 / CIF €27.91 / 到门 €32.88 / 29.99%，计费重 0.5kg；B 美国宠物喂食器——$82.41 / CIF $61.69 / 到门 $68.54 / 30.00%，计费重 2.5kg。")
p("**两个跨市场**：C 法国美妆（fr / EUR / beauty / CIF Le Havre）；D 日本电子（ja / JPY / electronics / CIF Yokohama）。")
p("**Step 9**：24 条离线证据（is_live=false）+ 5 因素可解释评分 + 合规证据链；5 Agent / 7 真实任务；6 项阻断审批，未批 409，批完仅 released_local；记忆为什么引用 / 删除审批；v3 草稿；暂停 / 重连。")
p("**测试**：Step 9 后端 83、Step 9 UI 47；历史浏览器 68 / 36 / 26 / 17、后端 125 / 45 / 182 / 113；浏览器控制台、页面错误与失败响应为空。Docker / 真实 LLM / 公网 / 外部平台发布 NOT RUN。")
p("**边界**：规则为演示规则、不构成法律意见；市场 / 费率是演示快照；真实 LLM 需 Key；Docker 未实机验证；真实物流 / 税率 / 认证库待接入；证据为离线索引而非实时抓取；v3 仅本地草稿、未重新合规扫描。")
p("**收束**：让每一个 OPC，都有一支自己的首单团队。谢谢。")

# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def md_escape(t):
    return t.replace("|", "\\|")

def render_md():
    lines = [
        "# 融境智航——全球跨境 OPC 智能决策与执行平台",
        "",
        "**答辩稿 · DEFENSE SCRIPT · 2026.12**",
        "",
        "RongJing Agent · Global Cross-Border OPC Decision & Execution Platform",
        "",
        "> 给跨境一人公司的 AI 首单工作台  \n> 人给目标与边界，Agent 接力交付。",
        "",
        "**真辩论 · 真算账 · 真记忆**",
        "",
        "---",
        "",
        "> 全文约 7 分钟；含 3 分钟压缩版、高频追问、现场操作卡与一页速记。",
        "",
    ]
    for block in BLOCKS:
        kind = block[0]
        if kind == "h2":
            lines += ["", f"## {block[1]}", ""]
        elif kind == "h3":
            lines += ["", f"### {block[1]}", ""]
        elif kind == "p":
            lines += [block[1], ""]
        elif kind == "speech":
            lines += [f"> {block[1]}", ""]
        elif kind == "action":
            lines += [f"> **【操作】** {block[1]}", ""]
        elif kind == "bullets":
            for b in block[1]:
                lines.append(f"- {b}")
            lines.append("")
        elif kind == "table":
            headers, rows, _ = block[1], block[2], block[3]
            lines.append("| " + " | ".join(md_escape(x) for x in headers) + " |")
            lines.append("| " + " | ".join("---" for _ in headers) + " |")
            for row in rows:
                lines.append("| " + " | ".join(md_escape(x) for x in row) + " |")
            lines.append("")
        elif kind == "callout":
            title, text = block[1], block[2].replace("\\n", "\n> ")
            lines += [f"> **{title}**", ">", f"> {text}", ""]
        elif kind == "qa":
            lines += [f"**{block[1]}**", "", block[2], ""]
        elif kind == "pagebreak":
            lines += ["---", ""]
        elif kind == "small":
            lines += [f"<sub>{block[1]}</sub>", ""]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

# ---------------------------------------------------------------------------
# HTML (for browser preview / PDF rendering)
# ---------------------------------------------------------------------------
def render_html():
    import html as _html
    import re as _re

    def inline(t):
        t = _html.escape(t)
        t = _re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = _re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        return t

    css = """
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; background: #fff; color: #22332B; }
    body { font-family: "Microsoft YaHei", "Noto Sans SC", sans-serif; font-size: 10.4pt; line-height: 1.62; }
    .cover { height: 250mm; page-break-after: always; display: flex; flex-direction: column; padding-top: 8mm; }
    .cover-kicker { font-family: Consolas, monospace; font-size: 9pt; font-weight: 700; color: #B8782E; letter-spacing: 1.2px; margin-bottom: 16pt; }
    .cover-title { font-family: SimSun, "Noto Serif SC", serif; font-weight: 700; color: #0B3A2E; font-size: 58pt; line-height: 1.05; margin: 0 0 8pt; letter-spacing: 1px; }
    .cover-sub { font-size: 21pt; color: #0B3A2E; margin: 0 0 8pt; letter-spacing: 1px; }
    .cover-en { font-family: Georgia, "Noto Serif SC", serif; font-style: italic; font-size: 13pt; color: #B8782E; margin: 0 0 28pt; }
    .cover-rule { height: 2px; width: 100%; background: #D8A25A; margin: 0 0 26pt; }
    .cover-tag { font-size: 16pt; margin-bottom: 6pt; }
    .cover-line { font-family: SimSun, serif; font-style: italic; font-size: 11.5pt; color: #5E6B63; margin-bottom: 36pt; }
    .cover-card { background: #0B3A2E; color: #F3E6CC; padding: 18pt 22pt; border-radius: 3px; margin-bottom: 28pt; }
    .cover-card .big { font-family: SimSun, serif; font-weight: 700; font-size: 21pt; margin-bottom: 8pt; }
    .cover-card .small { color: #C9D6CC; font-size: 10.5pt; line-height: 1.7; }
    .cover-foot { color: #5E6B63; font-size: 9pt; margin-top: auto; padding-bottom: 4mm; }
    h2 { font-size: 16pt; color: #0B3A2E; border-bottom: 1.2pt solid #D8A25A; padding-bottom: 5pt; margin: 16pt 0 9pt; page-break-after: avoid; line-height: 1.3; }
    h3 { font-size: 11pt; color: #B8782E; margin: 12pt 0 5pt; page-break-after: avoid; }
    p { margin: 0 0 6pt; }
    .speech { border-left: 3pt solid #E8B36B; background: #FBF7EF; padding: 8pt 12pt; margin: 3pt 0 7pt; line-height: 1.72; page-break-inside: avoid; }
    .action { background: #F2EEE5; padding: 6pt 10pt; margin: 3pt 0 8pt; color: #4E5A52; font-size: 9.6pt; line-height: 1.55; border-radius: 3px; page-break-inside: avoid; }
    .action b { color: #B8782E; }
    .callout { background: #F8F3E9; border: 0.8pt solid #E4D4B8; padding: 10pt 14pt; margin: 8pt 0 10pt; page-break-inside: avoid; }
    .callout-title { color: #B8782E; font-size: 9.8pt; font-weight: 700; margin-bottom: 4pt; }
    .callout-line { color: #0B3A2E; font-size: 9.8pt; line-height: 1.6; }
    table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; page-break-inside: avoid; }
    th { background: #0B3A2E; color: #fff; font-size: 8.7pt; font-weight: 700; text-align: left; padding: 6pt 6pt; border: 0.6pt solid #0B3A2E; line-height: 1.4; }
    td { font-size: 8.6pt; padding: 5.5pt 6pt; border: 0.6pt solid #D8D2C2; vertical-align: top; line-height: 1.45; }
    tr:nth-child(even) td { background: #F8F3E9; }
    ul { margin: 3pt 0 8pt; padding-left: 18pt; }
    li { margin-bottom: 3pt; line-height: 1.62; }
    .qa { margin: 0 0 8pt; page-break-inside: avoid; }
    .q { font-weight: 700; color: #0B3A2E; font-size: 10.7pt; margin-bottom: 2pt; }
    .a { margin-left: 10pt; line-height: 1.66; }
    code { font-family: Consolas, "Noto Sans SC", monospace; background: #F2EEE5; border-radius: 2px; padding: 0 3px; font-size: 9.2pt; }
    .pagebreak { page-break-after: always; height: 0; }
    .small { font-size: 9pt; color: #5E6B63; }
    """
    lines = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<title>融境智航——全球跨境 OPC 智能决策与执行平台 · 答辩稿</title>",
        f"<style>{css}</style></head><body>",
        "<div class='cover'>",
        "<div class='cover-kicker'>DEFENSE SCRIPT&nbsp;&nbsp;/&nbsp;&nbsp;2026.12</div>",
        "<div class='cover-title'>融境智航</div>",
        "<div class='cover-sub'>全球跨境 OPC 智能决策与执行平台</div>",
        "<div class='cover-en'>RongJing Agent · Global Cross-Border OPC Decision & Execution Platform</div>",
        "<div class='cover-rule'></div>",
        "<div class='cover-tag'>给跨境一人公司的 AI 首单工作台</div>",
        "<div class='cover-line'>人给目标与边界，Agent 接力交付。</div>",
        "<div class='cover-card'><div class='big'>真辩论 · 真算账 · 真记忆</div><div class='small'>一次首单，不只留下几份文档，<br>还留下下一单可以复用的经验。</div></div>",
        "<div class='cover-foot'>全文约 7 分钟&nbsp;&nbsp;·&nbsp;&nbsp;含 3 分钟压缩版 / 高频追问 / 现场操作卡 / 一页速记</div>",
        "</div>",
    ]
    for block in BLOCKS:
        kind = block[0]
        if kind == "h2":
            lines.append(f"<h2>{inline(block[1])}</h2>")
        elif kind == "h3":
            lines.append(f"<h3>{inline(block[1])}</h3>")
        elif kind == "p":
            lines.append(f"<p>{inline(block[1])}</p>")
        elif kind == "speech":
            lines.append(f"<div class='speech'>{inline(block[1])}</div>")
        elif kind == "action":
            lines.append(f"<div class='action'><b>【操作】</b> {inline(block[1])}</div>")
        elif kind == "bullets":
            lines.append("<ul>" + "".join(f"<li>{inline(b)}</li>" for b in block[1]) + "</ul>")
        elif kind == "table":
            headers, rows = block[1], block[2]
            head = "".join(f"<th>{inline(h)}</th>" for h in headers)
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in row) + "</tr>" for row in rows)
            lines.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif kind == "callout":
            title, text = block[1], block[2]
            parts = text.replace("\\n", "\n").split("\n")
            body = "".join(f"<div class='callout-line'>{inline(x)}</div>" for x in parts if x)
            lines.append(f"<div class='callout'><div class='callout-title'>{inline(title)}</div>{body}</div>")
        elif kind == "qa":
            lines.append(f"<div class='qa'><div class='q'>{inline(block[1])}</div><div class='a'>{inline(block[2])}</div></div>")
        elif kind == "pagebreak":
            lines.append("<div class='pagebreak'></div>")
        elif kind == "small":
            lines.append(f"<p class='small'>{inline(block[1])}</p>")
    lines.append("</body></html>")
    out = ROOT / "docs" / "答辩稿_融境智航.html"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out

# ---------------------------------------------------------------------------
# DOCX helpers
# ---------------------------------------------------------------------------
def set_run_font(run, name="微软雅黑", size=10.5, bold=False, italic=False, color=INK, spacing=None):
    run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = RGBColor.from_string(color)
    if spacing is not None:
        rPr = run._element.get_or_add_rPr()
        sp = OxmlElement("w:spacing")
        sp.set(qn("w:val"), str(spacing))
        rPr.append(sp)

def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)

def cell_margins(cell, top=70, bottom=70, left=110, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        e = OxmlElement(f"w:{k}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tcPr.append(mar)

def set_cell_borders(cell, color=LINE, sz=4):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "single")
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), color)
        borders.append(e)
    tcPr.append(borders)

def set_cell_text(cell, text, size=8.8, bold=False, color=INK, align=WD_ALIGN_PARAGRAPH.LEFT, font="微软雅黑"):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.22
    run = p.add_run(text)
    set_run_font(run, name=font, size=size, bold=bold, color=color)

def paragraph_shading(paragraph, fill):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)

def paragraph_border(paragraph, edge="bottom", color=AMBER, sz=14, space=4):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = pPr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        pPr.append(pbdr)
    e = OxmlElement(f"w:{edge}")
    e.set(qn("w:val"), "single")
    e.set(qn("w:sz"), str(sz))
    e.set(qn("w:space"), str(space))
    e.set(qn("w:color"), color)
    pbdr.append(e)

def add_field(paragraph, instr):
    run = paragraph.add_run()
    fldChar = OxmlElement("w:fldChar"); fldChar.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText"); instrText.set(qn("xml:space"), "preserve"); instrText.text = instr
    fldChar2 = OxmlElement("w:fldChar"); fldChar2.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar); run._r.append(instrText); run._r.append(fldChar2)
    set_run_font(run, size=8.5, color=MUTED)

def add_header_footer(section):
    section.different_first_page_header_footer = True
    hp = section.header.paragraphs[0]
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(16.6), WD_TAB_ALIGNMENT.RIGHT)
    hp.paragraph_format.space_after = Pt(3)
    r1 = hp.add_run("融境智航——全球跨境 OPC 智能决策与执行平台")
    set_run_font(r1, size=8.2, color=MUTED)
    r2 = hp.add_run("\\t答辩稿 · 2026.12")
    set_run_font(r2, size=8.2, color=MUTED)
    paragraph_border(hp, "bottom", color=LINE, sz=4, space=3)
    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    fp.paragraph_format.space_before = Pt(2)
    r = fp.add_run("融境智航 · 答辩稿　|　")
    set_run_font(r, size=8.2, color=MUTED)
    add_field(fp, "PAGE")
    r = fp.add_run(" / ")
    set_run_font(r, size=8.2, color=MUTED)
    add_field(fp, "NUMPAGES")

def add_cover(doc):
    def blank(space=10):
        q = doc.add_paragraph()
        q.paragraph_format.space_before = Pt(0)
        q.paragraph_format.space_after = Pt(0)
        q.paragraph_format.line_spacing = 1
        q.add_run("").font.size = Pt(space)
    blank(30)
    p0 = doc.add_paragraph()
    p0.paragraph_format.space_after = Pt(18)
    run = p0.add_run("DEFENSE SCRIPT  /  2026.12")
    set_run_font(run, name="Consolas", size=9, bold=True, color=AMBER)
    t = doc.add_paragraph()
    t.paragraph_format.space_after = Pt(2)
    t.paragraph_format.line_spacing = 1.0
    run = t.add_run("融境智航")
    set_run_font(run, name="宋体", size=48, bold=True, color=DEEP)
    s = doc.add_paragraph()
    s.paragraph_format.space_after = Pt(6)
    run = s.add_run("全球跨境 OPC 智能决策与执行平台")
    set_run_font(run, name="微软雅黑", size=21, bold=False, color=DEEP)
    e = doc.add_paragraph()
    e.paragraph_format.space_after = Pt(28)
    run = e.add_run("RongJing Agent · Global Cross-Border OPC Decision & Execution Platform")
    set_run_font(run, name="Georgia", size=12.5, italic=True, color=AMBER)
    rule = doc.add_paragraph()
    rule.paragraph_format.space_after = Pt(24)
    paragraph_border(rule, "bottom", color=AMBER_LIGHT, sz=12, space=2)
    tag = doc.add_paragraph()
    tag.paragraph_format.space_after = Pt(6)
    run = tag.add_run("给跨境一人公司的 AI 首单工作台")
    set_run_font(run, size=15.5, bold=False, color=INK)
    tag2 = doc.add_paragraph()
    tag2.paragraph_format.space_after = Pt(40)
    run = tag2.add_run("人给目标与边界，Agent 接力交付。")
    set_run_font(run, name="宋体", size=11.5, italic=True, color=MUTED)
    # dark quote card
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    tbl.autofit = False
    tbl.columns[0].width = Cm(16.6)
    cell = tbl.cell(0, 0)
    cell.width = Cm(16.6)
    shade(cell, DEEP)
    cell_margins(cell, 250, 250, 280, 280)
    cell.text = ""
    qp = cell.paragraphs[0]
    qp.paragraph_format.space_after = Pt(10)
    run = qp.add_run("真辩论 · 真算账 · 真记忆")
    set_run_font(run, name="宋体", size=20, bold=True, color="F3E6CC")
    q2 = cell.add_paragraph()
    q2.paragraph_format.space_after = Pt(0)
    run = q2.add_run("一次首单，不只留下几份文档，\\n还留下下一单可以复用的经验。")
    set_run_font(run, size=10.5, color="C9D6CC")
    blank(46)
    foot = doc.add_paragraph()
    foot.paragraph_format.space_before = Pt(40)
    run = foot.add_run("全文约 7 分钟  ·  含 3 分钟压缩版 / 高频追问 / 现场操作卡 / 一页速记")
    set_run_font(run, size=9, color=MUTED)
    doc.add_page_break()

def add_table(doc, headers, rows, widths):
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    total = sum(widths)
    scale = 16.6 / total
    for i, w in enumerate(widths):
        tbl.columns[i].width = Cm(w * scale)
    hdr = tbl.rows[0]
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Cm(widths[i] * scale)
        shade(c, DEEP)
        cell_margins(c)
        set_cell_borders(c, color=DEEP)
        set_cell_text(c, h, size=8.6, bold=True, color="FFFFFF")
    # repeat header row
    trPr = hdr._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader"); tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    for ridx, row in enumerate(rows):
        tr = tbl.add_row()
        for i, val in enumerate(row):
            c = tr.cells[i]
            c.width = Cm(widths[i] * scale)
            shade(c, "FFFFFF" if ridx % 2 == 0 else CREAM)
            cell_margins(c)
            set_cell_borders(c)
            set_cell_text(c, val, size=8.5, color=INK)
    # small gap after
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(2)
    sp.paragraph_format.line_spacing = 0.5
    sp.add_run("").font.size = Pt(3)

def add_callout(doc, title, text):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    tbl.columns[0].width = Cm(16.6)
    cell = tbl.cell(0, 0); cell.width = Cm(16.6)
    shade(cell, CREAM)
    cell_margins(cell, 170, 170, 240, 240)
    set_cell_borders(cell, color="E4D4B8", sz=4)
    cell.text = ""
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_after = Pt(5)
    run = p0.add_run(title)
    set_run_font(run, size=9.5, bold=True, color=AMBER)
    for i, line in enumerate(text.split("\\n")):
        q = cell.add_paragraph()
        q.paragraph_format.space_after = Pt(2)
        q.paragraph_format.line_spacing = 1.35
        run = q.add_run(line)
        set_run_font(run, size=9.8, color=DEEP)
    sp = doc.add_paragraph(); sp.paragraph_format.space_after = Pt(2); sp.add_run("").font.size = Pt(3)

def build_docx():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(1.95); sec.bottom_margin = Cm(1.7)
    sec.left_margin = Cm(2.2); sec.right_margin = Cm(2.2)
    sec.header_distance = Cm(0.9); sec.footer_distance = Cm(0.8)
    add_header_footer(sec)

    normal = doc.styles["Normal"]
    normal.font.name = "微软雅黑"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(INK)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    normal.paragraph_format.line_spacing = 1.55
    normal.paragraph_format.space_after = Pt(5)

    add_cover(doc)

    first_h2 = True
    for block in BLOCKS:
        kind = block[0]
        if kind == "h2":
            para = doc.add_paragraph()
            para.paragraph_format.space_before = Pt(10 if not first_h2 else 0)
            para.paragraph_format.space_after = Pt(9)
            para.paragraph_format.keep_with_next = True
            para.paragraph_format.line_spacing = 1.25
            run = para.add_run(block[1])
            set_run_font(run, size=15.5, bold=True, color=DEEP)
            paragraph_border(para, "bottom", color=AMBER_LIGHT, sz=9, space=4)
            first_h2 = False
        elif kind == "h3":
            para = doc.add_paragraph()
            para.paragraph_format.space_before = Pt(9)
            para.paragraph_format.space_after = Pt(4)
            para.paragraph_format.keep_with_next = True
            run = para.add_run(block[1])
            set_run_font(run, size=11, bold=True, color=AMBER)
        elif kind == "p":
            para = doc.add_paragraph()
            para.paragraph_format.space_after = Pt(5)
            for i, seg in enumerate(block[1].replace("`", "").split("**")):
                if not seg:
                    continue
                run = para.add_run(seg)
                set_run_font(run, size=10.4, bold=(i % 2 == 1), color=INK)
        elif kind == "speech":
            para = doc.add_paragraph()
            para.paragraph_format.left_indent = Cm(0.35)
            para.paragraph_format.right_indent = Cm(0.1)
            para.paragraph_format.space_before = Pt(2)
            para.paragraph_format.space_after = Pt(5)
            para.paragraph_format.line_spacing = 1.62
            paragraph_border(para, "left", color=AMBER_LIGHT, sz=16, space=9)
            paragraph_shading(para, "FBF7EF")
            run = para.add_run(block[1])
            set_run_font(run, size=10.5, color=INK)
        elif kind == "action":
            para = doc.add_paragraph()
            para.paragraph_format.left_indent = Cm(0.2)
            para.paragraph_format.space_before = Pt(2)
            para.paragraph_format.space_after = Pt(6)
            para.paragraph_format.line_spacing = 1.38
            paragraph_shading(para, "F2EEE5")
            run = para.add_run("【操作】 ")
            set_run_font(run, size=9.6, bold=True, color=AMBER)
            run = para.add_run(block[1])
            set_run_font(run, size=9.6, color="4E5A52")
        elif kind == "bullets":
            for b in block[1]:
                para = doc.add_paragraph(style="List Bullet")
                para.paragraph_format.space_after = Pt(3)
                para.paragraph_format.line_spacing = 1.5
                run = para.add_run(b.replace("**", "").replace("`", ""))
                set_run_font(run, size=10.1, color=INK)
        elif kind == "table":
            add_table(doc, block[1], block[2], block[3])
        elif kind == "callout":
            add_callout(doc, block[1], block[2])
        elif kind == "qa":
            qp = doc.add_paragraph()
            qp.paragraph_format.space_before = Pt(8)
            qp.paragraph_format.space_after = Pt(2)
            qp.paragraph_format.keep_with_next = True
            run = qp.add_run(block[1])
            set_run_font(run, size=10.6, bold=True, color=DEEP)
            ap = doc.add_paragraph()
            ap.paragraph_format.left_indent = Cm(0.25)
            ap.paragraph_format.space_after = Pt(4)
            ap.paragraph_format.line_spacing = 1.52
            run = ap.add_run(block[2])
            set_run_font(run, size=10.2, color=INK)
        elif kind == "pagebreak":
            doc.add_page_break()
        elif kind == "small":
            para = doc.add_paragraph()
            run = para.add_run(block[1])
            set_run_font(run, size=9, color=MUTED)
    doc.save(OUT_DOCX)

if __name__ == "__main__":
    render_md()
    build_docx()
    out_html = render_html()
    print("wrote", OUT_MD, OUT_MD.stat().st_size)
    print("wrote", OUT_DOCX, OUT_DOCX.stat().st_size)
    print("wrote", out_html, out_html.stat().st_size)
