"""多智能体首单工作流总控。

Step 2 编排顺序（真实执行，而非页面假动画）：
1. 市场雷达：读取长期记忆 → 检索合规规则 → 调用贸易计算器 → 产出 market_radar；
2. 本地化工作室 v1 → 合规批判官真实扫描 Landing HTML 与 Marketing Pack → debate_reject；
3. 本地化工作室接收 revision_feedback 重写 v2 → 合规官复审 → debate_pass；
4. 询盘成交官：自动生成/读取 B2B 询盘 → 100/500/1000 件阶梯报价 → 生成 quotation_sheet；
5. 记忆复盘官：把任务参数、合规踩坑与报价策略真实写入长期记忆 → 生成 memory_insight。

五个业务 Agent + 一个负责阶段验收与 HITL 的总控。SSE 事件类型：
agent_event、artifact、workflow_complete、error。
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

from ..config import Settings
from ..core.llm_client import LLMClient
from ..evidence_registry import EvidenceRegistry
from ..governance import RunTrace, finalize_governance
from ..memory.long_term_memory import LongTermMemory
from ..schemas import (
    ActionType,
    ArtifactSummary,
    WorkflowCompletion,
    WorkflowPhase,
    WorkflowRequest,
)
from ..tools.compliance_rules import infer_category
from ..tools.registry import build_tool_registry
from .base import AgentRuntime, BaseAgent, next_version
from .compliance_critic import ComplianceCriticAgent
from .inquiry_closer import InquiryCloserAgent
from .localization_studio import LocalizationStudioAgent
from .market_radar import MarketRadarAgent
from .memory_strategist import MemoryStrategistAgent

logger = logging.getLogger(__name__)


class SupervisorAgent(BaseAgent):
    """总控调度：只负责阶段播报、HITL 暂停与收口，不替代业务 Agent。"""

    agent_id = "supervisor"
    agent_name = "总控调度"
    role = "首单项目总控与阶段验收"
    default_phase = WorkflowPhase.system


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        llm: LLMClient,
        memory: LongTermMemory,
        *,
        approval_store: Any = None,
        run_store: Any = None,
        registry: EvidenceRegistry | None = None,
        assets: Any = None,
    ) -> None:
        self._settings = settings
        self._llm = llm
        self._memory = memory
        self._approvals = approval_store
        self._runs = run_store
        self._registry = registry or EvidenceRegistry()
        self._assets = assets

    async def _traced_run(
        self,
        trace: RunTrace,
        agent: BaseAgent,
        generator: AsyncIterator[tuple[str, Any]],
        *,
        input_refs: list[str],
        depends_on: list[str] | None = None,
    ):
        """Run one real agent execution and record an auditable task entry.

        Normal runs emit exactly the same SSE events as before. A QA-only fault
        (`debug_fail_agent`) injects one transient failure and an automatic retry.
        """
        task = trace.begin(
            agent_id=agent.agent_id,
            agent_name=agent.agent_name,
            role=agent.role,
            input_refs=input_refs,
            depends_on=depends_on or [],
        )
        requested_fault = str(self._runtime_debug_fail_agent(trace) or "")
        if (
            requested_fault
            and requested_fault == agent.agent_id
            and agent.agent_id not in trace.fault_injected
        ):
            trace.fault_injected.add(agent.agent_id)
            error_event = agent.event(
                ActionType.agent_error,
                f"[QA 故障注入] 模拟 {agent.agent_name} 的一次瞬时执行失败（error_code=INJECTED_TRANSIENT）；"
                "系统记录错误并自动重试，不会跳过该 Agent。",
            )
            trace.add_event(task, error_event)
            trace.finish(
                task,
                status="failed",
                error_code="INJECTED_TRANSIENT",
                error_message="QA injected transient failure",
                retry_state="retrying",
            )
            yield ("agent_event", error_event)
            task = trace.begin(
                agent_id=agent.agent_id,
                agent_name=agent.agent_name,
                role=agent.role,
                input_refs=input_refs,
                depends_on=depends_on or [],
                attempt=2,
            )
            retry_event = agent.event(
                ActionType.agent_retry,
                f"{agent.agent_name} 自动重试（第 2 次执行）；输入引用与依赖保持不变，继续执行。",
            )
            trace.add_event(task, retry_event)
            yield ("agent_event", retry_event)
        try:
            async for item in generator:
                kind, payload = item
                if kind == "agent_event":
                    trace.add_event(task, payload)
                elif kind == "artifact":
                    trace.add_event(task, payload, artifact_id=str(getattr(payload, "id", "") or "") or None)
                yield item
        except Exception as exc:
            trace.finish(
                task,
                status="failed",
                error_code=type(exc).__name__,
                error_message=str(exc),
                retry_state="failed",
            )
            raise
        else:
            trace.finish(task, status="completed")

    @staticmethod
    def _runtime_debug_fail_agent(trace: RunTrace) -> str | None:
        return getattr(trace.request, "debug_fail_agent", None)

    def _finalize_step9(
        self,
        runtime: AgentRuntime,
        trace: RunTrace,
        status: str,
        message: str = "",
    ) -> dict[str, Any]:
        if self._approvals is None or self._runs is None:
            return {}
        no_doc_uploads = True
        if self._assets is not None:
            try:
                kinds = {
                    str(a.get("kind"))
                    for a in (self._assets.snapshot().get("assets") or [])
                    if isinstance(a, dict)
                }
                no_doc_uploads = not bool(kinds & {"certificate", "test_report", "manual", "brand", "quotation"})
            except Exception:
                no_doc_uploads = True
        runtime.facts["completion_message"] = message
        governance = finalize_governance(
            runtime,
            run_id=runtime.run_id,
            trace=trace,
            run_status=status,
            approval_store=self._approvals,
            run_store=self._runs,
            registry=self._registry,
            no_doc_uploads=no_doc_uploads,
        )
        runtime.facts["step9"] = governance
        return governance

    async def stream_workflow(
        self, request: WorkflowRequest
    ) -> AsyncIterator[tuple[str, Any]]:
        run_id = f"run_{uuid4().hex[:12]}"
        started = time.perf_counter()
        temporary_llm: LLMClient | None = None
        runtime: AgentRuntime | None = None

        try:
            run_llm = self._llm
            if request.demo_mode and not self._llm.is_sandbox:
                # demo_mode：即使配置真实 API，也强制沙箱推理，保证评审可复现。
                temporary_llm = LLMClient(self._settings, force_sandbox=True)
                run_llm = temporary_llm

            tools = build_tool_registry()
            category = infer_category(f"{request.product_name}\n{request.product_desc}")
            runtime = AgentRuntime(
                run_id=run_id,
                request=request,
                tools=tools,
                llm=run_llm,
                memory=self._memory,
                category=category,
            )
            trace = RunTrace(run_id, request)
            runtime.facts.update(
                {
                    "engine_mode": (
                        "sandbox"
                        if run_llm.is_sandbox
                        else ("sandbox_fallback" if run_llm.circuit_open else "real")
                    ),
                    "llm_model": run_llm.model,
                    "demo_mode": request.demo_mode,
                    "input_adjustments": list(request.input_adjustments),
                }
            )
            if request.input_adjustments:
                logger.warning("请求参数已自动校正：%s", "；".join(request.input_adjustments))

            supervisor = SupervisorAgent(runtime)
            radar = MarketRadarAgent(runtime)
            localization = LocalizationStudioAgent(runtime)
            compliance = ComplianceCriticAgent(runtime)
            inquiry = InquiryCloserAgent(runtime)
            memory_agent = MemoryStrategistAgent(runtime)

            if run_llm.is_sandbox:
                engine_label = "智能沙箱（可复现）"
            elif run_llm.circuit_open:
                engine_label = "真实 LLM 熔断中（自动降级沙箱）"
            else:
                engine_label = "真实 LLM"
            adjustment_notice = (
                f"参数校正提示：{'；'.join(request.input_adjustments)}。\n"
                if request.input_adjustments
                else ""
            )
            start_message = (
                f"已接收「{request.product_name}」出海首单：目标市场 {request.target_country}，"
                f"渠道 {request.target_channel.value}，品类 {category}；"
                f"成本 ¥{request.cost_cny:,.2f}/件，重量 {request.weight_kg:g} kg。"
                f"当前引擎：{engine_label}。\n"
                f"{adjustment_notice}"
                "调度顺序：市场雷达（记忆+合规+报价）→ 本地化 v1 → 合规官真实扫描 →"
                "（驳回）→ 本地化 v2 带反馈修复 → 合规复审 → B2B 阶梯询盘报价 → 记忆复盘。\n"
                "所有价格、关税、物流与手续费由确定性计算器生成；合规结论由规则库扫描工具生成。"
            )
            yield (
                "agent_event",
                supervisor.event(
                    ActionType.thinking,
                    start_message,
                    phase=WorkflowPhase.system,
                ),
            )

            # ---- 阶段 1：市场雷达 -------------------------------------------
            async for item in self._traced_run(
                trace,
                radar,
                radar.run(),
                input_refs=["request:product_name", "request:target_country", "memory:snapshot", "rules:compliance"],
                depends_on=[],
            ):
                yield item

            # ---- 阶段 2：本地化 ⇄ 合规辩论闭环 ------------------------------
            localization_version = "v1"
            async for item in self._traced_run(
                trace,
                localization,
                localization.run(version=localization_version),
                input_refs=["fact:market_playbook", "fact:compliance_snapshot", "artifact:market_radar"],
                depends_on=["market_radar"],
            ):
                yield item

            while True:
                async for item in self._traced_run(
                    trace,
                    compliance,
                    compliance.run(),
                    input_refs=[
                        "artifact:landing_page",
                        "artifact:marketing_pack",
                        "fact:required_disclosures",
                        "rules:compliance",
                    ],
                    depends_on=["localization_studio", "market_radar"],
                ):
                    yield item

                review = runtime.facts.get("last_review") or {}
                if review.get("passed"):
                    runtime.final_version = str(review.get("version") or localization_version)
                    break

                if runtime.review_rounds >= self._settings.max_review_rounds:
                    runtime.needs_human_review = True
                    yield (
                        "agent_event",
                        supervisor.event(
                            ActionType.hitl_pause,
                            (
                                f"合规复核已完成 {runtime.review_rounds} 轮，{localization_version} 仍未通过；"
                                "自动发布已暂停并标记为需要人工介入（HITL）。请查看 debate_reject 中的具体片段、"
                                "法规依据与修复建议。"
                            ),
                            phase=WorkflowPhase.compliance_review,
                        ),
                    )
                    hitl_message = (
                        "工作流在合规复核处暂停并等待人工介入；未进入询盘报价与记忆复盘。"
                        "请查看 debate_reject 事件中的驳回意见。"
                    )
                    self._finalize_step9(runtime, trace, "needs_human_review", hitl_message)
                    completion = self._completion_payload(
                        runtime,
                        status="needs_human_review",
                        started=started,
                        message=hitl_message,
                    )
                    yield ("workflow_complete", completion)
                    return

                latest_rejection = runtime.rejection_notes[-1] if runtime.rejection_notes else {}
                feedback = list(latest_rejection.get("feedback") or [])
                next_localization_version = next_version(localization_version)
                latest_rejection["next_version"] = next_localization_version
                async for item in self._traced_run(
                    trace,
                    localization,
                    localization.run(
                        revision_feedback=feedback,
                        required_disclosures=runtime.facts.get("required_disclosures") or [],
                        version=next_localization_version,
                    ),
                    input_refs=[
                        "rejection:latest",
                        "fact:required_disclosures",
                        "artifact:landing_page",
                        "artifact:marketing_pack",
                    ],
                    depends_on=["market_radar", "compliance_critic"],
                ):
                    yield item
                localization_version = next_localization_version

            # ---- 阶段 3：B2B 阶梯询盘报价 -----------------------------------
            async for item in self._traced_run(
                trace,
                inquiry,
                inquiry.run(),
                input_refs=[
                    "artifact:landing_page",
                    "fact:price_band",
                    "fact:compliance_snapshot",
                    "request:buyer_inquiry",
                ],
                depends_on=["localization_studio", "compliance_critic", "market_radar"],
            ):
                yield item

            # ---- 阶段 4：记忆复盘与真实落盘 ---------------------------------
            runtime.facts["engine_mode"] = (
                "sandbox"
                if run_llm.is_sandbox
                else ("sandbox_fallback" if (run_llm.circuit_open or runtime.llm_fallbacks) else "real")
            )
            async for item in self._traced_run(
                trace,
                memory_agent,
                memory_agent.run(),
                input_refs=[
                    "artifact:market_radar",
                    "artifact:landing_page",
                    "artifact:marketing_pack",
                    "artifact:quotation_sheet",
                    "rejection:latest",
                ],
                depends_on=["market_radar", "localization_studio", "compliance_critic", "inquiry_closer"],
            ):
                yield item

            status = "completed_with_warnings" if runtime.memory_record_error else "completed"
            memory_text = (
                "长期记忆已写入"
                if runtime.memory_recorded
                else "长期记忆写入失败，已在 memory_insight 中标记"
            )
            completion_message = (
                f"五 Agent 协同完成：市场雷达 → 本地化 v1 → 合规官驳回 → 本地化 v2 带反馈修复 → "
                f"合规复审通过（共 {runtime.review_rounds} 轮复核、{len(runtime.rejection_notes)} 次驳回）→ "
                f"B2B 100/500/1000 件阶梯报价 → 记忆复盘；共生成 {len(runtime.artifacts)} 类产物，{memory_text}。"
            )
            yield (
                "agent_event",
                supervisor.event(
                    ActionType.thinking,
                    (
                        f"阶段验收：最终合规版本 {runtime.final_version}；"
                        f"长期记忆{'已写入' if runtime.memory_recorded else '写入失败'}；"
                        "产物与工具调用明细均可追溯。"
                    ),
                    phase=WorkflowPhase.system,
                ),
            )
            self._finalize_step9(runtime, trace, status, completion_message)
            completion = self._completion_payload(
                runtime,
                status=status,
                started=started,
                message=completion_message,
            )
            yield ("workflow_complete", completion)

        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - SSE 必须优雅收尾
            logger.exception("工作流执行失败 run_id=%s", run_id)
            error_payload: dict[str, Any] = {
                "run_id": run_id,
                "message": "工作流执行失败。请检查服务日志后重试。",
                "error_type": type(exc).__name__,
            }
            if self._settings.debug:
                error_payload["detail"] = str(exc)[:600]
            yield ("error", error_payload)
            if runtime is not None:
                try:
                    completion = self._completion_payload(
                        runtime,
                        status="failed",
                        started=started,
                        message="工作流执行失败；已中止后续阶段，请查看 error 事件与服务日志。",
                    )
                    yield ("workflow_complete", completion)
                except Exception:  # pragma: no cover - 收尾失败时不再抛出，避免破坏 SSE
                    logger.exception("生成失败状态收尾摘要时出错 run_id=%s", run_id)
        finally:
            if temporary_llm is not None:
                await temporary_llm.aclose()

    def _completion_payload(
        self,
        runtime: AgentRuntime,
        *,
        status: str,
        started: float,
        message: str,
    ) -> WorkflowCompletion:
        if runtime.llm.is_sandbox:
            engine_mode = "sandbox"
        elif runtime.llm_fallbacks or runtime.llm.circuit_open:
            engine_mode = "sandbox_fallback"
        else:
            engine_mode = "real"

        artifacts = [
            ArtifactSummary(
                id=artifact.id,
                type=artifact.type,
                title=artifact.title,
                format=artifact.format,
                version=artifact.version,
            )
            for artifact in runtime.artifacts.values()
        ]
        step9 = runtime.facts.get("step9") if isinstance(runtime.facts.get("step9"), dict) else {}
        return WorkflowCompletion(
            run_id=runtime.run_id,
            status=status,  # type: ignore[arg-type]
            engine_mode=engine_mode,  # type: ignore[arg-type]
            sandbox_mode=runtime.llm.is_sandbox,
            model=runtime.llm.model,
            demo_mode=runtime.request.demo_mode,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
            event_count=runtime.event_count,
            tool_call_count=runtime.tool_call_count,
            rejection_count=len(runtime.rejection_notes),
            compliance_rounds=runtime.review_rounds,
            llm_fallback_count=len(runtime.llm_fallbacks),
            artifacts=artifacts,
            memory_recorded=runtime.memory_recorded,
            quote_summary=_quote_summary(runtime),
            message=message,
            input_adjustments=list(runtime.request.input_adjustments),
            evidence_refs=list(step9.get("evidence_refs") or []),
            evidence_items=list(step9.get("evidence_items") or []),
            evidence_alerts=list(step9.get("evidence_alerts") or []),
            market_score=step9.get("market_score"),
            compliance_evidence=list(step9.get("compliance_evidence") or []),
            compliance_chain=step9.get("compliance_chain"),
            marketing_center=step9.get("marketing_center"),
            localization_analysis=list(step9.get("localization_analysis") or []),
            extra_sensitivity=step9.get("extra_sensitivity"),
            business_metrics=step9.get("business_metrics"),
            memory_refs=list(step9.get("memory_refs") or []),
            risk_center=step9.get("risk_center"),
            approvals=list(step9.get("approvals") or []),
            release_gate=step9.get("release_gate"),
            scheduler=step9.get("scheduler"),
        )


def _quote_summary(runtime: AgentRuntime) -> dict[str, Any] | None:
    """给前端与验收器的报价摘要：全部字段来自 InquiryCloser 的工具出参。"""
    summary = runtime.facts.get("quote_summary")
    if not isinstance(summary, dict):
        return None
    return {
        "source": summary.get("source", "InquiryCloserAgent"),
        "channel": "B2B询盘",
        "currency": summary.get("currency"),
        "incoterm": summary.get("incoterm"),
        "port": summary.get("port"),
        "payment_provider": summary.get("payment_provider"),
        "quantity_tiers": summary.get("quantity_tiers"),
        "target_margin_rate": summary.get("target_margin_rate"),
        "floor_margin_rate": summary.get("floor_margin_rate"),
        "buyer_inquiry_auto_generated": summary.get("buyer_inquiry_auto_generated"),
        "buyer_inquiry_source": summary.get("buyer_inquiry_source"),
        "buyer_intent": summary.get("buyer_intent"),
        "risk_level": summary.get("risk_level"),
        "requested_incoterm": summary.get("requested_incoterm"),
        "quoted_incoterm": summary.get("quoted_incoterm"),
        "buyer_requests": summary.get("buyer_requests"),
        "buyer_requirements": summary.get("buyer_requirements"),
        "follow_up_plan": summary.get("follow_up_plan"),
        "sensitivity": summary.get("sensitivity"),
        "trade_terms": summary.get("trade_terms"),
        "tiers": summary.get("tiers"),
    }
