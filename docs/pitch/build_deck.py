#!/usr/bin/env python
"""Build the product / roadshow deck for 《融境智航——全球跨境 OPC 智能决策与执行平台》。

用法（开发工具，不进入 requirements.txt）：
    python docs/pitch/build_deck.py

输出：docs/pitch/融境智航_产品路演_2026.pptx
截图来自 docs/screenshots/，裁切图来自 docs/pitch/assets/。
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "docs" / "pitch" / "assets"
OUT = ROOT / "docs" / "pitch" / "融境智航_产品路演_2026.pptx"

DARK = "071D16"
DARK2 = "0D352B"
DARK3 = "145446"
CREAM = "F8F1E4"
PAPER = "FCF8EF"
PAPER_DEEP = "EFE4D1"
INK = "17251E"
INK_SOFT = "3E4D44"
MUTED = "6F7C74"
AMBER = "E5A04A"
AMBER_BRIGHT = "F4C474"
EMERALD = "5CC79A"
CORAL = "EF7A5F"
LINE_LIGHT = "DFD0B7"
WHITE = "FFFDF8"

SERIF = "Noto Serif SC"
SANS = "Microsoft YaHei"
MONO = "Consolas"

SW, SH = 13.333, 7.5


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def set_run(run, *, text: str | None = None, size: float = 12, color: str = INK,
            font: str = SANS, bold: bool = False, italic: bool = False) -> None:
    if text is not None:
        run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = rgb(color)
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        node = rpr.find(qn(tag))
        if node is None:
            node = rpr.makeelement(qn(tag), {})
            rpr.append(node)
        node.set("typeface", font)


def rect(slide, x, y, w, h, fill, *, line=None, line_width=0.75, radius=False, adj=0.08):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(fill)
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    if radius:
        try:
            shape.adjustments[0] = adj
        except Exception:
            pass
    shape.shadow.inherit = False
    return shape


def oval(slide, x, y, w, h, *, fill=None, line=None, line_width=1.0):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
    else:
        shape.fill.background()
    if line:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(line_width)
    else:
        shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def text(slide, x, y, w, h, paras, *, anchor=MSO_ANCHOR.TOP, margins=(0, 0, 0, 0)):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    for index, item in enumerate(paras):
        if isinstance(item, str):
            item = {"text": item}
        p = tf.paragraphs[0] if index == 0 else tf.add_paragraph()
        p.alignment = item.get("align", PP_ALIGN.LEFT)
        if "space_after" in item:
            p.space_after = Pt(item["space_after"])
        if "space_before" in item:
            p.space_before = Pt(item["space_before"])
        if "line_spacing" in item:
            p.line_spacing = item["line_spacing"]
        runs = item.get("runs") or [{"text": item.get("text", "")}]
        for run_spec in runs:
            run = p.add_run()
            set_run(
                run,
                text=run_spec.get("text", ""),
                size=run_spec.get("size", item.get("size", 12)),
                color=run_spec.get("color", item.get("color", INK)),
                font=run_spec.get("font", item.get("font", SANS)),
                bold=run_spec.get("bold", item.get("bold", False)),
                italic=run_spec.get("italic", item.get("italic", False)),
            )
    return box


def pic(slide, path: Path, x, y, w, h, *, border=LINE_LIGHT, align="center"):
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    px = x + (w - pw) / 2 if align == "center" else x
    py = y + (h - ph) / 2 if align == "center" else y
    shape = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        try:
            shape.line.color.rgb = rgb(border)
            shape.line.width = Pt(0.75)
        except Exception:
            pass
    return shape, (px, py, pw, ph)


def bg_dark(slide):
    rect(slide, 0, 0, SW, SH, DARK)
    oval(slide, 8.0, -2.2, 7.2, 7.2, line="123B2F", line_width=1.0)
    oval(slide, 9.3, -0.9, 4.8, 4.8, line="0F3328", line_width=1.0)


def bg_cream(slide):
    rect(slide, 0, 0, SW, SH, CREAM)
    oval(slide, 11.3, 4.8, 3.8, 3.8, fill="F2E8D8")
    oval(slide, -1.2, 5.6, 3.4, 3.4, fill="F0E4D3")


def footer(slide, page: int, *, dark: bool, total: int = 10):
    color = "8E9A91" if dark else "8B958D"
    line = "24483C" if dark else LINE_LIGHT
    rect(slide, 0.62, 6.98, 12.10, 0.012, line)
    text(slide, 0.62, 7.06, 7.4, 0.22, [
    {"text": "融境智航——全球跨境 OPC 智能决策与执行平台 · 产品路演", "size": 8, "color": color, "font": MONO},
    ])
    text(slide, 11.45, 7.06, 1.27, 0.22, [
        {"text": f"{page:02d} / {total:02d}", "size": 8, "color": color, "font": MONO, "align": PP_ALIGN.RIGHT},
    ])


def brandmark(slide, *, dark: bool = True):
    rect(slide, 0.62, 0.46, 0.48, 0.48, AMBER, radius=True, adj=0.22)
    text(slide, 0.62, 0.55, 0.48, 0.28, [
        {"text": "01", "size": 12, "color": INK, "font": MONO, "bold": True, "align": PP_ALIGN.CENTER},
    ])
    text(slide, 1.22, 0.50, 5.0, 0.22, [
        {"text": "RONGJING AGENT", "size": 10, "color": CREAM if dark else INK, "font": MONO, "bold": True},
    ])
    text(slide, 1.22, 0.74, 5.0, 0.20, [
    {"text": "GLOBAL CROSS-BORDER OPC PLATFORM", "size": 7.5, "color": "9CA89F" if dark else MUTED, "font": MONO},
    ])


def header(slide, kicker: str, title: str, subtitle: str, *, dark: bool):
    color_title = CREAM if dark else INK
    color_sub = "A8B4AB" if dark else MUTED
    text(slide, 0.62, 0.42, 10.5, 0.24, [
        {"text": kicker, "size": 8.5, "color": AMBER_BRIGHT if dark else "A1712F", "font": MONO, "bold": True},
    ])
    text(slide, 0.60, 0.73, 12.2, 0.68, [
        {"text": title, "size": 28, "color": color_title, "font": SERIF, "bold": True, "line_spacing": 1.05},
    ])
    text(slide, 0.63, 1.42, 11.9, 0.36, [
        {"text": subtitle, "size": 10.5, "color": color_sub, "font": SANS, "line_spacing": 1.2},
    ])


def pill(slide, x, y, w, h, label, *, fill, color, line=None, size=8.5, font=SANS, bold=False):
    rect(slide, x, y, w, h, fill, line=line, radius=True, adj=0.5)
    text(slide, x + 0.06, y + 0.04, w - 0.12, h - 0.06, [
        {"text": label, "size": size, "color": color, "font": font, "bold": bold, "align": PP_ALIGN.CENTER},
    ], anchor=MSO_ANCHOR.MIDDLE)


def card_number(slide, x, y, n: str, *, dark: bool = False, size: float = 0.34):
    rect(slide, x, y, size, size, AMBER if not dark else "2A4C3D", radius=True, adj=0.3)
    text(slide, x, y + 0.035, size, size - 0.05, [
        {"text": n, "size": 8.5, "color": INK if not dark else AMBER_BRIGHT, "font": MONO, "bold": True, "align": PP_ALIGN.CENTER},
    ], anchor=MSO_ANCHOR.MIDDLE)


def add_notes(slide, text_value: str):
    slide.notes_slide.notes_text_frame.text = text_value


prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)
blank = prs.slide_layouts[6]


# ---------------------------------------------------------------------------
# 01 · Cover
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
brandmark(s, dark=True)
text(s, 0.66, 1.26, 7.2, 0.26, [
    {"text": "RONGJING AGENT  /  CROSS-BORDER OPC INTELLIGENT WORKBENCH", "size": 9.2, "color": AMBER_BRIGHT, "font": MONO},
])
text(s, 0.55, 1.64, 7.2, 1.12, [
    {"text": "融境智航", "size": 58, "color": CREAM, "font": SERIF, "bold": True},
])
text(s, 0.62, 2.72, 7.2, 0.44, [
    {"text": "全球跨境 OPC 智能决策与执行平台", "size": 21, "color": CREAM, "font": SERIF},
])
text(s, 0.62, 3.22, 7.2, 0.36, [
    {"text": "RongJing Agent · Global Cross-Border OPC Decision & Execution Platform", "size": 12, "color": AMBER_BRIGHT, "font": SERIF, "italic": True},
])
text(s, 0.62, 3.80, 7.2, 0.40, [
    {"text": "给跨境一人公司的 AI 首单工作台", "size": 17, "color": CREAM, "font": SERIF},
])
text(s, 0.64, 4.36, 7.15, 0.34, [
    {"text": "五页多智能体工作台  ·  可审计  ·  可复现", "size": 11.5, "color": AMBER_BRIGHT, "font": SANS, "bold": True},
])
text(s, 0.64, 4.84, 7.0, 0.40, [
    {
        "text": "人机协同   ·   跨文化与合规   ·   多智能体分工",
        "size": 10.5, "color": "B8C4BA", "font": SANS,
    },
])
rect(s, 0.64, 5.60, 0.64, 0.035, AMBER)
text(s, 0.64, 5.82, 7.0, 0.75, [
    {"text": "让每一个 OPC，都有一支自己的首单团队。", "size": 13, "color": CREAM, "font": SERIF, "italic": True},
    {"text": "Step 9 · 证据 / 审批 / 记忆闭环 · 2026.12", "size": 8.5, "color": "829188", "font": MONO, "space_before": 4},
])

# right cream panel
rect(s, 8.28, 1.58, 4.42, 4.68, CREAM, line="3A5A4D", radius=True, adj=0.06)
text(s, 8.66, 1.92, 3.7, 0.22, [
    {"text": "TRUST BY DESIGN", "size": 8, "color": "9B6B2A", "font": MONO, "bold": True},
])
text(s, 8.64, 2.18, 3.72, 0.82, [
    {"text": "v1 → v2", "size": 37, "color": INK, "font": SERIF, "bold": True},
])
text(s, 8.68, 2.94, 3.65, 0.34, [
    {"text": "真实扫描 · 可审计纠错 · 复检通过才放行", "size": 10, "color": INK_SOFT, "font": SANS},
])
rect(s, 8.68, 3.40, 3.60, 0.014, LINE_LIGHT)
rows = [
    ("33", "事件 / 10 次工具 / 1 次打回 / 2 轮复核"),
    ("5", "类产物：雷达 · 独立站 · 营销 · 报价 · 记忆"),
    ("1 / 3 / 3", "记忆种子：历史 / 踩坑 / 策略，重置即恢复"),
]
for idx, (num, label) in enumerate(rows):
    yy = 3.58 + idx * 0.62
    text(s, 8.68, yy, 0.86, 0.38, [
        {"text": num, "size": 17 if idx < 2 else 14, "color": "9B6B2A", "font": SERIF, "bold": True},
    ])
    text(s, 9.60, yy + 0.08, 2.70, 0.40, [
        {"text": label, "size": 9, "color": INK_SOFT, "font": SANS, "line_spacing": 1.25},
    ])
text(s, 8.68, 5.67, 3.6, 0.28, [
    {"text": "确定性工具  /  双模可用  /  本地可交互", "size": 8.5, "color": "7B5A29", "font": MONO, "bold": True},
])
footer(s, 1, dark=True)
add_notes(s, "开场（约 20 秒）：这是《融境智航——全球跨境 OPC 智能决策与执行平台》。它不是又一个文案工具，而是给跨境 OPC 的五 Agent 决策与执行平台；Step 9 把每个判断接入证据链、风险中心、人工审批与商业记忆。今天用真实运行证明：真协作、真驳回、真审批、真追溯。")


# ---------------------------------------------------------------------------
# 02 · Pain
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_cream(s)
header(s, "01 · THE GAP", "OPC 的首单，难在没人兜底", "不是不努力，是每一步都在用真金白银试错。", dark=False)
problems = [
    ("合规盲区", "先写文案再补合规；绝对化宣称、认证误用、强制披露，任何一项都可能让首单返工。", "BAD / 返工"),
    ("报价失真", "只看货值；体积重、关税、支付费与营销预留，把净利悄悄吃掉。", "PRICE / 失真"),
    ("本地化 = 翻译", "语言换了，场景、证据、合规与转化路径没换；成交当然难。", "LOCALIZE / 脱节"),
    ("经验留不住", "每一次驳回、还盘与受挫停在聊天记录里，下一轮重新交学费。", "MEMORY / 流失"),
]
for idx, (title, body, tag) in enumerate(problems):
    x = 0.62 + idx * 3.07
    rect(s, x, 2.05, 2.91, 3.63, PAPER, line=LINE_LIGHT, radius=True, adj=0.05)
    rect(s, x + 0.24, 2.05, 0.36, 0.045, AMBER)
    card_number(s, x + 0.24, 2.26, f"0{idx+1}", dark=False)
    text(s, x + 0.24, 2.78, 2.43, 0.42, [
        {"text": title, "size": 17, "color": INK, "font": SERIF, "bold": True},
    ])
    text(s, x + 0.24, 3.32, 2.42, 1.38, [
        {"text": body, "size": 10.5, "color": INK_SOFT, "font": SANS, "line_spacing": 1.48},
    ])
    text(s, x + 0.24, 5.03, 2.42, 0.25, [
        {"text": tag, "size": 7.5, "color": "A1712F", "font": MONO, "bold": True},
    ])
rect(s, 0.62, 6.02, 0.045, 0.54, AMBER)
text(s, 0.84, 6.00, 11.7, 0.55, [
    {"text": "要卖的不是“更便宜的货”，而是“更可计算、更可验证的首单”。", "size": 16, "color": INK, "font": SERIF, "italic": True},
])
footer(s, 2, dark=False)
add_notes(s, "痛点（约 30 秒）：合规、报价、本地化、记忆四道坎，让 OPC 在每个环节都靠运气。我们把它们串成一条可审计的首单链。")


# ---------------------------------------------------------------------------
# 03 · System
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
header(s, "02 · THE SYSTEM", "五 Agent 接力，一条可审计的首单链", "人机协同 × 跨文化本地化 × 合规优先；不是五个聊天机器人，而是共享 runtime、规则、工具与记忆的生产线。", dark=True)
agents = [
    ("01", "市场雷达", "RADAR", "画像 · 机会 · 买家", "目标国 / 品类 / 渠道 / 合规红线 / 30 天打法 / 跨文化沟通"),
    ("02", "本地化工作室", "LOCALIZE", "v1 → v2", "独立站 · 营销包 · 5 平台/4 渠道 · 关键词 · 冷启动"),
    ("03", "合规批判官", "COMPLIANCE", "真实扫描", "定位上下文 · 产品专项 · 打回 / 放行 · 保留并强化"),
    ("04", "询盘成交官", "INQUIRY", "算得清", "买家诉求 · 四档术语 · 阶梯 / 成本 / 敏感性 · 邮件 · 跟进"),
    ("05", "记忆复盘官", "MEMORY", "带得走", "标签 · 报价卡 · 履约卡 · 复用建议 · playbook"),
]
start_x = 0.50
card_w = 2.25
gap = 0.30
for idx, (num, name, role, hook, body) in enumerate(agents):
    x = start_x + idx * (card_w + gap)
    rect(s, x, 2.02, card_w, 2.72, DARK2, line="245144", radius=True, adj=0.06)
    rect(s, x + 0.20, 2.02, 0.42, 0.045, AMBER if idx != 2 else CORAL)
    text(s, x + 0.20, 2.22, 0.50, 0.24, [
        {"text": num, "size": 8, "color": AMBER_BRIGHT, "font": MONO, "bold": True},
    ])
    text(s, x + 0.20, 2.50, 1.88, 0.38, [
        {"text": name, "size": 16, "color": CREAM, "font": SERIF, "bold": True},
    ])
    text(s, x + 0.20, 2.94, 1.88, 0.22, [
        {"text": role, "size": 7.5, "color": "8CA297", "font": MONO},
    ])
    text(s, x + 0.20, 3.28, 1.88, 0.30, [
        {"text": hook, "size": 11.5, "color": AMBER_BRIGHT if idx != 2 else "F2A18D", "font": SERIF, "bold": True},
    ])
    text(s, x + 0.20, 3.68, 1.90, 0.84, [
        {"text": body, "size": 9.3, "color": "C5CFC7", "font": SANS, "line_spacing": 1.38},
    ])
    if idx < 4:
        # small amber connector between cards
        arrow_x = x + card_w + 0.035
        arrow = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(arrow_x), Inches(3.32), Inches(0.23), Inches(0.16))
        arrow.fill.solid()
        arrow.fill.fore_color.rgb = rgb(AMBER)
        arrow.line.fill.background()
        arrow.shadow.inherit = False

rect(s, 0.50, 5.16, 12.32, 0.72, "0A231C", line="1F4438", radius=True, adj=0.12)
text(s, 0.74, 5.27, 11.8, 0.48, [
    {"runs": [
        {"text": "确定性工具（LLM 不碰数字）  ", "size": 8.5, "color": AMBER_BRIGHT, "font": MONO, "bold": True},
        {"text": "calculate_cross_border_quote  ·  lookup_compliance_rules  ·  scan_marketing_text  ·  LongTermMemory", "size": 9, "color": "C5CFC7", "font": MONO},
    ]},
])
text(s, 0.52, 6.08, 12.2, 0.35, [
    {"runs": [
        {"text": "双模：", "size": 10, "color": AMBER_BRIGHT, "font": SANS, "bold": True},
        {"text": "真实 LLM / 高保真沙箱；无 API Key 也能完整跑 v1 → v2 → 报价 → 记忆；规则与数字永远走确定性路径。", "size": 10, "color": "C5CFC7", "font": SANS},
    ]},
])
footer(s, 3, dark=True)
add_notes(s, "架构（约 40 秒）：市场雷达先读记忆与规则；本地化出 v1；合规官真实扫描打回；v2 复修再扫描；通过后才进询盘与报价；最后记忆复盘。注意：数字和合规结论不交给 LLM。")


# ---------------------------------------------------------------------------
# 04 · Compliance debate
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_cream(s)
header(s, "03 · COMPLIANCE DEBATE", "不是模型自评，是合规官真实扫描打回", "独立规则库 + 两次独立扫描 + 逐条依据；v2 重新扫描通过才放行。", dark=False)
pic(s, ASSETS / "debate_reject_crop.png", 0.56, 1.80, 3.55, 4.22, border=LINE_LIGHT)
text(s, 0.58, 6.10, 3.55, 0.24, [
    {"text": "真实运行截图 · 五页工作台：v1 驳回 + 平台门禁 + 产品专项", "size": 8, "color": MUTED, "font": SANS},
])
steps = [
    ("v1 · 命中", "“100% Eco-Friendly” / “FDA Approved” 被真实扫描；给出定位、法规依据与修复建议，并做产品×国家专项。"),
    ("v2 · 修订", "移除 / 改写违规表述，补齐 4 项 / 3 项必填披露；新增质量区、本地表单与 v1→v2 对照，且不复述被驳回原文。"),
    ("复审 · 通过", "重新扫描 landing + marketing；平台审核红线同步清零；无高/关键风险；输出“修复确认 + 保留并强化”。"),
    ("产品 × 国家", "CE / REACH / 电池 / CPSC / UL 结构核查；FCC / 宠物接触材料 / Prop 65 与必填披露联动；无无线不列 RED。"),
]
for idx, (head, body) in enumerate(steps):
    y = 1.82 + idx * 1.02
    card_number(s, 4.55, y + 0.02, f"{idx+1:02d}", size=0.30)
    text(s, 4.96, y - 0.02, 7.8, 0.28, [
        {"text": head, "size": 12, "color": INK, "font": SANS, "bold": True},
    ])
    text(s, 4.96, y + 0.27, 7.72, 0.60, [
        {"text": body, "size": 10.2, "color": INK_SOFT, "font": SANS, "line_spacing": 1.38},
    ])
pill(s, 4.55, 6.20, 2.62, 0.32, "A · 1 违规 + 2 缺失 → 通过", fill="F3E6D3", color="7A5124", line=None, size=8.2)
pill(s, 7.35, 6.20, 2.62, 0.32, "B · 1 违规 + 3 缺失 → 通过", fill="F3E6D3", color="7A5124", line=None, size=8.2)
pill(s, 10.15, 6.20, 2.44, 0.32, "33 事件 / 10 工具 / 2 轮复核", fill="E9F2EC", color="2F6B51", line=None, size=8.2)
footer(s, 4, dark=False)
add_notes(s, "合规辩论（约 40 秒）：看这张真实的驳回卡——缺失披露、定位上下文、产品专项都在，平台审核红线也进入同一门禁。v2 不是嘴上修，而是重新扫描、平台红线清零后才放行。")


# ---------------------------------------------------------------------------
# 05 · Unit economics
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
header(s, "04 · UNIT ECONOMICS", "把“首单能不能赚”算到每一件", "体积重、四档贸易术语、成本拆解、敏感性；所有数字来自同一确定性工具。", dark=True)
metrics = [
    ("计费重", "0.5 / 2.5 kg", "A / B：实重与体积重取大，按 0.5kg 进位；B 从 1.35kg 升到 2.5kg"),
    ("四档术语", "EXW → FOB → CIF → 到门", "同一基准逐段加总；到门含关税/尾程/清关，不含进口 VAT/GST"),
    ("成本拆解", "100% 对账", "净收入 100%；B 100 件单件净利 ¥131.39、净利率 30.00%"),
    ("敏感性", "30% → 25.33%", "B 零售锚点组合压力：FX −3% 且运费 +10%；运费单项 +10% 为 27.12%"),
]
for idx, (label, big, small) in enumerate(metrics):
    col, row = idx % 2, idx // 2
    x = 0.58 + col * 2.92
    y = 1.82 + row * 1.88
    rect(s, x, y, 2.72, 1.67, DARK2, line="245144", radius=True, adj=0.07)
    text(s, x + 0.20, y + 0.18, 2.30, 0.22, [
        {"text": label, "size": 8.5, "color": AMBER_BRIGHT, "font": MONO, "bold": True},
    ])
    text(s, x + 0.20, y + 0.45, 2.34, 0.40, [
        {"text": big, "size": 20 if idx != 1 else 16, "color": CREAM, "font": SERIF, "bold": True},
    ])
    text(s, x + 0.20, y + 0.94, 2.32, 0.60, [
        {"text": small, "size": 8.4, "color": "C1CCC3", "font": SANS, "line_spacing": 1.40},
    ])
text(s, 0.60, 5.74, 5.6, 0.45, [
    {"runs": [
        {"text": "B 场景  ", "size": 9, "color": AMBER_BRIGHT, "font": MONO, "bold": True},
        {"text": "锚点 $82.41 · 100 件 CIF $61.69 · 到门 $68.54", "size": 10.5, "color": CREAM, "font": SANS, "bold": True},
    ]},
])
text(s, 0.60, 6.20, 5.8, 0.38, [
    {"text": "邮件 / 正文 / 记忆只引用工具出参；任何还盘先回工具复核。", "size": 8.8, "color": "9FB0A5", "font": SANS},
])
pic(s, ASSETS / "quote_detail_crop.png", 6.38, 1.80, 6.32, 3.42, border="245144")
text(s, 6.40, 5.38, 6.3, 0.24, [
    {"text": "真实报价单 · 五页成交页：2.3 计费重 / 2.4 EXW-FOB-CIF-到门对照", "size": 8, "color": "9FB0A5", "font": SANS},
])
text(s, 6.40, 5.86, 6.2, 0.52, [
    {"text": "到门参考 = CIF + 预估关税 + 尾程 + 清关系数；不含进口 VAT/GST，不作为 DDP 报价；改港 / 改箱规 / 走海运整柜需按实际货代重新核价。", "size": 8.2, "color": "9FB0A5", "font": SANS, "line_spacing": 1.4},
])
footer(s, 5, dark=True)
add_notes(s, "报价（约 35 秒）：B 的实重只有 1.35kg，但按宠物包装系数估箱规后体积重 2.157kg，计费重 2.5kg；运费从旧模型口径变成 ¥163。四档贸易术语、成本拆解、敏感性都一表可查。")


# ---------------------------------------------------------------------------
# 06 · Localization & content
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_cream(s)
header(s, "05 · LOCALIZATION & CONTENT", "内容不是翻译，是本地化的证据链", "五页 Hash 路由：工作台 / 任务与素材 / 独立站与营销 / 报价与线索 / 长期记忆；SSE 跨页不中断。", dark=False)
pic(s, ASSETS / "landing_inquiry_crop.png", 0.58, 1.80, 6.12, 3.58, border=LINE_LIGHT)
text(s, 0.60, 5.48, 6.10, 0.24, [
    {"text": "独立站与营销页 · 07 真实询盘表单：提交保存线索，成交页可查看 / 导出", "size": 8, "color": MUTED, "font": SANS},
])
features = [
    ("独立站 v2", "质量/合规区 · 真实线索表单 · 素材上传 · FAQ；CTA 统一为询盘语义"),
    ("营销包 v2", "5 平台文案 · 4 渠道脚本 · 关键词词库 · 平台审核 · 冷启动开发信"),
    ("可信的修订", "v1→v2 对照不复述被驳回原文，改用规则编号；质量区不替代必填披露"),
    ("冷启动获客", "6 条渠道路径 + 目标语言开发信 / LinkedIn / 达人邀约 / 跟进；替换签名即可发"),
]
for idx, (title, body) in enumerate(features):
    y = 1.78 + idx * 1.19
    card_number(s, 7.02, y + 0.02, f"{idx+1:02d}", size=0.30)
    text(s, 7.44, y - 0.04, 5.2, 0.28, [
        {"text": title, "size": 12.2, "color": INK, "font": SANS, "bold": True},
    ])
    text(s, 7.44, y + 0.25, 5.22, 0.68, [
        {"text": body, "size": 9.8, "color": INK_SOFT, "font": SANS, "line_spacing": 1.38},
    ])
text(s, 7.02, 6.26, 5.5, 0.28, [
    {"text": "页面不是装饰；它和营销包、合规披露、报价数字共享同一 runtime。", "size": 9.5, "color": "8A5B1F", "font": SERIF, "italic": True},
])
footer(s, 6, dark=False)
add_notes(s, "本地化（约 30 秒）：独立站不只是翻译——质量区、真实线索表单、素材上传都服务于转化与合规。整个工作台拆为五页：协同工作台、任务与素材、独立站与营销、报价与线索、长期记忆；Hash 路由切页时 SSE 不中断。表单提交会保存为本地线索，成交页可查看并导出 CSV/JSON；Logo 与产品图可上传并挂载到页面和营销物料。v2 营销含 5 平台文案、4 渠道脚本、关键词词库和平台审核清单；还有 6 条冷启动渠道路径与目标语言开发信、LinkedIn、达人邀约和跟进话术。")


# ---------------------------------------------------------------------------
# 07 · Memory
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
header(s, "06 · MEMORY ASSETS", "让一次首单，变成下一轮的先手", "每一次驳回、还盘与履约细节都写回真实 memory_db.json；不是日志，是资产。", dark=True)
pic(s, ASSETS / "memory_tags_crop.png", 0.52, 1.82, 3.60, 4.48, border="245144")
text(s, 0.54, 6.36, 3.4, 0.24, [
    {"text": "真实长期记忆页 · 踩坑/策略/历史均带 #标签与 reuse_advice", "size": 8, "color": "9FB0A5", "font": SANS},
])
memory_cards = [
    ("每条记忆有标签", "市场 / 分类 / #标签 / 来源 / 证据；长期记忆页直接可见，种子记忆也已补齐标签。"),
    ("两类策略卡", "报价策略卡：计费重 + 四档术语 + 敏感性；首单履约卡：签样 + 交期 + 收款 + 单证。"),
    ("真写入，可恢复", "原子写盘、损坏自动备份；种子 1 / 3 / 3；重置后回到初始状态，仍保留备份。"),
    ("下一轮先手", "playbook + 跨文化沟通 + 30 天行动清单；历史复盘自带 advice 与下一轮复用建议。"),
]
for idx, (title, body) in enumerate(memory_cards):
    col, row = idx % 2, idx // 2
    x = 4.38 + col * 4.14
    y = 1.82 + row * 2.06
    rect(s, x, y, 3.92, 1.80, DARK2, line="245144", radius=True, adj=0.08)
    text(s, x + 0.22, y + 0.20, 3.5, 0.28, [
        {"text": title, "size": 12.5, "color": CREAM, "font": SERIF, "bold": True},
    ])
    text(s, x + 0.22, y + 0.62, 3.48, 1.0, [
        {"text": body, "size": 9.6, "color": "C1CCC3", "font": SANS, "line_spacing": 1.42},
    ])
text(s, 4.40, 6.10, 8.1, 0.38, [
    {"text": "记忆不是记住这次，而是让下一次少交学费。", "size": 14, "color": AMBER_BRIGHT, "font": SERIF, "italic": True},
])
footer(s, 7, dark=True)
add_notes(s, "记忆（约 30 秒）：这条资产链里，每条记忆都有标签，踩坑和策略还各有独立的 reuse_advice 复用建议；策略拆成报价卡与履约卡；写入真实 JSON，种子 1/3/3 可重置；下一轮先读记忆再决策。")


# ---------------------------------------------------------------------------
# 08 · Validation
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_cream(s)
header(s, "07 · VALIDATION", "数字能对上，闭环才算真的跑通", "本轮代码的自动化验收与实际运行结果，均可复现。", dark=False)
table_shape = s.shapes.add_table(3, 5, Inches(0.58), Inches(1.82), Inches(6.58), Inches(1.72))
table = table_shape.table
table.columns[0].width = Inches(1.55)
table.columns[1].width = Inches(1.20)
table.columns[2].width = Inches(1.38)
table.columns[3].width = Inches(1.16)
table.columns[4].width = Inches(1.29)
table_rows = [
    ["场景", "独立站锚点", "100 件 CIF", "到门参考", "净利率"],
    ["A · 德国露营灯", "EUR 50.57", "EUR 27.91", "EUR 32.88", "29.99%"],
    ["B · 美国喂食器", "USD 82.41", "USD 61.69", "USD 68.54", "30.00%"],
]
for r, row in enumerate(table_rows):
    table.rows[r].height = Inches(0.53 if r else 0.56)
    for c, value in enumerate(row):
        cell = table.cell(r, c)
        cell.margin_left = Inches(0.10)
        cell.margin_right = Inches(0.04)
        cell.margin_top = Inches(0.04)
        cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        cell.fill.solid()
        cell.fill.fore_color.rgb = rgb(DARK if r == 0 else (PAPER if r == 1 else "F6EEE0"))
        tf = cell.text_frame
        tf.clear()
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.RIGHT
        run = p.add_run()
        set_run(
            run,
            text=value,
            size=9.3 if r == 0 else 10.2,
            color=AMBER_BRIGHT if r == 0 else (INK if c == 0 else "8A5B1F"),
            font=SANS,
            bold=(r == 0 or c == 0),
        )
text(s, 0.60, 3.66, 6.6, 0.21, [
    {"text": "计费重：A 0.5kg / B 2.5kg（体积重） · 每场景 33 events / 10 tools / 1 reject / 2 rounds / 5 artifact types", "size": 7.9, "color": MUTED, "font": SANS},
])
text(s, 0.60, 3.88, 6.6, 0.21, [
    {"text": "Step 9：5 Agent / 7 真实任务 · 6 项阻断审批 · 故障重试 33→35 事件 · 83 后端 + 47 UI 全绿。", "size": 7.9, "color": MUTED, "font": SANS},
])
stats = [("83 / 83", "Step 9 后端"), ("47 / 47", "Step 9 UI"), ("125 / 125", "Step 5 后端"), ("68 / 68", "多页面 UI")]
for idx, (num, label) in enumerate(stats):
    x = 0.58 + idx * 1.66
    rect(s, x, 4.12, 1.52, 1.02, PAPER, line=LINE_LIGHT, radius=True, adj=0.10)
    text(s, x + 0.12, 4.24, 1.28, 0.36, [
        {"text": num, "size": 17, "color": "8A5B1F", "font": SERIF, "bold": True},
    ])
    text(s, x + 0.12, 4.65, 1.28, 0.22, [
        {"text": label, "size": 8, "color": INK_SOFT, "font": SANS},
    ])
text(s, 0.60, 5.42, 6.6, 0.28, [
    {"text": "PAGE ERRORS: []   ·   CONSOLE errors/warnings: []   ·   FAILED RESPONSES: []", "size": 8.4, "color": "2F6B51", "font": MONO, "bold": True},
])
text(s, 0.60, 5.84, 6.55, 0.72, [
    {"text": "五页工作台 + 证据库 / 风险中心 / 调度中心 / 人工审批 / 任务版本 / 记忆智能；45 Step6、36 Step5 UI、26 Step6 UI、17 历史、182 Step4、113 Step2 全绿；390 / 360 无溢出。", "size": 9.1, "color": INK_SOFT, "font": SANS, "line_spacing": 1.4},
])
pic(s, ASSETS / "scenario_b_crop.png", 7.42, 1.80, 5.36, 3.35, border=LINE_LIGHT)
text(s, 7.44, 5.20, 5.3, 0.24, [
    {"text": "真实完成态 · 场景 B：$82.41 锚点 / $61.69 CIF / v2 通过", "size": 8, "color": MUTED, "font": SANS},
])
text(s, 7.44, 5.63, 5.3, 0.65, [
    {"runs": [
        {"text": "“", "size": 22, "color": AMBER, "font": SERIF},
        {"text": "数字不是写出来的，是工具跑出来的；结论不是自评的，是复检通过的。", "size": 12.5, "color": INK, "font": SERIF, "italic": True},
    ]},
])
text(s, 7.46, 6.42, 5.2, 0.28, [
    {"text": "—— 来自 test_step9 / test_step9_ui 及历史回归的自动化验收", "size": 8, "color": MUTED, "font": SANS},
])
footer(s, 8, dark=False)
add_notes(s, "验证（约 25 秒）：Step 9 后端 83/83、UI 47/47；旧套件 125/45/68/36/26/17/182/113 全绿。A/B 两套数字、C 法国美妆 / D 日本电子跨市场；390 / 360 无溢出、浏览器无错误；Step 9 的 5 Agent / 7 真实任务、6 项阻断审批、故障重试与审批放行都有真实断言。")


# ---------------------------------------------------------------------------
# 09 · Pitch brief
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
header(s, "08 · PITCH & VALUE", "把复杂留给自己，把一句话留给评审", "工作台内“亮点速览”实时拼装；不运行时明确不虚构实测数字。", dark=True)
pic(s, ASSETS / "pitch_brief_crop.png", 0.52, 1.46, 5.42, 4.76, border="245144")
text(s, 0.54, 6.30, 5.4, 0.24, [
    {"text": "工作台内 · 亮点与商业价值速览：全文 / 30 秒路演稿一键复制", "size": 8, "color": "9FB0A5", "font": SANS},
])
rect(s, 6.32, 1.70, 6.36, 2.14, "0A231C", line="245144", radius=True, adj=0.06)
text(s, 6.56, 1.88, 5.8, 0.22, [
    {"text": "30-SECOND PITCH / 30 秒路演稿", "size": 8, "color": AMBER_BRIGHT, "font": MONO, "bold": True},
])
text(s, 6.56, 2.18, 5.86, 1.46, [
    {"text": "“融境智航”是为跨境 OPC 打造的五 Agent 智能决策与执行平台：Step 9 把市场判断、跨文化本地化、合规复核、B2B 报价、人工审批与长期记忆串成一条可追溯链路。合规官真实扫描 v1 并打回，v2 复检通过仍需 6 项人工审批；未批准不得放行，所有证据、判断和审批都留痕。", "size": 11.2, "color": CREAM, "font": SERIF, "line_spacing": 1.38},
])
values = [
    ("有据可查", "每条规则 / 报价 / 评分都有来源、有效期与解释。"),
    ("审批把关", "6 项阻断审批；未通过 409，通过也只做本地放行。"),
    ("记忆会复用", "本轮为什么引用、删除为何要审批，都能回答。"),
]
for idx, (title, body) in enumerate(values):
    x = 6.32 + idx * 2.16
    rect(s, x, 4.10, 2.02, 1.62, DARK2, line="245144", radius=True, adj=0.08)
    text(s, x + 0.18, 4.26, 1.70, 0.30, [
        {"text": title, "size": 13, "color": AMBER_BRIGHT, "font": SERIF, "bold": True},
    ])
    text(s, x + 0.18, 4.64, 1.68, 0.88, [
        {"text": body, "size": 8.9, "color": "C1CCC3", "font": SANS, "line_spacing": 1.38},
    ])
text(s, 6.34, 5.98, 6.3, 0.28, [
    {"text": "docs/演示说明_Step9.md · 8 分钟走查 · docs/ACCEPTANCE.md · 真实验收", "size": 8.5, "color": "9FB0A5", "font": MONO},
])
text(s, 6.34, 6.34, 6.3, 0.28, [
    {"text": "真协作  /  真驳回  /  真审批  /  真追溯", "size": 9.5, "color": CREAM, "font": SANS, "bold": True},
])
footer(s, 9, dark=True)
add_notes(s, "路演与价值（约 30 秒）：Step 9 的价值不是多几个面板，而是把五 Agent 的判断接入证据、风险、审批与记忆四条闭环。你可以复跑真实测试，也可以现场看到审批阻断和本地放行。")


# ---------------------------------------------------------------------------
# 10 · Closing
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(blank)
bg_dark(s)
oval(s, 8.1, -2.0, 7.0, 7.0, line="123B2F", line_width=1.0)
oval(s, 9.4, -0.7, 4.4, 4.4, line="0F3328", line_width=1.0)
brandmark(s, dark=True)
text(s, 0.62, 2.02, 11.8, 0.28, [
    {"text": "RONGJING AGENT  /  GLOBAL CROSS-BORDER OPC DECISION & EXECUTION PLATFORM", "size": 8.2, "color": AMBER_BRIGHT, "font": MONO},
])
text(s, 0.55, 2.46, 11.7, 1.55, [
    {"text": "让每一个 OPC，", "size": 42, "color": CREAM, "font": SERIF, "bold": True, "line_spacing": 1.18},
    {"text": "都有一支自己的首单团队。", "size": 42, "color": CREAM, "font": SERIF, "bold": True, "line_spacing": 1.18},
])
rect(s, 0.64, 4.38, 0.66, 0.035, AMBER)
text(s, 0.64, 4.60, 11.6, 0.46, [
    {"text": "市场雷达  →  合规辩论  →  本地化建站  →  B2B 阶梯报价  →  长期记忆", "size": 12.5, "color": "B8C4BA", "font": SANS},
])
pills = [("真辩论", 0.64), ("真算账", 2.38), ("真记忆", 4.12), ("双模可用", 5.86)]
for label, x in pills:
    pill(s, x, 5.48, 1.48, 0.40, label, fill="102F26", color=AMBER_BRIGHT, line="2A4C3D", size=9.5, bold=True)
text(s, 0.64, 6.38, 11.8, 0.30, [
{"text": "融境智航——全球跨境 OPC 智能决策与执行平台  ·  Step 9", "size": 8.2, "color": "8FA096", "font": MONO},
])
text(s, 9.50, 6.36, 2.8, 0.32, [
    {"text": "谢谢 · THANK YOU", "size": 10, "color": AMBER_BRIGHT, "font": SERIF, "italic": True, "align": PP_ALIGN.RIGHT},
])
footer(s, 10, dark=True)
add_notes(s, "收束：融境智航——让每一个 OPC，都有一支自己的首单团队。谢谢。")


OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print(f"wrote {OUT} ({OUT.stat().st_size:,} bytes, {len(prs.slides)} slides)")
