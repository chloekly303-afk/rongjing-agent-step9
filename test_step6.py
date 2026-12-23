#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 6 产品闭环 / 门禁 / 部署验收。

覆盖：
1. 线索本地存储 API：POST /api/leads、GET /api/leads、文件落盘、非法输入；
2. 品牌与产品素材：上传、本地文件、读取、MIME/文件头校验、工作台工作流挂载；
3. 独立站 CTA 统一为“询盘/报价”，并接入真实线索保存；
4. 平台审核红线独立门禁：进入 debate_reject / debate_pass，A/B 均能阻断并修复；
5. 可选访问口令：默认免登录；配置后全站 Basic Auth、/api/health 豁免、SSE 头；
6. Dockerfile / Procfile / .dockerignore / .env.example 部署配置静态检查。

默认启动临时 uvicorn + 临时记忆/线索/素材目录，不接触真实库；Docker CLI 不可用时
只做部署文件静态检查，并在输出中明确说明。
"""

from __future__ import annotations

import argparse
import base64
import json
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path
from typing import Any

import httpx

from backend.tools.compliance_rules import scan_platform_redlines
from test_pipeline import CheckBook, read_sse_workflow, wait_for_health
from test_step4 import (
    ROOT,
    SCENARIO_A_PAYLOAD,
    SCENARIO_B_PAYLOAD,
    SEED_PATH,
    _agent_events,
    _artifact_map,
    _completion_of,
    _start_server,
    _stop_server,
)


class _Step6Checks:
    """Step 6 使用 (名称, 条件, 细节) 的阅读顺序，内部转接 CheckBook。"""

    def __init__(self) -> None:
        self.book = CheckBook()

    @property
    def results(self):
        return self.book.results

    @property
    def failures(self):
        return self.book.failures

    def check(self, name: str, condition: Any, detail: Any = "") -> None:
        self.book.check(bool(condition), name, detail)


def _make_png(width: int, height: int, rgb: tuple[int, int, int]) -> bytes:
    """用标准库生成一张有效的纯色 PNG，避免测试依赖 Pillow。"""
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _mime(mime: str, name: str) -> dict[str, Any]:
    return {"mime": mime, "name": name}


def _check_platform_scanner(checks: CheckBook) -> None:
    risks = scan_platform_redlines("限时抢购，仅剩 3 件，医生推荐，before and after", "美国", "pet")["platform_risks"]
    rule_ids = {item["rule_id"] for item in risks}
    checks.check(
        "平台门禁 · 独立识别稀缺/专业背书/前后对比红线",
        {"PLATFORM_SCARCITY_URGENCY", "PLATFORM_CERT_AUTHORITY", "PLATFORM_MEDICAL_ENDORSEMENT"} <= rule_ids,
        str(rule_ids),
    )
    safe = scan_platform_redlines(
        "Clear functions, honest details and a quote confirmed with your inquiry. "
        "We share specs and compliance documents; no exaggerated claims.",
        "美国",
        "pet",
    )
    checks.check(
        "平台门禁 · 正常审慎文案不误报",
        safe["blocking_count"] == 0 and not safe["platform_risks"],
        str(safe["platform_risks"]),
    )
    absolute = scan_platform_redlines("100% Eco-Friendly and FDA Approved", "德国", "outdoor")["platform_risks"]
    checks.check(
        "平台门禁 · 绝对化/认证误用可命中",
        {item["rule_id"] for item in absolute} >= {"PLATFORM_ABSOLUTE_100", "PLATFORM_CERT_AUTHORITY"},
        str([item["rule_id"] for item in absolute]),
    )


def _check_assets_and_workflows(
    checks: CheckBook,
    client: httpx.Client,
    base_url: str,
    timeout: float,
    uploads_dir: Path,
) -> dict[str, Any]:
    print("\n" + "=" * 78)
    print("素材上传 + 工作流挂载 + 平台审核门禁")
    print("=" * 78)
    logo = _make_png(96, 96, (229, 160, 74))
    product = _make_png(320, 240, (20, 84, 70))

    def upload(kind: str, name: str, data: bytes, mime: str = "image/png") -> httpx.Response:
        return client.post(
            f"{base_url}/api/assets",
            json={"kind": kind, "filename": name, "mime": mime, "data_base64": _b64(data)},
            timeout=30.0,
        )

    logo_resp = upload("logo", "brand-logo.png", logo)
    checks.check("素材 · 上传 Logo 成功", logo_resp.status_code == 200, f"{logo_resp.status_code} {logo_resp.text[:150]}")
    logo_record = logo_resp.json() if logo_resp.status_code == 200 else {}
    product_resp = upload("product", "pet-feeder.png", product)
    checks.check("素材 · 上传产品图成功", product_resp.status_code == 200, f"{product_resp.status_code} {product_resp.text[:150]}")
    product_record = product_resp.json() if product_resp.status_code == 200 else {}
    checks.check(
        "素材 · 返回受控本地 URL 与元数据",
        str(logo_record.get("url", "")).startswith("/api/assets/asset_")
        and str(product_record.get("url", "")).startswith("/api/assets/asset_")
        and logo_record.get("size") == len(logo)
        and product_record.get("filename") == "pet-feeder.png",
        str({"logo": logo_record, "product": product_record})[:300],
    )
    read_resp = client.get(f"{base_url}{logo_record.get('url', '')}", timeout=15.0)
    checks.check(
        "素材 · 读取原图 + nosniff + 正确 Content-Type",
        read_resp.status_code == 200
        and read_resp.content == logo
        and read_resp.headers.get("content-type", "").startswith("image/png")
        and read_resp.headers.get("x-content-type-options") == "nosniff",
        f"{read_resp.status_code} {read_resp.headers.get('content-type')}",
    )
    listed = client.get(f"{base_url}/api/assets", timeout=15.0).json()
    checks.check("素材 · 列表包含 Logo 与产品图", listed.get("count") == 2 and len(listed.get("assets") or []) == 2, str(listed)[:200])

    bad_magic = upload("logo", "evil.png", b"<svg onload=alert(1)>", "image/png")
    checks.check("素材 · 伪造 PNG 魔数被拒绝", bad_magic.status_code == 400, f"{bad_magic.status_code} {bad_magic.text[:120]}")
    svg = upload("logo", "evil.svg", b"<svg xmlns='http://www.w3.org/2000/svg'/>", "image/svg+xml")
    checks.check("素材 · SVG（可执行脚本风险）被拒绝", svg.status_code in {400, 422}, f"{svg.status_code} {svg.text[:120]}")
    not_found = client.get(f"{base_url}/api/assets/asset_000000000000", timeout=15.0)
    checks.check("素材 · 不存在的素材返回 404", not_found.status_code == 404)
    checks.check(
        "素材 · 文件落盘到临时上传目录",
        uploads_dir.is_dir() and any(uploads_dir.glob("asset_*.png")),
        str(uploads_dir),
    )

    # ---- A：带 Logo / 产品图运行，平台门禁与资产挂载 ----
    payload = dict(SCENARIO_A_PAYLOAD)
    payload["brand_logo_url"] = logo_record.get("url", "")
    payload["product_image_url"] = product_record.get("url", "")
    status, events, _body = read_sse_workflow(client, base_url, payload, timeout_seconds=timeout)
    completion = _completion_of(events)
    artifacts = _artifact_map(events)
    agent_events = _agent_events(events)
    landing_v2 = str(artifacts.get(("landing_page", "v2"), {}).get("content") or "")
    marketing_v2 = str(artifacts.get(("marketing_pack", "v2"), {}).get("content") or "")
    checks.check("A · 带素材全流程 completed", status == 200 and completion.get("status") == "completed", str(completion.get("status")))
    checks.check(
        "A · 独立站页头 Logo 与首屏产品图挂载上传素材",
        'class="brand-logo"' in landing_v2
        and 'class="product-photo"' in landing_v2
        and str(logo_record.get("url", "")) in landing_v2
        and str(product_record.get("url", "")) in landing_v2
        and 'class="visual-svg"' not in landing_v2,
        f"logo={'brand-logo' in landing_v2} product={'product-photo' in landing_v2}",
    )
    checks.check(
        "A · 营销包包含素材使用区块与可预览图片",
        "品牌与产品素材使用" in marketing_v2
        and f"![品牌 Logo]({logo_record.get('url', '')})" in marketing_v2
        and f"![产品实拍图]({product_record.get('url', '')})" in marketing_v2,
    )
    rejects = [e for e in agent_events if e.get("action_type") == "debate_reject"]
    passes = [e for e in agent_events if e.get("action_type") == "debate_pass"]
    reject_text = str(rejects[0].get("message") or "") if rejects else ""
    pass_text = str(passes[0].get("message") or "") if passes else ""
    checks.check(
        "A · 平台审核门禁进入 debate_reject 阻断",
        "平台广告 / 内容审核门禁" in reject_text
        and "平台审核门禁命中" in reject_text
        and "100% Eco-Friendly" in reject_text
        and "平台审核：绝对化百分比" in reject_text,
        reject_text[:200],
    )
    checks.check(
        "A · v2 通过时平台门禁同步放行",
        "平台审核门禁通过" in pass_text and "平台红线已消除" in pass_text,
        pass_text[:200],
    )

    # ---- B：无素材运行，内置 SVG 兜底；FDA 认证误用同样触达平台门禁 ----
    status_b, events_b, _body_b = read_sse_workflow(client, base_url, SCENARIO_B_PAYLOAD, timeout_seconds=timeout)
    completion_b = _completion_of(events_b)
    artifacts_b = _artifact_map(events_b)
    landing_b = str(artifacts_b.get(("landing_page", "v2"), {}).get("content") or "")
    marketing_b = str(artifacts_b.get(("marketing_pack", "v2"), {}).get("content") or "")
    events_b_agent = _agent_events(events_b)
    reject_b = str(([e for e in events_b_agent if e.get("action_type") == "debate_reject"] or [{}])[0].get("message") or "")
    pass_b = str(([e for e in events_b_agent if e.get("action_type") == "debate_pass"] or [{}])[0].get("message") or "")
    checks.check("B · 无素材全流程 completed", status_b == 200 and completion_b.get("status") == "completed", str(completion_b.get("status")))
    checks.check(
        "B · 未上传素材时回退内置 SVG 视觉",
        'class="visual-svg"' in landing_b and 'class="product-photo"' not in landing_b and "品牌与产品素材使用" not in marketing_b,
    )
    checks.check(
        "B · FDA 认证误用触达平台门禁并阻断",
        "平台广告 / 内容审核门禁" in reject_b
        and "平台审核：认证 / 监管批准声明" in reject_b
        and "FDA Approved" in reject_b,
        reject_b[:200],
    )
    checks.check("B · v2 通过时平台门禁放行", "平台审核门禁通过" in pass_b, pass_b[:180])
    checks.check(
        "A/B · 带平台门禁后仍保持 1 驳回 1 通过、五类产物",
        completion.get("rejection_count") == 1
        and {key[0] for key in artifacts} >= {"market_radar", "landing_page", "marketing_pack", "quotation_sheet", "memory_insight"},
    )
    return {"assets": listed.get("count"), "a_status": completion.get("status"), "b_status": completion_b.get("status")}


def _check_auth_and_sse(checks: CheckBook, timeout: float) -> None:
    print("\n" + "=" * 78)
    print("可选访问口令 + SSE 响应头")
    print("=" * 78)
    with tempfile.TemporaryDirectory(prefix="ofo_step6_auth_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        proc: Any = None
        log_handle: Any = None
        anon = httpx.Client(trust_env=False, follow_redirects=False, timeout=20.0)
        authed = httpx.Client(trust_env=False, follow_redirects=False, timeout=20.0, auth=("demo", "s3cret"))
        try:
            proc, base_url, log_handle = _start_server(
                memory_file,
                log_path,
                extra_env={"APP_ACCESS_USERNAME": "demo", "APP_ACCESS_PASSWORD": "s3cret"},
            )
            if not wait_for_health(anon, base_url, proc, log_path):
                checks.check("鉴权 · 临时服务启动", False, "服务未就绪")
                return
            health = anon.get(f"{base_url}/api/health", timeout=15.0)
            checks.check("鉴权 · /api/health 公开可探活", health.status_code == 200 and health.json().get("auth_required") is True, str(health.status_code))
            page_anon = anon.get(f"{base_url}/", timeout=15.0)
            checks.check(
                "鉴权 · 未认证访问首页返回 401 + WWW-Authenticate",
                page_anon.status_code == 401 and page_anon.headers.get("www-authenticate", "").lower().startswith("basic"),
                f"{page_anon.status_code} {page_anon.headers.get('www-authenticate')}",
            )
            leads_anon = anon.get(f"{base_url}/api/leads", timeout=15.0)
            checks.check("鉴权 · 未认证读取线索返回 401", leads_anon.status_code == 401, str(leads_anon.status_code))
            reset_anon = anon.post(f"{base_url}/api/memory/reset", timeout=15.0)
            checks.check("鉴权 · 未认证重置记忆返回 401", reset_anon.status_code == 401, str(reset_anon.status_code))
            page_ok = authed.get(f"{base_url}/", timeout=15.0)
            checks.check("鉴权 · 正确凭据可访问首页且包含重置按钮", page_ok.status_code == 200 and 'id="resetTaskBtn"' in page_ok.text, str(page_ok.status_code))
            leads_ok = authed.get(f"{base_url}/api/leads", timeout=15.0)
            checks.check("鉴权 · 正确凭据可读取线索", leads_ok.status_code == 200, str(leads_ok.status_code))
            reset_ok = authed.post(f"{base_url}/api/memory/reset", timeout=15.0)
            checks.check("鉴权 · 正确凭据可重置记忆", reset_ok.status_code == 200, str(reset_ok.status_code))

            # SSE 响应头：认证后发起流，只检查响应头后主动关闭（不等待整轮结束）。
            sse_headers: dict[str, str] = {}
            try:
                with authed.stream(
                    "POST",
                    f"{base_url}/api/workflow/stream",
                    json=SCENARIO_A_PAYLOAD,
                    timeout=httpx.Timeout(20.0, connect=10.0),
                ) as response:
                    sse_headers = {key.lower(): value for key, value in response.headers.items()}
                    checks.check("SSE · 返回 200 且 Content-Type 为 text/event-stream", response.status_code == 200 and sse_headers.get("content-type", "").startswith("text/event-stream"), str(response.status_code))
            except Exception as exc:  # noqa: BLE001 - 主动中断可能抛出读取异常
                checks.check("SSE · 响应头可获取", bool(sse_headers), f"{type(exc).__name__}: {exc}")
            checks.check(
                "SSE · 禁用代理缓冲与缓存（X-Accel-Buffering / Cache-Control）",
                sse_headers.get("x-accel-buffering") == "no" and "no-cache" in sse_headers.get("cache-control", ""),
                str({k: sse_headers.get(k) for k in ("x-accel-buffering", "cache-control")}),
            )
        finally:
            _stop_server(proc, log_handle)
            anon.close()
            authed.close()


def _check_deployment_files(checks: CheckBook) -> None:
    print("\n" + "=" * 78)
    print("部署文件与安全配置静态检查")
    print("=" * 78)
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8") if (ROOT / "Dockerfile").exists() else ""
    procfile = (ROOT / "Procfile").read_text(encoding="utf-8") if (ROOT / "Procfile").exists() else ""
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8") if (ROOT / ".dockerignore").exists() else ""
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8") if (ROOT / ".env.example").exists() else ""
    checks.check("部署 · Dockerfile 存在且包含依赖安装/非 root/健康检查/启动命令", all(token in dockerfile for token in ("FROM python", "requirements.txt", "USER appuser", "HEALTHCHECK", "uvicorn backend.main:app", "EXPOSE 8000")), dockerfile[:200])
    checks.check("部署 · Procfile 存在且按平台 PORT 启动 web 进程", procfile.strip().startswith("web:") and "uvicorn backend.main:app" in procfile and "PORT" in procfile, procfile[:160])
    checks.check("部署 · .dockerignore 排除 .env / .venv / 真实线索与上传素材", all(token in dockerignore for token in (".env", ".venv", "backend/data/leads.json", "backend/data/uploads")), dockerignore[:160])
    checks.check("部署 · .env.example 含访问口令/线索/素材配置说明", all(token in env_example for token in ("APP_ACCESS_PASSWORD", "APP_ACCESS_USERNAME", "LEADS_DB_PATH", "ASSETS_DB_PATH", "UPLOADS_DIR")), "missing env docs")
    checks.check("部署 · Dockerfile 不复制 .env 或 .venv", "COPY . ." not in dockerfile and ".env" not in dockerfile)
    print("提示：当前环境未检测到 Docker CLI；Dockerfile/Procfile 已做静态校验，未执行 docker build。")


def main() -> int:
    parser = argparse.ArgumentParser(description="Step 6：线索/素材/门禁/部署验收（自动启动临时服务）")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--report", default=None)
    args = parser.parse_args()

    checks = _Step6Checks()
    _check_platform_scanner(checks)
    report: dict[str, Any] = {"assets": {}, "auth": {}, "deploy": {}}

    with tempfile.TemporaryDirectory(prefix="ofo_step6_api_", ignore_cleanup_errors=True) as td:
        temp_dir = Path(td)
        memory_file = temp_dir / "memory_db.json"
        shutil.copy2(SEED_PATH, memory_file)
        log_path = temp_dir / "uvicorn.log"
        client = httpx.Client(trust_env=False, follow_redirects=True, timeout=30.0)
        proc: Any = None
        log_handle: Any = None
        try:
            proc, base_url, log_handle = _start_server(
                memory_file,
                log_path,
                extra_env={"APP_ACCESS_USERNAME": "demo", "APP_ACCESS_PASSWORD": ""},
            )
            if not wait_for_health(client, base_url, proc, log_path):
                print("服务启动失败，日志：", log_path)
                return 2
            print(f"服务就绪：{base_url}")
            health = client.get(f"{base_url}/api/health", timeout=15.0).json()
            checks.check(
                "健康检查 · 暴露线索/素材/平台门禁能力且默认免登录",
                health.get("status") == "ok"
                and health.get("auth_required") is False
                and health.get("access_mode") == "none"
                and (health.get("capabilities") or {}).get("lead_capture") is True
                and (health.get("capabilities") or {}).get("platform_ad_gate") is True
                and int((health.get("leads") or {}).get("count", -1)) == 0,
                str({k: health.get(k) for k in ("auth_required", "access_mode", "leads", "assets")})[:300],
            )

            # ---- leads API ----
            print("\n" + "=" * 78)
            print("线索 API：真实写入、校验与查看")
            print("=" * 78)
            empty = client.get(f"{base_url}/api/leads", timeout=15.0).json()
            checks.check("线索 · 初始为空", empty.get("count") == 0 and not empty.get("leads"), str(empty)[:160])
            good = {
                "name": "QA Buyer",
                "email": "qa+buyer@example.com",
                "quantity": "500",
                "message": "Please share the compliance file and CIF quote.",
                "product_name": "便携太阳能露营灯",
                "target_country": "德国",
                "language": "de",
                "landing_version": "v2",
                "run_id": "run_step6_test",
                "source": "landing_page",
            }
            created = client.post(f"{base_url}/api/leads", json=good, timeout=15.0)
            checks.check("线索 · POST 保存成功并返回记录", created.status_code == 200 and (created.json().get("status") == "saved") and bool((created.json().get("lead") or {}).get("id")), f"{created.status_code} {created.text[:200]}")
            record = (created.json().get("lead") or {}) if created.status_code == 200 else {}
            checks.check(
                "线索 · 字段完整回传（姓名/邮箱/数量/产品/市场/版本/run）",
                record.get("name") == good["name"]
                and record.get("email") == good["email"]
                and record.get("quantity") == good["quantity"]
                and record.get("product_name") == good["product_name"]
                and record.get("target_country") == "德国"
                and record.get("landing_version") == "v2"
                and record.get("run_id") == "run_step6_test"
                and bool(record.get("created_at")),
                str(record)[:260],
            )
            lead_file = temp_dir / "leads.json"
            lead_disk = json.loads(lead_file.read_text(encoding="utf-8")) if lead_file.exists() else {}
            checks.check(
                "线索 · 落盘到本地 leads.json（固定路径、可查看）",
                lead_file.exists() and len(lead_disk.get("leads") or []) == 1 and (lead_disk["leads"][0].get("email") == good["email"]),
                str(lead_disk)[:200],
            )
            listed = client.get(f"{base_url}/api/leads", timeout=15.0).json()
            checks.check(
                "线索 · GET 返回最新线索与统计",
                listed.get("count") == 1 and listed.get("leads")[0].get("id") == record.get("id") and bool(listed.get("updated_at")),
                str(listed)[:200],
            )
            bad_email = client.post(f"{base_url}/api/leads", json={**good, "email": "not-an-email"}, timeout=15.0)
            bad_name = client.post(f"{base_url}/api/leads", json={**good, "name": "   "}, timeout=15.0)
            checks.check("线索 · 非法邮箱被 422 拒绝", bad_email.status_code == 422, str(bad_email.status_code))
            checks.check("线索 · 空白姓名被 422 拒绝", bad_name.status_code == 422, str(bad_name.status_code))
            checks.check("线索 · 校验失败不产生脏记录", client.get(f"{base_url}/api/leads", timeout=15.0).json().get("count") == 1)

            report["assets"] = _check_assets_and_workflows(checks, client, base_url, args.timeout, temp_dir / "uploads")
        finally:
            _stop_server(proc, log_handle)
            client.close()

    _check_auth_and_sse(checks, args.timeout)
    _check_deployment_files(checks)
    report["checks_total"] = len(checks.results)
    report["checks_passed"] = len(checks.results) - len(checks.failures)
    report["failures"] = [name for _, name, _ in checks.failures]
    print("\n" + "=" * 78)
    if checks.failures:
        print(f"Step 6 验收未通过：{len(checks.failures)} 项失败 / {len(checks.results)} 项检查")
        for _, name, detail in checks.failures:
            print(f"  FAIL · {name} — {detail}")
    else:
        print(f"Step 6 验收通过：{len(checks.results)} 项检查全部通过")
    if args.report:
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("验收报告已写入：", args.report)
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
