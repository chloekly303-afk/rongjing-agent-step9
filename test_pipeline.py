#!/usr/bin/env python
"""《融境智航——全球跨境 OPC 智能决策与执行平台》Step 2 端到端验收脚本。

默认行为：
1. 用当前 Python 启动一个本地 uvicorn（随机空闲端口）；
2. 使用项目真实长期记忆库 backend/data/memory_db.json（可用 --temp-memory 使用临时副本）；
3. 以 Step 2 验收用例“便携太阳能露营灯 · 成本 45 元 · 0.45 kg · 出海德国”调用 SSE；
4. 验证五个 Agent、工具调用、v1 合规驳回、v2 修复通过、100/500/1000 阶梯报价与长期记忆真实写入；
5. 打印五 Agent 关键日志摘要与验收结论，退出码 0 表示全部通过。

用法：
    .\\.venv\\Scripts\\python.exe test_pipeline.py            # 写入真实记忆库
    .\\.venv\\Scripts\\python.exe test_pipeline.py --temp-memory
    .\\.venv\\Scripts\\python.exe test_pipeline.py --base-url http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import codecs
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent
ACTUAL_MEMORY_PATH = ROOT / "backend" / "data" / "memory_db.json"
SEED_MEMORY_PATH = ROOT / "backend" / "data" / "memory_seed.json"
TEST_PAYLOAD = {
    "product_name": "便携太阳能露营灯",
    "product_desc": (
        "IPX4 防水，太阳能板充电，内置可充电电池，支持 USB-C 充电，三档亮度模式；"
        "轻巧便携，适合露营、徒步与应急备用。"
    ),
    "cost_cny": 45,
    "weight_kg": 0.45,
    "target_country": "德国",
    "target_channel": "独立站",
    "demo_mode": True,
}
EXPECTED_AGENTS = [
    "market_radar",
    "localization_studio",
    "compliance_critic",
    "inquiry_closer",
    "memory_strategist",
]
AGENT_LABELS = {
    "market_radar": "市场雷达",
    "localization_studio": "本地化工作室",
    "compliance_critic": "合规批判官",
    "inquiry_closer": "询盘成交官",
    "memory_strategist": "记忆复盘官",
}


@dataclass
class CheckBook:
    results: list[tuple[bool, str, str]] = field(default_factory=list)

    def check(self, ok: bool, name: str, detail: str = "") -> bool:
        self.results.append((bool(ok), name, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
        return bool(ok)

    @property
    def failures(self) -> list[tuple[bool, str, str]]:
        return [item for item in self.results if not item[0]]


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def wait_for_health(client: httpx.Client, base_url: str, proc: subprocess.Popen[Any] | None, log_path: Path) -> dict[str, Any] | None:
    deadline = time.time() + 45
    last_error = ""
    while time.time() < deadline:
        try:
            response = client.get(f"{base_url}/api/health", timeout=5.0)
            if response.status_code == 200:
                return response.json()
            last_error = f"HTTP {response.status_code}"
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
        if proc is not None and proc.poll() is not None:
            break
        time.sleep(0.5)
    print(f"服务健康检查失败：{last_error}")
    if log_path.exists():
        tail = log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        print("---- uvicorn 日志尾部 ----")
        print("\n".join(tail))
        print("-------------------------")
    return None


def parse_sse_block(block: str) -> dict[str, Any] | None:
    event_name = "message"
    data_lines: list[str] = []
    for line in block.split("\n"):
        if not line or line.startswith(":"):
            continue
        if line.startswith("event:"):
            event_name = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
    if not data_lines:
        return None
    raw = "\n".join(data_lines)
    try:
        data: Any = json.loads(raw)
    except json.JSONDecodeError:
        data = raw
    return {"event": event_name, "data": data}


def read_sse_workflow(
    client: httpx.Client,
    base_url: str,
    payload: dict[str, Any],
    *,
    timeout_seconds: float,
) -> tuple[int, list[dict[str, Any]], str]:
    events: list[dict[str, Any]] = []
    with client.stream(
        "POST",
        f"{base_url}/api/workflow/stream",
        json=payload,
        timeout=httpx.Timeout(timeout_seconds, connect=10.0),
    ) as response:
        if response.status_code != 200:
            body = response.read().decode("utf-8", errors="replace")
            return response.status_code, events, body
        decoder = codecs.getincrementaldecoder("utf-8")()
        buffer = ""
        for chunk in response.iter_bytes():
            buffer += decoder.decode(chunk)
            buffer = buffer.replace("\r\n", "\n")
            while "\n\n" in buffer:
                block, buffer = buffer.split("\n\n", 1)
                parsed = parse_sse_block(block)
                if parsed is not None:
                    events.append(parsed)
        buffer += decoder.decode(b"", final=True)
        buffer = buffer.replace("\r\n", "\n")
        for block in buffer.split("\n\n"):
            if block.strip():
                parsed = parse_sse_block(block)
                if parsed is not None:
                    events.append(parsed)
    return 200, events, ""


def is_sse_artifact(events: list[dict[str, Any]], kind: str, **fields: Any) -> list[dict[str, Any]]:
    found = []
    for event in events:
        if event.get("event") != kind or not isinstance(event.get("data"), dict):
            continue
        data = event["data"]
        if all(data.get(key) == value for key, value in fields.items()):
            found.append(data)
    return found


def latest_artifact(events: list[dict[str, Any]], artifact_id: str) -> dict[str, Any] | None:
    found = is_sse_artifact(events, "artifact", id=artifact_id)
    return found[-1] if found else None


def artifact_versions(events: list[dict[str, Any]], artifact_id: str) -> list[str]:
    return [item.get("version", "") for item in is_sse_artifact(events, "artifact", id=artifact_id)]


def _tool_summary(event: dict[str, Any]) -> str:
    data = event.get("data", {})
    detail = data.get("tool_detail") or {}
    name = detail.get("tool_name", "?")
    args = detail.get("arguments") or {}
    if name == "calculate_cross_border_quote":
        return (
            f"calculate_cross_border_quote(channel={args.get('target_channel')}, "
            f"tiers={args.get('quantity_tiers')}, margin={args.get('target_margin_rate')})"
        )
    if name == "scan_marketing_text":
        return (
            f"scan_marketing_text(chars={len(str(args.get('text') or ''))}, "
            f"country={args.get('target_country')}, product_context={len(str(args.get('product_context') or ''))} chars)"
        )
    if name == "lookup_compliance_rules":
        return f"lookup_compliance_rules(country={args.get('target_country')}, category={args.get('category')})"
    return name


def print_agent_log_summary(agent_events: list[dict[str, Any]], artifacts: list[dict[str, Any]], checks: CheckBook) -> None:
    print("\n" + "=" * 78)
    print("五 Agent 关键日志摘要")
    print("=" * 78)
    for agent_id in EXPECTED_AGENTS:
        label = AGENT_LABELS[agent_id]
        agent_tools = [
            event for event in agent_events
            if (event.get("data") or {}).get("agent_id") == agent_id
            and (event.get("data") or {}).get("action_type") == "tool_call"
        ]
        agent_notes = [
            event for event in agent_events
            if (event.get("data") or {}).get("agent_id") == agent_id
            and (event.get("data") or {}).get("action_type") in {"debate_reject", "debate_pass", "hitl_pause"}
        ]
        agent_artifacts = [
            artifact for artifact in artifacts
            if artifact.get("_agent_id") == agent_id
        ]
        print(f"\n[{label}] ({agent_id})")
        print(f"  tool_call × {len(agent_tools)}")
        for event in agent_tools:
            data = event["data"]
            detail = data.get("tool_detail") or {}
            print(f"    - {_tool_summary(event)} | success={detail.get('success')}")
        if agent_notes:
            for event in agent_notes:
                data = event["data"]
                print(f"  {data.get('action_type')}：")
                print("\n".join("    " + line for line in str(data.get("message", "")).splitlines()))
        if agent_artifacts:
            print("  artifacts：")
            for artifact in agent_artifacts:
                print(
                    f"    - {artifact.get('id')} {artifact.get('version')} "
                    f"({artifact.get('format')}, {len(str(artifact.get('content') or ''))} chars)"
                )
        if agent_id == "memory_strategist":
            memory_ready = [
                event for event in agent_events
                if (event.get("data") or {}).get("agent_id") == "memory_strategist"
                and (event.get("data") or {}).get("action_type") == "artifact_ready"
            ]
            for event in memory_ready:
                print("  memory_ready：" + str((event.get("data") or {}).get("message", "")))


def main() -> int:
    parser = argparse.ArgumentParser(description="《融境智航——全球跨境 OPC 智能决策与执行平台》Step 2 端到端验收脚本")
    parser.add_argument("--base-url", default=None, help="已有服务地址；不填则本脚本自行启动 uvicorn")
    parser.add_argument("--port", type=int, default=0, help="自行启动服务时使用的端口；默认随机空闲端口")
    parser.add_argument("--memory-path", default=None, help="自行启动服务时覆盖长期记忆文件路径；默认真实库")
    parser.add_argument("--temp-memory", action="store_true", help="使用临时记忆副本，不污染真实长期记忆库")
    parser.add_argument("--timeout", type=float, default=180.0, help="SSE 工作流超时秒数")
    parser.add_argument("--report", default=None, help="可选：把验收摘要写入 JSON 报告")
    args = parser.parse_args()

    checks = CheckBook()
    proc: subprocess.Popen[Any] | None = None
    log_handle: Any = None
    log_path: Path | None = None
    memory_file = Path(args.memory_path) if args.memory_path else ACTUAL_MEMORY_PATH

    if args.base_url is None and args.temp_memory:
        temp_file = Path(tempfile.mkdtemp(prefix="ofo_step2_memory_")) / "memory_db.json"
        # 干净环境可能没有运行时 memory_db.json：从 seed 初始化临时记忆，
        # 不在仓库里创建真实运行库；首次运行由 LongTermMemory 从 seed 正常加载。
        source_memory = ACTUAL_MEMORY_PATH if ACTUAL_MEMORY_PATH.exists() else SEED_MEMORY_PATH
        if source_memory.exists():
            shutil.copy2(source_memory, temp_file)
        else:
            temp_file.parent.mkdir(parents=True, exist_ok=True)
        memory_file = temp_file
    elif args.base_url is None and args.memory_path is None:
        memory_file = ACTUAL_MEMORY_PATH

    base_url = args.base_url.rstrip("/") if args.base_url else f"http://127.0.0.1:{args.port or free_port()}"
    log_path = Path(tempfile.gettempdir()) / f"ofo_step2_server_{abs(hash(base_url))}.log"

    client = httpx.Client(trust_env=False, follow_redirects=True)
    report: dict[str, Any] = {
        "base_url": base_url,
        "payload": TEST_PAYLOAD,
        "checks": [],
    }

    try:
        if args.base_url is None:
            env = os.environ.copy()
            env["MEMORY_DB_PATH"] = str(memory_file)
            env.setdefault("PYTHONUTF8", "1")
            log_handle = log_path.open("w", encoding="utf-8")
            cmd = [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                base_url.rsplit(":", 1)[-1],
            ]
            print(f"启动服务：{' '.join(cmd)}")
            print(f"长期记忆文件：{memory_file}")
            proc = subprocess.Popen(
                cmd,
                cwd=str(ROOT),
                env=env,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
            )

        print("等待 /api/health ...")
        health = wait_for_health(client, base_url, proc, log_path)
        if health is None:
            return 1

        checks.check(health.get("status") == "ok", "GET /api/health 返回 status=ok")
        checks.check(
            "阿联酋" in (health.get("supported_countries") or []),
            "支持国家已包含阿联酋",
            f"supported_countries={health.get('supported_countries')}",
        )
        checks.check(
            "calculate_cross_border_quote" in ((health.get("capabilities") or {}).get("deterministic_tools") or []),
            "health 暴露确定性报价工具",
        )
        checks.check(
            (health.get("capabilities") or {}).get("quantity_tiers") == [100, 500, 1000],
            "health 声明 100/500/1000 阶梯报价能力",
        )
        print(
            f"health：engine_mode={health.get('engine_mode')}，version={health.get('version')}，"
            f"memory={health.get('memory')}"
        )

        before_memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
        before_history = before_memory.get("interaction_history") or []
        before_stats = health.get("memory") or {}
        storage_path = Path(str(before_stats.get("storage_path") or memory_file))
        if not storage_path.exists():
            storage_path = memory_file
        report["memory_before"] = {
            "count": len(before_history),
            "pitfalls": before_stats.get("pitfalls"),
            "winning_strategies": before_stats.get("winning_strategies"),
            "storage_path": str(storage_path),
        }
        print(f"工作流前长期记忆：历史 {len(before_history)} 条；文件 {storage_path}")

        status_code, events, error_body = read_sse_workflow(
            client, base_url, TEST_PAYLOAD, timeout_seconds=args.timeout
        )
        checks.check(status_code == 200, "POST /api/workflow/stream 返回 HTTP 200", f"HTTP {status_code}: {error_body[:500]}")
        if status_code != 200:
            return 1

        kind_counts: dict[str, int] = {}
        for event in events:
            kind_counts[event["event"]] = kind_counts.get(event["event"], 0) + 1
        agent_events = [event for event in events if event["event"] == "agent_event"]
        artifact_events = [event for event in events if event["event"] == "artifact"]
        complete_events = [event for event in events if event["event"] == "workflow_complete"]
        error_events = [event for event in events if event["event"] == "error"]
        actions = [event["data"].get("action_type") for event in agent_events]
        agents_seen = {
            (event.get("data") or {}).get("agent_id")
            for event in agent_events
        }
        tool_events = [
            event for event in agent_events
            if (event.get("data") or {}).get("action_type") == "tool_call"
        ]
        tool_calls = [
            (event.get("data") or {}).get("tool_detail") or {}
            for event in tool_events
        ]
        reject_events = [event for event in agent_events if (event.get("data") or {}).get("action_type") == "debate_reject"]
        pass_events = [event for event in agent_events if (event.get("data") or {}).get("action_type") == "debate_pass"]
        artifacts = [(event.get("data") or {}) for event in artifact_events]
        final_artifacts: dict[str, dict[str, Any]] = {}
        for artifact in artifacts:
            final_artifacts[artifact.get("id", "")] = artifact

        checks.check(not error_events, "SSE 无 error 事件", str(error_events[:1])[:300])
        checks.check(bool(complete_events), "收到 workflow_complete 事件")
        checks.check(kind_counts.get("artifact", 0) >= 7, "收到 7 个 artifact 事件（含 v1/v2）", f"counts={kind_counts}")
        checks.check("tool_call" in actions, "出现 tool_call 事件")
        checks.check(len(reject_events) == 1, "出现 1 次 debate_reject（v1 合规驳回）", f"count={len(reject_events)}")
        checks.check(len(pass_events) == 1, "出现 1 次 debate_pass（v2 合规通过）", f"count={len(pass_events)}")
        checks.check(
            all(agent in agents_seen for agent in EXPECTED_AGENTS),
            "五个业务 Agent 均参与工作流",
            f"seen={sorted(str(item) for item in agents_seen)}",
        )
        checks.check(
            "localization_studio" in agents_seen and "compliance_critic" in agents_seen,
            "本地化工作室与合规批判官均留下了事件日志",
        )

        landing_v1 = next((a for a in artifacts if a.get("id") == "landing_page" and a.get("version") == "v1"), None)
        landing_v2 = next((a for a in artifacts if a.get("id") == "landing_page" and a.get("version") == "v2"), None)
        marketing_v1 = next((a for a in artifacts if a.get("id") == "marketing_pack" and a.get("version") == "v1"), None)
        marketing_v2 = next((a for a in artifacts if a.get("id") == "marketing_pack" and a.get("version") == "v2"), None)
        checks.check(landing_v1 is not None and landing_v2 is not None, "landing_page 同时存在 v1 与 v2")
        checks.check(marketing_v1 is not None and marketing_v2 is not None, "marketing_pack 同时存在 v1 与 v2")
        checks.check(
            (landing_v1 or {}).get("format") == "html" and (landing_v2 or {}).get("format") == "html",
            "landing_page 为 HTML 格式",
        )
        checks.check(
            (marketing_v1 or {}).get("format") == "markdown" and (marketing_v2 or {}).get("format") == "markdown",
            "marketing_pack 为 Markdown 格式",
        )
        if landing_v1 and landing_v2 and marketing_v1 and marketing_v2:
            v1_html = str(landing_v1.get("content") or "")
            v2_html = str(landing_v2.get("content") or "")
            v1_md = str(marketing_v1.get("content") or "")
            v2_md = str(marketing_v2.get("content") or "")

            checks.check("100% Eco-Friendly" in v1_html, "v1 落地页含种子合规瑕疵：100% Eco-Friendly")
            checks.check("100% Eco-Friendly" in v1_md, "v1 营销包含种子合规瑕疵：100% Eco-Friendly")
            checks.check("WEEE" not in v1_html and "Impressum" not in v1_html, "v1 落地页确实缺少 WEEE 与 Impressum")
            checks.check("WEEE" not in v1_md and "Impressum" not in v1_md, "v1 营销包确实缺少 WEEE 与 Impressum")
            checks.check(
                "100% Eco-Friendly" not in v2_html and "100% Eco-Friendly" not in v2_md,
                "v2 落地页与营销包已移除 100% Eco-Friendly",
            )
            checks.check("WEEE" in v2_html and "Impressum" in v2_html, "v2 落地页补齐 WEEE 与 Impressum")
            checks.check("WEEE" in v2_md and "Impressum" in v2_md, "v2 营销包补齐 WEEE 与 Impressum")
            checks.check("EU-Bevollmächtigter" in v2_html, "v2 落地页含 EU-Bevollmächtigter 标记")
            checks.check("LUCID" in v2_html, "v2 落地页含 LUCID 包装登记标记")
            checks.check(
                v2_html.lstrip().startswith("<!DOCTYPE html>") and "</html>" in v2_html,
                "v2 落地页为完整单文件 HTML5",
            )
            checks.check('lang="de"' in v2_html, "v2 落地页 HTML lang=de")
            checks.check(
                "Tragbare Solarlampe für Camping" in v2_html and "Licht, das mit der Sonne arbeitet." in v2_html,
                "v2 落地页含德语商品名与本地化主标题",
            )
            checks.check(
        "Technische Daten" in v2_html and "Angebot anfragen" in v2_html and "Impressum" in v2_html,
        "v2 落地页含参数表、询盘 CTA 与合规披露区",
            )
            checks.check(
                "Gewicht" in v2_html and "Schutzart" in v2_html and "IPX4" in v2_html,
                "v2 落地页含核心参数表（重量 / 防护等级 / IPX4）",
            )
            checks.check(
        "Klare Zahlungsbedingungen" in v2_html and "Rückgabe nach Widerrufsrecht" in v2_html,
        "v2 落地页含信任徽章（清晰付款条件 / 退货条款等）",
            )
            checks.check("€" in v2_html, "v2 落地页显示本地货币价格（EUR）")
            checks.check(
                "TikTok / Instagram" in v2_md and "Zeit" in v2_md and "Voiceover" in v2_md,
                "v2 营销包含 TikTok/Instagram 分镜脚本（德语）",
            )
            checks.check(
                "Post 1" in v2_md and "高点击率广告标题" in v2_md,
                "v2 营销包含本地化社媒贴文与广告标题",
            )
            checks.check(
                "已消费合规官" in v2_md or "驳回意见" in v2_md,
                "v2 营销包记录了 revision_feedback 消费与修复",
            )
            checks.check(
                "WEEE-Reg.-Nr." in v2_html and "Impressum:" in v2_html,
                "v2 落地页含具体 WEEE 与 Impressum 披露行",
            )

            # 价格必须与确定性工具一致（独立站目标净利方案）
            before_policy = (
                (before_memory.get("market_preferences") or {}).get("pricing_policy") or {}
            )
            target_margin = float(before_policy.get("target_net_margin") or 0.30)
            expected_price: float | None = None
            for event in tool_events:
                data = event.get("data") or {}
                detail = data.get("tool_detail") or {}
                if (
                    data.get("agent_id") == "market_radar"
                    and detail.get("tool_name") == "calculate_cross_border_quote"
                    and detail.get("success")
                ):
                    call_args = detail.get("arguments") or {}
                    if (
                        call_args.get("target_channel") == "独立站"
                        and abs(float(call_args.get("target_margin_rate") or 0) - target_margin) < 1e-6
                    ):
                        expected_price = float(((detail.get("result") or {}).get("pricing") or {}).get("unit_price_foreign") or 0)
                        break
            if expected_price is not None:
                formatted = f"{expected_price:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                checks.check(
                    f"{formatted} €" in v2_html,
                    "v2 落地页价格与独立站确定性计算锚点一致",
                    f"expected {formatted} €",
                )

        checks.check(
            landing_v1 is not None and landing_v2 is not None and "debate_reject" in actions and "debate_pass" in actions,
            "v1 / 驳回 / v2 / 通过 的事件链路存在",
        )

        # 工具调用细节
        calc_tiers = [
            detail for detail in tool_calls
            if detail.get("tool_name") == "calculate_cross_border_quote"
            and (detail.get("arguments") or {}).get("quantity_tiers") == [100, 500, 1000]
        ]
        checks.check(len(calc_tiers) == 1, "InquiryCloser 以 quantity_tiers=[100,500,1000] 调用计算器一次", f"count={len(calc_tiers)}")
        tier_agents = [
            (event.get("data") or {}).get("agent_id")
            for event in tool_events
            if (((event.get("data") or {}).get("tool_detail") or {}).get("arguments") or {}).get("quantity_tiers")
            == [100, 500, 1000]
        ]
        checks.check(
            tier_agents == ["inquiry_closer"],
            "阶梯报价工具调用由询盘成交官（inquiry_closer）发起",
            f"agents={tier_agents}",
        )
        checks.check(
            all(detail.get("success") for detail in tool_calls),
            "本轮所有工具调用均成功",
            f"failed={[detail.get('tool_name') for detail in tool_calls if not detail.get('success')]}",
        )
        if calc_tiers:
            calc = calc_tiers[0]
            result = calc.get("result") or {}
            tiered = result.get("tiered_quotes") or []
            checks.check(len(tiered) == 3, "计算器返回 3 档阶梯报价", f"tiers={len(tiered)}")
            if tiered:
                required_fields = [
                    "quantity",
                    "volume_discount_rate",
                    "fob_unit",
                    "cif_unit",
                    "estimated_duty_rate",
                    "estimated_duty_total_cny",
                    "logistics_total_cny",
                    "platform_fee_total_cny",
                    "payment_fee_total_cny",
                    "payment_provider",
                    "net_profit_unit_cny",
                    "net_margin_rate",
                ]
                checks.check(
                    all(all(field in tier for field in required_fields) for tier in tiered),
                    "阶梯报价包含 FOB/CIF、关税、头程+尾程、平台/支付费、单件净利与净利率字段",
                )
                checks.check(
                    all(0.29 <= float(tier.get("net_margin_rate") or 0) <= 0.31 for tier in tiered),
                    "三档阶梯报价净利率保持在 30% 目标附近",
                    str([tier.get("net_margin_rate") for tier in tiered]),
                )
                checks.check(
                    str(tiered[0].get("payment_provider")) == "PayPal",
                    "B2B 渠道支付手续费按 PayPal 估算",
                )
                report["tier_quote"] = {
                    "arguments": calc.get("arguments"),
                    "tiers": [
                        {
                            "quantity": tier.get("quantity"),
                            "fob_unit": tier.get("fob_unit"),
                            "cif_unit": tier.get("cif_unit"),
                            "estimated_duty_total_cny": tier.get("estimated_duty_total_cny"),
                            "logistics_total_cny": tier.get("logistics_total_cny"),
                            "platform_fee_total_cny": tier.get("platform_fee_total_cny"),
                            "payment_fee_total_cny": tier.get("payment_fee_total_cny"),
                            "net_profit_unit_cny": tier.get("net_profit_unit_cny"),
                            "net_margin_rate": tier.get("net_margin_rate"),
                        }
                        for tier in tiered
                    ],
                }

        scan_calls = [
            detail for detail in tool_calls
            if detail.get("tool_name") == "scan_marketing_text" and detail.get("success")
        ]
        checks.check(len(scan_calls) >= 4, "合规批判官至少调用 4 次 scan_marketing_text（两轮 × 落地页/营销包）", f"count={len(scan_calls)}")
        checks.check(
            any(str((detail.get("arguments") or {}).get("text") or "").lstrip().startswith("<!DOCTYPE html>") for detail in scan_calls),
            "scan_marketing_text 实参含真实 Landing HTML 源码",
        )
        checks.check(
            any("本地化营销包" in str((detail.get("arguments") or {}).get("text") or "") for detail in scan_calls),
            "scan_marketing_text 实参含 Marketing Pack Markdown",
        )
        v1_scans = [
            detail for detail in scan_calls
            if "100% Eco-Friendly" in str((detail.get("arguments") or {}).get("text") or "")
        ]
        checks.check(len(v1_scans) == 2, "v1 的落地页与营销包都被真实扫描到种子瑕疵", f"count={len(v1_scans)}")
        if v1_scans:
            v1_first_result = v1_scans[0].get("result") or {}
            checks.check(
                any("100% Eco-Friendly" == violation.get("matched_text") for violation in (v1_first_result.get("violations") or [])),
                "v1 扫描结果命中违规片段 100% Eco-Friendly",
            )
            missing_codes = {item.get("code") for item in (v1_first_result.get("missing_disclosures") or [])}
            checks.check(
                {"EU_WEEE_DISCLOSURE", "DE_IMPRESSUM_DISCLOSURE"}.issubset(missing_codes),
                "v1 扫描结果缺失 WEEE 与 Impressum",
                f"missing={sorted(str(code) for code in missing_codes)}",
            )
        v2_scans = [
            detail for detail in scan_calls
            if "100% Eco-Friendly" not in str((detail.get("arguments") or {}).get("text") or "")
        ]
        checks.check(len(v2_scans) >= 2, "v2 的落地页与营销包被复审扫描", f"count={len(v2_scans)}")
        checks.check(
            all(
                not (detail.get("result") or {}).get("has_blocking_issues")
                and not (detail.get("result") or {}).get("missing_disclosures")
                for detail in v2_scans
            ),
            "v2 两件产物扫描均无阻断项、无缺失披露",
        )

        # 驳回与通过事件内容
        reject_message = ""
        pass_message = ""
        if reject_events:
            reject_message = str((reject_events[0].get("data") or {}).get("message") or "")
            checks.check(
                "100% Eco-Friendly" in reject_message
                and "WEEE" in reject_message
                and "Impressum" in reject_message,
                "驳回事件同时包含违规片段与缺失披露",
            )
            checks.check(
                "Directive 2005/29/EC" in reject_message
                and "Directive 2012/19/EU" in reject_message
                and "UCPD" in reject_message,
                "驳回事件引用目标国法规依据",
            )
            checks.check("修复建议" in reject_message, "驳回事件给出具体修复建议")
        if pass_events:
            pass_message = str((pass_events[0].get("data") or {}).get("message") or "")
            checks.check(
                "合规通过" in pass_message and "WEEE" in pass_message and "Impressum" in pass_message,
                "通过事件明确确认 WEEE / Impressum 已补齐",
            )
            checks.check("100% Eco-Friendly" in pass_message, "通过事件确认原违规片段已修复")
        checks.check(
            bool(reject_events and pass_events)
            and actions.index("debate_reject") < actions.index("debate_pass"),
            "debate_reject 早于 debate_pass",
        )

        # 市场雷达、记忆写入与询盘报价
        radar = final_artifacts.get("market_radar") or {}
        radar_md = str(radar.get("content") or "")
        checks.check(bool(radar), "生成 market_radar 产物")
        if radar_md:
            checks.check(radar.get("format") == "markdown", "market_radar 为 Markdown")
            for needle in ["目标市场画像", "核心合规清单", "竞品 / 价格带分析", "建议利润底线", "动作："]:
                checks.check(needle in radar_md, f"market_radar 含「{needle}」")
            checks.check("WEEE" in radar_md and "Impressum" in radar_md, "market_radar 的合规清单覆盖 WEEE 与 Impressum")
        checks.check(bool(final_artifacts.get("quotation_sheet")), "生成 quotation_sheet 产物")
        checks.check(bool(final_artifacts.get("memory_insight")), "生成 memory_insight 产物")
        quote = final_artifacts.get("quotation_sheet") or {}
        quote_md = str(quote.get("content") or "")
        if quote_md:
            checks.check(quote.get("format") == "markdown", "quotation_sheet 为 Markdown")
            for needle in [
                "买家意图与风险评级",
                "100 / 500 / 1,000",
                "FOB 单价",
                "CIF 单价",
                "预估关税",
                "国际头程+尾程物流",
                "平台费",
                "支付手续费",
                "PayPal",
                "单件净利",
                "净利率",
                "30% T/T",
                "Guten Tag",
                "Hello",
                "Deutsch",
                "English",
                "系统自动生成",
                "Nordhafen Outdoor GmbH",
            ]:
                checks.check(needle in quote_md, f"quotation_sheet 含「{needle}」")
            if calc_tiers:
                calc_result = calc_tiers[0].get("result") or {}
                tiers = calc_result.get("tiered_quotes") or []
                if tiers:
                    checks.check("EUR 16.91" in quote_md or f"EUR {float(tiers[0]['fob_unit']):.2f}" in quote_md, "报价单展示 100 件档 FOB 价格（EUR）")
                    checks.check("EUR 27.91" in quote_md or f"EUR {float(tiers[0]['cif_unit']):.2f}" in quote_md, "报价单展示 100 件档 CIF 价格（EUR）")
        insight = final_artifacts.get("memory_insight") or {}
        insight_md = str(insight.get("content") or "")
        if insight_md:
            checks.check("记忆写入" in insight_md and "存储路径" in insight_md, "memory_insight 含记忆写入回执与存储路径")
            checks.check("合规避坑" in insight_md and "最优报价策略" in insight_md, "memory_insight 含合规避坑与报价策略卡片")
            checks.check(
                "100% Eco-Friendly" in insight_md or "WEEE" in insight_md,
                "memory_insight 记录本轮被驳回的具体教训",
            )

        # 完成事件
        completion = (complete_events[0].get("data") or {}) if complete_events else {}
        if completion:
            checks.check(completion.get("status") in {"completed", "completed_with_warnings"}, "workflow_complete status 为完成态", str(completion.get("status")))
            checks.check(completion.get("memory_recorded") is True, "workflow_complete.memory_recorded=true")
            checks.check(completion.get("rejection_count") == 1, "workflow_complete.rejection_count=1", str(completion.get("rejection_count")))
            checks.check(completion.get("compliance_rounds") == 2, "workflow_complete.compliance_rounds=2", str(completion.get("compliance_rounds")))
            complete_artifacts = {item.get("id"): item for item in (completion.get("artifacts") or [])}
            checks.check(
                {"market_radar", "landing_page", "marketing_pack", "quotation_sheet", "memory_insight"}.issubset(complete_artifacts),
                "完成摘要列出 5 类产物",
                str(sorted(complete_artifacts)),
            )
            checks.check(
                (complete_artifacts.get("landing_page") or {}).get("version") == "v2"
                and (complete_artifacts.get("marketing_pack") or {}).get("version") == "v2",
                "完成摘要中落地页与营销包版本为 v2",
            )
            quote_summary = completion.get("quote_summary") or {}
            checks.check(
                quote_summary.get("buyer_inquiry_auto_generated") is True,
                "报价摘要标记买家询盘为自动生成",
            )
            checks.check(
                quote_summary.get("quantity_tiers") == [100, 500, 1000]
                and len(quote_summary.get("tiers") or []) == 3,
                "报价摘要包含 100/500/1000 三档",
            )
            checks.check(
                quote_summary.get("risk_level") in {"中", "高", "低"},
                "报价摘要含买家风险评级",
            )
            report["completion"] = {
                "status": completion.get("status"),
                "engine_mode": completion.get("engine_mode"),
                "duration_ms": completion.get("duration_ms"),
                "tool_call_count": completion.get("tool_call_count"),
                "event_count": completion.get("event_count"),
                "rejection_count": completion.get("rejection_count"),
                "compliance_rounds": completion.get("compliance_rounds"),
                "memory_recorded": completion.get("memory_recorded"),
                "quote_summary": quote_summary,
            }

        # 长期记忆 API + 文件双重验证
        after_memory = client.get(f"{base_url}/api/memory", timeout=10.0).json()
        after_history = after_memory.get("interaction_history") or []
        before_ids = [str(item.get("id")) for item in before_history]
        after_ids = [str(item.get("id")) for item in after_history]
        last_episode = after_history[-1] if after_history else {}
        checks.check(
            len(after_history) > len(before_history) or (after_ids and after_ids[-1] not in before_ids),
            "GET /api/memory 历史记录新增本轮 episode",
            f"before={len(before_history)} after={len(after_history)}",
        )
        checks.check(
            last_episode.get("product_name") == TEST_PAYLOAD["product_name"]
            and last_episode.get("market") == TEST_PAYLOAD["target_country"],
            "新记忆记录本轮产品与目标市场",
            f"last={last_episode.get('product_name')} / {last_episode.get('market')}",
        )
        checks.check(bool(last_episode.get("rejected_reasons")), "新记忆包含被驳回原因")
        checks.check(
            last_episode.get("accepted_artifact_version") == "v2",
            "新记忆记录最终通过版本 v2",
            str(last_episode.get("accepted_artifact_version")),
        )
        recommended = last_episode.get("recommended_quote") or {}
        checks.check(
            len(recommended.get("tiers") or []) == 3,
            "新记忆记录三档推荐报价",
        )
        checks.check(
            bool(last_episode.get("next_round_playbook")),
            "新记忆包含下一轮可复用建议",
        )
        checks.check(
            bool(last_episode.get("compliance_lessons")),
            "新记忆包含合规踩坑经验",
        )

        after_file_exists = storage_path.exists()
        checks.check(after_file_exists, "长期记忆文件真实存在", str(storage_path))
        file_payload: dict[str, Any] = {}
        if after_file_exists:
            try:
                file_payload = json.loads(storage_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                checks.check(False, "长期记忆文件可读且是合法 JSON", f"{type(exc).__name__}: {exc}")
            if file_payload:
                file_history = file_payload.get("interaction_history") or []
                file_last = file_history[-1] if file_history else {}
                checks.check(
                    file_last.get("product_name") == TEST_PAYLOAD["product_name"]
                    and file_last.get("accepted_artifact_version") == "v2",
                    "落盘文件最后一条记忆为本轮产品且版本 v2",
                    f"file_last={file_last.get('product_name')} / {file_last.get('accepted_artifact_version')}",
                )
                checks.check(
                    bool(file_last.get("rejected_reasons")) and bool(file_last.get("next_round_playbook")),
                    "落盘文件包含驳回原因与下一轮建议",
                )
                report["memory_after"] = {
                    "history_count": len(file_history),
                    "pitfalls": len(file_payload.get("pitfalls") or []),
                    "winning_strategies": len(file_payload.get("winning_strategies") or []),
                    "last_episode_id": file_last.get("id"),
                    "storage_path": str(storage_path),
                }

        # 可视化日志与报告
        for artifact in artifacts:
            artifact["_agent_id"] = {
                "market_radar": "market_radar",
                "landing_page": "localization_studio",
                "marketing_pack": "localization_studio",
                "quotation_sheet": "inquiry_closer",
                "memory_insight": "memory_strategist",
            }.get(str(artifact.get("id")), artifact.get("_agent_id", ""))
        print_agent_log_summary(agent_events, artifacts, checks)

        print("\n" + "=" * 78)
        print("产物版本")
        print("=" * 78)
        for artifact in artifacts:
            print(
                f"- {artifact.get('id')} {artifact.get('version')} | {artifact.get('format')} | "
                f"{len(str(artifact.get('content') or ''))} chars | {artifact.get('title')}"
            )
        print("\n" + "=" * 78)
        print("关键数字")
        print("=" * 78)
        if (final_artifacts.get("landing_page") or {}).get("content"):
            landing_html = str(final_artifacts["landing_page"]["content"])
            import re

            prices = sorted(set(re.findall(r"\d+[.,]\d{2}\s*€", landing_html)))
            print(f"落地页本地货币价格：{', '.join(prices)}；语言标记：lang=de；包含 WEEE/Impressum：是")
        if report.get("tier_quote"):
            for tier in report["tier_quote"]["tiers"]:
                print(
                    f"  {tier['quantity']} 件：FOB {tier['fob_unit']} / CIF {tier['cif_unit']} {report['tier_quote']['arguments'].get('target_country', '')}，"
                    f"单件净利 ¥{tier['net_profit_unit_cny']}，净利率 {tier['net_margin_rate'] * 100:.2f}%"
                )
        if report.get("memory_after"):
            m = report["memory_after"]
            print(
                f"长期记忆文件：{m['storage_path']}；历史 {m['history_count']} 条；"
                f"踩坑 {m['pitfalls']} 条；策略 {m['winning_strategies']} 条；最新 episode={m['last_episode_id']}"
            )
        print("\n" + "=" * 78)
        failures = checks.failures
        if failures:
            print(f"验收未通过：{len(failures)} 项失败")
            for _, name, detail in failures:
                print(f"  - {name}" + (f" — {detail}" if detail else ""))
            report["result"] = "failed"
        else:
            print(f"验收通过：{len(checks.results)} 项检查全部通过")
            report["result"] = "passed"
        report["checks"] = [
            {"ok": ok, "name": name, "detail": detail} for ok, name, detail in checks.results
        ]
        report["reject_message"] = reject_message
        report["pass_message"] = pass_message
        report["artifacts"] = [
            {
                "id": artifact.get("id"),
                "version": artifact.get("version"),
                "format": artifact.get("format"),
                "title": artifact.get("title"),
                "chars": len(str(artifact.get("content") or "")),
            }
            for artifact in artifacts
        ]
        report["tool_calls"] = [
            {
                "agent_id": (event.get("data") or {}).get("agent_id"),
                "tool_name": ((event.get("data") or {}).get("tool_detail") or {}).get("tool_name"),
                "success": ((event.get("data") or {}).get("tool_detail") or {}).get("success"),
                "arguments": {
                    key: value
                    for key, value in (((event.get("data") or {}).get("tool_detail") or {}).get("arguments") or {}).items()
                    if key not in {"text"}
                },
            }
            for event in tool_events
        ]
        if args.report:
            Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"验收报告已写入：{args.report}")
        return 0 if not failures else 1

    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
        client.close()
        if log_handle is not None:
            log_handle.close()


if __name__ == "__main__":
    raise SystemExit(main())
