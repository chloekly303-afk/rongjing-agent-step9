"""FastAPI 主入口：健康检查、长期记忆查看、SSE 工作流与静态前端托管。

启动：uvicorn backend.main:app --reload --port 8000
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .asset_store import AssetStore
from .agents.orchestrator import Orchestrator
from .approval_store import ApprovalStore
from .config import FRONTEND_DIR, Settings, get_settings
from .core.llm_client import LLMClient
from .evidence_registry import EvidenceRegistry
from .lead_store import LeadStore
from .memory.long_term_memory import LongTermMemory
from .run_store import RunStore, TaskStore
from .schemas import (
    ApprovalDecisionRequest,
    AssetCreate,
    AssetListResponse,
    AssetRecord,
    LeadCreate,
    LeadCreateResult,
    LeadListResponse,
    LeadRecord,
    MemoryResetResult,
    MemoryItemPatch,
    MemoryDeleteRequest,
    MemorySnapshot,
    TaskSaveRequest,
    WorkflowRequest,
    utc_now,
)
from .tools.registry import build_tool_registry
from .tools.trade_calculator import CATEGORIES, SUPPORTED_COUNTRIES
from .governance import build_release_decision, release_gate_for

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.settings = settings
    app.state.memory = LongTermMemory(settings.memory_db_path)
    app.state.leads = LeadStore(settings.leads_db_path)
    app.state.assets = AssetStore(settings.uploads_dir, settings.assets_db_path)
    app.state.llm = LLMClient(settings)
    runtime_base = settings.memory_db_path.parent
    approvals_path = Path(os.getenv("APPROVALS_DB_PATH") or (runtime_base / "approvals.json"))
    runs_path = Path(os.getenv("RUNS_DB_PATH") or (runtime_base / "runs.json"))
    tasks_path = Path(os.getenv("TASKS_DB_PATH") or (runtime_base / "tasks.json"))
    app.state.approvals = ApprovalStore(approvals_path)
    app.state.runs = RunStore(runs_path)
    app.state.tasks = TaskStore(tasks_path)
    app.state.evidence = EvidenceRegistry()
    app.state.orchestrator = Orchestrator(
        settings,
        app.state.llm,
        app.state.memory,
        approval_store=app.state.approvals,
        run_store=app.state.runs,
        registry=app.state.evidence,
        assets=app.state.assets,
    )
    logger.info(
        "融境智航服务已启动：engine_mode=%s model=%s sandbox_mode=%s",
        "sandbox" if app.state.llm.is_sandbox else "real",
        app.state.llm.model,
        app.state.llm.is_sandbox,
    )
    try:
        yield
    finally:
        await app.state.llm.aclose()


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
    "融境智航——全球跨境 OPC 智能决策与执行平台：为跨境一人公司提供可审计、可追溯、可复现的五 Agent 决策与执行工作台。"
    ),
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _basic_auth_ok(header: str, username: str, password: str) -> bool:
    scheme, _, encoded = str(header or "").partition(" ")
    if scheme.lower() != "basic" or not encoded:
        return False
    try:
        decoded = base64.b64decode(encoded.strip(), validate=True).decode("utf-8")
    except Exception:  # noqa: BLE001 - 非法认证头直接视为未认证
        return False
    supplied_user, sep, supplied_pass = decoded.partition(":")
    if not sep:
        return False
    return bool(
        secrets.compare_digest(supplied_user, username)
        and secrets.compare_digest(supplied_pass, password)
    )


@app.middleware("http")
async def optional_access_guard(request: Request, call_next):
    """可选访问口令：默认关闭；配置 APP_ACCESS_PASSWORD 后全站 Basic Auth。

    `/api/health` 保持公开，供容器/平台健康检查；其余页面、管理接口和 API
    需要 `用户名:口令`。浏览器访问首页时会弹出原生 Basic 登录框，
    同源 fetch/表单请求会自动复用凭据。
    """

    cfg = getattr(request.app.state, "settings", settings)
    if not cfg.access_enabled or request.url.path == "/api/health":
        return await call_next(request)
    if _basic_auth_ok(request.headers.get("authorization", ""), cfg.access_username, cfg.access_password):
        return await call_next(request)
    headers = {"WWW-Authenticate": 'Basic realm="OFO Demo", charset="UTF-8"'}
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"detail": "需要访问口令（HTTP Basic）；未配置 APP_ACCESS_PASSWORD 时默认免登录。"},
            status_code=401,
            headers=headers,
        )
    return Response(
        "<!doctype html><html lang=\"zh-CN\"><meta charset=\"utf-8\"><title>需要访问口令</title>"
        "<body style=\"font-family:system-ui;padding:40px;background:#0b1f17;color:#f8f1e4\">"
        "<h1>融境智航——全球跨境 OPC 智能决策与执行平台</h1><p>需要访问口令</p>"
        "<p>本演示已启用可选访问口令。请刷新页面并输入 HTTP Basic 用户名与口令；未配置 <code>APP_ACCESS_PASSWORD</code> 时默认免登录。</p>"
        "</body></html>",
        status_code=401,
        media_type="text/html; charset=utf-8",
        headers=headers,
    )


def _encode_sse(event_name: str, payload: Any) -> str:
    if isinstance(payload, BaseModel):
        data = payload.model_dump(mode="json")
    else:
        data = payload
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event_name}\ndata: {encoded}\n\n"


@app.get("/api/health", tags=["system"], summary="系统健康状态与运行模式")
async def health(request: Request) -> dict[str, Any]:
    config: Settings = request.app.state.settings
    llm: LLMClient = request.app.state.llm
    memory: LongTermMemory = request.app.state.memory
    leads: LeadStore = request.app.state.leads
    assets: AssetStore = request.app.state.assets
    registry = build_tool_registry()
    if llm.is_sandbox:
        engine_mode = "sandbox"
    elif llm.circuit_open:
        engine_mode = "sandbox_fallback"
    else:
        engine_mode = "real"
    return {
        "status": "ok",
        "service": config.app_name,
        "version": config.app_version,
        "sandbox_mode": llm.is_sandbox,
        "sandbox_reason": config.sandbox_reason,
        "engine_mode": engine_mode,
        "llm": {
            "configured": bool(config.llm_api_key.strip()),
            "model": llm.model,
            "base_url": config.llm_base_url,
            "circuit_open": llm.circuit_open,
            "structured_json": True,
            "streaming": True,
        },
        "capabilities": {
            "deterministic_tools": registry.names(),
            "sse": True,
            "agents": [
                "market_radar",
                "localization_studio",
                "compliance_critic",
                "inquiry_closer",
                "memory_strategist",
            ],
            "critic_revision_loop": True,
            "debate_reject_and_revise": True,
            "quantity_tiers": [100, 500, 1000],
            "bilingual_quote_email": True,
            "hitl_pause": True,
            "auth_required": config.access_enabled,
            "lead_capture": True,
            "asset_upload": True,
            "platform_ad_gate": True,
            "long_term_memory": True,
        },
        "tools": [
            {
                "name": item["name"],
                "display_name": item["display_name"],
                "description": item["description"],
            }
            for item in registry.describe()
        ],
        "supported_countries": list(SUPPORTED_COUNTRIES),
        "categories": list(CATEGORIES),
        "memory": memory.stats(),
        "leads": leads.stats(),
        "assets": assets.stats(),
        "auth_required": config.access_enabled,
        "access_mode": "basic_all" if config.access_enabled else "none",
        "timestamp": utc_now().isoformat(timespec="seconds"),
    }


@app.get(
    "/api/memory",
    tags=["memory"],
    summary="查看当前 OPC 长期记忆库",
    response_model=MemorySnapshot,
)
async def get_memory(request: Request) -> dict[str, Any]:
    memory: LongTermMemory = request.app.state.memory
    return memory.snapshot()


@app.post(
    "/api/memory/reset",
    tags=["memory"],
    summary="将长期记忆重置为初始演示种子（录屏 / 评审前一键恢复初始状态）",
    response_model=MemoryResetResult,
)
async def reset_memory(request: Request) -> MemoryResetResult:
    memory: LongTermMemory = request.app.state.memory
    snapshot = memory.reset_to_seed()
    stats = memory.stats()
    counts = {
        "interaction_history": int(stats.get("interaction_history") or 0),
        "pitfalls": int(stats.get("pitfalls") or 0),
        "winning_strategies": int(stats.get("winning_strategies") or 0),
        "priority_markets": int(stats.get("priority_markets") or 0),
    }
    message = (
        f"演示记忆已重置：历史 {counts['interaction_history']} 条 · "
        f"踩坑 {counts['pitfalls']} 条 · 策略 {counts['winning_strategies']} 条"
    )
    logger.info("长期记忆重置完成：%s", message)
    return MemoryResetResult(
        status="reset",
        message=message,
        reset_at=utc_now(),
        counts=counts,
        snapshot=MemorySnapshot.model_validate(snapshot),
    )


# ===========================================================================
# Step 9 · evidence / approvals / scheduler observability / task versions
# ===========================================================================
@app.get("/api/evidence", tags=["evidence"], summary="全局证据登记表（含来源、有效期与可信状态）")
async def list_evidence(
    request: Request,
    kind: str | None = None,
    country: str | None = None,
    query: str | None = None,
    include_expired: bool = True,
    limit: int = 100,
) -> dict[str, Any]:
    registry: EvidenceRegistry = request.app.state.evidence
    return registry.list(
        kind=kind,
        country=country,
        query=query,
        include_expired=include_expired,
        limit=limit,
    )


@app.get("/api/evidence/{evidence_id}", tags=["evidence"], summary="单条证据详情")
async def get_evidence(evidence_id: str, request: Request) -> dict[str, Any]:
    registry: EvidenceRegistry = request.app.state.evidence
    item = registry.get(evidence_id)
    if item is None:
        raise HTTPException(status_code=404, detail="证据不存在")
    return item


@app.get("/api/approvals", tags=["approvals"], summary="人工审批中心列表（可按运行 / 状态筛选）")
async def list_approvals(
    request: Request,
    run_id: str | None = None,
    status: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    store: ApprovalStore = request.app.state.approvals
    return store.list(run_id=run_id, status=status, limit=limit)


@app.post("/api/approvals/{approval_id}/decision", tags=["approvals"], summary="人工审批：通过或驳回，并留存记录")
async def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    request: Request,
) -> dict[str, Any]:
    store: ApprovalStore = request.app.state.approvals
    memory: LongTermMemory = request.app.state.memory
    try:
        approval = store.decide(
            approval_id,
            decision=payload.decision,
            reviewer=payload.reviewer,
            note=payload.note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="审批记录不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    memory_action: str | None = None
    if approval.get("action") == "memory_delete" and approval.get("status") == "approved":
        meta = approval.get("metadata") or {}
        try:
            deleted = memory.delete_item(str(meta.get("section") or ""), str(meta.get("item_id") or ""))
            memory_action = "deleted" if deleted else "not_found"
        except Exception as exc:  # noqa: BLE001
            logger.exception("审批通过后删除记忆失败：%s", exc)
            memory_action = "delete_failed"
    return {"approval": approval, "memory_action": memory_action}


@app.post("/api/memory/delete-request", tags=["memory"], summary="重要记忆删除：先提交人工审批，不直接删除")
async def request_memory_delete(payload: MemoryDeleteRequest, request: Request) -> dict[str, Any]:
    memory: LongTermMemory = request.app.state.memory
    store: ApprovalStore = request.app.state.approvals
    item = memory.find_item(payload.section, payload.item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="记忆条目不存在")
    records = store.add_many(
        [
            {
                "run_id": None,
                "action": "memory_delete",
                "target_id": f"{payload.section}:{payload.item_id}",
                "title": "重要记忆删除需人工审批",
                "reason": payload.reason or f"申请删除 {payload.section}/{payload.item_id}（{str(item.get('lesson') or '')[:60]}）",
                "risk_level": "high",
                "blocking": True,
                "evidence_refs": [],
                "metadata": {"section": payload.section, "item_id": payload.item_id, "lesson_preview": str(item.get("lesson") or "")[:120]},
                "product_name": None,
                "target_country": None,
            }
        ]
    )
    return {"status": "pending_approval", "approval": records[0], "message": "已提交人工审批；审批通过后才会删除该记忆。"}


@app.patch("/api/memory/items/{section}/{item_id}", tags=["memory"], summary="编辑 / 归档一条记忆（保留来源与编辑时间）")
async def patch_memory_item(
    section: str,
    item_id: str,
    payload: MemoryItemPatch,
    request: Request,
) -> dict[str, Any]:
    memory: LongTermMemory = request.app.state.memory
    try:
        updated = memory.update_item(section, item_id, payload.model_dump(exclude_unset=True))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="记忆条目不存在") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"status": "updated", "item": updated, "snapshot": memory.snapshot()}


@app.get("/api/runs", tags=["scheduler"], summary="运行审计列表（调度中心）")
async def list_runs(request: Request, limit: int = 30) -> dict[str, Any]:
    store: RunStore = request.app.state.runs
    return store.list(limit=limit)


@app.get("/api/runs/{run_id}", tags=["scheduler"], summary="单次运行的任务依赖、执行记录与放行门禁")
async def get_run(run_id: str, request: Request) -> dict[str, Any]:
    store: RunStore = request.app.state.runs
    run = store.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="运行记录不存在")
    return run


@app.post("/api/runs/{run_id}/release", tags=["approvals"], summary="本地放行检查（不连接外部发布/邮件平台）")
async def release_run(run_id: str, request: Request) -> dict[str, Any]:
    runs: RunStore = request.app.state.runs
    approvals_store: ApprovalStore = request.app.state.approvals
    run = runs.get(run_id)
    records = approvals_store.list(run_id=run_id, limit=500).get("approvals") or []
    code, payload = build_release_decision(run, records)
    if code == 200 and payload.get("status") == "released_local":
        return payload
    if code == 200 and payload.get("status") == "ready":
        updated = runs.update_release(
            run_id,
            status="released_local",
            approval_id="all_blocking_approved",
            note="本地放行检查通过；未连接外部发布、广告或邮件平台。",
        )
        fresh_gate = release_gate_for(records, str((run or {}).get("status") or ""))
        if updated is not None:
            updated["release_gate"] = fresh_gate
            updated["release_status"] = "released_local"
            runs.record(updated)
            updated = runs.get(run_id) or updated
        payload = {
            "status": "released_local",
            "run_id": run_id,
            "external_publish": False,
            "message": "所有阻断性审批已通过；已完成本地放行检查。本系统未连接外部发布/广告/邮件平台。",
            "release_gate": fresh_gate,
        }
        return payload
    if code != 200:
        raise HTTPException(status_code=code, detail=payload)
    return payload


@app.get("/api/tasks", tags=["tasks"], summary="任务版本列表（任务与素材页）")
async def list_tasks(request: Request, name: str | None = None, limit: int = 40) -> dict[str, Any]:
    store: TaskStore = request.app.state.tasks
    return store.list(name=name, limit=limit)


@app.post("/api/tasks", tags=["tasks"], summary="保存任务 / 创建任务版本快照")
async def save_task(payload: TaskSaveRequest, request: Request) -> dict[str, Any]:
    store: TaskStore = request.app.state.tasks
    snapshot = payload.snapshot if isinstance(payload.snapshot, dict) else {}
    record = store.add(
        name=(payload.name.strip() or "未命名任务")[:120],
        snapshot=json.loads(json.dumps(snapshot, ensure_ascii=False)),
        note=payload.note,
    )
    return {"status": "saved", "task": record, "message": f"任务版本 {record.get('version')} 已保存"}


@app.delete("/api/tasks/{task_id}", tags=["tasks"], summary="删除一个任务版本")
async def delete_task(task_id: str, request: Request) -> dict[str, Any]:
    store: TaskStore = request.app.state.tasks
    if not store.delete(task_id):
        raise HTTPException(status_code=404, detail="任务版本不存在")
    return {"status": "deleted", "id": task_id}


@app.post(
    "/api/leads",
    tags=["leads"],
    summary="保存独立站询盘表单提交的线索（本地 JSON，原子写入）",
    response_model=LeadCreateResult,
)
async def create_lead(payload: LeadCreate, request: Request) -> LeadCreateResult:
    store: LeadStore = request.app.state.leads
    try:
        record = store.add(payload.model_dump())
    except Exception as exc:  # noqa: BLE001 - 存储失败要明确返回，不能假装保存成功
        logger.exception("线索写入失败")
        raise HTTPException(status_code=500, detail="线索写入失败，请稍后重试") from exc
    logger.info("线索已保存：%s", record.get("id"))
    return LeadCreateResult(
        message=f"线索已保存：{record.get('name', '')} · 编号 {record.get('id', '')}",
        lead=LeadRecord.model_validate(record),
    )


@app.get(
    "/api/leads",
    tags=["leads"],
    summary="查看工作台收到的线索 / 询盘",
    response_model=LeadListResponse,
)
async def list_leads(request: Request) -> LeadListResponse:
    store: LeadStore = request.app.state.leads
    snapshot = store.snapshot()
    return LeadListResponse(
        count=len(snapshot.get("leads") or []),
        leads=[LeadRecord.model_validate(item) for item in (snapshot.get("leads") or [])],
        updated_at=snapshot.get("updated_at"),
    )


@app.post(
    "/api/assets",
    tags=["assets"],
    summary="上传品牌 Logo / 产品实拍图（PNG/JPEG/WebP，base64，本地存储）",
    response_model=AssetRecord,
)
async def upload_asset(payload: AssetCreate, request: Request) -> AssetRecord:
    store: AssetStore = request.app.state.assets
    try:
        record = store.add(
            kind=payload.kind,
            filename=payload.filename,
            mime=payload.mime,
            data_base64=payload.data_base64,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.exception("素材保存失败")
        raise HTTPException(status_code=500, detail="素材保存失败，请稍后重试") from exc
    logger.info("素材已保存：%s（%s）", record.get("id"), record.get("kind"))
    return AssetRecord.model_validate(record)


@app.get(
    "/api/assets",
    tags=["assets"],
    summary="查看已上传的品牌 / 产品素材",
    response_model=AssetListResponse,
)
async def list_assets(request: Request) -> AssetListResponse:
    store: AssetStore = request.app.state.assets
    snapshot = store.snapshot()
    return AssetListResponse(
        count=len(snapshot.get("assets") or []),
        assets=[AssetRecord.model_validate(item) for item in (snapshot.get("assets") or [])],
        updated_at=snapshot.get("updated_at"),
    )


@app.get(
    "/api/assets/{asset_id}",
    tags=["assets"],
    summary="读取已上传的品牌 / 产品图片（仅受支持的位图；nosniff）",
    response_class=FileResponse,
)
async def read_asset(asset_id: str, request: Request) -> FileResponse:
    store: AssetStore = request.app.state.assets
    found = store.get(asset_id)
    if found is None:
        raise HTTPException(status_code=404, detail="素材不存在")
    record, path = found
    return FileResponse(
        path,
        media_type=str(record.get("mime") or "application/octet-stream"),
        filename=str(record.get("filename") or "image"),
        content_disposition_type="inline",
        headers={
            "Cache-Control": "public, max-age=31536000, immutable",
            "X-Content-Type-Options": "nosniff",
        },
    )


@app.post(
    "/api/workflow/stream",
    tags=["workflow"],
    summary="运行五 Agent 多智能体首单工作流（SSE，含合规辩论闭环）",
    response_class=StreamingResponse,
)
async def stream_workflow(payload: WorkflowRequest, request: Request) -> StreamingResponse:
    config: Settings = request.app.state.settings
    orchestrator: Orchestrator = request.app.state.orchestrator

    async def event_generator() -> AsyncIterator[str]:
        try:
            async for event_name, data in orchestrator.stream_workflow(payload):
                yield _encode_sse(event_name, data)
                if event_name in {"agent_event", "artifact"} and config.event_delay_ms > 0:
                    await asyncio.sleep(config.event_delay_ms / 1000.0)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - SSE 已经返回 200，异常只能通过事件收尾
            logger.exception("SSE 事件流异常终止")
            yield _encode_sse(
                "error",
                {"message": "流式响应异常终止", "error_type": "internal_error"},
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


if FRONTEND_DIR.exists():
    # 将 / 挂载为静态前端；API 路由先注册，优先级高于静态挂载。
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:  # pragma: no cover - 仓库中应始终存在 frontend/index.html
    @app.get("/", include_in_schema=False)
    async def frontend_missing() -> dict[str, str]:
        return {
            "message": "frontend/index.html 尚未创建",
            "docs": "/docs",
            "health": "/api/health",
        }


if __name__ == "__main__":  # pragma: no cover
    import uvicorn

    runtime_settings = get_settings()
    uvicorn.run(
        "backend.main:app",
        host=runtime_settings.app_host,
        port=runtime_settings.app_port,
        reload=runtime_settings.debug,
    )
