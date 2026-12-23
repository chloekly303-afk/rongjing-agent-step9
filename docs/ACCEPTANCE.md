# Step 9 验收报告（真实运行记录）

- 生成时间：2026-12-19T23:46:14+08:00
- 工作目录：`RongJing_Agent_Step9`
- 测试套件：**10 PASS / 0 FAIL / 0 NOT RUN**（共 10 个）

> 本报告由 `scripts/verify_release.py` 在本地实际运行后生成；PASS 仅在进程退出码为 0 且输出包含通过摘要时记录；缺失或未选择的套件标记为 NOT RUN，不计为通过。

## 1. 测试套件结果

| 套件 | 状态 | 摘要 | 日志 |
| --- | --- | --- | --- |
| Step 2 端到端（干净环境） | **PASS** | 113 checks · 4s | [backend-step2.log](docs/acceptance_logs/backend-step2.log) |
| Step 4 场景 / 状态 / 记忆恢复 | **PASS** | 182 checks · 8s | [backend-step4.log](docs/acceptance_logs/backend-step4.log) |
| Step 5 报价 / 营销 / 跨市场 | **PASS** | 125 checks · 8s | [backend-step5.log](docs/acceptance_logs/backend-step5.log) |
| Step 6 线索 / 素材 / 门禁 / 鉴权 / 部署静态 | **PASS** | 45 checks · 6s | [backend-step6.log](docs/acceptance_logs/backend-step6.log) |
| Step 9 证据 / 审批 / 调度 / 重试 / 记忆 / 文档 | **PASS** | 83 checks · 3s | [backend-step9.log](docs/acceptance_logs/backend-step9.log) |
| 多页面 UI（五页 / 跨页 SSE / 390） | **PASS** | 68 checks · 46s | [ui-multipage.log](docs/acceptance_logs/ui-multipage.log) |
| Step 5/7 UI（A/B / 亮点速览 / 记忆） | **PASS** | 36 checks · 37s | [ui-step5.log](docs/acceptance_logs/ui-step5.log) |
| Step 6/7 UI（素材 / 线索 / 多市场） | **PASS** | 26 checks · 32s | [ui-step6.log](docs/acceptance_logs/ui-step6.log) |
| 历史核心契约 UI（多页面适配） | **PASS** | 17 checks · 15s | [ui-step3.log](docs/acceptance_logs/ui-step3.log) |
| Step 9 UI（指挥中心 / 审批 / 证据 / v3 / 记忆 / 响应式 / 重连） | **PASS** | 47 checks · 56s | [ui-step9.log](docs/acceptance_logs/ui-step9.log) |

## 2. 本轮新增验收重点

| 验收点 | 覆盖方式 | 结果 |
| --- | --- | --- |
| 五个 Agent 是否真正协作 | `test_step9.py`：调度账本 5 Agent / 7 次真实执行（本地化×2、合规×2）、输入→输出引用、工具调用留痕；`test_step9_ui.py`：点击 Agent 查看真实日志与调度记录 | 见上表 |
| 合规驳回 → 修改 → 复检 | 原有 `test_pipeline` / `test_step4` / `test_step5`；`test_step9.py`：证据链 v1 驳回记录、v2 修复确认、规则范围 A/B、人工待确认；`test_step9_ui.py`：证据链 UI | 见上表 |
| 报价 / 市场 / 合规可追溯 | 原有确定性报价测试 + `test_step9.py`：证据元数据、过期提醒、5 因素评分、毛利率口径、敏感性假设；UI：证据库 / 评分条 / 报价情景 | 见上表 |
| Agent 失败与重试 | `test_step9.py`：QA 注入 `market_radar` 失败 → `agent_error` / `agent_retry` → 重试成功，事件 33→35，工具/驳回/复核不变 | 见上表 |
| SSE 断线与暂停 / 继续 | `test_step9_ui.py`：首请求中断自动重连（2 次请求、重连 1 次、完成 33 事件）；暂停缓冲 / 继续完成 | 见上表 |
| 人工审批阻断 | `test_step9.py`：6 项阻断审批 → 放行 409 → 逐项通过 → 200 `released_local` 且 `external_publish=false`；UI：逐项通过 / 本地放行 | 见上表 |
| 上传安全 | 原有 `test_step6`：PNG/JPEG/WebP 魔数、SVG/伪造拒绝；新增 `test_step9.py`：TXT 资料接收为待核验、SVG/脚本伪装拒绝、图片 kind 不接受文档 | 见上表 |
| CSV 公式注入防护 / 备份恢复 / 响应式 / 控制台 | 原有 `test_step6` / `test_step6_ui` / `test_step4`；`test_step9_ui.py`：1440/1280/1024/768/390/360 与 390 五页溢出、console/pageerror/失败响应 | 见上表 |

## 3. 未运行 / 未验证事项（不得视为通过）

| 项目 | 状态 | 说明 |
| --- | --- | --- |
| Docker build / run | **NOT RUN** | 未在本机实机构建/运行 |
| 真实 LLM 调用 | **NOT RUN** | 未配置 LLM_API_KEY；沙箱产品流程已通过，真实模式未在此环境验证 |
| 公网部署 / HTTPS / 域名 | **NOT RUN** | 只做本地服务与部署文件静态检查 |
| 外部平台发布 | **NOT RUN** | 本系统未连接建站/广告/邮件平台；审批放行仅为本地放行 |

## 4. 环境与隔离

- 测试脚本均以临时记忆 / 线索 / 素材 / 审批 / 运行 / 任务文件运行；不触碰真实 `backend/data` 运行库。
- Docker CLI：`not available`；本轮只对 Dockerfile / Procfile / `.dockerignore` 做静态检查。
- 真实 LLM Key：`not configured`；产品演示默认高保真沙箱，真实模式未在本机验证。
- 沙箱不是真实模型：所有演示输出来自确定性规则、工具与模板；有 Key 才切换真实 LLM，且会如实显示 engine_mode。

## 5. 已知限制与未完成事项

- 汇率、运费、关税、平台费率与合规规则均为内置演示快照 / 静态规则；`ev-trade-fx-2026q4` 已过期，按设计触发更新提醒与人工确认；正式交易需目标国专业人士、货代与税率数据库复核。
- 官方链接是证据索引，不是实时抓取；`is_live=false` 全部为 true 语义（不伪造实时数据）。
- 市场机会评分是内置演示启发式，非市场调研报告；不使用虚构的市场规模或竞品价格。
- v3 为本地人工修订草稿（Hero / CTA 编辑），不会自动重新合规扫描或发布；编辑更多字段与重新扫描后续可扩展。
- 审批放行只在本机记录为 `released_local`，本系统未连接建站 / 广告 / SMTP 平台；对外发布与邮件发送必须人工在外部系统执行。
- 未接入真实 Google Ads / Meta / TikTok 审核 API、CRM、SMTP、物流 / 税率 / 认证数据库；不宣称已接入。
- 未在本机验证 Docker build/run、公网 HTTPS、真实 LLM 线上调用与真实用户账号隔离；交付包仍排除 `.env`、真实 API Key、真实线索、上传素材与运行时记忆。

## 6. 复跑命令

```powershell
.\.venv\Scripts\python.exe scripts\verify_release.py
```

> 如借用已有开发环境的测试依赖：把 `.venv\Scripts\python.exe` 替换为你的 Python 解释器即可；本项目交付包不包含 `.venv`。
