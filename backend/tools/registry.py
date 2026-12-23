"""工具注册与统一调度器。

每次工具调用都会被包装为 ToolDetail（工具名、入参、出参、耗时、是否成功），
由 Agent 放进 AgentEvent.tool_detail 中实时推送给前端，实现“零幻觉、可审计”。
"""

from __future__ import annotations

import inspect
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from ..schemas import ToolDetail
from .compliance_rules import lookup_compliance_rules, scan_marketing_text
from .trade_calculator import calculate_cross_border_quote


@dataclass(frozen=True)
class ToolSpec:
    name: str
    display_name: str
    description: str
    function: Callable[..., Any]
    parameters: dict[str, Any]


class ToolRegistry:
    """单次工作流使用的隔离工具注册表，避免不同请求之间串审计记录。"""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}
        self._history: list[ToolDetail] = []
        self._lock = threading.Lock()

    def register(
        self,
        *,
        name: str,
        description: str,
        function: Callable[..., Any],
        parameters: dict[str, Any] | None = None,
        display_name: str | None = None,
    ) -> None:
        if name in self._tools:
            raise ValueError(f"工具已注册：{name}")
        if not callable(function):
            raise TypeError(f"工具 {name} 的 function 必须可调用")
        self._tools[name] = ToolSpec(
            name=name,
            display_name=display_name or name,
            description=description,
            function=function,
            parameters=parameters or {"type": "object", "properties": {}, "required": []},
        )

    def has_tool(self, name: str) -> bool:
        return name in self._tools

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def describe(self) -> list[dict[str, Any]]:
        return [
            {
                "name": spec.name,
                "display_name": spec.display_name,
                "description": spec.description,
                "parameters": spec.parameters,
            }
            for spec in self._tools.values()
        ]

    def history(self) -> list[ToolDetail]:
        with self._lock:
            return [detail.model_copy(deep=True) for detail in self._history]

    def call(self, name: str, arguments: Mapping[str, Any] | None = None) -> ToolDetail:
        """执行工具并将入参/出参包装为 ToolDetail；任何异常都会被记录而不是泄漏堆栈。"""
        started = time.perf_counter()
        tool = self._tools.get(name)
        args: dict[str, Any] = {}

        if arguments is None:
            args = {}
        elif isinstance(arguments, Mapping):
            args = dict(arguments)
        else:
            detail = ToolDetail(
                tool_name=name,
                arguments={},
                result={},
                success=False,
                error="arguments 必须是字典",
            )
            return self._finish(detail, started)

        if tool is None:
            detail = ToolDetail(
                tool_name=name,
                arguments=args,
                result={},
                success=False,
                error=f"工具未注册：{name}",
            )
            return self._finish(detail, started)

        try:
            # 用函数签名做一次严格绑定，防止模型编造不存在的参数。
            inspect.signature(tool.function).bind(**args)
            raw_result = tool.function(**args)
            if not isinstance(raw_result, dict):
                raw_result = {"value": raw_result}
            detail = ToolDetail(
                tool_name=name,
                arguments=args,
                result=raw_result,
                success=True,
            )
        except Exception as exc:  # noqa: BLE001 - 工具失败必须被如实记录给前端
            detail = ToolDetail(
                tool_name=name,
                arguments=args,
                result={"error": str(exc)},
                success=False,
                error=f"{type(exc).__name__}: {exc}",
            )
        return self._finish(detail, started)

    def _finish(self, detail: ToolDetail, started: float) -> ToolDetail:
        detail.duration_ms = round((time.perf_counter() - started) * 1000, 3)
        with self._lock:
            self._history.append(detail.model_copy(deep=True))
        return detail


def build_tool_registry() -> ToolRegistry:
    """函数式工厂：每次编排请求调用，保证工具审计记录只属于当前 run。"""
    registry = ToolRegistry()

    registry.register(
        name="calculate_cross_border_quote",
        display_name="跨境报价与净利计算器",
        description=(
            "确定性计算跨境首单的汇率折算、实重/体积重与计费重、头程运费、关税、平台/支付手续费、"
            "FOB/CIF 报价与净利润率；输出 EXW/FOB/CIF/到门参考阶梯、单位成本拆解、"
            "汇率/运费敏感性与多阶梯报价；支持按目标售价或目标净利率反推。"
        ),
        function=calculate_cross_border_quote,
        parameters={
            "type": "object",
            "properties": {
                "cost_cny": {"type": "number", "description": "出厂成本（RMB/件）"},
                "weight_kg": {"type": "number", "description": "单件重量（kg）"},
                "target_country": {"type": "string", "description": "目标国家，如 美国/德国"},
                "target_channel": {
                    "type": "string",
                    "enum": ["独立站", "TikTok", "B2B询盘"],
                    "description": "目标渠道",
                },
                "target_price_foreign": {
                    "type": "number",
                    "description": "目标售价（外币）；与 target_margin_rate 二选一",
                },
                "target_margin_rate": {
                    "type": "number",
                    "description": "目标净利润率（0-1），如 0.3",
                },
                "category": {"type": "string", "description": "品类，用于平均关税"},
                "quote_term": {
                    "type": "string",
                    "enum": ["FOB", "CIF"],
                    "description": "B2B 贸易术语，默认 CIF",
                },
                "quantity": {"type": "integer", "description": "数量，默认 1"},
                "price_includes_vat": {
                    "type": "boolean",
                    "description": "传入价格是否含 VAT/GST；DTC 建议为 true",
                },
                "quantity_tiers": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 1},
                    "description": (
                        "可选的数量阶梯，例如 [100, 500, 1000]；对出厂成本应用演示批量折扣，"
                        "返回各阶梯 FOB/CIF、关税、物流、平台/支付手续费与净利率"
                    ),
                },
                "package_dimensions_cm": {
                    "type": "array",
                    "items": {"type": "number", "minimum": 0.1, "maximum": 500},
                    "minItems": 3,
                    "maxItems": 3,
                    "description": (
                        "可选实际箱规 [长, 宽, 高]（cm）；不填则按品类包装体积系数估算体积重"
                        "（体积重/实重；pet=1.6、outdoor=1.05 等），按 0.5kg 进位取计费重"
                    ),
                },
            },
            "required": ["cost_cny", "weight_kg", "target_country"],
        },
    )

    registry.register(
        name="lookup_compliance_rules",
        display_name="目标国合规规则库",
        description="按目标国家与品类检索准入要求、认证/注册义务与页面必须披露项。",
        function=lookup_compliance_rules,
        parameters={
            "type": "object",
            "properties": {
                "target_country": {"type": "string", "description": "目标国家"},
                "category": {"type": "string", "description": "品类，默认 general"},
                "product_context": {
                    "type": "string",
                    "description": "产品名称与描述；用于识别电子/电池/无线/宠物等跨品类合规轨道",
                },
            },
            "required": ["target_country"],
        },
    )

    registry.register(
        name="scan_marketing_text",
        display_name="营销文案合规扫描器",
        description=(
            "对落地页 HTML 与营销包做可见文本扫描，识别绝对化/医疗/环保等高风险宣称，"
            "并检查目标市场要求的披露项是否出现。"
        ),
        function=scan_marketing_text,
        parameters={
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "待扫描的营销文本或 HTML"},
                "target_country": {"type": "string", "description": "目标国家"},
                "category": {"type": "string", "description": "品类，默认 general"},
                "product_context": {
                    "type": "string",
                    "description": "产品名称与描述；用于匹配产品特征与必填披露项",
                },
            },
            "required": ["text", "target_country"],
        },
    )

    return registry
