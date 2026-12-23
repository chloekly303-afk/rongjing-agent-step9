# 融境智航——全球跨境 OPC 智能决策与执行平台

> RongJing Agent · Global Cross-Border OPC Decision & Execution Platform  
> 在线展示页（GitHub Pages）：https://chloekly303-afk.github.io/rongjing-agent-step9/ ｜ 源码仓库：https://github.com/chloekly303-afk/rongjing-agent-step9


> 面向跨境“一人公司（OPC）”的五 Agent 智能决策与执行平台：以证据闭环、风险控制、人工审批与商业记忆，把市场雷达、跨文化本地化、合规复核、B2B 阶梯报价、线索跟单与长期复盘串成一条可追溯、可审计、可执行的工作流。

**Step 9 已交付（本包）**：在五页 / 五 Agent 工作台之上新增 **证据闭环、Agent 协作闭环、风险控制闭环、商业记忆闭环**；新增市场情报中心、合规证据链、Agent 调度中心、人工审批中心、任务版本管理、14 项专业任务配置、资料上传、本地化对照、全球营销中心、v3 人工修订、报价敏感性扩展、记忆智能中心，以及暂停 / 继续、SSE 自动重连、响应式与可访问性升级。**没有把演示说成已接入真实平台**：全部证据 `is_live=false`，审批后只做本地放行（`external_publish=false`）；Docker 实机构建、真实 LLM、公网与真实数据源仍明确标记为未验证（见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) 与 [docs/Step9_升级说明.md](docs/Step9_升级说明.md)）。

历史步骤均保留：Step 1 FastAPI / Pydantic / SSE 底座；Step 2 五 Agent 合规辩论闭环、确定性工具链与长期记忆；Step 3 双栏工作台；Step 4 双场景、成效摘要、记忆重置与 SSE 状态保护；Step 5 重置当前任务、逐条 `reuse_advice`、冷启动触达、多平台内容、关键词词库；Step 6 真实线索、Logo / 产品图、平台审核门禁、Dockerfile / Procfile / 可选访问口令；Step 7 五页 Hash 路由与本地字体；Step 8 对外口径清理。SSE 在页面内切换时保持运行，不因切页而中断。

---

## Step 9 交付速览（先看这一页）

| 维度 | Step 9 交付 |
| --- | --- |
| **产品名** | 融境智航——全球跨境 OPC 智能决策与执行平台（界面 / 标题 / 导出 / 文档统一） |
| **保留** | 五个页面 `#/workbench` `#/setup` `#/studio` `#/deals` `#/memory`；五个 Agent；A / B 场景、合规驳回→修订→复检、阶梯报价、独立站留资、长期记忆；正常 B 场景 33 事件 / 10 工具 / 1 驳回 / 2 轮复核不变 |
| **证据闭环** | 24 条离线证据（`evidence_seed.json`，`is_live=false`）+ 过期提醒（汇率 `ev-trade-fx-2026q4`）+ 市场评分 5 因素 + 合规证据链（规则 / 来源 / 检查时间 / 人工状态） |
| **协作闭环** | RunTrace：5 Agent / 7 次真实执行、输入→输出引用、工具调用、耗时、尝试、错误 / 重试；点击 Agent 节点可深读；`POST /api/workflow/stream` 仍保持旧事件口径 |
| **风险 / 审批** | 风险中心；6 项阻断审批；未审批放行 409；逐项通过 / 驳回留痕；本地放行 `released_local`；`external_publish=false` |
| **商业记忆** | 搜索 / 分类 / 本轮引用 / 已验证 / 待复核 / 已归档 / 已过期；每条 why_referenced；编辑 / 归档 / 删除审批；审批通过后才真正删除 |
| **五页升级** | 01 全球指挥中心 + 7 指标 + Agent 详情 + 治理四标签；02 14 项专业简报 + 资料上传 + 任务版本管理；03 本地化配置条（国家 / 语言 / 人群 / 渠道 / 语气 / 价格 / 风格）+ 本地化对照 + 营销中心 + v3 人工修订；04 询盘管理 + 扩展敏感性 + 审批门禁；05 记忆智能中心 |
| **可靠性** | 暂停缓冲 / 继续；SSE 首请求断线自动重连一次；QA 故障注入 `debug_fail_agent` → 失败重试（33→35 事件，仅故障场景）；所有运行 / 审批 / 任务 / 记忆原子落盘、损坏备份 |
| **验收** | 新增 `test_step9.py` **83/83**、`test_step9_ui.py` **47/47**；旧套件 113 / 182 / 125 / 45 / 68 / 36 / 26 / 17 全部回归通过；详见 [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)（机器生成） |
| **未验证 / 不做假** | Docker 实机 build/run、真实 LLM、公网 HTTPS、真实数据源 / 外部平台发布均 **NOT RUN**；不宣称已接入建站 / 广告 / SMTP / CRM |

### Step 9 新文件与文档索引

- 产品升级说明：[docs/Step9_升级说明.md](docs/Step9_升级说明.md)
- 8 分钟演示脚本：[docs/演示说明_Step9.md](docs/演示说明_Step9.md)
- **作品演示 PDF（12 页 16:9，真实界面配图）**：[docs/融境智航_Step9_作品演示.pdf](docs/融境智航_Step9_作品演示.pdf)（源文件与生成脚本：`docs/demo/`）
- 机器真实验收：[docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) · [docs/acceptance_step9.json](docs/acceptance_step9.json) · [docs/acceptance_logs/](docs/acceptance_logs/)
- 版本记录：[CHANGELOG.md](CHANGELOG.md)
- 代码：`backend/evidence_registry.py`、`backend/governance.py`、`backend/approval_store.py`、`backend/run_store.py`、`backend/data/evidence_seed.json`、`frontend/step9.css`、`frontend/step9.js`
- 测试：`test_step9.py`、`test_step9_ui.py`；统一验收：`scripts/verify_release.py`
- 演示材料：`docs/融境智航_Step9_作品演示.pdf`（12 页）；`docs/demo/作品演示_Step9.html` + `docs/demo/build_demo_pdf.py`（可重建）；`docs/demo/assets/`（干净的实机演示截图）
- 新截图：`docs/screenshots/63–77`（1440 / 390 / 证据链 / 调度 / 审批 / Agent 详情 / v3）

### Step 9 快速运行

```powershell
cd RongJing_Agent_Step9
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
# 打开 http://127.0.0.1:8000/
```

> 完全干净的环境：本项目无需预置 `backend/data/memory_db.json`；`test_pipeline.py --temp-memory` 会由 `memory_seed.json` 初始化临时库。真实运行库、线索、素材、上传、审批、运行、任务数据均不进入交付 ZIP。

---

## 〇、作品定位与设计原则

| 项目 | 内容 |
| --- | --- |
| **作品名称** | **《融境智航——全球跨境 OPC 智能决策与执行平台》** |
| 英文副标 | `RongJing Agent · Global Cross-Border OPC Decision & Execution Platform` |
| 产品定位 | 面向跨境一人公司（OPC）的五 Agent 智能决策与执行平台：把市场判断、跨文化本地化、合规审查、B2B 阶梯报价、线索跟单、人工审批与复盘记忆串成一条有证据、有门禁、有审批、可审计的工作流 |
| 对外口径 | 界面、页面 title、记忆库、导出文件名、文档与路演材料只保留产品名与通用业务内容；不包含非产品身份信息。历史版本中的非产品标识已从交付目录移除 |
| 命名规则 | 品牌统一为“融境智航”；导出统一为 `融境智航_全球跨境OPC智能决策与执行平台_<产物>_<市场>_<产品>_<版本>.<ext>`；线索 CSV / JSON 同规则 |

### 设计原则：人机协同 × 跨文化 × 合规优先

| 设计原则 | 作品机制 | 界面与验收落点 |
| --- | --- | --- |
| **人机协同** | 人给目标、约束与最终判断；五位 Agent 接力研究、生成、审查、报价与复盘；合规官独立打回，v2 复检通过才放行；修改输入重跑由人掌控 | 工作台实时过程与时间线；亮点速览“设计原则”；SSE 过程可观察 |
| **跨文化与合规** | 五语本地化（德/英/法/日/阿）、九市场准入与跨文化商务提示；法规披露 + 平台广告红线双闸；质量区不替代必填披露 | 任务与素材页 9 市场提示；A/B v1→v2 真实驳回；平台门禁；C/D 多市场回归 |
| **多智能体分工** | 市场雷达 → 本地化工作室 → 合规批判官 → 询盘成交官 → 记忆复盘官；工具算账、规则审查、共享 runtime 与记忆 | 五 Agent 团队条、六段流水线、时间线；跨页产物挂载；`reuse_advice`、种子 1 / 3 / 3 |
| **为一人公司而设计** | 一个 OPC 也能拿到团队级交付：多市场定位、可上线独立站与营销物料、B2B 阶梯报价与首单履约、线索跟单与复盘 | 五页工作台；C 法国美妆 / D 日本电子；B2B 阶梯价、邮件、SOP、线索导出 |
| **可交互 · 可复现** | 交互式工作台 + 真实 DEMO；确定性计算与规则；证据 / 风险 / 审批 / 记忆四条闭环；本地双模（真实 LLM + 高保真沙箱）；默认免登录、离线零 CDN | 全量测试 83/47 + 68/36/26/17 + 125/45/182/113；字体/截图/文档可复跑；Dockerfile / Procfile 静态检查；未验证项单独标注 |

## 一、作品定位与 Step 5 / 6 / 7 / 8 交付总览

| 能力 | 主要实现位置 | 说明 |
| --- | --- | --- |
| 商机与合规雷达 | `agents/market_radar.py`、`agents/common.py`、`tools/compliance_rules.py` | 目标市场画像 + 切入机会雷达 + 潜在买家画像 + 产品×国家红线 + 价格带 + 30 天首单打法 + 跨文化商务沟通提示；所有数字仍来自工具与规则库 |
| 本地化建站与营销 | `agents/localization_studio.py`、`agents/i18n.py`、`tools/compliance_rules.py` | 落地页 07 节本地询盘表单、05 节质量与合规保障区、CTA 指向 `#inquiry`；营销包 v2 新增 5 平台社媒文案与标签组、4 条分渠道短视频脚本、关键词词库、首单冷启动触达（开发信/LinkedIn/达人/跟进 + 6 条渠道路径）、平台广告审核关注点 |
| 合规辩论 | `agents/compliance_critic.py`、`tools/compliance_rules.py` | 违规定位上下文、产品专项核查、整改要求、修复确认、“保留并强化”；平台广告/内容审核关注点与法规并行（雷达与营销包双处输出） |
| 报价与跟单 | `tools/trade_calculator.py`、`agents/inquiry_closer.py`、`agents/i18n.py` | 体积重/计费重、四档贸易术语、单位成本拆解、五情景敏感性；买家诉求/目标价/MOQ/交期/付款/DDP；个人化双语邮件（清晰称谓、条款摘要、交期/合规/有效期、行动指引与落款）、14 天跟进、履约风控、跨文化提示 |
| 长期记忆复盘 | `agents/memory_strategist.py`、`memory/long_term_memory.py` | 标签、买家诉求、首轮跟进、计费重/贸易术语、报价卡 + 履约卡；每条踩坑/策略新增独立 `reuse_advice` 并逐条展示；种子/重置/损坏恢复保留 |
| 多页面前端 | `frontend/index.html`、`pages.css`、`app.js` | 五页 Hash 路由 + 持久顶栏；全局启动/停止/重置；工作台、任务与素材、独立站与营销、报价与线索、长期记忆五页分工；跨页 SSE 不中断；保留亮点速览、旧结果提示、`reuse_advice`、中文文件名导出 |
| 字体与排版 | `frontend/assets/fonts/`、`pages.css`、`styles.css` | 本地 Noto Sans SC / Noto Serif SC 子集 + Instrument Serif / Manrope / IBM Plex Mono；正文 14.5px / 行高 1.75；辅助标签 10.5px+；页面大标题 clamp；390px 全页无溢出 |
| OPC 实用面板 | `frontend/app.js`、`pages.css` | 输入完整度、目标市场提示、发布前 8 问、首单 8 步 SOP、线索下一步建议、报价 KPI、素材说明、结果入口 |
| 线索 / 素材 / 平台门禁 | `backend/lead_store.py`、`backend/asset_store.py`、`backend/main.py`、`agents/compliance_critic.py`、`tools/compliance_rules.py`、`frontend/app.js` | 独立站真实留资 → 本地 `leads.json` → 报价与线索页 / CSV/JSON；Logo/产品图本地上传 → 独立站与营销物料；平台红线进入 `debate_reject` / `debate_pass` |
| 部署与安全 | `Dockerfile`、`Procfile`、`.dockerignore`、`.env.example`、`backend/main.py` | 单容器/平台启动；SSE 禁缓冲头；默认免登录，可选全站 Basic Auth；持久卷与只读/非 root 容器；健康检查公开 |
| 工程收口与测试 | `.env.example`、`backend/config.py`、`test_*.py` | 125 Step5 后端 + 45 Step6 后端 + 182 Step4 + 113 Step2；68 多页面 UI + 36 Step5 UI + 26 Step6 UI + 17 历史契约；Docker 仅静态校验（当前环境无 Docker CLI） |

### 本轮精准补缺（六项）

| 缺口 | 落地结果 |
| --- | --- |
| 顶部缺少独立重置 | 顶栏新增 `重置当前任务`：清空时间线、产物、旧结果提示，恢复当前场景输入，运行状态回到「待命」；不删除长期记忆，toast 明确说明；与长期记忆页的「重置演示记忆」分离 |
| 记忆缺少逐条复用建议 | 种子与新增踩坑/策略均带独立 `reuse_advice`；长期记忆页逐条展示 `REUSE / 后续复用建议`，`memory_insight` 也同步写出 |
| 首单冷启动触达 | 新增 6 条渠道路径与跟进节奏；目标语言开发信、LinkedIn/社群 DM、达人/联盟邀约、第 2 个工作日跟进话术；按目标市场与产品事实生成，非通用占位 |
| 多平台/分渠道/关键词 | 营销包 v2 新增 TikTok / Instagram / LinkedIn / X / Pinterest 五平台专属文案与标签；TikTok / Reels / YouTube Shorts / 独立站首屏四条分渠道脚本；核心词/长尾词/修饰词/否定词与风险词管理 |
| 平台规则与邮件完整度 | 新增 8 条平台广告/内容审核关注点（法规并行）；报价邮件加入个人化称谓、条款摘要、交期/合规/有效期、下一步行动与完整落款；条款去掉易被误扫的百分号写法 |
| 窄屏与多市场回归 | 5 个 Tab 在 390/768 均断言无溢出/遮挡；法国美妆（fr）与日本电子（ja）全流程通过；C/D 均产出 5 类产物、v2、报价与记忆 |

### Step 6 产品闭环升级（五项）

| 本轮升级 | 落地结果 |
| --- | --- |
| 线索留资闭环 | 独立站 CTA 从“Add to cart / Jetzt bestellen”统一为“Request a quote / Angebot anfragen / Demander un devis / 見積を依頼 / اطلب عرض سعر”；表单校验后经 `postMessage` 交给父页面调用 `POST /api/leads`，保存姓名、邮箱、数量、留言与产品/市场/语言/版本/run 上下文；成功文案明确“已保存”；`GET /api/leads` + 「报价与线索」页 + CSV（带 BOM、防公式注入）/ JSON 导出 |
| 品牌与产品素材 | 输入区「品牌与产品素材」支持 Logo / 产品实拍图上传；后端 `POST /api/assets` 校验 MIME + 文件魔数、限制 4 MB、随机命名、写入本地上传目录；`GET /api/assets/{id}` 以 `nosniff` 返回；独立站页头/首屏与营销包素材区使用已选图片，下拉框可切换已上传素材，「改用内置」回退 01 / SVG；上传/切换会触发旧结果提示 |
| 平台审核门禁 | `scan_platform_redlines` 独立于法规宣称扫描，识别绝对化百分比、认证/监管批准、虚假稀缺、医疗/前后对比、无依据对比、未验证口碑；高风险命中直接进入 `debate_reject`，驳回卡显示“平台广告 / 内容审核门禁”与平台红线计数；v2 清除后 `debate_pass` 明确“平台审核门禁通过 / 平台红线已消除” |
| 部署与可选安全 | `Dockerfile`（Python 3.12-slim、非 root、健康检查、持久卷提示）、`Procfile`（`$PORT`）、`.dockerignore`；SSE 响应头带 `X-Accel-Buffering: no` 与 `Cache-Control: no-cache, no-transform`；默认免登录；设置 `APP_ACCESS_PASSWORD` 后全站 + API 走 HTTP Basic，`/api/health` 豁免，未认证 401 + `WWW-Authenticate` |
| 旧断言与回归 | 旧单页 5 Tab / 抽屉时代的 86 项 UI 测试已按新路由重写为 [test_step3_ui.py](test_step3_ui.py) 的 **17 项历史核心契约**；Step 6 后端 [test_step6.py](test_step6.py) 45 项、多页面 UI [test_step6_ui.py](test_step6_ui.py) 26 项；详见第十一节 |

### Step 7 五页多视图、字体排版与实用化升级（六项）

| 本轮升级 | 落地结果 |
| --- | --- |
| 五页 Hash 架构 | `#/workbench`（默认首页：快捷操作、结果速览、五 Agent 状态、实时协同与合规辩论时间线、工具调用、商机雷达、下一步入口）；`#/setup`（场景预设、任务参数、买家询盘、Logo/产品图与输入完整度）；`#/studio`（独立站 v1/v2、桌面/移动预览、模拟留资、营销物料与发布前检查）；`#/deals`（阶梯报价/成本/邮件、线索列表与导出、8 步首单 SOP）；`#/memory`（本轮复盘 + 长期账本 + `reuse_advice` + 重置管理）。旧线索弹窗、记忆抽屉不再占用主流程。 |
| 持久顶栏与全局运行 | 顶部固定品牌、模式徽章、全局 `待命 / 协同运行中 / 已完成` 状态、启动 / 停止 / 重置与五页导航；页面内容滚动，顶栏不挤占正文；390px 下导航收为 5 列、运行控制收为紧凑图标/主按钮。 |
| 跨页状态与 SSE | 运行从任意页面启动，切页不 abort SSE；工作台时间线、独立站 iframe、报价单、记忆复盘和长期账本按页面独立挂载；切页期间事件、产物与输入 snapshot 持续同步；`Ctrl/⌘+Enter` 全局启动、旧结果提示跨页可见。 |
| 字体栈与本地中文字体 | 新增 `noto-sans-sc-ui-subset.woff2`（约 1.2 MB，项目用字 + GB2312 一级字 3755 + 标点）与 `noto-serif-sc-display-subset.woff2`（约 1.6 MB）；`--display` / `--display-cn` / `--ui` / `--mono` 四级字体栈，中文标题、正文、英文品牌词、数字/代码各司其职；字体许可与子集说明在 `frontend/assets/fonts/README.md`、`frontend/vendor/licenses/`。 |
| 字号 / 行高 / 留白 | 正文 14.5px / 行高 1.75，表单与输入 14.5–15px，标签垫底 10.5px+，页面大标题 `clamp(34px, 4.1vw, 57px)`；Markdown 15px / 1.84，表格 13px；记忆与线索卡片放宽行高与内边距；正文最大阅读宽度约 880px；页面/卡片圆角、间距与内边距统一放大。 |
| OPC 实用化与测试 | 新增输入完整度、九市场提示、发布前 8 问、渠道节奏、首单 8 步 SOP、线索下一步建议、报价/线索 KPI；`marked`/`DOMPurify` 全量本地 vendor，离线不依赖 CDN；UI 测试按新结构重写并新增 `test_multipage_ui.py` 68 项。 |

### Step 8 对外口径与隐私清理（三项）

| 升级 | 落地结果 |
| --- | --- |
| 界面去标识化 | 移除顶栏徽章、主题横条与页头身份标识，恢复中性的 `PAGE FOCUS`；页面 title / meta / 品牌区只保留作品名与英文副标；“融境智航——全球跨境 OPC 智能决策与执行平台”为唯一产品名。 |
| 外部产物去标识化 | 导出文件名统一为 `融境智航_OPC跨境服务智能体工作台_<产物>_<市场>_<产品>_<版本>.<ext>`，不再追加团队后缀；线索 CSV / JSON 同规则；记忆 `owner` 仅保留作品名；后端 app_name / OpenAPI / 登录页 / 启动日志 / Agent 系统提示只使用作品名；文档与路演材料去除全部非产品身份信息；旧命名截图（01–36）与旧命名 PPT/PDF 已移出交付目录。 |
| 防回归 | `test_multipage_ui.py` 新增“全页无非产品身份标识”扫描；`test_step5_ui.py` 检查亮点速览不含身份信息；`test_step6_ui.py` 检查导出文件名只含作品名前缀；三项测试计数保持 68 / 36 / 26，全部通过。 |

### 核心能力速览

- **五页多智能体工作台**：协同工作台、任务与素材、独立站与营销、报价与线索、长期记忆；SSE 跨页不中断。
- **可审计的合规辩论**：法规披露 + 平台广告红线双闸，独立合规官真实打回，v2 复检通过才放行报价。
- **跨文化本地化**：五语独立站 / 营销 / 邮件，九市场准入与跨文化沟通提示；质量区不替代必填披露。
- **算得清的首单报价**：计费重、EXW / FOB / CIF / 到门参考、成本拆解、敏感性与 14 天跟进；线索真实留资与导出。
- **带得走的长期记忆**：标签、报价策略卡、首单履约卡、逐条 `reuse_advice`、种子 1 / 3 / 3 可重置。

![融境智航——全球跨境 OPC 智能决策与执行平台：五页导航、快捷控制、结果速览与商机雷达](docs/screenshots/43-multipage-workbench.png)

### 界面速览（Step 7 多页面版）

**五页初始结构（1440）：**

- [01 协同工作台](docs/screenshots/43-multipage-workbench.png) · [02 任务与素材](docs/screenshots/44-multipage-setup.png) · [03 独立站与营销](docs/screenshots/45-multipage-studio.png) · [04 报价与线索](docs/screenshots/46-multipage-deals.png) · [05 长期记忆](docs/screenshots/47-multipage-memory.png)

**五页 390px 窄屏（均无文档横向溢出）：**

- [390 工作台](docs/screenshots/48-multipage-390-workbench.png) · [390 任务与素材](docs/screenshots/49-multipage-390-setup.png) · [390 独立站与营销](docs/screenshots/50-multipage-390-studio.png) · [390 报价与线索](docs/screenshots/51-multipage-390-deals.png) · [390 长期记忆](docs/screenshots/52-multipage-390-memory.png)

**Step 7 交互与排版：**

- [场景 A 完成态：工作台 + 结果速览 + 商机雷达](docs/screenshots/53-step7-workbench-completed.png)
- [全局旧结果提示：输入修改后跨页可见](docs/screenshots/54-step7-stale-input.png)
- [独立站与营销：v2 改版 + 发布前 8 问 + 渠道节奏](docs/screenshots/55-step7-studio-marketing-b.png)
- [亮点速览（评审视角）](docs/screenshots/56-step7-pitch.png)
- [长期记忆：本轮复盘 + reuse_advice（场景 B）](docs/screenshots/57-step7-memory-reuse-b.png)
- [390px 重置当前任务：清空结果、保留记忆与线索](docs/screenshots/58-step7-narrow-reset-task.png)
- [场景 B 完成态：$82.41 / CIF $61.69 / v2 通过](docs/screenshots/59-step7-workbench-b-completed.png)
- [工作台 v1 驳回卡 + 平台门禁（场景 A）](docs/screenshots/60-step7-reject-card.png) · [成交页报价明细（场景 B）](docs/screenshots/61-step7-deals-quote-b.png) · [760px 记忆账本（完整 reuse_advice 卡片）](docs/screenshots/62-step7-memory-760.png)

**Step 6 闭环（已按多页面刷新）：**

- [品牌 Logo / 产品图上传与预览（任务与素材页）](docs/screenshots/37-step6-assets-upload.png)
- [线索与询盘（报价与线索页）+ CSV/JSON 导出](docs/screenshots/38-step6-leads-inbox.png)
- [浏览器全流程 · 法国美妆](docs/screenshots/39-step6-france-beauty.png) · [浏览器全流程 · 日本电子](docs/screenshots/40-step6-japan-electronics.png)
- [390px 长期记忆 reuse_advice](docs/screenshots/41-step6-narrow-memory-reuse.png) · [390px 重置当前任务](docs/screenshots/42-step6-narrow-reset-task.png)

**历史对照：**


> 43–62 由 `test_multipage_ui.py`（43–52）与 `test_step5_ui.py`（53–62）自动生成；37–42 由 `test_step6_ui.py` 按多页面刷新。当前多页面版本的测试与截图以 37–62 为准；截图 37–62 已按去标识化界面重拍；更早的旧版截图已移出交付目录。

> 评审/路演可直接使用 [docs/PITCH.md](docs/PITCH.md)：一句话定位、四个痛点、协同机制、三条评审记忆点、本轮实测、商业价值、30 秒路演稿、3 分钟结构与答辩速记。
> **答辩稿**：[Word 版](docs/答辩稿_融境智航.docx) ｜ [PDF 版](docs/答辩稿_融境智航.pdf) ｜ [Markdown 源稿](docs/答辩稿_融境智航.md)（约 7 分钟逐字稿、3 分钟压缩版、15 个高频追问、现场操作卡与一页速记）。

> **产品路演 PPT**：[PPTX](docs/pitch/融境智航_产品路演_2026.pptx) ｜ [PDF](docs/pitch/融境智航_产品路演_2026.pdf) ｜ [10 页速览](docs/pitch/deck-overview.png) ｜ [生成说明](docs/pitch/README.md)（10 页 16:9，含演讲者备注；由真实截图与验收数据生成）。

---

## 二、两个场景与推荐演示脚本

| | 场景 A · 德国露营灯 | 场景 B · 美国宠物喂食器 |
| --- | --- | --- |
| 产品 | 便携太阳能露营灯 | 智能无线宠物喂食器 |
| 出厂成本 / 单件重量 | 45 RMB / 0.45 kg | 110 RMB / 1.35 kg |
| 目标市场 / 渠道 | 德国 / 独立站 | 美国 / 独立站 |
| 买手询盘 | Nordhafen Outdoor GmbH；100 / 500 / 1,000 件；CIF Hamburg；CE/WEEE/LUCID；交期与付款 | Northstar Pet Supply Co.；100 / 500 / 1,000 件；CIF Los Angeles；FCC Part 15 / FCC ID、宠物接触材料、BPA/迁移报告、Prop 65；DTC + 区域零售 |
| 合规重点 | CE / WEEE / 包装法 EPR / EU 授权代表 / 德国 Impressum | FCC Part 15 / 宠物接触材料安全 / 加州 Prop 65 / CPSC / UL/ETL（如适用） |
| v1 演示种子 | `100% Eco-Friendly`（环保绝对化） | `FDA Approved`（认证/监管批准误用） |
| v1 缺失披露 | WEEE、Impressum | FCC Part 15 合规声明、宠物接触材料安全声明、加州 Prop 65 提示 |
| 目标语言 | 德语（`lang="de"`） | 英语（`lang="en"`） |
| 计费重（实重 / 体积重） | 0.5 kg（0.45 / 0.469；户外系数 1.05） | 2.5 kg（1.35 / 2.157；宠物系数 1.6） |
| 零售参考锚点（目标净利 30%） | EUR 50.57 | USD 82.41 |
| B2B 100 件档 CIF | EUR 27.91；净利率 29.99% | USD 61.69；净利率 30.00% |
| B2B 100 件档到门参考（CIF+关税+尾程+清关，未含进口 VAT） | EUR 32.88 | USD 68.54 |
| 通过后必填披露 | 4 项 | 3 项（其中 Prop 65 为中等严重度） |

### 场景 A 会看到什么

- v1 落地页与营销包含 `100% Eco-Friendly` 与基础 EU 披露（EU 授权代表 / LUCID），但缺 WEEE 与 Impressum；
- 合规官真实扫描并给出 1 项宣称风险 + 2 项缺失披露；
- 本地化工作室带反馈重写 v2：移除绝对化环保徽章，补齐 4 项必填披露，德语页保持 EUR 50.57 锚点；
- 独立站 v2 新增质量/合规区（CE / REACH / 电池；无无线模块不误列 RED）与真实询盘表单；提交成功会保存线索并显示本地化成功反馈；
- B2B 阶梯报价 100 / 500 / 1,000 件 CIF 为 EUR 27.91 / 27.73 / 27.55（以工具出参为准）；对应到门参考 EUR 32.88 / 32.69 / 32.50；
- 记忆新增本轮 episode，含 WEEE / Impressum 教训和「100% Eco-Friendly」驳回原因；策略新增“首单履约”卡片。

### 场景 B 会看到什么

- v1 落地页与营销包含 `FDA Approved`、英文生活方式主标题与宠物喂食器卖点；缺 FCC Part 15、宠物接触材料与 Prop 65 三项披露；
- 合规官命中 `CERT_MISUSE` 并列出 1 项宣称风险 + 3 项缺失披露；通过后 v2 **同时**在落地页与营销包补齐三项披露；
- v2 独立站为英文：`Smart Wireless Pet Feeder` / `Dinner on time, even when you're away.` / `Meals on schedule` / `Wi-Fi app control` / `Low-jam dispensing` / `Tool-free cleaning` / `Long workdays` 等北美生活场景；
- 内联 SVG 是带食盆、粮桶、Wi-Fi 弧线与手机定时的宠物喂食器插画（不是复用露营灯或宠物水瓶）；
- 体积重改变报价：1.35kg 实重按品类系数 1.6 估箱规，体积重 2.157kg → 计费重 2.5kg（0.5kg 进位），国际运费 ¥163；B2B 阶梯 100 / 500 / 1,000 件 CIF 为 USD 61.69 / 61.21 / 60.72（到门参考 68.54 / 68.04 / 67.53）；零售锚点 USD 82.41，净利率约 30%；
- 记忆的下一轮建议自动切换为美国 FCC / 宠物接触材料 / Prop 65 要点，不再出现德国 Impressum 四件套建议；同时沉淀美国“首单履约”策略。

### 推荐 5 步演示

1. 打开工作台；可先点顶部「亮点速览」看未运行时的评审速览（明确不虚构数字），关闭后确认 **场景预设** 处于 `A 德国 · 露营灯`，点击「启动多 Agent 协同」；
2. 观察左栏时间线的 **驳回（定位上下文 + 产品专项）→ v2 修订 → 通过（修复确认 + 保留强化）**；摘要栏由「待运行」变成 `1 轮打回 → v2 合规通过`；
3. 在右栏查看 v1/v2、报价单 1.1 买家诉求 / 2.3 计费重 / 2.4 贸易术语 / 2.5 成本拆解 / 2.6 敏感性 / 5.1 履约风控 / 5.2 沟通提示；在独立站 07 节填写询盘表单并提交，线索会保存到本地；
4. 回到参数栏修改成本等输入，观察“当前输入已修改、下方仍显示上次结果”的提示；可“恢复上次输入”或“用当前输入重新运行”；点击 **B 美国 · 喂食器** 时旧结果清空并明确提示，再启动走美国 FCC / 宠物接触材料 / Prop 65 闭环；
5. 点击顶部「亮点速览」复制全文或 30 秒路演稿；打开「长期记忆库」查看带标签的踩坑/策略、逐条 `reuse_advice` 与改写后的历史；如需重新演示，先点顶栏「重置当前任务」（只清当前任务/恢复输入，不动记忆），再在记忆库单独「重置演示记忆」回到 1 / 3 / 3。
6. Step 6/7 增量演示：在「任务与素材」上传品牌 Logo / 产品实拍图（可选）再启动；在「独立站与营销」07 节表单提交后，切到「报价与线索」查看真实保存的询盘并导出 CSV / JSON；驳回卡与通过卡会显示平台广告 / 内容审核门禁；最后可在 390px 宽复验长期记忆账本与「重置当前任务」。

---

## 三、核心新增能力详解

### 3.1 核心成效摘要栏

位置：顶部参数栏下方、左右工作区上方；1440×900 下为单行 5 格，900px 以下折叠为两列，移动端为「市场 / 辩论 / 记忆」全宽 + 报价 / 净利率并排。

| 指标 | 取值来源 | 示例 |
| --- | --- | --- |
| 目标市场 · 核心合规 | 当前运行 / 预览的目标国 + `lookup_compliance_rules.required_disclosures`（与核心规则合并去重） | A：`CE · 包装法 EPR · WEEE · Impressum`；B：`FCC Part 15 · 宠物接触材料 · Prop 65` |
| 合规辩论 | `debate_reject` / `debate_pass` 事件解析出的轮次、版本与修复数量 | `1 轮打回 → v2 合规通过`；副标 `已修复 4 项 · 必填披露 3 项` |
| 参考报价 | 市场雷达独立站 `retail_consumer_price` 的目标净利锚点；同时取 B2B 首档 CIF 作副标 | A：`€50.57` / `B2B 100 件 CIF €27.91`；B：`$82.41` / `B2B 100 件 CIF $61.69`（体积重计费） |
| 净利率 | B2B 首档实际 `net_margin_rate`；未出询盘时回退独立站锚点实际/目标净利率 | A：`29.99%`；B：`30.00%`；副标 `目标净利 30% · B2B 100 件` |
| OPC 长期记忆 | `GET /api/memory`（无快照时回退 `/api/health`） | `2 条`，副标 `踩坑 6 · 策略 4` |

- 初始 / 场景切换后为 **预览态**：目标市场和合规提示来自当前场景，报价 / 净利率为 `—`，状态「待运行」；
- 运行中由工具调用事件驱动：第一次 `lookup_compliance_rules` 更新合规，`calculate_cross_border_quote` 更新锚点 / B2B；辩论事件更新轮次；结束、停止、错误、超时都会更新状态 pill；
- 记忆格子是入口：点击进入长期记忆页；重置成功后同步刷新并做一次轻量脉冲提示。

### 3.2 参数兜底：自动修正并给出提示

| 字段 | 有效区间 | 非正 / 过小 | 超上限 | 非有限 / 非数字字符串 |
| --- | --- | --- | --- | --- |
| `cost_cny` | `0.01 – 1,000,000` | 自动按 `0.01` 处理 | 自动按 `1,000,000` 处理 | 自动按 `0.01` 处理 |
| `weight_kg` | `0.01 – 1,000` | 自动按 `0.01 kg` 处理 | 自动按 `1,000 kg` 处理 | 自动按 `0.01 kg` 处理 |

- 输入可以带千分位、`¥` / `￥` / `CNY` / `RMB` / `元` 等常见格式；空值不会悄悄兜底，仍由 Pydantic 返回 422；
- 修正提示写入 `WorkflowRequest.input_adjustments`（仅服务端生成，`exclude=True` 不回显输入），并写入：
  - 起步 supervisor 事件正文：`参数校正提示：…` 与校正后的成本 / 重量；
  - `workflow_complete.input_adjustments` 数组；
  - 前端完成 toast：`参数已自动校正：…`；
- 前端在提交前对非空但越界的数值显示 warning toast，并把原始值交给后端；非有限值以字符串提交，由后端兜底；表单为空、产品名为空、国家/渠道为空仍在本地拦截；
- 缺失必填字段（如不传 `weight_kg`）仍返回 **422**，不会 500；数值自动校正的 SSE 请求仍返回 HTTP 200。

### 3.3 记忆种子、重置与自动重建

- 初始种子文件：`backend/data/memory_seed.json`，从原 seed 数据中提取：
  - 1 条历史（`episode-seed-001`）、3 条踩坑、3 条策略、3 个优先市场、品牌基因与定价纪律；
- 运行时文件：`backend/data/memory_db.json`（可用 `MEMORY_DB_PATH` 覆盖）；两文件职责分离，避免把运行时增长记录误当种子；
- `POST /api/memory/reset`：
  - 无请求体，线程锁内复制种子、将 `updated_at` 置为当前 UTC、原子写盘并返回完整快照；
  - 响应：`{status:"reset", message, reset_at, counts:{interaction_history,pitfalls,winning_strategies,priority_markets}, snapshot}`；
  - 重置不清理浏览器内的产物 / 时间线，也不清空 `memory_insight`；它只更新记忆库、计数与摘要栏；
- 前端：「长期记忆」页底部「重置演示记忆」→ 页内确认条（`role="group"`，支持 Esc 取消、焦点回到按钮）→「确认重置」；重置过程中按钮禁用；成功 toast + 记忆条目数/摘要刷新；运行中该按钮 disabled，防止写入竞态；
- 损坏恢复：`LongTermMemory` 在构造时发现文件缺失、JSON 无法解析或 Pydantic 结构校验失败时：
  - 把坏的 `memory_db.json` 备份为 `memory_db.corrupt-<UTC时间>-<4位随机>.json`；
  - 用种子重建并原子写回；若坏文件不可备份/不可写，内存中仍持有种子快照，不阻止服务启动；
  - `health.memory.recovered=true`、`health.memory.recovery={reason, detail, backup_path, rebuilt_at, write}`；
  - 前端打开时检测到恢复标记会显示一次 warning toast；手动 reset 后会清除 `recovered` 标记；
- 限制：历史最多 20 条、踩坑 15 条、策略 15 条；踩坑/策略按 lesson 去重；默认单进程文件记忆，因此线上建议 **单 worker**。

### 3.4 SSE 状态保护

- `runToken` + `finalizedToken` 双闸门：旧流的迟到事件、重复收尾与多次点击无法写入新运行；
- 主动停止：`handleStop` 立即 abort 并 finalize 为「已停止」，保留已收到的事件与产物；新运行开始时清零时间线、旧产物、辩论卡片、Tab 红点与摘要状态；
- 网络失败 / SSE 无 `workflow_complete` / 服务端 `error` 事件：分别落到「执行失败」「连接结束」「接口错误」，清理 loading、恢复开始按钮与表单；
- 90 秒无新事件 watchdog：abort 当前流，写出 `TIMEOUT` 错误卡，状态「连接超时」，**不会永久卡在协同运行中**（开发测试通过 `window.OFO_STREAM_STALL_MS` 临时缩短阈值）；
- `dispatchSSE` 拒绝非对象负载；`pagehide` 时 abort 正在进行的流；未知事件忽略；
- 场景切换时清空上一场景的时间线与产物；手动编辑表单不会误触发；重复运行是干净的 33 条 `agent_event`，不会叠加旧事件；
- 场景切换 / 一键 Demo 现在会重置工作区为空态，并同时重置摘要栏预览；如果只想重载表单而不清空结果，可手动修改字段并直接再次启动（新一轮开始时仍会清理）。

### 3.5 场景 B：美国宠物喂食器的合规与本地化增量

- **合规轨道**：`infer_category` 识别 `pet`；`detect_product_flags` 识别 `pet / wireless / battery / electronics`；`_applicable_categories` 返回 `pet + electronics`，因此同时触发 US 基础、FCC 电子与宠物专项；
- **规则**：`US_FCC_PART_15`、`US_PET_CONTACT_MATERIALS`（新增：材料安全、BPA/迁移测试、可清洁性与不得以 FDA 批准替代材料证据）、`US_CALIFORNIA_PROP65`；
- **必填披露**（新增，v2 才会补齐）：
  - `US_FCC_DISCLOSURE`：FCC Part 15 compliance statement + FCC ID / responsible party 占位；
  - `US_PET_CONTACT_DISCLOSURE`：Pet-contact material safety + 304 不锈钢食盆 / BPA-free 粮桶 / 迁移测试占位；
  - `US_PROP65_DISCLOSURE`：California Proposition 65 notice 或豁免评估说明占位；
- **v1 种子**：美国场景使用 `FDA Approved`（`CERT_MISUSE`）；德国/其他场景继续使用 `100% Eco-Friendly`。两端同步出现在 Landing 与 Marketing Pack，确保合规官真实命中；
- **本地化内容**：
  - 产品名：`Smart Wireless Pet Feeder`（并支持多语言）；
  - 主标题：`Dinner on time, even when you're away.`；
  - 功能：`Meals on schedule` / `Wi-Fi app control` / `Low-jam dispensing` / `Tool-free cleaning`（另有 `Pet-contact materials` / `Dual power` 可扩展卖点）；
  - 场景：`Long workdays` / `Weekend getaways` / `Multi-pet homes` / `Everyday feeding routines`；
  - 营销钩子：`The 7 a.m. breakfast? Already handled.` / `Long day at work. Dinner still lands on schedule.` / `A calmer routine for you and your pet.`；
  - 专属内联 SVG 喂食器插画；`pet_feeder` 角色、persona、特征抽取与参数表（4L / 304 不锈钢 / USB-C / 备用电池等）；
- **记忆建议**：`memory_strategist` 按市场选择下一轮建议，美国输出 FCC / 宠物接触材料 / Prop 65 与「不要把 FDA Approved 当合规捷径」；德国保留 EU 四件套与环保徽章建议。

### 3.6 报价模型：从“按实重估算”升级为“按计费重算账”

- **体积重 / 计费重**：`volume = 长×宽×高`；`volumetric_weight = volume / 6000`；`chargeable_weight = ceil(max(实重, 体积重) / 0.5) × 0.5`。未传入箱规时，按品类包装体积系数估算（`pet=1.6`、`outdoor=1.05`、`electronics=1.25` 等），并在结果里标记 `package_source=category_factor`；支持 `package_dimensions_cm=[L,W,H]` 覆盖，标记 `provided`。
  - 场景 A：实重 0.45kg、体积重 0.469kg → 计费重 0.5kg，`billing_basis=volumetric`，锚点保持 EUR 50.57；
  - 场景 B：实重 1.35kg、体积重 2.157kg → 计费重 2.5kg，基础运费 ¥58 + 2.5×¥42 = ¥163；零售锚点变为 USD 82.41，B2B 100 件 CIF 变为 USD 61.69。
- **EXW / FOB / 目的港 CIF / 到门参考**：同一成本、阶梯折扣与目标净利推导；EXW = FOB − 国内操作 − 出口单证；到门参考 = CIF + 预估进口关税 + 尾程 + 清关系数（到岸税基 × 1.0%），不含进口 VAT/GST，明确标注不是正式 DDP 报价；每项带 `delta_previous_*` 与 `is_quoted_term`。
- **单位成本拆解**：以不含 VAT/GST 的净收入为 100%，逐项列 `exw / domestic / doc / freight / insurance / duty / last_mile / platform / payment / marketing / net_profit`，输出 `share_of_net_revenue`、`reconciles` 与说明；B2B 由买方承担的关税/尾程不伪装成卖方成本。
- **敏感性**：FX −3%、FX +3%、运费 −10%、运费 +10%、组合压力（FX −3% 且运费 +10%），输出净利率、pp 变动和单件净利；B2B FOB 下海运费由买方承担，运费情景净利不变（有测试覆盖）。

### 3.7 询盘拆解、邮件、跟进与履约风控

- **结构化诉求**：`_extract_target_price / _extract_moq / _extract_certifications / _extract_lead_time / _extract_payment_mentions / _extract_contact`；目标价支持 `target price USD 50 per unit` 等写法，MOQ 优先显式值（如 300），否则按最低阶梯推定；识别 Net 30 等账期信号；提取联系人与公司；处理样品询问；
- **贸易术语**：默认识别 EXW/FCA/FOB/CIF/DAP/DDP；FOB/CIF 作为主报价术语；买家提 DDP/EXW 时在报价单保留请求、明确“本单主报价按 CIF 出具”并给出四档对照，不擅自承诺到门价；
- **报价单结构**：1 买家意图与风险 → 1.1 买家核心诉求提取与响应 → 2.1 阶梯 → 2.2 成本税费 → 2.3 计费重与包装 → 2.4 贸易术语对照 → 2.5 单位成本拆解 → 2.6 敏感性 → 3 双语邮件（附带资质文件与交期/付款）→ 4 付款与风控 → 5 14 天跟进表 + 5.1 首单履约与风控提醒 + 5.2 跨文化商务沟通提示 → 6 计算口径。
- **首单履约与风控**：样品费 / 打样周期 / 签样标准；交期以定金到账 + 包装与合规文件确认为起算并留缓冲；30% T/T 定金 + 70% 发货前付清；核验公司、地址、联系人与付款账户；不接受个人账户或第三方代付；验货与单证齐套；汇率/运费复算；素材/商标/评价合规。
- **跨文化沟通**：`agents/common.py` 提供 9 个市场的邮件风格、报价谈判、跟进节奏与关注点（如德国 2–3 个工作日、美国 1–2 个工作日、日本 3–5 个工作日、阿联酋避开周五周六与祷告时段）；同时写入市场雷达、报价单和记忆复盘。

### 3.8 商机雷达与 30 天首单打法

- 在原有 5 节基础上增加：1.1 切入机会雷达（价格空间 / 单件利润 / 物流结构 / 合规门槛 / 验证重点）、1.2 潜在买家画像与首轮验证（按目标渠道分三层）、1.3 跨文化商务沟通提示、3.1 计费重与贸易术语、3.2 敏感性、5 首单 30 天打法（第 1 周上架与合规打底 → 第 2 周询盘试单 → 第 3 周还盘与成本复核 → 第 4 周放大或停止）。
- 验证门槛用可计算公式表达（如可承受 CAC ≤ 单件净利 × 安全系数 0.5–0.7；退货/拒付/尾程后净利率 ≥ 底线），不编造“行业均值”；并明确首单不应大额投放、破底价或把一次性试单当稳定需求。
- “验证重点”按品类给出差异化假设（宠物关注材质/可清洁/防卡粮/断电续航；户外关注季节性与防护；电子关注兼容/售后等）。

### 3.9 合规辩论：产品 × 国家、定位证据与可信 v2

- `scan_marketing_text` 的每个违规新增 `position` 与 `context`（命中位置前后 48 字符的可见文本），前端在违规卡中展示“定位上下文”；
- 新增 `_build_product_focus`：将 CE / RED / REACH / 电池 / CPSC / UL·ETL 等结构项与 `required_disclosures` 联动；无无线模块的德国露营灯会标注 RED 未触发，不误列质量支柱；FCC / 宠物接触材料 / Prop 65 则与缺失披露状态联动；
- 驳回意见新增“页面必填披露清单：共 N 项；本轮缺失 M 项”与“三、产品 × 国家专项审查（结构/覆盖定位）”；整改要求明确不能删空内容规避复核；
- v2 营销包新增“v1 → v2 修订对照”表：违规项用规则编号 + 安全说明，**不复述被驳回原文**（否则复检会再次命中），缺失披露写清补齐动作与依据；通过意见增加“修复确认 + 产品专项 + 保留并强化 + 复核结论”，同时保留原 `N 项必填披露` / `上一轮 N 项…已全部修复` 语义，前端计数解析不变。
- **平台广告 / 内容审核红线门禁（Step 6）**：`scan_platform_redlines` 独立扫描 landing + marketing；`PLATFORM_ABSOLUTE_100`、`PLATFORM_CERT_AUTHORITY`、`PLATFORM_SCARCITY_URGENCY`、`PLATFORM_MEDICAL_ENDORSEMENT`、`PLATFORM_UNVERIFIED_COMPARISON`、`PLATFORM_UGC_UNVERIFIED` 的 high/critical 命中直接阻断，进入 `debate_reject` 的“平台广告 / 内容审核门禁”段并给出片段、常见平台、关注点与修复建议；v2 清除后 `debate_pass` 注明“平台审核门禁通过 / 平台红线已消除”。前端驳回卡/通过卡同步显示 `PLATFORM GATE` 区块与平台红线计数。

### 3.10 独立站质量区、真实线索表单与营销包细化

- 落地页新增 05 质量与合规保障区：只选不替代必填披露的结构性支柱（A：CE / REACH / 电池；B：CPSC / UL·ETL），RED 仅在带无线模块时出现；法务强制披露仍由 `required_disclosures` 控制，保证 v1 缺失 → v2 补齐的辩论真实；
- 07 询盘表单升级为**真实线索留资**：姓名、邮箱、数量、留言；必填 + 邮箱格式校验；提交时 iframe 通过 `postMessage` 把数据交给工作台父页面，由父页面调用 `POST /api/leads` 写入 `backend/data/leads.json`；成功 / 提交中 / 失败三态与“已保存”文案本地化；提交成功后表单重置、线索计数 +1，切到「报价与线索」页即可看到记录。iframe 仍使用 `sandbox="allow-scripts allow-forms"`（无同源权限），不直接访问后端。
- 页面 CTA（顶部 / 首屏 / 尾部）统一指向 `#inquiry`，文案改为询盘语义：`Request a quote` / `Angebot anfragen` / `Demander un devis` / `見積を依頼` / `اطلب عرض سعر`；不再使用 `Add to cart` / `Jetzt bestellen` 这类与本地表单不一致的下单措辞。
- 新增**品牌与产品素材**区：Logo / 产品实拍图上传（PNG / JPEG / WebP ≤ 4 MB）→ 本地 `/api/assets`；工作台可预览、切换已上传素材或“改用内置”；独立站页头/首屏挂载已选图片，未选择时回退内置 01 标记 / SVG；营销包含“品牌与产品素材使用”区块与可预览图片。
- 营销包新增：质量与合规保障、6.1 渠道内容矩阵（TikTok / 图文 / 广告 / 独立站 / B2B）、6.2 首周发布节奏、7 多语种关键词与卖点提炼（English / Deutsch / Français / 日本語 / العربية 五语同表）、8 合规复核与披露（含 v1→v2 对照）、9 复核提示；
- **v2 新增（仅修订版追加，保持 v1 缺失—驳回—v2 补齐的真实辩论）**：10 分平台社媒文案与标签组（5 平台逐条）、11 分渠道短视频脚本（4 渠道）、12 关键词词库（核心/长尾/修饰/否定与风险词管理）、13 首单冷启动获客与触达话术（6 条渠道路径 + 目标语言开发信/LinkedIn/达人/跟进）、14 平台广告 / 内容审核关注点（8 项）。平台审核清单与关键词否定词使用去风险化表述，避免被 scan_marketing_text 误扫为新的违规宣称。

### 3.11 前端：五页路由、亮点速览与微交互

- **五页 Hash 路由（Step 7）**：`#/workbench` 协同工作台、`#/setup` 任务与素材、`#/studio` 独立站与营销、`#/deals` 报价与线索、`#/memory` 长期记忆；默认进入工作台，未知 Hash 回退工作台；支持深链、刷新和浏览器前进后退；标题与导航高亮随路由更新。顶栏保留品牌、模式徽章、全局运行状态、启动/停止/重置与五页导航；页面内容自然滚动，顶栏在桌面端吸附、窄屏回归顶部静态布局。
- **快捷操作与状态**：工作台提供 A/B 快捷场景（与 setup 的场景预设双向同步）、一键 Demo、亮点速览、长期记忆入口；顶栏全局状态覆盖 `待命 / 协同运行中 / 已完成 / 需人工介入`；从 setup 启动后仍停留在当前页，切到工作台可看事件流继续；`Ctrl/⌘+Enter` 全局启动。
- **亮点速览**：评审视角模态，按当前场景与结果拼装定位、四个真问题、协同机制、评审记忆点、本轮实测（含场景 A/B、工具次数、复核轮数、引擎）、商业价值、30 秒路演稿、答辩速记；未运行明确“尚未运行，不虚构实测数字”；支持复制全文 / 30 秒路演稿，Esc 关闭、焦点陷阱与焦点返回；文案已同步五页结构与真实留资闭环。
- **输入变更提示**：运行后修改任一关键字段会显示全局旧结果提示条与变更项；提供“恢复上次输入”“用当前输入重新运行”；改回原值自动隐藏；切换场景/重跑/重置会清空并给出文案；提示条跨页面可见（在 setup 改输入，去工作台仍能看到）。
- **重置当前任务**：顶栏独立按钮；清空时间线、产物、旧结果提示并回到当前场景预设输入，运行状态回到「待命」；不调用记忆重置接口，toast 明确长期记忆未受影响；重置记忆在「长期记忆」页独立确认，不删当前时间线与产物。
- **线索 / 素材 / 平台门禁 UI**：工作台线索入口只作快捷跳转；线索列表与 CSV/JSON 导出移入「报价与线索」页（无弹窗），并给每条线索生成「NEXT · 建议跟进」；素材上传/预览/切换/回退在「任务与素材」页；驳回卡、通过卡显示 `PLATFORM GATE` 区域。
- **微交互**：运行中禁用重复点击、阶段进度、独立站 v1/v2 切换、桌面/移动预览、工具 JSON 展开、复制成功反馈、中文安全文件名下载；`/studio` 内营销包未读红点仍保留。
- **导出健壮性**：文件名去除 `\\ / : * ? " < > |` 与控制字符，保留中文与产品名；工作台雷达、独立站/营销、报价单、记忆复盘各自有复制/下载入口，文件名归入各自产物类型。
- **无障碍与响应式**：亮点速览使用 `role=dialog` + `aria-modal` + 背景 inert；5 个页面在 1440 / 390 断言无文档横向溢出；iframe 内落地页在桌面/移动预览与独立站页内均无页面级溢出；导航、素材上传、线索导出、记忆重置在 390px 可操作。

### 3.12 工程收口与测试

- `.env.example` + `backend/config.py` 零依赖读取（`setdefault`，不覆盖 Shell / 平台变量）；全部配置项与默认值见文件注释；`.env` 只作为本地/部署注入，不提交；
- `test_step5.py`：**125 项**，计算器、询盘解析、A/B、自定义询价、营销五新节、冷启动、平台审核、逐条 `reuse_advice`、法国美妆 / 日本电子后端闭环；
- `test_step6.py`：**45 项**，线索 POST/GET/落盘/校验、素材上传/读取/魔数校验、带素材与无素材 A/B、平台门禁、可选 Basic Auth、SSE 响应头、Dockerfile / Procfile / `.dockerignore` / `.env` 静态检查；
- `test_multipage_ui.py`：**68 项** Playwright（五页路由 + 品牌/privacy 扫描）；五页导航与职责、URL Hash 深链/回退、跨页 SSE（setup 启动 → 切工作台/studio → 完成）、页面级产物挂载与独立复制/下载、线索列表与 CSV/JSON、390px 五页、深链、错误为空；
- `test_step5_ui.py`：**36 项** Playwright（按多页重写，含作品名/设计原则与隐私断言）；亮点速览、A 运行、旧结果提示 / 恢复 / 重跑、场景 B 清空与运行、独立站/营销/报价页内容、记忆 reuse_advice、重置记忆、390px 重置当前任务、错误为空；截图 53–62；
- `test_step6_ui.py`：**26 项** Playwright（按多页重写）；素材上传 / 切换 / 回退、带素材 A、平台门禁、线索提交 / 列表 / 导出、390px 记忆账本与重置、法国 / 日本浏览器流程；截图 37–42；
- `test_step3_ui.py`：**17 项** Playwright（旧单页 5 Tab / 抽屉时代的历史核心契约，按新路由重写）；初始种子、A 完成、独立站 v1/v2、营销修订、报价、记忆、重置分离；原 86 项旧 DOM 选择器已随架构迁移重写，不再作为旧单页测试运行；
- 保留并重跑：`test_step4.py` 182/182、`test_pipeline.py --temp-memory` 113/113。

### 3.13 Step 6 闭环：线索、素材、门禁与面向部署的安全

- **线索存储**：`backend/lead_store.py` 线程锁 + 候选副本 + fsync + 原子替换；`POST /api/leads` 校验姓名/邮箱/数量/长度，`GET /api/leads` 返回最新列表；本地文件为 `backend/data/leads.json`（`LEADS_DB_PATH` 可覆盖），最多保留 500 条；损坏文件备份为 `leads.corrupt-*.json` 并以空库继续。线索含 `id`、`created_at`、姓名、邮箱、数量、留言、`product_name`、`target_country`、`language`、`landing_version`、`run_id`、`source`。独立站不可直接访问后端，由父页面 `postMessage` 代理校验后写入；CSV 导出对 `=`、`+`、`-`、`@` 开头字段加前缀防公式注入。
- **素材存储**：`backend/asset_store.py` 只接受 PNG / JPEG / WebP，校验 MIME 与魔数一致性（拒绝 SVG / 伪造文件），base64 解码上限 4 MB；随机 `asset_<12hex>` 文件名写入 `UPLOADS_DIR`，清单 `ASSETS_DB_PATH` 原子写盘；`GET /api/assets/{id}` 以正确 Content-Type、`X-Content-Type-Options: nosniff` 与长缓存返回；原始文件名只作展示并清洗控制字符。独立站 URL 仅接受 `/api/assets/asset_<12hex>`；营销包素材使用独立区块。
- **平台门禁**：规则在 `backend/tools/compliance_rules.py` 的 `PLATFORM_REDLINE_RULES`；`compliance_critic.py` 合并两件产物的平台风险，阻断条件为 `violations ∪ missing ∪ platform_risks`，并与上一轮平台风险逐条对照；与法规违规同源的片段不重复计入修订反馈，平台独有风险追加修订反馈。A/B 的 v1 “100% Eco-Friendly” / “FDA Approved” 均已触达平台门禁并在 v2 消除。
- **访问口令**：`backend/config.py` 读取 `APP_ACCESS_USERNAME`（默认 `demo`）与 `APP_ACCESS_PASSWORD`（默认空 = 免登录）；`backend/main.py` 的 `optional_access_guard` 在配置口令后对除 `/api/health` 外的页面与 API 做 HTTP Basic 校验，401 返回 `WWW-Authenticate: Basic realm="OFO Demo"`；浏览器首页会弹出原生登录，同源 fetch 自动复用凭据。密码字段 `repr=False`，不写日志。**注意**：这是单口令演示级访问控制，不替代正式账号体系、按用户隔离或 WAF。
- **部署文件**：`Dockerfile` 使用 `python:3.12-slim`，非 root `appuser`，把 `/app/backend/data` 设为可写数据卷，`HEALTHCHECK` 检查 `/api/health`；`Procfile` 用 `$PORT`；`.dockerignore` 排除 `.env`、`.venv`、测试/文档、真实记忆/线索/上传素材；默认路径的数据文件在缺少时自动创建。**Docker CLI 在本机不可用，因此仅完成 Dockerfile/Procfile 静态断言；未在本环境执行 docker build / run**（需在具备 Docker 的机器上执行 README 的命令验证）。

### 3.14 Step 7 多页面架构、字体系统与 OPC 实用化

- **页面映射**：`workbench` 的过程归属工作台；`setup` 承载输入与资产；`studio` 只保留独立站 / 营销两个视图；`deals` 挂载报价与线索；`memory` 挂载本轮复盘与长期账本。原先的线索弹窗、记忆抽屉、工作台 5 Tab 不再存在，避免内容重复和弹窗叠层；「亮点速览」仍作为评审用覆盖层保留。
- **跨页状态**：路由切换只切换 `.page-view` 的可见性，不重建应用、不重启 SSE；`handleArtifact` 将 `market_radar` / `quotation_sheet` / `memory_insight` 分别挂载到工作台雷达 / 成交报价 / 记忆复盘，`landing_page` 与 `marketing_pack` 留在 studio；`state.lastRunInput` / `outcome` / `debate` / `leadCount` / `memoryCount` 全局保持。切页时 `session` 不丢失；刷新页面会回到对应深链，运行中的内存态按浏览器刷新预期重置。
- **字体系统**：保留 Instrument Serif / Manrope / IBM Plex Mono 本地字体；新增 Noto Sans SC 与 Noto Serif SC 子集（项目全部中文 + GB2312 一级字 3755 + 常用标点，fonttools 子集化）；`@font-face` 使用可变字重范围。中文大标题走 `--display-cn`，英文品牌词与数字走 `--display`，UI 正文走 `--ui`，编号/数据/代码走 `--mono`。字体许可、子集来源与字体栈见 `frontend/assets/fonts/README.md` 及 `frontend/vendor/licenses/noto-*-OFL.txt`。
- **字号与版面**：原 CSS 中 6–9px 的辅助字号统一上调（下限 10.5px），表单/输入/正文 14.5–15px，Markdown 正文 15px / 行高 1.84，表格 13px；页面大标题 clamp、章节标题 20–30px；正文宽度约 880px，卡片内边距 18–26px，页面底部留白 56px；两栏间距 16–20px，390px 切换单列并隐藏非必要英文副标。修复了旧版商机雷达、独立站落地页与长表格在窄屏的横向挤压；`overflow-x` 仅由表格自身滚动容器承担。
- **OPC 实用化**：输入完整度按核心字段 / 素材两部分动态提示；九市场提示随目标市场切换；发布前 8 问覆盖绝对化、认证背书、前后对比、促销、评价与隐私；首单 SOP 从 24h 回复到复盘入库；线索建议根据留言/数量生成下一步；这些是前端运营提示，不替代后端确定性报价与合规规则。
- **依赖收敛**：`marked`、`DOMPurify` 从 CDN 优先改为本地 `vendor/` 全量加载；页面运行时无外部字体/CDN 请求，断网也能完整演示。新增字体许可与 sources 说明，不引入任何追踪脚本。

---

## 四、五个 Agent 与编排顺序

```text
总控调度器（系统播报 / HITL）
  │
  ├─ 1. MarketRadarAgent 市场雷达
  │     读取长期记忆（市场偏好 / 定价纪律 / 踩坑）
  │       → lookup_compliance_rules（产品上下文扩展电子 / 电池 / 无线 / 宠物轨道）
  │       → calculate_cross_border_quote（目标渠道 + 独立站锚点 / 保底价）
  │       → market_radar
  │
  ├─ 2. LocalizationStudioAgent 本地化工作室（v1）
  │       → landing_page v1 + marketing_pack v1
  │
  ├─ 3. ComplianceCriticAgent 合规批判官（第 1 轮）
  │       → 独立 lookup + 真实扫描 landing_page / marketing_pack
  │       → debate_reject（违规片段 + 法规依据 + 修复建议 + 缺失披露）
  │
  ├─ 4. LocalizationStudioAgent（v2，带 revision_feedback）
  │       → landing_page v2 + marketing_pack v2
  │
  ├─ 5. ComplianceCriticAgent（第 2 轮）
  │       → 逐条确认已修复、无新增阻断、全部必填披露在落地页与营销包中均出现
  │       → debate_pass（或 HITL）
  │
  ├─ 6. InquiryCloserAgent 询盘成交官
  │       → 解析用户 / 自动生成询盘
  │       → calculate_cross_border_quote（B2B 100/500/1000 阶梯）
  │       → quotation_sheet（报价 + 意图 / 风险 + 双语回复邮件）
  │
  └─ 7. MemoryStrategistAgent 记忆复盘官
          → 真实写回长期记忆 + memory_insight
```

- 合规结论、售价、费率与阶梯价均由确定性工具与规则产生；LLM / 沙箱只负责思考与沟通表达。
- 每个 Agent 的 `thinking`、`tool_call`（含完整 arguments / result）、`artifact_ready` 都会进入 SSE；前端既有 Step 3 的团队条、进度轨、工具 JSON 审计与辩论卡全部保留。
- 所有产物 id 稳定：`market_radar`、`landing_page`、`marketing_pack`、`quotation_sheet`、`memory_insight`；`landing_page` 与 `marketing_pack` 保留 v1/v2 双版本。

---

## 五、快速开始

环境要求：**Python 3.10+**；无 Node 构建、无 `node_modules`。

```powershell
cd first-overseas-order
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

打开：

- 工作台：<http://127.0.0.1:8000/>
- OpenAPI：<http://127.0.0.1:8000/docs>
- 前端设计与交互说明：[frontend/README.md](frontend/README.md)
- Step 5 截图：[docs/screenshots/](docs/screenshots/)

默认进入 **场景 A 德国露营灯**；任务上下文已带德国买手询盘。若要验证自动生成询盘：展开「任务上下文」→「清空并使用系统自动生成」→ 启动协同。

### 没有 Key 时：高保真沙箱；有 Key 时：真实 LLM

没有 `LLM_API_KEY` 也能直接运行：系统自动进入「高保真沙箱」，五个业务 Agent 仍调用 `BaseAgent.think` 的双模客户端，只是返回确定性的高保真沙箱推理，保证离线可复现；价格、关税、物流、支付费率、FOB/CIF、净利与合规判定始终由确定性工具计算，不交给 LLM。

真实模式：

```powershell
$env:LLM_BASE_URL = "https://api.deepseek.com/v1"   # 默认值；可换 OpenAI 兼容端点
$env:LLM_API_KEY = "sk-..."                         # 只放本地/平台 Secret，不提交仓库
$env:LLM_MODEL = "deepseek-chat"
$env:SANDBOX_MODE = "false"                         # true 可强制沙箱
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

然后把前端「演示模式」关掉（或请求体 `demo_mode=false`）。`demo_mode=true` 即使配置了 Key 也强制沙箱，保证演示稳定；真实 API 失败时会自动降级沙箱并标记 `engine_mode=sandbox_fallback`，不会假装真实成功。

### 环境变量（全部可选）

先复制根目录的 [`.env.example`](.env.example) 为 `.env`（不要提交 `.env`）。`backend/config.py` 用标准库轻量读取项目根目录 `.env`（不引入 `python-dotenv`，不覆盖 Shell / 平台已设置的环境变量）；没有 `.env` 时全部使用默认值。离线演示可以保持 `LLM_API_KEY=` 为空，系统自动进入高保真沙箱。

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `LLM_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI / DeepSeek 兼容接口地址 |
| `LLM_API_KEY` | 空 | 为空时自动进入沙箱；只在部署平台 Secret / 本地环境设置 |
| `LLM_MODEL` | `deepseek-chat` | 真实模式模型 |
| `SANDBOX_MODE` | `false` | `true` 时即使有 Key 也强制沙箱 |
| `LLM_TIMEOUT_SECONDS` | `30` | 真实 API 超时 |
| `LLM_CONNECT_TIMEOUT_SECONDS` | `5` | 连接超时 |
| `LLM_FAILURE_COOLDOWN_SECONDS` | `60` | 失败后的熔断冷却 |
| `LLM_MAX_TOKENS` | `900` | 思考输出上限 |
| `EVENT_DELAY_MS` | `20` | SSE 事件节拍（0–2000） |
| `MAX_REVIEW_ROUNDS` | `2` | 合规复核最大轮数（1–4）；超过触发 HITL |
| `CORS_ORIGINS` | `*` | 逗号分隔；线上请收紧到真实域名 |
| `MEMORY_DB_PATH` | `backend/data/memory_db.json` | 运行时长期记忆文件；线上请指向持久化卷 |
| `LEADS_DB_PATH` | `backend/data/leads.json` | 独立站线索 JSON；含个人信息，勿入仓库；线上挂载持久卷 |
| `ASSETS_DB_PATH` | `backend/data/assets.json` | 上传素材清单 JSON；线上挂载持久卷 |
| `UPLOADS_DIR` | `backend/data/uploads` | Logo / 产品图本地存储目录；请随数据卷持久化 |
| `APP_ACCESS_USERNAME` | `demo` | 可选 HTTP Basic 用户名；仅在 `APP_ACCESS_PASSWORD` 非空时生效 |
| `APP_ACCESS_PASSWORD` | 空 | 空 = 免登录；设置后全站 + API 需 Basic 凭据（`/api/health` 豁免） |
| `APP_HOST` / `APP_PORT` | `0.0.0.0` / `8000` | 直接执行 `python -m backend.main` 时生效；uvicorn 命令请用 `--host/--port` |
| `DEBUG` | `false` | 调试开关；线上保持关闭 |

> 记忆种子固定读取仓库内 `backend/data/memory_seed.json`；如果要将种子随项目一起部署，请确保该文件在部署包中。`MEMORY_DB_PATH` 所在目录需要有写权限；损坏备份也会写到同目录。

> 线索与素材同样按“文件 + 进程内状态”运行；**请只运行 1 个 uvicorn worker**，并把 `/app/backend/data` 挂载为持久卷。Docker 部署示例：`docker build -t first-overseas-order .`，`docker run -p 8000:8000 -v ofo-data:/app/backend/data -e APP_ACCESS_PASSWORD=替换为强口令 first-overseas-order`。当前本机无 Docker CLI，本轮只做了 Dockerfile/Procfile 静态检查，未在本环境实际 build/run。

### 后端验收脚本

```powershell
# Step 4 新增：场景 A/B、reset、异常输入、损坏记忆自动重建；全部使用临时记忆，不改真实库
.\.venv\Scripts\python.exe test_step4.py --timeout 180 --report step4_report.json

# Step 5：计算器/询盘解析/新产物/自定义询价/法国美妆+日本电子/冷启动与平台规则；125 项，自动启动临时服务
.\.venv\Scripts\python.exe test_step5.py --timeout 180 --report step5_report.json

# Step 5/7 UI：五页多页面交互、亮点速览、旧结果提示/恢复/重跑、场景 B、记忆重置、390 重置任务；36 项
.\.venv\Scripts\python.exe test_step5_ui.py

# 多页面 UI（新增）：五页 Hash 路由、跨页 SSE、页面产物挂载、390px 全页、品牌/隐私断言；68 项
.\.venv\Scripts\python.exe test_multipage_ui.py

# Step 6 后端：线索 / 素材 / 平台门禁 / 可选访问口令 / SSE 头 / 部署文件静态检查；45 项
.\.venv\Scripts\python.exe test_step6.py --timeout 180 --report step6_report.json

# Step 6/7 UI：素材上传、真实线索与导出、平台门禁 UI、390 记忆账本/重置、法国/日本 UI；26 项
.\.venv\Scripts\python.exe test_step6_ui.py

# 历史核心契约（多页面适配版）：初始、A 闭环、v1/v2、报价、记忆、重置分离；17 项
.\.venv\Scripts\python.exe test_step3_ui.py

# Step 2 回归：113 项；--temp-memory 使用临时副本，不改真实库
.\.venv\Scripts\python.exe test_pipeline.py --temp-memory

# 或对已启动服务执行 Step 2 验收
.\.venv\Scripts\python.exe test_pipeline.py --base-url http://127.0.0.1:8000 --report step2_report.json
```

- `test_step4.py` / `test_step5.py` / `test_step6.py` / `test_multipage_ui.py` / `test_step5_ui.py` / `test_step6_ui.py` / `test_step3_ui.py` 均会自行启动临时 uvicorn（随机端口、临时记忆/线索/素材），退出码 0 表示全部通过；不会改写真实记忆库。
- Playwright 仅作为开发自检依赖（不在 `requirements.txt` 运行时依赖内）；使用本机 Chrome，并更新 `docs/screenshots/` 当前多页面截图（37–62）。UI 测试覆盖五页路由、跨页 SSE、亮点速览、旧结果提示/恢复/重跑、v1/v2、独立站/营销/报价/线索/记忆的页面挂载、复制/下载、记忆重置、重置当前任务、素材上传、线索导出、C/D 多市场与 390px 五页。

### 重置演示记忆（两种方式）

- UI：「长期记忆」页底部 →「重置演示记忆」→ 确认条 →「确认重置」；
- API：

```powershell
curl.exe --noproxy "*" -X POST http://127.0.0.1:8000/api/memory/reset
```

重置只影响长期记忆（历史 / 踩坑 / 策略 / 优先市场 / 品牌基因），不删除浏览器里的当前产物；如需完全干净的画面，重置后刷新页面并重新运行场景。

---

## 六、API 契约

### 1. `GET /api/health`

返回状态、版本、沙箱 / 引擎模式、LLM 配置摘要（不含 Key）、工具清单、能力清单、支持市场与品类、长期记忆统计。Step 4 的 `memory` 中额外包含：

- `recovered`：当前进程是否刚从缺失 / 损坏文件恢复；
- `recovery`：`{recovered, reason, detail, backup_path, rebuilt_at, write}` 或 `null`；
- 其余字段仍为 `pitfalls` / `winning_strategies` / `interaction_history` / `priority_markets` / `updated_at` / `storage_path`。

### 2. `GET /api/memory`

返回 OPC 长期记忆库 JSON（`schemas.MemorySnapshot`）：品牌基因、市场偏好与定价纪律、踩坑、高转化策略与互动历史。完整成功运行后新增的 episode 还包含（允许扩展字段）：

- 成本 / 重量 / 目标净利 / 底线 / 渠道；
- 被驳回原因、最终通过版本；
- 三档推荐报价；
- 合规踩坑 `compliance_lessons`；
- 下一轮可执行建议 `next_round_playbook`（按市场生成）。

### 3. `POST /api/memory/reset`（Step 4 新增）

无请求体；线程安全地把长期记忆恢复为种子并原子写盘。响应：

```json
{
  "status": "reset",
  "message": "演示记忆已重置：历史 1 条 · 踩坑 3 条 · 策略 3 条",
  "reset_at": "2026-12-17T01:39:00Z",
  "counts": {
    "interaction_history": 1,
    "pitfalls": 3,
    "winning_strategies": 3,
    "priority_markets": 3
  },
  "snapshot": {
    "schema_version": 1,
    "updated_at": "2026-12-17T01:39:00Z",
    "pitfalls": [],
    "winning_strategies": [],
    "interaction_history": []
  }
}
```

> 上面的 `snapshot` 仅示出字段结构；真实响应包含完整种子快照。配置 `APP_ACCESS_PASSWORD` 后该接口需要 HTTP Basic 凭据；未配置时免登录，仅适合本地 / 受控演示环境。前端在运行中禁用按钮，公开部署请用访问控制保护。

### 4. `POST /api/workflow/stream`

请求体（场景 B 示例；场景 A 见 `test_step4.py` 或前端预设）：

```json
{
  "product_name": "智能无线宠物喂食器",
  "product_desc": "智能无线宠物喂食器：2.4GHz Wi-Fi + 手机 App 远程定时定量喂食，4L 密封粮仓，防卡粮出粮结构，可拆洗食品级 304 不锈钢食盆与密封粮桶，双电源（USB-C + 备用电池），适合猫犬日常与出行照护。",
  "cost_cny": 110,
  "weight_kg": 1.35,
  "target_country": "美国",
  "target_channel": "独立站",
  "buyer_inquiry": "（Northstar Pet Supply Co. 的美国 DTC / 分销询盘，见前端预设或 test_step4.py）",
  "demo_mode": true
}
```

说明：

- `product_desc` 可省略；省略时使用产品名作为最小描述；
- `target_channel` 可省略，默认 `独立站`；
- 不填 `buyer_inquiry` 时，由 InquiryCloser 按目标国 B2B 场景自动生成高拟真询盘；
- 支持国家：美国、德国、法国、英国、日本、澳大利亚、加拿大、新加坡、阿联酋；`target_country` 接受 `United States`、`Germany`、`UAE` 等别名；
- 支持渠道：独立站、TikTok、B2B询盘；
- 填写 `buyer_inquiry` 时，系统解析贸易术语、目的港、数量、合规文件与账期/赊销信号；风险评级随账期信号上调；
- **Step 6 可选素材**：`brand_logo_url` / `product_image_url` 只接受本系统上传返回的 `/api/assets/asset_<12hex>`；为空时独立站使用内置 01 / SVG 视觉。
- **Step 4 容错**：`cost_cny` / `weight_kg` 非正数、超限、非有限值或不可解析字符串会按第三节的规则自动校正，并写入 `input_adjustments`；缺失必填字段仍返回 422。

SSE 事件（契约不变）：

- `agent_event`：`AgentEvent`（`thinking` / `tool_call` / `debate_reject` / `debate_pass` / `artifact_ready` / `hitl_pause`）
- `artifact`：`ArtifactItem`（同一 id 保持稳定，v2 时版本号递增）
- `workflow_complete`：`WorkflowCompletion`，含 `quote_summary`、`memory_recorded`、`artifacts`、`input_adjustments`
- `error`：异常收尾

`ArtifactItem.type`：`market_radar` / `landing_page` / `marketing_pack` / `quotation_sheet` / `memory_insight`；`format`：`markdown` / `html` / `json`。

> 前端如何把事件映射为团队状态、工具审计、驳回/通过卡、Tab 红点与独立站 v1/v2，见 [frontend/README.md](frontend/README.md)。

### 5. 线索与素材 API（Step 6）

- **`POST /api/leads`**：接收姓名、邮箱、数量、留言，以及可选 `product_name` / `target_country` / `language` / `landing_version` / `run_id` / `source`；校验姓名非空、邮箱格式、数量非空与长度上限；写入 `backend/data/leads.json`；成功返回 `{"status":"saved","message":"...","lead":{...}}`。
- **`GET /api/leads`**：返回 `{"count": N, "leads": [...], "updated_at": "..."}`，按写入顺序（新记录在末尾）；工作台倒序展示最新线索。
- **`POST /api/assets`**：JSON `{kind, filename, mime, data_base64}`；`kind` 支持 `logo / product / manual / test_report / certificate / brand / quotation / other`。图片（Logo / 产品图）为 PNG / JPEG / WebP ≤ 4 MB；文档（说明书 / 检测报告 / 认证文件 / 品牌资料 / 报价文件 / 其他）支持 PDF / TXT / Markdown / 图片 ≤ 6 MB；文档返回 `verification_status=pending_human_review` 与 `verification_label=待人工核验（上传不等于认证通过）`；拒绝 SVG、script、伪造魔数与超限文件。
- **`GET /api/assets`**：素材列表；**`GET /api/assets/{id}`**：返回图片字节，`Content-Type` 为原 MIME，响应含 `X-Content-Type-Options: nosniff` 与长缓存。
- 凭据：默认免登录；配置 `APP_ACCESS_PASSWORD` 后 `/api/leads`、`/api/assets` 与页面一样需要 Basic 凭据（`/api/health` 豁免）。`POST /api/leads` 由独立站父页面调用，iframe 本身无同源权限。

### 6. Step 9 新增 API（证据 / 审批 / 运行 / 任务 / 记忆）

- **`GET /api/evidence?kind=&country=&query=&include_expired=&limit=`**、**`GET /api/evidence/{id}`**：返回登记表、`count` / `expired_count`、每条 `freshness` / `freshness_label` / `days_remaining` / `trust_label` / `is_live` / `notice`；`include_expired=false` 仅返回当前有效证据。
- **`GET /api/approvals?run_id=&status=&limit=`**：返回审批列表与状态计数；审批含 `action / title / reason / risk_level / blocking / evidence_refs / product_name / target_country / reviewer / note / created_at / decided_at`。
- **`POST /api/approvals/{id}/decision`**：`{"decision":"approved"|"rejected","reviewer":"...","note":"..."}`；记录审批人 / 备注 / 时间；若为 `memory_delete` 且通过，返回 `memory_action=deleted` 并真正删除对应记忆。
- **`GET /api/runs?limit=`**、**`GET /api/runs/{run_id}`**：运行审计（Step9 字段、scheduler、release_gate、release_status）；保留最近 80 次。
- **`POST /api/runs/{run_id}/release`**：所有阻断审批未通过时 **409**；全部通过后 **200**，返回 `status=released_local`、`external_publish=false`、`approval_ids` 等；再次调用幂等返回 `released_local`。**不调用外部建站 / 广告 / 邮件平台。**
- **`GET /api/tasks?name=&limit=`**、**`POST /api/tasks`**（`{name, snapshot, note}`）、**`DELETE /api/tasks/{id}`**：任务版本；同名列自动 v1 → v2；快照包含 14 项专业字段；删除只影响任务底稿。
- **`PATCH /api/memory/items/{section}/{item_id}`**：编辑 `lesson / reuse_advice / category / market / tags / archived / valid_until`；自动写 `edited_at` / `edited_by` 并保留 `source_run`。
- **`POST /api/memory/delete-request`**（`{section, item_id, reason}`）：只创建 `memory_delete` 审批，不直接删除；审批通过后删除。
- **`GET /api/health`** 仍保持旧字段；运行时通过 `MEMORY_DB_PATH` / `APPROVALS_DB_PATH` / `RUNS_DB_PATH` / `TASKS_DB_PATH` 可隔离到临时目录；未显式配置时审批 / 运行 / 任务文件由 `MEMORY_DB_PATH` 所在目录派生。

---

## 七、工具、合规与本地化口径

### 报价工具

`backend/tools/trade_calculator.py` 全部使用 Python `Decimal`；输入包括 `cost_cny`、`weight_kg`、`target_country`、`target_channel`、`target_price_foreign` 或 `target_margin_rate`、`category`、`quote_term`、`quantity`、`price_includes_vat`、`quantity_tiers`。阶梯报价对出厂成本应用演示批量折扣（≥100 件 2%、≥500 件 4%、≥1000 件 6%），返回每档 FOB/CIF、预估关税、国际与尾程物流、平台/支付手续费、单件净利与净利率。

本次两组场景的确定性结果（以工具出参为准）：

| 场景 | 零售参考锚点 | 100 件 CIF | 500 件 CIF | 1,000 件 CIF | 100 件净利率 |
| --- | ---: | ---: | ---: | ---: | ---: |
| A · 德国露营灯 | EUR 50.57 | EUR 27.91 | EUR 27.73 | EUR 27.55 | 29.99% |
| B · 美国宠物喂食器 | USD 82.41 | USD 61.69 | USD 61.21 | USD 60.72 | 30.00% |

口径：FOB 成本 = 出厂成本 + 国内操作费（1.5%，最低 ¥4）+ 出口单证费（0.5%，最低 ¥3）；计费重 = max(实重, 体积重) 按 0.5kg 向上进位（未提供箱规时按品类包装系数估算，`pet=1.6`、`outdoor=1.05`）；保险 =（FOB 成本 + 国际运费）× 0.3%；B2B 支付按 PayPal 估算；DTC 计入支付 / 营销预留；VAT/GST 可按含税口径剔除。EXW / FOB / 目的港 CIF / 到门参考四档来自同一基准，到门参考含预估关税 + 尾程 + 1.0% 清关费、不含进口 VAT/GST，不是正式 DDP 报价。所有汇率、运费、关税与费率均为演示用静态规则 / 快照；正式报价前须以货代、海关、收单机构实时数据复核。

### 合规规则库与扫描

- 覆盖 9 个市场（美国、德国、法国、英国、日本、澳大利亚、加拿大、新加坡、阿联酋），市场分组 EU / US / UK / JP / AU / CA / SG / AE；
- 认证 / 注册：CE、UKCA、FCC、UL/ETL、PSE、RCM、IMDA、G-Mark、ECAS/EQM、TDRA、WEEE、包装 EPR、GPSR 负责人、德国 Impressum、电池 / 无线 / 玩具 / 化妆品专项等；
- 产品上下文（名称 + 描述）识别电子、电池、无线、宠物等标签，自动扩展适用轨道；场景 B 为 `pet + electronics`，因此不必把喂食器当普通宠物用品漏掉 FCC；
- Step 4 新增美国宠物接触材料规则：**US_PET_CONTACT_MATERIALS**「宠物接触材料与可清洁性」，要求材料安全、BPA/迁移测试与清洁耐久说明，不得以「FDA 批准」替代材料证据；
- 新增必填披露：**US_FCC_DISCLOSURE**、**US_PET_CONTACT_DISCLOSURE**、**US_PROP65_DISCLOSURE**；EU 原有 4 项（EU 负责人 / LUCID / WEEE / Impressum）保持不变；
- 合规扫描读取真实 HTML 的可见文本与 `alt` / `title` / `aria-label` / `meta content` 等属性，移除 script/style/comment；营销包按 Markdown 扫描；违规项带 `regulation` / `source` / `context` / `position`（定位上下文）；支持德语 / 法语 / 日语 / 阿拉伯语相关词；
- 产品 × 国家专项审查：对 CE / RED / REACH / 电池 / CPSC / UL·ETL 做结构覆盖检查，对 FCC / 宠物接触材料 / Prop 65 / GPSR / EPR / WEEE 与必填披露联动；无无线模块时不误列 RED；通过/驳回意见都把专项结果写入 SSE 与 `runtime.facts`；
- 规则库为**竞赛演示用静态整理，不构成法律意见**；正式销售前请由目标市场专业机构按具体 SKU / HS 编码复核。

### 本地化与内容设计

- 目标语言：德国→de、法国→fr、日本→ja、阿联酋→ar（RTL），其余英语市场→en；
- 产品名与模块化卖点按产品名 / 描述识别；Step 4 新增 `pet_feeder` 角色及 `feed_schedule / app_control / anti_jam / pet_safe_materials / easy_clean / dual_power` 特征，并加入 4L 容量、304 不锈钢与双电源等参数识别；
- 落地页：单文件 HTML5、无外部依赖、响应式；含目标语言商品名 / 主标题、本地货币价格、参数表、信任徽章、质量/合规保障区、FAQ、本地询盘表单、主 CTA、最终 CTA 与合规披露区；露营灯使用内联灯笼 SVG 夜景，宠物喂食器使用专属喂食器 SVG；
- 表单与 iframe：`sandbox="allow-scripts allow-forms"`（无同源权限）；表单用本地 JS 校验，经 `postMessage` 交给父页面 `POST /api/leads` 保存到本地线索库，再展示本地化成功反馈；CTA 统一锚定 `#inquiry`；
- 营销包：两套 15–20 秒 TikTok/Instagram 分镜、2 条本地化社媒贴文、5 个广告标题与标签；场景 B 使用北美生活方式钩子与 `#PetParentLife` 等标签；Step 5 新增质量保障、渠道内容矩阵、首周节奏、五语卖点词表与 v1→v2 修订对照；
- **v1 种子瑕疵按市场切换**：德国 / 其他市场为 `100% Eco-Friendly` + 缺 WEEE / Impressum；美国为 `FDA Approved` + 缺 FCC / 宠物接触材料 / Prop 65。v2 同步移除违规宣称、补齐目标市场必填披露，保持价格锚点与卖点不漂移；
- 本地化语料与合规化模板保证关键声明、价格与披露稳定可复现；LLM / 沙箱负责思考与表达；价格、合规扫描与通过/驳回结论始终由确定性工具与规则判定。

---

## 八、长期记忆与演示复现

- 运行时文件：**`backend/data/memory_db.json`**（可用 `MEMORY_DB_PATH` 覆盖）；种子文件：**`backend/data/memory_seed.json`**。
- 记忆库重置后的状态为种子：**1 条历史、3 条踩坑、3 条验证策略、3 个优先市场**（1 条 seed episode `episode-seed-001`）。运行演示会继续增长；录屏前可用「重置演示记忆」回到此状态。
- 写入方式：`LongTermMemory.record_episode()` 用线程锁 + 候选副本 + 临时文件 + 原子替换；踩坑 / 策略按 lesson 去重；历史上限 20、踩坑上限 15、策略上限 15。
- 每次完整成功运行追加一条 `interaction_history`，记录任务参数、驳回原因、通过版本 `v2`、三档推荐报价（含 EXW / 到门 / 计费重）、买家诉求、首轮跟进、合规教训、下一轮 playbook 与标签；`memory_strategist` 还会生成 `memory_insight`，策略拆出“报价策略卡”和“首单履约卡”。
- **逐条复用建议**：每条踩坑与策略都有独立 `reuse_advice`（种子与新写入均补齐），并在长期记忆页以 `REUSE / 后续复用建议` 展示；`memory_insight` 的“已写回”部分同步输出该字段。`reuse_advice` 是独立字段，不再仅依赖 episode 级 `advice` / `next_round_playbook`。
- 恢复机制：启动时文件缺失 / JSON 坏 / 结构非法 → 备份为 `memory_db.corrupt-*.json` 并用种子重建；`health.memory.recovery` 可审计。手动 reset 只重置种子，不删除备份。
- 测试建议：`test_step4.py` 与 `test_pipeline.py --temp-memory` 都不写真实库；开发 UI 自检也使用临时文件或最终重置。若要保留某次运行结果，请先复制 `memory_db.json`。

---

## 九、目录结构与文件职责

```text
first-overseas-order/
├── backend/
│   ├── main.py                         # FastAPI 入口、健康 / 记忆 / reset / SSE、静态前端托管
│   ├── config.py                       # 环境变量与路径；零依赖 .env 读取；DEFAULT_MEMORY_SEED_PATH
│   ├── schemas.py                      # Pydantic 契约；输入兜底；input_adjustments；MemoryResetResult
│   ├── core/
│   │   ├── llm_client.py               # 双模 LLM 客户端（真实 API + 沙箱 + 熔断）
│   │   └── ...
│   ├── memory/
│   │   └── long_term_memory.py         # 长期记忆；种子加载、reset、损坏备份与重建
│   ├── tools/
│   │   ├── registry.py                 # 工具注册与统一调度
│   │   ├── trade_calculator.py         # 体积重/计费重、四档贸易术语、成本拆解、敏感性、阶梯
│   │   └── compliance_rules.py         # 9 市场规则、US FCC / 宠物接触材料 / Prop 65、扫描上下文
│   ├── agents/
│   │   ├── orchestrator.py             # 总控；参数校正提示；五 Agent 编排；完整 quote_summary
│   │   ├── market_radar.py             # 市场雷达（机会/买家/30 天打法/沟通/合规/价格带）
│   │   ├── localization_studio.py      # v1/v2；质量区、本地表单、渠道矩阵、五语词表、修订对照
│   │   ├── compliance_critic.py        # 定位上下文、产品×国家专项、驳回/通过、保留强化
│   │   ├── inquiry_closer.py           # 买家诉求解析、四档贸易术语、阶梯、跟单与履约风控
│   │   ├── memory_strategist.py        # 复盘；标签/诉求/计费重；报价策略卡 + 首单履约卡
│   │   ├── i18n.py                     # 多语言语料；质量支柱、询盘表单、pet feeder 本地化
│   │   └── common.py                   # 市场/品类/渠道知识 + 9 市场跨文化商务沟通提示
│   ├── lead_store.py                   # Step 6：线索线程安全 / 原子写盘 / 损坏备份
│   ├── asset_store.py                  # Step 6：Logo / 产品图魔数校验、随机命名、本地读取
│   └── data/
│       ├── memory_seed.json            # 初始种子（1 历史 / 3 踩坑 / 3 策略 / 3 市场）
│       └── memory_db.json              # 运行时记忆；不随交付包分发，首次启动从 memory_seed.json 自动创建
├── frontend/                           # 无 Node 构建的五页工作台
│   ├── index.html                      # 顶栏 + 多页面导航 + 5 个 page-view + 素材/表单/报价/记忆/Pitch
│   ├── styles.css                      # 原组件设计系统（字号已整体可读化）
│   ├── pages.css                       # Step 7：五页布局、字体栈、留白、390 响应式与页面级样式
│   ├── app.js                          # Hash 路由、跨页 SSE、产物挂载、场景/摘要/导出/记忆
│   ├── assets/fonts/                   # 本地字体（OFL）+ Noto Sans/Serif SC 子集 + 字体说明
│   ├── vendor/                         # marked / DOMPurify 全量本地加载与许可证
│   ├── favicon.svg
│   └── README.md                       # Step 7 前端说明、交互与 UI 验收
├── docs/screenshots/                   # 37–62 历史 + 63–77 Step 9（1440 / 390 / 证据链 / 调度 / 审批 / v3）
├── docs/ACCEPTANCE.md                  # Step 9 机器生成的真实验收报告（PASS / FAIL / NOT RUN）
├── docs/Step9_升级说明.md              # Step 9 产品 / 架构 / API / 边界
├── docs/演示说明_Step9.md              # 8 分钟完整走查脚本
├── docs/acceptance_logs/               # 每个验收套件的日志尾部
├── scripts/verify_release.py           # 统一验收器
├── docs/PITCH.md                       # 评审速览、30 秒路演稿、3 分钟结构与答辩速记
├── docs/答辩稿_融境智航.*              # 7 分钟逐字稿 / 3 分钟版 / 高频追问 / 操作卡（DOCX、PDF、MD）
├── docs/pitch/                         # 10 页产品路演 PPTX / PDF / 缩略总览 / 生成脚本
├── test_step3_ui.py                    # 历史核心契约（多页面适配版，17 项）
├── test_multipage_ui.py                # Step 7/8 五页路由/跨页 SSE/390px/品牌/隐私 UI 回归（68 项）
├── test_step5.py                       # Step 5 后端深度验收（125 项，临时记忆）
├── test_step5_ui.py                    # Step 5/7 多页面交互验收（36 项，自动截图 53–62）
├── test_step6.py                       # Step 6 线索/素材/门禁/鉴权/部署验收（45 项）
├── test_step6_ui.py                    # Step 6/7 多页面浏览器回归（26 项，截图 37–42）
├── test_step9.py                       # Step 9 后端（83 项，证据 / 审批 / 调度 / 重试 / 记忆 / 文档）
├── test_step9_ui.py                    # Step 9 浏览器（47 项，截图 63–77；暂停 / 重连 / 审批 / v3 / 记忆 / 响应式）
├── test_step4.py                       # Step 4 自动化验收（182 项，临时记忆）
├── test_pipeline.py                    # Step 2 端到端验收（113 项）
├── Dockerfile                          # Step 6：单容器部署（非 root / 健康检查 / 持久卷）
├── Procfile                            # Step 6：平台 $PORT 启动
├── .dockerignore                       # Step 6：排除密钥 / 测试 / 真实线索与素材
├── .env.example                        # 可选环境配置模板（Key/接口/沙箱/端口/记忆/节拍）
├── requirements.txt
├── README.md
└── .gitignore
```

职责速查：

| 目录 / 文件 | 职责 |
| --- | --- |
| `backend/main.py` | API 路由、CORS、SSE、静态托管；`POST /api/memory/reset`；Step 6 增加 `/api/leads`、`/api/assets` 与可选 Basic Auth；SSE 防代理缓冲头；`/` 挂载在 API 路由之后 |
| `backend/schemas.py` | 请求 / 事件 / 产物 / 记忆强类型契约；输入自动校正；`MemoryResetResult` |
| `backend/agents/` | 五 Agent 与 i18n / 共享知识；不直接读写数据库；记忆写回由 `LongTermMemory` 统一负责 |
| `backend/tools/` | 确定性工具与规则；Step 6 平台审核红线 `PLATFORM_REDLINE_RULES` / `scan_platform_redlines`；LLM 不自行计算价格或作合规结论 |
| `backend/data/` | 运行时数据与种子；`memory_db.json` / `leads.json` / `assets.json` / `uploads/` 应挂载持久卷；真实线索与素材不入库 |
| `frontend/` | 纯静态五页应用；Hash 路由 + 跨页 SSE；`marked` / `DOMPurify` 与字体全部本地加载；无需构建 |
| `docs/screenshots/` | 历史截图 37–62 + Step 9 截图 63–77（去标识化界面） |
| `test_multipage_ui.py` / `test_step5_ui.py` / `test_step6_ui.py` / `test_step3_ui.py` / `test_step9_ui.py` / 后端测试 | 自动验收；默认临时记忆、线索、素材、审批、运行、任务与上传目录；浏览器套件自动更新当前截图 |

---

## 十、线上部署检查清单

> **现状说明**：本仓库目前完成的是本地可运行交付；公网主机、域名、HTTPS 与真实 API Key 仍需部署方提供。当前开发机无 Docker CLI，Dockerfile / Procfile / `.dockerignore` 仅做静态检查，尚未实机 build / run。

本项目是「FastAPI 托管静态前端」的单体应用，部署不需要 Node 构建；最简单是 **1 个 uvicorn worker + 一个反向代理**。记忆是文件 + 进程内状态，**不要多 worker 共享同一文件**。

- [ ] **运行时**：Python 3.10+；安装 `requirements.txt`；工作目录为项目根（`backend/` 与 `frontend/` 同级）；不要用 `--reload`。
- [ ] **容器构建**：`docker build -t rongjing-agent .`；`docker run -p 8000:8000 -v ofo-data:/app/backend/data -e APP_ACCESS_PASSWORD=强口令 rongjing-agent`。镜像使用非 root `appuser`，`/api/health` 供健康检查；本轮未实机验证，需在目标主机补跑。
- [ ] **启动命令**：`uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1`；或直接使用 `Procfile` / 容器默认 `CMD`（`$PORT` 为空时回退 8000）。记忆、线索与素材都是文件 + 进程内状态，**不要多 worker**。
- [ ] **环境变量 / Secret**：按 `.env.example` 设置 `LLM_API_KEY`（仅真实模式）、`LLM_MODEL`、`SANDBOX_MODE`、`CORS_ORIGINS`（建议真实域名，不用 `*`）、`MEMORY_DB_PATH`、`LEADS_DB_PATH`、`ASSETS_DB_PATH`、`UPLOADS_DIR`、`MAX_REVIEW_ROUNDS`、`EVENT_DELAY_MS`；可选 `APP_ACCESS_USERNAME` / `APP_ACCESS_PASSWORD`。不要提交 `.env`，Key 与口令只存 Secret。
- [ ] **持久化数据**：把 `MEMORY_DB_PATH`、`LEADS_DB_PATH`、`ASSETS_DB_PATH`、`UPLOADS_DIR` 指到挂载卷（容器默认 `/app/backend/data`）；确保目录可写；首次启动自动创建种子 / 空文件；保留 `.corrupt-*.json` 备份。真实线索与上传素材不入仓库。
- [ ] **HTTPS 与域名**：配置 TLS 证书；Demo URL 使用 HTTPS；确认 `/`、`/docs` 可访问。
- [ ] **SSE 代理**：反向代理必须关闭缓冲并给足超时，否则驳回 / 完成事件会延迟或断流：
  - Nginx 示例（放在 `location /`）：`proxy_http_version 1.1; proxy_set_header Connection ""; proxy_buffering off; proxy_cache off; proxy_read_timeout 300s; proxy_send_timeout 300s; add_header X-Accel-Buffering no;`
  - 保留后端 `Cache-Control: no-cache` / `X-Accel-Buffering: no` 响应头；不要用会缓冲整个响应的无服务器网关。
- [ ] **静态资源与离线**：`marked` / `DOMPurify`、全部字体与样式均为本地文件，运行时不再请求 CDN；断网也可完整演示。上传素材只能由本地 `/api/assets/asset_*` 提供。
- [ ] **启动后冒烟**：
  - [ ] `GET /api/health` 返回 200；`memory.storage_path` 指向持久化路径；
  - [ ] 若配置访问口令：未认证 `/`、`/api/leads`、`/api/memory/reset` 返回 401；`/api/health` 仍 200；携带 Basic 凭据后全部 200；
  - [ ] `POST /api/memory/reset` 返回 200 且计数 1 / 3 / 3；刷新页面摘要栏记忆 = 1；
  - [ ] 上传一张 PNG Logo，独立站页头出现 `/api/assets/` 图片；提交一条独立站询盘后，`GET /api/leads` 与「报价与线索」页出现记录并可导出 CSV / JSON；
  - [ ] 场景 A 完整运行：1 次打回 → v2 通过、摘要约 `€50.57 / 29.99%`；
  - [ ] 场景 B 完整运行：1 次打回 → v2 通过、摘要约 `$82.41 / 30%`；报价单显示计费重 2.5kg 与 100 件 CIF USD 61.69；
  - [ ] 打开「亮点速览」确认可复制；修改成本观察旧结果提示；五页切页与 390px 窄屏可用；
  - [ ] 模拟错误输入（成本 `-5`、重量 `9999999`）仍能完成且出现校正提示；缺失字段返回 422；
  - [ ] 关闭浏览器再打开、换设备访问，确认记忆 / 种子状态符合预期。
- [ ] **安全 / 访问控制**：默认免登录；公网演示请设置 `APP_ACCESS_PASSWORD`（全站 + API HTTP Basic，`/api/health` 豁免）或使用反代 IP 白名单；单口令只是演示级保护，正式使用仍需账号体系、按用户隔离、限流与 WAF；打开 `DEBUG=false`；不要把记忆、线索、备份、`.env` 作为静态文件暴露。
- [ ] **演示前重置纪律**：在受控环境调用 reset 或点 UI 重置；避免在别人正在运行时 reset（前端会禁用，API 本身无锁）；重置后验证 `GET /api/memory` 与摘要栏。
- [ ] **监控与备份**：收集 uvicorn / 代理日志；定期备份 `memory_db.json` 与 `.corrupt-*`；若进程重启，验证种子 / 记忆文件仍可读；保留离线视频与本地启动 fallback。
- [ ] **公网回填**：把最终 HTTPS Demo URL 回填到文档；确认无需扫码 / 无需额外权限即可打开；再检查一次移动端和 Chrome / Edge。
- [ ] **隐私检查**：交付前扫描 `frontend/`、`backend/`、`docs/` 与导出样例，确认不含非产品身份信息；实际运行库与上传素材不进入交付包。

### 上线后快速验证命令

```powershell
$base = "https://your-demo.example.com"
curl.exe --noproxy "*" "$base/api/health"
curl.exe --noproxy "*" -X POST "$base/api/memory/reset"
# SSE 最小冒烟：观察是否逐事件返回、无代理缓冲
curl.exe --noproxy "*" -N -H "Content-Type: application/json" -H "Accept: text/event-stream" `
  -d '{\"product_name\":\"智能无线宠物喂食器\",\"cost_cny\":110,\"weight_kg\":1.35,\"target_country\":\"美国\",\"target_channel\":\"独立站\",\"demo_mode\":true}' `
  "$base/api/workflow/stream" | Select-Object -First 20
```

> 如果 SSE 在线上表现为「一次性刷出」或 60 秒断开，优先检查代理缓冲、读取超时、网关请求超时与 `EVENT_DELAY_MS`；不要用 serverless 短超时网关承载本应用。

---

## 十一、验收记录与可交付状态

### 1. Step 7/8 多页面 UI：`test_multipage_ui.py` → 68 / 68 通过

| 范围 | 结果 |
| --- | --- |
| 路由与导航 | 默认 `#/workbench`；五个 Hash 路由仅显示对应 page-view、导航高亮、标题同步；未知 Hash 回退工作台；`#/studio` / `#/deals` 深链可直达 |
| 页面职责 | 工作台（快捷操作 / 结果速览 / 雷达 / 下一步）、任务与素材（输入 / 素材 / 完整度）、studio（2 个视图 + 预览 + 发布前 8 问）、deals（报价 / 线索 / 8 步 SOP）、memory（复盘 + 账本 + 返回）均逐页断言 |
| 跨页 SSE | 在 setup 点击启动 → 即时切工作台事件继续 → 运行中切 studio 未中断 → 最终工作台完成；保留 33 事件、1 驳回 / 1 通过、平台门禁、雷达与下一步状态 |
| 产物挂载 | 独立站 v1/v2、移动预览、iframe 留资；营销包复制 / 下载；报价单复制 / 下载；线索列表 / CSV / JSON；记忆复盘复制；均按新页面挂载而非旧 5 Tab |
| 390px | 五页逐一断言文档宽度 = 390、仅当前页可见、5 个导航均可见、顶栏高度 ≤ 220；线索卡 / KPI / 导出、记忆与时间线仍可用 |
| 质量门 | `console / pageerror / 失败响应` 全部为空（实际为 `CONSOLE errors/warnings: []`、`PAGE ERRORS: []`、`FAILED RESPONSES: []`） |

运行：`.\.venv\Scripts\python.exe test_multipage_ui.py`（自动刷新 43–52 号截图）。

### 2. Step 5 / 7 UI：`test_step5_ui.py` → 36 / 36 通过

- 亮点速览：未运行不虚构数字；30 秒稿 / 全文复制；Esc 恢复焦点；运行后场景 A/B 动态实测；
- 场景 A：33 事件 / 10 工具 / 1 驳回 / 1 通过；驳回含定位 / 产品专项 / 平台门禁；通过含强化与平台放行；
- 输入变更：跨页旧结果提示 → 恢复输入 → 用当前输入重跑；切换 B 结果清空并回到待命；B 完成后 $82.41 / 30% / CIF 61.69 / 到门 68.54；
- 独立站 / 营销 / 报价 / 记忆：v2 英语询盘、营销 10–14 章节、B 报价明细、`reuse_advice` 逐条；
- 重置：记忆重置 → 种子 1 / 3 / 3；390px 重置当前任务 → 清空时间线与产物、恢复 B 预设 110、保留记忆与线索。
- `CONSOLE errors/warnings: []`、`PAGE ERRORS: []`、`FAILED RESPONSES: []`。

运行：`.\.venv\Scripts\python.exe test_step5_ui.py`（自动刷新 53–62 号截图）。

### 3. Step 6 / 7 UI：`test_step6_ui.py` → 26 / 26 通过

- 素材：内置 01 / SVG → 上传 Logo / 产品图 → 自动选中 → 改用内置 → 下拉恢复 → 独立站 `brand-logo` / `product-photo` 与营销素材区；
- 平台门禁 UI：A 驳回 / 通过卡显示平台红线与放行；
- 线索：独立站 iframe 提交 → 德语保存成功 → `leads.json` 含产品 / 市场 / 版本 / run 上下文 → deals 页卡片 + 下一步建议 → CSV（BOM）/ JSON 导出；
- 390px：记忆账本 `reuse_advice` 可见、无横向溢出；重置当前任务清空结果、恢复 A 预设、保留记忆与线索；
- 多市场：法国美妆 `lang=fr` + “Demander un devis”；日本电子 `lang=ja` + “見積を依頼”；两页完整运行；
- `CONSOLE errors/warnings: []`、`PAGE ERRORS: []`、`FAILED RESPONSES: []`。

运行：`.\.venv\Scripts\python.exe test_step6_ui.py`（自动刷新 37–42 号截图）。

### 4. 后端与历史回归

| 测试 | 结果 |
| --- | --- |
| `test_step5.py`（Step 5 后端） | **125 / 125**；报价/询盘/营销/冷启动/平台审核/`reuse_advice`/C-D 后端闭环 |
| `test_step6.py`（线索/素材/门禁/鉴权/部署） | **45 / 45**；线索 API、素材魔数、平台门禁、可选 Basic Auth、SSE 头、Dockerfile / Procfile 静态检查 |
| `test_step4.py` | **182 / 182**；场景 A/B、reset、输入校正、损坏记忆 |
| `test_pipeline.py --temp-memory` | **113 / 113**；Step 2 德国闭环 |
| `test_step3_ui.py`（历史核心契约 · 多页面适配） | **17 / 17**；初始种子、A 闭环、v1/v2、营销修订、报价、记忆、重置分离。原单页 5 Tab / 抽屉的 86 项旧 DOM 选择器已随架构迁移重写，不再在原单页结构上运行 |

- **Docker**：当前开发机无 Docker CLI，Step 6/7 只做 Dockerfile / Procfile / `.dockerignore` 的静态断言，**未在本机执行 build / run**；需在目标主机补跑。
- **停止 / 网络错误 / SSE 断线 / watchdog**：仍保留 Step 4 实现；新增路由切换不会 abort SSE，运行中切页在 68 项多页面套件中实测；浏览器套件均检查 console / pageerror / 失败响应为空。

### 5. Step 9 专项：`test_step9.py` → 83 / 83，`test_step9_ui.py` → 47 / 47

| 验收点 | 结果 |
| --- | --- |
| 证据来源 / 有效期 / 过期提醒 | 24 条离线证据，四类齐全，`is_live=false`；过期汇率 `ev-trade-fx-2026q4` 触发提醒与 `data_freshness_ack`；FCC 等官方来源可点；A / B 合规范围不越界 |
| 市场评分可解释 | 5 因素、逐项 raw / score / max / rationale、总分等于因素和、不确定性、免责声明；B 90.0 / A，A 86.8 / A |
| 合规驳回 → 修改 → 复检 | 1 条 v1 驳回记录、v2 修复 / 复检通过、平台门禁通过、规则表 ≥10 条、高/关键规则待人工确认；既有 33/10/1/2 口径不变 |
| 五 Agent 真正协作 | 5 Agent / 7 次真实任务（本地化与合规各 2 次）；每次有输入引用、输出引用、工具入参/出参、耗时、依赖；UI 可点击节点查看；调度表 7 行 |
| 人工审批阻断 | 6 项阻断审批；未审批放行 409；逐项通过 / 驳回留痕；全部通过后 200 `released_local`，`external_publish=false`，重复放行幂等 |
| 失败与重试 | 注入 `market_radar` 失败 → 任务失败 `INJECTED_TRANSIENT` → `agent_error` / `agent_retry` → attempt 2 成功；8 次任务、事件 35、工具 10、驳回 1、复核 2；正常 B 仍 33 事件 |
| 暂停 / 重连 | 暂停期间事件数冻结、状态显示已暂停 → 继续完成 33 事件；首请求中断自动重连 2 次请求、重连 1 次并完成 |
| 任务版本 / 专业字段 / 资料 | 同名列 v1 → v2；差异、恢复、删除只影响任务底稿；TXT 检测报告进入“待人工核验”；SVG / script 伪装拒绝；图片 kind 不接受文档 |
| 记忆编辑 / 归档 / 删除审批 | 编辑保留来源与 `edited_at`；归档可恢复；删除申请不立即删除；驳回保留；批准后删除并留审批人 / 备注 / 决定时间；种子 `source_run` 已补全 |
| 五页与响应式 | 1440 / 1280 / 1024 / 768 / 390 / 360 无文档横向溢出；390 五页（含 Step9 面板）均通过；顶栏 ≤220；Agent 节点键盘可开；console / pageerror / 失败响应为空 |
| 统一真实验收 | `scripts/verify_release.py` 输出 `docs/ACCEPTANCE.md`；PASS 以退出码 + 通过摘要为准；缺失 / 未选择标 NOT RUN；Docker、真实 LLM、公网、外平台发布 **NOT RUN** |

运行：`.\.venv\Scripts\python.exe test_step9.py --timeout 180`、`... test_step9_ui.py`；新截图 63–77。  
完整证据：[docs/ACCEPTANCE.md](docs/ACCEPTANCE.md)、[docs/acceptance_step9.json](docs/acceptance_step9.json)、[docs/Step9_升级说明.md](docs/Step9_升级说明.md)。

### 6. 可交付状态

- **Step 9 已完成并可演示**：`http://127.0.0.1:8000/` 本地启动正常；五页可深链 / 切页；正常 B 场景 5 Agent / 7 真实任务、v1 驳回 → v2 复检、6 项阻断审批、本地放行、证据链 / 调度 / 任务版本 / 记忆智能 / v3 草稿 / 390 与 360 响应式均可操作。
- **尚未完成（需外部资源 / 确认）**：Docker 实机 build/run；公网部署与 HTTPS 实测；真实 LLM Key 实测；真实数据源（汇率 / 物流 / 关税 / 认证库）接入；真实外部平台发布 / 广告 / SMTP / CRM 接入；正式多账号与 SSO 权限；演示视频。以上均未在本轮验证，不冒充通过。
- **默认演示路径**：打开工作台（B 场景）→ 启动 → 暂停 / 继续 → 看 7 指标与 Agent 节点 / 调度中心 → 证据库看评分与合规链 → 审批中心逐项通过 / 驳回并本地放行 → 独立站 v3 / 营销中心 → Deal Desk → 记忆智能（编辑 / 引用 / 删除审批）→ 390 px。详见 [docs/演示说明_Step9.md](docs/演示说明_Step9.md)。

---

## 十二、安全与合规说明

- 仓库不含真实 API Key；`Settings.llm_api_key` 关闭 repr，日志不输出密钥；日志与错误提示不拼接 Key。
- 默认 CORS 为 `*`，仅用于本地演示；部署前请按第十节收紧；默认免登录，公网请设置 `APP_ACCESS_PASSWORD`（全站 + API HTTP Basic，`/api/health` 豁免）并配合平台 / 反代访问控制；单口令并非正式账号体系。
- 长期记忆、线索与素材清单均使用原子写盘，损坏文件自动备份为 `*.corrupt-*.json`；测试脚本使用临时记忆、线索与上传目录，避免污染真实库。线索含个人信息，`.gitignore` / `.dockerignore` 均排除 `leads.json` 与 `uploads/`；导出前请确认使用边界。
- Step 9 新增的 `approvals.json` / `runs.json` / `tasks.json` 同样原子写盘并支持损坏备份；运行时数据不进入交付 ZIP。审批放行仅为本地状态（`external_publish=false`），不会连接外部平台。
- 证据库为离线索引 / 演示快照：**所有 `is_live=false`**；`notice`、每条 `caveat`、市场评分 `disclaimer` 与利润 / 合规免责声明均保留在 API 与界面；不把演示数据声称为实时数据、法律意见或投资建议。
- 资料上传新增文档（PDF / TXT / Markdown）校验：拒绝 SVG、`<script`、NUL、伪造魔数与超限内容；文档一律标为“待人工核验”，上传成功不构成认证通过，系统不会自动生成证书编号。
- 记忆删除必须经过 `memory_delete` 审批；普通编辑 / 归档保留 `edited_at` / `edited_by` 与来源；测试证明驳回后不删除、通过后才删除。
- 独立站 HTML 在 `<iframe sandbox="allow-scripts allow-forms">` 中渲染，允许本地表单事件但不授予同源权限；表单提交经 `postMessage` 交给父页面校验并写入本地 `leads.json`；营销包中的素材引用仅接受本地 `/api/assets/asset_*`；Markdown 经 DOMPurify 清洗；所有用户内容经转义后写入 DOM；工具 JSON 以 `textContent` 写入。
- 运行时无外部 CDN 依赖：marked.js、DOMPurify、全部字体与样式均为本地文件；无外部追踪脚本。
- 示例费率、关税、运费与合规规则均带免责声明，不构成法律意见；真实交易前需由目标市场专业机构复核。
- 线上部署需要账号、Key、主机与授权；本文件提供检查清单，不代替部署方的实际账号操作与平台最终规则。

---

## 十三、后续可确认事项

- 产品演示视频与说明材料（可直接使用 `docs/screenshots/`、`README` 中的亮点速览口径与 `frontend/README.md`）；
- 是否配置真实 LLM 模式、真实域名与公网演示环境，并将最终 Demo URL 回填 README；
- 是否将真实数据源（汇率、物流、关税、认证库）纳入后续阶段；当前仍为演示型确定性快照与静态规则；
- Step 9 已新增 `test_step9.py`（83 项）/ `test_step9_ui.py`（47 项）与统一验收 `scripts/verify_release.py`；Docker、真实 LLM、公网、真实外部平台仍未验证，结果以 `docs/ACCEPTANCE.md` 为准；
- Playwright 自检已固化为仓库内可选 `test_multipage_ui.py` / `test_step5_ui.py` / `test_step6_ui.py` / `test_step3_ui.py`（需要开发依赖，不进入 `requirements.txt` 运行时依赖）；如平台环境不能安装 Chrome，可在本地生成报告后提交。字体子集重建需开发期 `fonttools` + `brotli`，运行与验收不需要。
- Docker 构建/运行需在具备 Docker 的机器上完成；当前开发机无 Docker CLI，仅做静态校验。正式公网使用前，建议再验证 HTTPS、反向代理 SSE 缓冲、Basic Auth、`leads.json`/`uploads/` 持久卷与备份恢复。
