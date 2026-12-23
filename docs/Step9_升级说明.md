# Step 9 升级说明 · 融境智航——全球跨境 OPC 智能决策与执行平台

> 版本：Step 9 · 2026-12-19  
> 定位：基于 Step 8 五页 / 五 Agent 工作台，升级为“证据驱动、审批把关、可复盘”的全球跨境 OPC 智能决策与执行平台。  
> 说明：本文档与软件界面一致，不含任何非产品身份信息；全部测试与限制以 `docs/ACCEPTANCE.md` 为准。

---

## 1. 升级一句话

**从“五位 Agent 接力生成”升级为“五位 Agent 在同一套证据、风险、审批与记忆账本上真正协作”。**

保留：五个页面（`#/workbench`、`#/setup`、`#/studio`、`#/deals`、`#/memory`）、五个 Agent、A / B 场景、v1 → 合规驳回 → v2 修复 → 复检通过、阶梯报价、独立站留资与长期记忆。

新增：证据闭环、风险控制闭环、商业记忆闭环、市场情报中心、合规证据链、Agent 调度中心、人工审批中心、任务版本管理、专业任务配置、资料上传、本地化分析、营销中心、v3 人工修订、报价敏感性扩展、响应式与可访问性、SSE 断线重连与暂停 / 继续。

---

## 2. 五个页面的 Step 9 升级

### 01 协同工作台 · 全球指挥中心

- **全球指挥中心**：当前产品 / 市场 / 渠道 / 运行模式 / 阶段 / 事件数 / Run ID / 进度条；一键启动、暂停、继续、停止、重试。
- **7 个核心经营指标**：市场机会评分、合规风险等级、报价毛利率、净利润率、有效询盘数、待审批任务、项目完成度。未运行显示“尚无数据”，不使用虚构指标。
- **Agent 节点深读**：五个 Agent 节点可点击 / 键盘打开详情：角色、当前状态、任务执行次数、尝试、输入引用、输出引用、工具调用、执行日志、错误 / 重试、人工接管、历史记录。
- **治理层四标签**：
  - **风险中心**：过期证据、合规人工确认、到门税费估算、付款条件、体积重、利润底线、认证/检测文件缺失；每条有等级与处理入口。
  - **市场情报 / 证据库**：市场评分 5 因素与可解释性、23 条有效证据 + 1 条过期项、按类型筛选；合规证据链含 v1 驳回 / v2 修复 / 规则表 / 来源 / 检查时间 / 人工状态。
  - **Agent 调度中心**：5 Agent / 7 次真实执行的 Run ID、尝试、状态、耗时、输入→输出、工具调用、错误 / 重试 / 人工接管。
  - **人工审批中心**：6 项阻断审批；逐项通过 / 驳回并留审批人 / 备注 / 时间；本地放行检查。**不连接外部发布平台。**

### 02 任务与素材 · 专业任务 + 资料 + 版本

- **14 个可选专业字段**：产品类别、SKU、材质、尺寸、包装、MOQ、产能、目标客户、目标语言、目的港、贸易术语、品牌语气、价格定位、品牌风格；进入 `WorkflowRequest` 与任务快照。
- **证据资料上传**：说明书 / 检测报告 / 认证文件 / 品牌资料 / 报价文件 / 其他；支持 PDF / TXT / Markdown / 图片，文档 ≤ 6 MB；文档只标记“待人工核验（上传不等于认证通过）”；SVG / script / 伪造内容拒绝。
- **任务版本管理**：同名校验自动 v1 → v2；保存快照、字段差异、恢复、删除；只影响任务底稿，不影响运行 / 线索 / 记忆。
- 保留原输入完整度、9 市场提示、Logo / 产品图上传、场景 A/B。

### 03 独立站与营销 · 跨文化对照 + 全球营销 + v3

- **本地化配置条**：目标国家 / 目标语言 / 目标人群 / 目标渠道 / 品牌语气 / 价格定位 / 品牌风格；与「任务与素材」共享任务底稿，修改后重新运行才改变结果，不静默改写当前运行。
- **本地化分析**：Hero / CTA / 强制披露三项对照：原始中文 → 直译参考（演示对照）→ 本地化版本 → 修改原因 → 文化适配 → 语言风险 → 来源。
- **全球营销中心**：SEO 关键词（核心 / 长尾 / 修饰 / 否定）、Google 广告草稿、社媒帖子、分渠道短视频脚本、邮件主题 / 正文 / 跟进、14 天内容日历；全部“本地草稿 · 待审批 / 平台审核”。
- **v3 人工修订**：编辑 Hero / CTA 生成 v3 草稿，仅本地预览；状态明确“人工修订草稿 · 待重新合规扫描”；v1 / v2 / v3 可切换；不改变 v1 / v2 合规结论。
- 保留独立站桌面 / 移动预览、iframes 留资、发布前 8 问与营销包。

### 04 报价与线索 · Deal Desk

- **询盘管理**：客户 / 公司 / 国家 / 产品 / 数量 / 目标价格 / 付款方式 / 交货要求 / 认证需求 / 当前状态 / 下一步跟进时间。
- **报价 / 利润**：既有 100 / 500 / 1,000 件阶梯、四档贸易术语、FOB / CIF / 到门参考；新增 `business_metrics` 毛利率 / 净利率与公式口径（工具计算，不替代会计口径）。
- **扩展敏感性**：原有 5 个场景 + 原料 +5%、账期 30 → 60 天（演示假设）、订单数量三档；均标“情景分析 · 非预测”，不修改正式报价。
- **人工审批门禁**：显示阻断待办；未通过时不可本地放行；已通过仅 `released_local`（非外部发布）；低利润报价自动追加 `low_margin_quote` 审批。
- 保留线索列表、CSV / JSON 导出、14 天跟进、沟通话术、8 步 SOP。

### 05 长期记忆 · 记忆智能中心

- **检索 / 筛选**：全文搜索、分类筛选、本轮引用、已验证、待复核、已归档、已过期。
- **每条记忆**：类别、市场、标签、来源 run、记录时间、有效期、可信状态（已验证种子 / 待复核 / 人工编辑）、复用建议、**本轮为什么引用**（命中市场 / 品类 / 标签 / 未命中原因）。
- **编辑 / 归档 / 申请删除**：普通编辑保留 `edited_at` / `edited_by` 与来源；归档可恢复；删除必须提交审批，审批通过后才真正删除；审批人与备注留痕。
- 保留本轮复盘 + 长期账本 + 重置演示记忆；`source_run` 完整。

---

## 3. 架构与新增 API

### 运行时数据（全部本地 JSON + 原子写盘）

| 文件 | 内容 | 隔离 |
| --- | --- | --- |
| `memory_db.json` | 长期记忆 | 可用 `MEMORY_DB_PATH` 指向临时目录 |
| `approvals.json` | 审批记录（run / memory delete） | 从 `MEMORY_DB_PATH` 派生 / 可用 `APPROVALS_DB_PATH` |
| `runs.json` | 运行审计（保留最近 80 条） | 派生 / `RUNS_DB_PATH` |
| `tasks.json` | 任务版本（最多 120 条） | 派生 / `TASKS_DB_PATH` |
| `leads.json` | 本地线索 | 既有 `LEADS_DB_PATH` |
| `assets.json` + `uploads/` | 本地上传素材 / 资料 | 既有 `ASSETS_DB_PATH` / `UPLOADS_DIR` |

### 新增 API（详见 `README` 第六节补充）

- `GET /api/evidence?kind=&country=&query=&include_expired=&limit=`
- `GET /api/evidence/{id}`
- `GET /api/approvals?run_id=&status=&limit=`
- `POST /api/approvals/{id}/decision` — `{decision: "approved"|"rejected", reviewer, note}`；`memory_delete` 通过后真正删除记忆。
- `GET /api/runs`、`GET /api/runs/{run_id}`
- `POST /api/runs/{run_id}/release` — 未全部审批通过 409；全部通过返回 `released_local`（`external_publish: false`）。
- `GET /api/tasks`、`POST /api/tasks`、`DELETE /api/tasks/{id}`
- `PATCH /api/memory/items/{section}/{item_id}` — 编辑 / 归档 / 恢复。
- `POST /api/memory/delete-request` — 只创建 `memory_delete` 审批，不直接删除。

### 运行追踪与故障注入

- `RunTrace` 通过 `_traced_run` 包裹五个阶段；正常不增加 SSE 事件，保留 B 场景 **33 事件 / 10 工具 / 1 驳回 / 2 轮复核**。
- QA 专用 `debug_fail_agent`（`exclude=True`，不进 OpenAPI）指定 Agent 时：真实记录一次失败（`error_code=INJECTED_TRANSIENT`）→ `agent_error` → `agent_retry` → attempt 2 成功；事件数 35、任务数 8；仅用于验证失败 / 重试与审计。
- LLM 生成的 claim 仍由规则工具重扫；未通过时走既有 v1 驳回 / v2 修订路径。

---

## 4. 证据与合规口径

- 证据条目字段：`id / kind / title / publisher / url / published_at / retrieved_at / valid_until / countries / categories / trust / access_method / is_live / summary / excerpt / caveat / match_keywords`。
- 24 条种子：24 = 10 条市场入口（9 国 + 欧盟 Access2Markets）+ 9 条合规规则/平台红线 + 5 条报价假设；其中汇率 `ev-trade-fx-2026q4` 已于 2026-12-15 过期（当前运行触发提醒与审批）。
- 全部 `is_live: false`；`access_method: seed_reference_index` 或 `demo_snapshot`；`notice` 明确“离线内置索引 / 演示快照，不代表实时抓取，不构成法律、税务或投资意见”。
- 官方链接为证据索引；正式交易前仍需目标国律师、税代、货代、认证机构与平台复核。
- 市场机会评分：价格 25 / 合规 20 / 证据 20 / 市场 15 / 平台 20 = 100；每项列出 raw、score、max、rationale、uncertainties、disclaimer；仅内置演示启发式。

---

## 5. 诚实边界（必须读）

- 本机未配置真实 LLM Key；默认高保真沙箱由确定性工具 / 规则 / 模板组成；真实模式未在本机验证。
- Docker CLI 当前不可用：Dockerfile / Procfile / `.dockerignore` 只做静态检查，未实机 build/run。
- 未连接建站 / 广告 / SMTP / CRM / 物流 / 税率 / 认证数据库；不宣称已接入；`released_local` 仅在本地留痕，不对外发布。
- 汇率、运费、关税、平台费率、合规规则是内置演示快照 / 静态规则，不是实时数据或法律意见。
- 市场评分是演示启发式；不使用虚构市场规模或竞品价格。
- v3 只支持当前人工编辑 Hero / CTA 的本地草稿；不会自动重新合规扫描；编辑更多字段与重新扫描为后续扩展。
- 资料上传成功不等于认证通过；不会自动补录证书编号；证书须品牌方与人工核验。
- 审批为本地单用户演示；无正式多账号 / 角色 / SSO 权限体系；公网部署前需配置 `APP_ACCESS_PASSWORD`、HTTPS、反向代理与持久卷。

---

## 6. 验收与复跑

```powershell
# 全量验收（自动启动临时服务 / 浏览器；生成 docs/ACCEPTANCE.md）
.\.venv\Scripts\python.exe scripts\verify_release.py

# 单跑 Step 9
.\.venv\Scripts\python.exe test_step9.py --timeout 180
.\.venv\Scripts\python.exe test_step9_ui.py
```

- `docs/ACCEPTANCE.md`：机器生成的真实结果（PASS / FAIL / NOT RUN + 日志链接 + 未运行事项）。
- `docs/acceptance_step9.json`：机器可读结果。
- `docs/acceptance_logs/`：每个套件的最近日志尾部。
- 新截图：`docs/screenshots/63-step9-workbench.png`、`64-step9-setup.png`、`65-step9-studio-localization.png`、`66-step9-deals.png`、`67-step9-memory.png`、`68–72-step9-390-*.png`、`73-step9-approvals-pending.png`、`73b-step9-approvals-released.png`、`74-step9-scheduler.png`、`75-step9-evidence-chain.png`、`76-step9-agent-detail.png`、`77-step9-v3-draft.png`、`63b-step9-risk.png`。
- 作品演示 PDF：`docs/融境智航_Step9_作品演示.pdf`（12 页 16:9；源 HTML 与构建脚本在 `docs/demo/`；干净演示截图在 `docs/demo/assets/`）。
