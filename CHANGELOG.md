# CHANGELOG · 融境智航

## Step 9 · 2026-12-19 — 全球跨境 OPC 智能决策与执行平台

**版本定位**：在 Step 8 五页 / 五 Agent 工作台的基础上，升级为「融境智航——全球跨境 OPC 智能决策与执行平台」。从“能生成”升级为“能解释、能追溯、能拦截、能审批、能复盘”。

### 新增闭环

| 闭环 | 落地 |
| --- | --- |
| **证据闭环** | 新增 24 条离线证据登记表 `backend/data/evidence_seed.json`（9 个市场官方入口 / 欧盟 Access2Markets / 8 条合规规则 / 1 条平台红线 / 5 条报价假设），由 `backend/evidence_registry.py` 计算 `fresh` / `expiring` / `expired`、有效期、可信度、适用范围与来源。`ev-trade-fx-2026q4` 已过期，触发提醒与人工审批 `data_freshness_ack`。所有条目 `is_live=false`，不冒充实时抓取。 |
| **Agent 协作闭环** | `backend/governance.py` 的 `RunTrace` 记录每次真实 Agent 任务的 `task_id / agent_id / attempt / status / input_refs / output_refs / tool_calls / error_code / retry_state / human_takeover / depends_on`；正常 B 场景 5 个 Agent、7 次真实执行（本地化 ×2、合规 ×2）。工作台点击任一 Agent 节点可查看输入、输出、工具调用、错误与执行日志。 |
| **风险控制闭环** | 新增风险中心：证据过期、合规人工确认、到门税费估算、付款条件、体积重、利润底线、认证/检测文件缺失；每条带风险等级与处理入口。新增 6 类阻断审批（合规、税费、数据时效、付款、发布、邮件）；低利润 / 需人工介入时追加审批。未获批时 `POST /api/runs/{run_id}/release` 返回 409；全部通过后只做 **本地放行**（`external_publish=false`），不连接任何外部发布 / 广告 / 邮件平台。 |
| **商业记忆闭环** | 记忆编辑（`PATCH /api/memory/items/{section}/{item_id}`）、归档 / 恢复、删除申请（`POST /api/memory/delete-request`）与审批通过后真正删除（`memory_action=deleted`）；人工编辑保留 `edited_at`、`edited_by`、来源与可信状态；每条记忆说明“本轮为什么引用 / 为什么未引用”。记忆智能中心提供搜索、分类、本轮引用、已验证、待复核、已归档、已过期筛选。 |
| **市场情报中心** | 证据库 UI 显示 23 条当前有效证据与 1 条过期项；市场评分 5 因素（价格 25 / 合规 20 / 证据 20 / 市场 15 / 平台 20）逐项给出原始输入、分值与理由、不确定性与免责声明。B 场景 90.0 / A / 可推进（附人工审批）；A 场景 86.8 / A。评分是内置演示启发式，不是市场调研报告。 |
| **合规证据链** | v1 驳回 → v2 修复 → 复检通过逐条留痕；规则表含 `rule_name / rule_code / country / scope / risk_level / trigger / suggestion / official_source / evidence_id / evidence_url / publisher / checked_at / human_review_status / freshness`；平台门禁独立列出；高/关键规则必须人工确认。A 场景德国范围仅 WEEE / Impressum 等德国规则，B 场景美国范围仅 FCC / 宠物接触 / Prop 65 等美国规则，不越界引用。 |
| **Agent 调度中心** | 工作台新增调度账本，显示 Run ID、5 个 Agent 的执行次数、任务尝试、状态、开始 / 结束、耗时、输入引用 → 输出引用、工具调用、错误 / 重试 / 人工接管；落盘 `runs.json`，保留最近 80 次运行。 |
| **人工审批中心** | `approvals.json` 原子写盘：6 项阻断审批、审批人、备注、时间、依据证据；逐项通过 / 驳回、本地放行检查；全局记忆删除审批也在此处理。审批是真实的 API 状态与持久化记录，不是界面装饰。 |
| **任务版本管理** | `tasks.json`：同名校验自动 v1 → v2…；保存当前任务快照（含 14 个可选专业字段）；列表、字段差异、恢复、删除；不改变运行中的任务、不删除运行 / 记忆 / 线索。 |
| **专业任务配置** | 任务与素材页新增 14 个可选字段：产品类别、SKU、材质、尺寸、包装、MOQ、产能、目标客户、目标语言、目的港、贸易术语、品牌语气、价格定位、品牌风格；已接入 `WorkflowRequest` 与任务快照。 |
| **资料上传** | 在图片素材之外支持 PDF / TXT / Markdown 文档（说明书、检测报告、认证文件、品牌资料、报价文件等，≤6 MB）；文档一律 `pending_human_review`（“待人工核验（上传不等于认证通过）”）；SVG / script / 伪造魔数拒绝。上传不会自动生成认证编号或宣称。 |
| **本地化分析** | 独立站页新增本地化配置条（目标国家 / 语言 / 人群 / 渠道 / 品牌语气 / 价格定位 / 品牌风格，与任务底稿双向同步）；三项逐项对照：Hero / CTA / 强制披露；字段含原始中文、直译参考、本地化版本、修改原因、文化适配、语言风险、来源；直译明确标注为“系统内置演示直译对照（未调用外部机器翻译）”。 |
| **营销中心** | SEO 核心 / 长尾 / 修饰 / 否定词；3 条 Google 广告草稿；社媒帖子；分渠道短视频脚本；邮件主题 / 正文 / 跟进；14 天内容发布日历；全部标记“本地草稿 · 待审批 / 平台审核”。 |
| **v3 人工修订** | 独立站工作台新增人工编辑 Hero / CTA → 生成 `v3` 草稿（仅本地预览、未重新合规扫描、不发布）；v1 / v2 / v3 可切换；v3 状态明确“人工修订草稿 · 待重新合规扫描”。 |
| **报价敏感性扩展** | 保留原有 5 个情景（FX ±3%、Freight ±10%、组合压力）与 100 / 500 / 1,000 件三档报价；新增原料成本 +5、账期 30 → 60 天（演示假设）、订单数量档净利率；全部标明情景假设，不改变正式报价。经营指标毛利率 / 净利率给出公式与口径。 |
| **响应式与可访问性** | 新增 Step9 组件样式 360 / 390 / 768 / 1024 / 1280 / 1440 适配；Agent 节点可 Tab / Enter 打开；治理 tabs、审批按钮、任务恢复、记忆筛选可键盘操作；reduced-motion 媒体查询；190+ 视口断言纳入新 UI 套件。 |
| **运行可靠性** | SSE 首请求在尚未收到任何事件时自动重连一次（`reconnectCount`）；暂停 / 继续按钮缓冲事件消费，恢复后按序处理；正常 B 场景保持 33 事件 / 10 工具 / 1 驳回 / 2 轮复核；QA 故障注入 `debug_fail_agent` 仅在该场景额外产生 `agent_error` / `agent_retry` 并使事件数 33 → 35，不影响正常口径。 |

### 新增文件

- `backend/data/evidence_seed.json` — 24 条证据登记（离线索引 / 演示快照）。
- `backend/evidence_registry.py` — 证据查询、有效期 / 过期提醒、规则映射、运行引用。
- `backend/approval_store.py`、`backend/run_store.py` — 审批 / 运行 / 任务原子存储。
- `backend/governance.py` — 运行追踪、市场评分、合规证据链、营销中心、敏感性扩展、经营指标、记忆引用、风险中心、审批规格、放行门禁。
- `frontend/step9.css`、`frontend/step9.js` — Step 9 指挥中心 / 治理层 / 专业任务 / 资料 / 版本 / 本地化 / 营销 / Deal Desk / 记忆智能 UI。
- `test_step9.py`（83 项后端检查）、`test_step9_ui.py`（47 项浏览器检查）。
- `scripts/verify_release.py` — 统一验收器；真实汇总 PASS / FAIL / NOT RUN。
- `docs/ACCEPTANCE.md`、`docs/acceptance_step9.json`、`docs/acceptance_logs/`、`docs/Step9_升级说明.md`、`docs/演示说明_Step9.md`。
- `docs/screenshots/63–77` — Step9 新界面（1440 / 390 / 证据链 / 调度 / 审批 / Agent 详情 / v3）。
- `docs/融境智航_Step9_作品演示.pdf` — 12 页 16:9 作品演示（封面 / 100 字介绍 / 五页五 Agent / 协作 / 合规 / 证据与评分 / 审批 / 五页实机 / v3 / 验收边界）；源 `docs/demo/作品演示_Step9.html`、`build_demo_pdf.py`、`capture_demo.py`、`assets/`。
- `CHANGELOG.md`。

### 修改文件（摘要）

- `backend/main.py`：新增 `/api/evidence`、`/api/approvals`、`/api/approvals/{id}/decision`、`/api/runs`、`/api/runs/{id}/release`、`/api/tasks`、`/api/memory/delete-request`、`/api/memory/items/{section}/{id}`；lifespan 创建 EvidenceRegistry / ApprovalStore / RunStore / TaskStore；记忆删除审批落地。
- `backend/schemas.py`：`WorkflowRequest` 14 个可选字段与 `debug_fail_agent`；`WorkflowCompletion` Step9 字段；`ActionType` 新增 `agent_error` / `agent_retry`；审批 / 任务 / 记忆编辑模型；素材 kind 扩展与验证状态字段。
- `backend/agents/orchestrator.py`：`_traced_run` 真实任务追踪与 QA 故障注入重试；`_finalize_step9` 统一落盘与 completion 载荷；保持旧事件口径。
- `backend/agents/localization_studio.py`：本地化对照 `localization_analysis` 与结构化营销 `marketing_struct`。
- `backend/asset_store.py`：文档上传支持与 MIME / 魔数 / 文本 / SVG 安全检查；`verification_status` / `verification_label` / `evidence_role` / `source`。
- `backend/memory/long_term_memory.py`：记忆编辑、归档、删除；保留来源、人工编辑标记与校验。
- `frontend/app.js`：暂停 / 继续、SSE 重连、14 个可选字段、任务快照 / 恢复、v3 版本支持、Step9 全局桥 `window.OFO_STEP9`。
- `frontend/index.html`：Step9 CSS / JS、v3 版本按钮、产品名更新为「融境智航——全球跨境 OPC 智能决策与执行平台」。
- `backend/config.py`、`backend/main.py`、`backend/schemas.py`、`frontend/app.js`：品牌名 / 导出前缀更新为 Step9 平台名；旧测试中受影响的品牌 / 导出断言同步更新。
- `backend/data/memory_seed.json`：补齐 3 条种子策略缺失的 `source_run`（`seed-2026-11`），保证每条记忆可追溯。
- `test_pipeline.py`：干净环境 `--temp-memory` 时自动由 `memory_seed.json` 初始化，无需预置 `memory_db.json`。

### 兼容性与未改变口径

- 保留五页：`#/workbench`、`#/setup`、`#/studio`、`#/deals`、`#/memory`，保留五个 Agent 与原有 A / B 报价 / 合规 / 记忆核心数字。
- 正常 B：33 事件 / 10 工具 / 1 驳回 / 2 轮复核；A 同样保持；`event_count` 等旧断言不变。
- 旧 API 仍可用；新增字段均在独立键下，旧客户端可忽略。
- 未连接外部平台：所有发布 / 广告 / 邮件 / 建站 / CRM / SMTP 均为本地草稿或本地审批；`external_publish=false`。
- Docker 仅静态校验；真实 LLM 未在本机实测；公网 / HTTPS / 真实数据源未验证。详见 `docs/ACCEPTANCE.md`。

### 测试与真实验收

- 新增 `test_step9.py`：**83 / 83**；`test_step9_ui.py`：**47 / 47**。
- 旧套件回归：Step 2 `113/113`、Step 4 `182/182`、Step 5 `125/125`、Step 6 `45/45`、多页面 UI `68/68`、Step 5 UI `36/36`、Step 6 UI `26/26`、历史核心 UI `17/17`。
- 统一验收运行方式：`.\.venv\Scripts\python.exe scripts\verify_release.py`；真实结果以 `docs/ACCEPTANCE.md` 与 `docs/acceptance_step9.json` 为准。

---

## Step 8 · 2026-12-19 — 对外口径与隐私清理

- 统一作品名与导出命名；清理界面、导出、记忆、文档与路演材料中的非产品身份信息；保留五页、五 Agent、字体与 OPC 实用化能力（详见历史 README / 交接记录）。

## Step 7 · 2026-12-18 — 五页多视图、字体与实用化

- 单页重构为五页 Hash 路由；跨页 SSE 不中断；本地字体系统；输入完整度 / 发布前 8 问 / 首单 SOP 等 OPC 实用面板；`test_multipage_ui.py` 68 项。

## Step 6 · 2026-12-18 — 线索 / 素材 / 平台门禁 / 部署

- 独立站真实留资 → 本地线索；品牌 / 产品图上传；平台审核红线独立门禁；Dockerfile / Procfile / Basic Auth；`test_step6.py` 45 项。

## Step 5 · 2026-12-17 — 跨市场 / 营销 / 报价 / 记忆深化

- 法 / 日市场、多平台营销、五情景敏感性、逐条 `reuse_advice`、首单触达；`test_step5.py` 125 项。

## Step 4 · 2026-12-16 — 双场景与状态保护

- 场景 A / B、成效摘要、旧结果提示、SSE 状态保护、记忆重置、损坏恢复；`test_step4.py` 182 项。

## Step 1–3 · 2026-12-15

- FastAPI / Pydantic / SSE 底座；五 Agent 协同与确定性工具链；双栏工作台；`test_pipeline.py` 113 项与历史 UI 契约。
