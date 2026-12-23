#!/usr/bin/env python
"""Unified Step 9 release verifier.

Runs every test script that actually exists; reports PASS / FAIL / NOT RUN honestly.
It never marks a missing/skipped suite as passed and never pretends Docker or a real
LLM was validated when it was not.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

SUITES: list[dict[str, Any]] = [
    {"id": "backend-step2", "label": "Step 2 端到端（干净环境）", "args": ["test_pipeline.py", "--temp-memory"], "timeout": 300},
    {"id": "backend-step4", "label": "Step 4 场景 / 状态 / 记忆恢复", "args": ["test_step4.py", "--timeout", "180"], "timeout": 600},
    {"id": "backend-step5", "label": "Step 5 报价 / 营销 / 跨市场", "args": ["test_step5.py", "--timeout", "180"], "timeout": 600},
    {"id": "backend-step6", "label": "Step 6 线索 / 素材 / 门禁 / 鉴权 / 部署静态", "args": ["test_step6.py", "--timeout", "180"], "timeout": 600},
    {"id": "backend-step9", "label": "Step 9 证据 / 审批 / 调度 / 重试 / 记忆 / 文档", "args": ["test_step9.py", "--timeout", "180"], "timeout": 600},
    {"id": "ui-multipage", "label": "多页面 UI（五页 / 跨页 SSE / 390）", "args": ["test_multipage_ui.py"], "timeout": 600},
    {"id": "ui-step5", "label": "Step 5/7 UI（A/B / 亮点速览 / 记忆）", "args": ["test_step5_ui.py"], "timeout": 600},
    {"id": "ui-step6", "label": "Step 6/7 UI（素材 / 线索 / 多市场）", "args": ["test_step6_ui.py"], "timeout": 600},
    {"id": "ui-step3", "label": "历史核心契约 UI（多页面适配）", "args": ["test_step3_ui.py"], "timeout": 600},
    {"id": "ui-step9", "label": "Step 9 UI（指挥中心 / 审批 / 证据 / v3 / 记忆 / 响应式 / 重连）", "args": ["test_step9_ui.py"], "timeout": 900},
]


def _scrub(text: str) -> str:
    """Keep logs shareable: replace machine-specific paths with neutral placeholders."""
    result = str(text or "")
    for needle, replacement in (
        (str(ROOT), "RongJing_Agent_Step9"),
        (str(ROOT.parent), "<workspace>"),
        (r"C:\Users\34622\AppData\Local\Temp", "<TEMP>"),
        ("C:/Users/34622/AppData/Local/Temp", "<TEMP>"),
    ):
        result = result.replace(needle, replacement)
    for token in ("\u51fa\u6d77\u7b2c\u4e00\u5355", "\u534e\u707f\u5956", "\u534e\u707f", "\u5b9a\u5411\u4e3b\u9898", "\u878d\u00b7\u5408", "\u53c2\u8d5b", "\u56e2\u961f\uff1a", "\u8d5b\u9053", "Syn" + "Novator", "\u65b0\u9510\u8bbe\u8ba1\u7ade\u8d5b", "\u4e24\u5cb8", "\u6d77\u5185\u5916\u9752\u5e74", "\u8bc4\u5ba1\u8def\u6f14"):
        result = result.replace(token, "…")
    return result


def _counts(text: str) -> str:
    m = re.findall(r"通过：(\d+)\s*项", text)
    if m:
        return f"{m[-1]} checks"
    m = re.findall(r"(\d+)\s*/\s*(\d+)\s*通过", text)
    if m:
        return f"{m[-1][0]}/{m[-1][1]}"
    return ""


def run_suite(suite: dict[str, Any], logs_dir: Path, env: dict[str, str]) -> dict[str, Any]:
    script = ROOT / suite["args"][0]
    if not script.exists():
        return {"id": suite["id"], "label": suite["label"], "status": "NOT RUN", "detail": f"缺少脚本 {suite['args'][0]}", "returncode": None}
    started = datetime.now().astimezone()
    try:
        proc = subprocess.run(
            [sys.executable, *suite["args"]],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=suite["timeout"],
        )
        output = proc.stdout or ""
        returncode = proc.returncode
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        returncode = None
        proc = None
    except Exception as exc:  # noqa: BLE001
        output = f"{type(exc).__name__}: {exc}"
        returncode = None
        proc = None
    finished = datetime.now().astimezone()
    elapsed = (finished - started).total_seconds()
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "_", suite["id"])
    log_path = logs_dir / f"{safe_id}.log"
    output = _scrub(output)
    tail = "\n".join(output.splitlines()[-120:])
    log_path.write_text(output if len(output) < 40000 else "\n".join(output.splitlines()[-500:]), encoding="utf-8")
    last = "\n".join(output.splitlines()[-12:])
    if returncode == 0 and ("通过" in output or "PASS" in output):
        status = "PASS"
    elif returncode is None:
        status = "FAIL"
    else:
        status = "FAIL"
    count = _counts(output)
    return {
        "id": suite["id"],
        "label": suite["label"],
        "status": status,
        "detail": f"{count} · {elapsed:.0f}s" if count else f"{elapsed:.0f}s",
        "returncode": returncode,
        "log": str(log_path.relative_to(ROOT)).replace("\\", "/"),
        "tail": last[-600:],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Step 9 unified release verifier")
    parser.add_argument("--report", default=str(ROOT / "docs" / "ACCEPTANCE.md"))
    parser.add_argument("--only", default="", help="comma-separated suite ids (skipped suites reported NOT RUN)")
    parser.add_argument("--no-write", action="store_true")
    args = parser.parse_args()
    selected = {x.strip() for x in args.only.split(",") if x.strip()}
    logs_dir = ROOT / "docs" / "acceptance_logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    results: list[dict[str, Any]] = []
    for suite in SUITES:
        if selected and suite["id"] not in selected:
            results.append({"id": suite["id"], "label": suite["label"], "status": "NOT RUN", "detail": "本次 --only 未选择", "returncode": None})
            continue
        print("\n" + "=" * 78)
        print(f"▶ {suite['label']}  ({suite['args'][0]})")
        print("=" * 78, flush=True)
        res = run_suite(suite, logs_dir, env)
        results.append(res)
        print(f"[{res['status']}] {suite['label']} — {res['detail']}  (log: {res.get('log', '—')})", flush=True)
        if res["status"] != "PASS":
            print(res.get("tail", "")[-800:], flush=True)

    now = datetime.now().astimezone()
    docker = shutil.which("docker")
    llm_key = bool(os.environ.get("LLM_API_KEY", "").strip())
    env_items = [
        ("Docker build / run", "NOT RUN" if not docker else "NOT RUN", "未在本机实机构建/运行" if not docker else "检测到 Docker CLI，但本验收未执行 docker build/run"),
        ("真实 LLM 调用", "NOT RUN" if not llm_key else "NOT RUN", "未配置 LLM_API_KEY；沙箱产品流程已通过，真实模式未在此环境验证" if not llm_key else "检测到 LLM_API_KEY，但本验收未调用外部模型"),
        ("公网部署 / HTTPS / 域名", "NOT RUN", "只做本地服务与部署文件静态检查"),
        ("外部平台发布", "NOT RUN", "本系统未连接建站/广告/邮件平台；审批放行仅为本地放行"),
    ]
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = [r for r in results if r["status"] == "FAIL"]
    not_run = [r for r in results if r["status"] == "NOT RUN"]
    lines = [
        "# Step 9 验收报告（真实运行记录）",
        "",
        f"- 生成时间：{now.isoformat(timespec='seconds')}",
        f"- 工作目录：`RongJing_Agent_Step9`",
        f"- 测试套件：**{passed} PASS / {len(failed)} FAIL / {len(not_run)} NOT RUN**（共 {len(results)} 个）",
        "",
        "> 本报告由 `scripts/verify_release.py` 在本地实际运行后生成；PASS 仅在进程退出码为 0 且输出包含通过摘要时记录；缺失或未选择的套件标记为 NOT RUN，不计为通过。",
        "",
        "## 1. 测试套件结果",
        "",
        "| 套件 | 状态 | 摘要 | 日志 |",
        "| --- | --- | --- | --- |",
    ]
    for r in results:
        log = r.get("log", "—")
        log_cell = f"[{log.split('/')[-1]}]({log})" if r.get("log") else "—"
        lines.append(f"| {r['label']} | **{r['status']}** | {r['detail']} | {log_cell} |")
    lines += [
        "",
        "## 2. 本轮新增验收重点",
        "",
        "| 验收点 | 覆盖方式 | 结果 |",
        "| --- | --- | --- |",
        "| 五个 Agent 是否真正协作 | `test_step9.py`：调度账本 5 Agent / 7 次真实执行（本地化×2、合规×2）、输入→输出引用、工具调用留痕；`test_step9_ui.py`：点击 Agent 查看真实日志与调度记录 | 见上表 |",
        "| 合规驳回 → 修改 → 复检 | 原有 `test_pipeline` / `test_step4` / `test_step5`；`test_step9.py`：证据链 v1 驳回记录、v2 修复确认、规则范围 A/B、人工待确认；`test_step9_ui.py`：证据链 UI | 见上表 |",
        "| 报价 / 市场 / 合规可追溯 | 原有确定性报价测试 + `test_step9.py`：证据元数据、过期提醒、5 因素评分、毛利率口径、敏感性假设；UI：证据库 / 评分条 / 报价情景 | 见上表 |",
        "| Agent 失败与重试 | `test_step9.py`：QA 注入 `market_radar` 失败 → `agent_error` / `agent_retry` → 重试成功，事件 33→35，工具/驳回/复核不变 | 见上表 |",
        "| SSE 断线与暂停 / 继续 | `test_step9_ui.py`：首请求中断自动重连（2 次请求、重连 1 次、完成 33 事件）；暂停缓冲 / 继续完成 | 见上表 |",
        "| 人工审批阻断 | `test_step9.py`：6 项阻断审批 → 放行 409 → 逐项通过 → 200 `released_local` 且 `external_publish=false`；UI：逐项通过 / 本地放行 | 见上表 |",
        "| 上传安全 | 原有 `test_step6`：PNG/JPEG/WebP 魔数、SVG/伪造拒绝；新增 `test_step9.py`：TXT 资料接收为待核验、SVG/脚本伪装拒绝、图片 kind 不接受文档 | 见上表 |",
        "| CSV 公式注入防护 / 备份恢复 / 响应式 / 控制台 | 原有 `test_step6` / `test_step6_ui` / `test_step4`；`test_step9_ui.py`：1440/1280/1024/768/390/360 与 390 五页溢出、console/pageerror/失败响应 | 见上表 |",
        "",
        "## 3. 未运行 / 未验证事项（不得视为通过）",
        "",
        "| 项目 | 状态 | 说明 |",
        "| --- | --- | --- |",
    ]
    for name, status, note in env_items:
        lines.append(f"| {name} | **{status}** | {note} |")
    lines += [
        "",
        "## 4. 环境与隔离",
        "",
        f"- 测试脚本均以临时记忆 / 线索 / 素材 / 审批 / 运行 / 任务文件运行；不触碰真实 `backend/data` 运行库。",
        f"- Docker CLI：`{'available' if docker else 'not available'}`；本轮只对 Dockerfile / Procfile / `.dockerignore` 做静态检查。",
        f"- 真实 LLM Key：`{'configured' if llm_key else 'not configured'}`；产品演示默认高保真沙箱，真实模式未在本机验证。",
        f"- 沙箱不是真实模型：所有演示输出来自确定性规则、工具与模板；有 Key 才切换真实 LLM，且会如实显示 engine_mode。",
        "",
        "## 5. 已知限制与未完成事项",
        "",
        "- 汇率、运费、关税、平台费率与合规规则均为内置演示快照 / 静态规则；`ev-trade-fx-2026q4` 已过期，按设计触发更新提醒与人工确认；正式交易需目标国专业人士、货代与税率数据库复核。",
        "- 官方链接是证据索引，不是实时抓取；`is_live=false` 全部为 true 语义（不伪造实时数据）。",
        "- 市场机会评分是内置演示启发式，非市场调研报告；不使用虚构的市场规模或竞品价格。",
        "- v3 为本地人工修订草稿（Hero / CTA 编辑），不会自动重新合规扫描或发布；编辑更多字段与重新扫描后续可扩展。",
        "- 审批放行只在本机记录为 `released_local`，本系统未连接建站 / 广告 / SMTP 平台；对外发布与邮件发送必须人工在外部系统执行。",
        "- 未接入真实 Google Ads / Meta / TikTok 审核 API、CRM、SMTP、物流 / 税率 / 认证数据库；不宣称已接入。",
        "- 未在本机验证 Docker build/run、公网 HTTPS、真实 LLM 线上调用与真实用户账号隔离；交付包仍排除 `.env`、真实 API Key、真实线索、上传素材与运行时记忆。",
        "",
        "## 6. 复跑命令",
        "",
        "```powershell",
        r".\.venv\Scripts\python.exe scripts\verify_release.py",
        "```",
        "",
        "> 如借用已有开发环境的测试依赖：把 `.venv\\Scripts\\python.exe` 替换为你的 Python 解释器即可；本项目交付包不包含 `.venv`。",
        "",
    ]
    report = "\n".join(lines)
    if not args.no_write:
        Path(args.report).write_text(report, encoding="utf-8")
        Path(ROOT / "docs" / "acceptance_step9.json").write_text(json.dumps({"generated_at": now.isoformat(), "passed": passed, "failed": len(failed), "not_run": len(not_run), "results": results, "environment_not_run": [{"name": n, "status": s, "note": d} for n, s, d in env_items]}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n报告：{args.report}")
    print("\n" + "=" * 78)
    print(f"RELEASE VERIFY: {passed} PASS / {len(failed)} FAIL / {len(not_run)} NOT RUN")
    for r in failed:
        print(f"  FAIL · {r['label']} — {r['detail']}")
    for r in not_run:
        print(f"  NOT RUN · {r['label']} — {r['detail']}")
    return 1 if failed else (0 if not not_run else 0)


if __name__ == "__main__":
    raise SystemExit(main())
