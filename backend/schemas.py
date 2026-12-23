"""强类型数据契约（Pydantic v2）。

本文件固定了前后端、SSE 与多智能体之间共享的全部核心结构：
- WorkflowRequest：一次出海首单工作流请求
- AgentEvent：SSE 推送的 Agent 思考 / 工具 / 辩论 / 产物事件
- ArtifactItem：右侧可持久展示的产物（支持 v1 → v2 版本升级）
- ToolDetail：确定性工具调用的入参与出参（供前端透明展示）
- WorkflowCompletion：工作流收尾摘要（SSE 的 workflow_complete 事件）
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    """统一使用带时区的 UTC 时间，避免赛事部署在不同机器上出现时区漂移。"""
    return datetime.now(timezone.utc)


def _fmt_input_value(value: Any) -> str:
    """安全、简短地展示用户原始输入，供自动校正提示使用。"""

    if isinstance(value, str):
        clipped = value.strip()
        if len(clipped) > 40:
            clipped = clipped[:39] + "…"
        return f'"{clipped}"'
    return str(value)[:48]


def _fmt_limit(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:g}"


class ActionType(str, Enum):
    thinking = "thinking"
    tool_call = "tool_call"
    debate_reject = "debate_reject"
    debate_pass = "debate_pass"
    artifact_ready = "artifact_ready"
    hitl_pause = "hitl_pause"
    # Step 9: agent fault-injection / automatic retry evidence (QA-only, never on normal runs).
    agent_error = "agent_error"
    agent_retry = "agent_retry"


class ArtifactType(str, Enum):
    market_radar = "market_radar"
    landing_page = "landing_page"
    marketing_pack = "marketing_pack"
    quotation_sheet = "quotation_sheet"
    memory_insight = "memory_insight"


class ArtifactFormat(str, Enum):
    markdown = "markdown"
    html = "html"
    json = "json"


class WorkflowPhase(str, Enum):
    system = "system"
    radar = "radar"
    localization = "localization"
    compliance_review = "compliance_review"
    quotation = "quotation"
    retrospective = "retrospective"


class TargetChannel(str, Enum):
    independent_site = "独立站"
    tiktok = "TikTok"
    b2b_inquiry = "B2B询盘"


class ToolDetail(BaseModel):
    """确定性工具调用记录：前端可直接渲染“入参 → 出参”的审计卡片。"""

    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    error: str | None = None
    duration_ms: float = 0.0


class AgentEvent(BaseModel):
    """SSE `agent_event` 事件体。"""

    event_id: str = Field(default_factory=lambda: f"evt_{uuid4().hex}")
    run_id: str | None = None
    agent_id: str
    agent_name: str
    role: str
    phase: WorkflowPhase
    action_type: ActionType
    message: str
    tool_detail: ToolDetail | None = None
    artifact_id: str | None = None
    timestamp: datetime = Field(default_factory=utc_now)


class ArtifactItem(BaseModel):
    """SSE `artifact` 事件体。同一产物被打回重生成时保持 id 不变、version 升级。"""

    id: str
    type: ArtifactType
    title: str
    format: ArtifactFormat
    content: str
    version: str = Field(default="v1", pattern=r"^v\d+$")
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class WorkflowRequest(BaseModel):
    """POST /api/workflow/stream 的请求体。"""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    product_name: str = Field(min_length=1, max_length=120, description="产品名称")
    product_desc: str = Field(
        default="",
        max_length=4000,
        description="产品描述与核心卖点；未填写时使用产品名作为最小描述",
    )
    cost_cny: float = Field(gt=0, le=1_000_000, description="出厂成本（人民币/件）")
    weight_kg: float = Field(gt=0, le=1000, description="单件重量（kg）")
    target_country: str = Field(min_length=1, max_length=40, description="目标国家（中文名或英文别名）")
    target_channel: TargetChannel = Field(
        default=TargetChannel.independent_site,
        description="目标渠道：独立站 / TikTok / B2B询盘；默认独立站",
    )
    buyer_inquiry: str | None = Field(default=None, max_length=8000, description="模拟海外买家询盘邮件；留空时自动生成")
    brand_logo_url: str = Field(
        default="",
        max_length=300,
        description="可选：已上传品牌 Logo 的本地素材 URL（/api/assets/{id}）",
    )
    product_image_url: str = Field(
        default="",
        max_length=300,
        description="可选：已上传产品实拍图的本地素材 URL（/api/assets/{id}）",
    )
    demo_mode: bool = Field(
        default=True,
        description="演示模式：强制沙箱推理并保留 v1 合规驳回 → v2 修复的完整闭环",
    )
    # Step 9 · professional mission brief fields (optional, backward compatible).
    product_category: str = Field(default="", max_length=80, description="产品类别 / 品类（可选）")
    sku: str = Field(default="", max_length=80, description="SKU（可选）")
    material: str = Field(default="", max_length=300, description="材质（可选）")
    dimensions: str = Field(default="", max_length=200, description="产品尺寸（可选）")
    packaging: str = Field(default="", max_length=300, description="包装方式（可选）")
    moq: str = Field(default="", max_length=80, description="MOQ（可选）")
    capacity: str = Field(default="", max_length=160, description="生产能力（可选）")
    target_customer: str = Field(default="", max_length=200, description="目标客户（可选）")
    target_language: str = Field(default="", max_length=40, description="目标语言（可选）")
    destination_port: str = Field(default="", max_length=80, description="目的港（可选）")
    incoterm: str = Field(default="", max_length=20, description="希望使用的贸易术语（可选）")
    brand_tone: str = Field(default="", max_length=120, description="品牌语气（可选）")
    price_position: str = Field(default="", max_length=120, description="价格定位（可选）")
    brand_style: str = Field(default="", max_length=120, description="品牌风格（可选）")
    debug_fail_agent: str | None = Field(
        default=None,
        exclude=True,
        description="QA 故障注入：指定 Agent 首次执行失败并重试（仅用于可靠性验收，不会出现在响应中）",
    )
    input_adjustments: list[str] = Field(
        default_factory=list,
        exclude=True,
        description="服务端自动修正提示（只读输出，客户端无需填写）",
    )

    @model_validator(mode="before")
    @classmethod
    def _sanitize_numeric_inputs(cls, data: Any) -> Any:
        """对成本/重量做边界兜底：越界、非数值或非有限值自动修正并记录提示。

        保持 Step 1–3 的字段名与正数/上限约束不变，同时避免评委演示时因误输入
        出现 422/500 中断；修正结果与提示会写入 `input_adjustments`，并随
        `workflow_complete` 返回给前端。
        """

        if not isinstance(data, dict):
            return data
        payload = dict(data)
        adjustments: list[str] = []
        limits = (
            ("cost_cny", "出厂成本", 0.01, 1_000_000.0, ""),
            ("weight_kg", "单件重量", 0.01, 1000.0, " kg"),
        )
        for field, label, minimum, maximum, unit in limits:
            if field not in payload:
                continue
            raw = payload[field]
            parsed: float | None
            if isinstance(raw, bool):
                parsed = None
            else:
                try:
                    if isinstance(raw, str):
                        cleaned = raw.strip().replace(",", "")
                        for token in ("¥", "￥", "CNY", "RMB", "元", " "):
                            cleaned = cleaned.replace(token, "")
                        parsed = float(cleaned) if cleaned else None
                    else:
                        parsed = float(raw)
                except (TypeError, ValueError):
                    parsed = None
            if parsed is None or math.isnan(parsed):
                payload[field] = minimum
                adjustments.append(
                    f"{label} {field}={_fmt_input_value(raw)} 无法识别为有效数值，"
                    f"已自动按最低有效值 {_fmt_limit(minimum)}{unit} 处理"
                )
                continue
            if parsed == float("inf"):
                payload[field] = maximum
                adjustments.append(
                    f"{label} {field}={_fmt_input_value(raw)} 超出上限 {_fmt_limit(maximum)}{unit}，"
                    f"已自动修正为 {_fmt_limit(maximum)}{unit}"
                )
                continue
            if parsed == float("-inf") or parsed < minimum:
                payload[field] = minimum
                adjustments.append(
                    f"{label} {field}={_fmt_input_value(raw)} 低于合理范围，"
                    f"已自动按最低有效值 {_fmt_limit(minimum)}{unit} 处理"
                )
                continue
            if parsed > maximum:
                payload[field] = maximum
                adjustments.append(
                    f"{label} {field}={_fmt_input_value(raw)} 超出上限 {_fmt_limit(maximum)}{unit}，"
                    f"已自动修正为 {_fmt_limit(maximum)}{unit}"
                )
                continue
            payload[field] = parsed
        payload["input_adjustments"] = adjustments
        return payload

    @field_validator("product_name")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不能为空")
        return value

    @model_validator(mode="after")
    def _fill_product_desc(self) -> "WorkflowRequest":
        if not self.product_desc.strip():
            self.product_desc = self.product_name
        return self

    @field_validator("cost_cny", "weight_kg")
    @classmethod
    def _must_be_finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("必须是有限数值")
        return value

    @field_validator("buyer_inquiry", mode="before")
    @classmethod
    def _blank_inquiry_to_none(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("target_channel", mode="before")
    @classmethod
    def _normalize_channel(cls, value: Any) -> Any:
        if isinstance(value, TargetChannel):
            return value
        from .tools.trade_calculator import normalize_channel

        return normalize_channel(value)

    @field_validator("target_country")
    @classmethod
    def _normalize_country(cls, value: str) -> str:
        from .tools.trade_calculator import normalize_country

        return normalize_country(value)

    @field_validator("brand_logo_url", "product_image_url")
    @classmethod
    def _only_local_asset_urls(cls, value: str) -> str:
        """只接受本系统上传接口返回的素材路径，避免外部图片 / 跟踪像素注入。"""
        cleaned = str(value or "").strip()
        if not cleaned:
            return ""
        return cleaned if re.fullmatch(r"/api/assets/asset_[a-f0-9]{12}", cleaned) else ""


class _MemoryModel(BaseModel):
    """长期记忆相关模型的公共配置：允许未来扩展字段而不破坏旧数据。"""

    model_config = ConfigDict(extra="allow")


class BrandGenome(_MemoryModel):
    brand_name: str = ""
    brand_promise: str = ""
    voice: list[str] = Field(default_factory=list)
    visual_identity: dict[str, Any] = Field(default_factory=dict)
    non_negotiables: list[str] = Field(default_factory=list)


class PriorityMarket(_MemoryModel):
    country: str
    reason: str = ""
    default_channel: str | None = None


class PricingPolicy(_MemoryModel):
    target_net_margin: float = 0.30
    floor_net_margin: float = 0.18
    cutoff_rule: str | None = None


class MarketPreferences(_MemoryModel):
    priority_markets: list[PriorityMarket] = Field(default_factory=list)
    pricing_policy: PricingPolicy = Field(default_factory=PricingPolicy)
    compliance_red_lines: list[str] = Field(default_factory=list)
    channel_dna: dict[str, str] = Field(default_factory=dict)


class MemoryPitfall(_MemoryModel):
    id: str | None = None
    market: str = "通用"
    category: str = "通用"
    lesson: str = ""
    source_run: str | None = None
    recorded_at: datetime | None = None


class MemoryStrategy(MemoryPitfall):
    evidence: str | None = None


class MemoryEpisode(_MemoryModel):
    id: str | None = None
    recorded_at: datetime | None = None
    product_name: str | None = None
    market: str | None = None
    channel: str | None = None
    category: str | None = None
    summary: str = ""
    rejected_reasons: list[str] = Field(default_factory=list)
    accepted_artifact_version: str | None = None
    recommended_quote: dict[str, Any] | None = None
    net_margin_rate: float | None = None
    buyer_target_price: float | None = None
    buyer_target_net_margin_rate: float | None = None
    advice: str | None = None
    outcome: str | None = None
    review_rounds: int | None = None
    engine_mode: str | None = None
    tool_call_count: int | None = None


class MemorySnapshot(_MemoryModel):
    """GET /api/memory 与 backend/data/memory_db.json 的强类型契约。"""

    schema_version: int = 1
    owner: str = "One-Person Company (OPC) · 融境智航——全球跨境 OPC 智能决策与执行平台"
    updated_at: datetime | None = None
    brand_genome: BrandGenome = Field(default_factory=BrandGenome)
    market_preferences: MarketPreferences = Field(default_factory=MarketPreferences)
    pitfalls: list[MemoryPitfall] = Field(default_factory=list)
    winning_strategies: list[MemoryStrategy] = Field(default_factory=list)
    interaction_history: list[MemoryEpisode] = Field(default_factory=list)


class MemoryResetResult(BaseModel):
    """POST /api/memory/reset 的响应：返回重置后的完整快照与统计。"""

    status: Literal["reset"] = "reset"
    message: str
    reset_at: datetime = Field(default_factory=utc_now)
    counts: dict[str, int] = Field(default_factory=dict)
    snapshot: MemorySnapshot


class LeadCreate(BaseModel):
    """POST /api/leads：独立站询盘表单提交。"""

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=200)
    quantity: str = Field(min_length=1, max_length=80)
    message: str = Field(default="", max_length=2000)
    product_name: str = Field(default="", max_length=120)
    target_country: str = Field(default="", max_length=40)
    language: str = Field(default="", max_length=16)
    landing_version: str = Field(default="", max_length=16)
    run_id: str = Field(default="", max_length=80)
    source: str = Field(default="landing_page", max_length=40)

    @field_validator("name", "quantity")
    @classmethod
    def _must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("不能为空")
        return value

    @field_validator("email")
    @classmethod
    def _email_shape(cls, value: str) -> str:
        cleaned = value.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", cleaned):
            raise ValueError("邮箱格式不正确")
        return cleaned


class LeadRecord(LeadCreate):
    """GET /api/leads 返回的已保存线索。"""

    id: str
    created_at: datetime


class LeadCreateResult(BaseModel):
    status: Literal["saved"] = "saved"
    message: str
    lead: LeadRecord


class LeadListResponse(BaseModel):
    count: int = 0
    leads: list[LeadRecord] = Field(default_factory=list)
    updated_at: datetime | None = None


class AssetCreate(BaseModel):
    """POST /api/assets：上传品牌 Logo / 产品实拍图（base64，无 multipart 依赖）。"""

    kind: Literal[
        "logo", "product", "manual", "test_report", "certificate", "brand", "quotation", "other"
    ]
    filename: str = Field(default="image", max_length=160)
    mime: str = Field(max_length=40)
    data_base64: str = Field(max_length=8_000_000)


class AssetRecord(BaseModel):
    id: str
    kind: Literal[
        "logo", "product", "manual", "test_report", "certificate", "brand", "quotation", "other"
    ]
    kind_label: str = ""
    filename: str = ""
    mime: str
    size: int = 0
    url: str
    verification_status: str = ""
    verification_label: str = ""
    evidence_role: str = ""
    source: str = "local_upload"
    created_at: datetime


class AssetListResponse(BaseModel):
    count: int = 0
    assets: list[AssetRecord] = Field(default_factory=list)
    updated_at: datetime | None = None


class ArtifactSummary(BaseModel):
    id: str
    type: ArtifactType
    title: str
    format: ArtifactFormat
    version: str


class WorkflowCompletion(BaseModel):
    """SSE `workflow_complete` 事件体，便于前端关闭 loading 与展示全局统计。"""

    run_id: str
    status: Literal["completed", "completed_with_warnings", "needs_human_review", "failed"]
    engine_mode: Literal["real", "sandbox", "sandbox_fallback"]
    sandbox_mode: bool
    model: str
    demo_mode: bool = True
    duration_ms: float
    event_count: int
    tool_call_count: int
    rejection_count: int
    compliance_rounds: int
    llm_fallback_count: int = 0
    artifacts: list[ArtifactSummary] = Field(default_factory=list)
    memory_recorded: bool = False
    quote_summary: dict[str, Any] | None = None
    message: str
    input_adjustments: list[str] = Field(
        default_factory=list,
        description="本轮请求命中的参数自动修正提示；为空表示参数均在正常范围内",
    )
    completed_at: datetime = Field(default_factory=utc_now)
    # Step 9 · traceable governance payloads (optional; old clients safely ignore them).
    evidence_refs: list[str] = Field(default_factory=list)
    evidence_items: list[dict[str, Any]] = Field(default_factory=list)
    evidence_alerts: list[dict[str, Any]] = Field(default_factory=list)
    market_score: dict[str, Any] | None = None
    compliance_evidence: list[dict[str, Any]] = Field(default_factory=list)
    compliance_chain: dict[str, Any] | None = None
    marketing_center: dict[str, Any] | None = None
    localization_analysis: list[dict[str, Any]] = Field(default_factory=list)
    extra_sensitivity: dict[str, Any] | None = None
    business_metrics: dict[str, Any] | None = None
    memory_refs: list[dict[str, Any]] = Field(default_factory=list)
    risk_center: dict[str, Any] | None = None
    approvals: list[dict[str, Any]] = Field(default_factory=list)
    release_gate: dict[str, Any] | None = None
    scheduler: dict[str, Any] | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(default="人类审批员", max_length=80)
    note: str = Field(default="", max_length=1000)


class MemoryDeleteRequest(BaseModel):
    section: Literal["pitfalls", "winning_strategies"]
    item_id: str = Field(min_length=1, max_length=120)
    reason: str = Field(default="", max_length=300)


class MemoryItemPatch(BaseModel):
    model_config = ConfigDict(extra="ignore")

    lesson: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, max_length=80)
    market: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = None
    reuse_advice: str | None = Field(default=None, max_length=2000)
    valid_until: str | None = Field(default=None, max_length=40)
    archived: bool | None = None


class TaskSaveRequest(BaseModel):
    name: str = Field(default="未命名任务", max_length=120)
    snapshot: dict[str, Any] = Field(default_factory=dict)
    note: str = Field(default="", max_length=500)
