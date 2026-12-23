# Step 9 · 融境智航——全球跨境 OPC 智能决策与执行平台（`frontend/`）

> 作品：《融境智航——全球跨境 OPC 智能决策与执行平台》 ｜ 英文副标：RongJing Agent · Global Cross-Border OPC Decision & Execution Platform  
> 五页前端交付说明 · Step 9  
> 对外口径：界面、页面 title、记忆、导出与文档仅包含产品名与通用业务内容，不含非产品身份信息。

本目录是正式五页工作台，由 FastAPI 在 `/` 直接托管，**不需要 Node 构建、不需要 `node_modules`**。页面与后端契约保持稳定：SSE、五类产物、v1→v2 合规辩论、线索、素材、记忆与双模均来自同一 `runtime`。

![Step 9 全球指挥中心](../docs/screenshots/63-step9-workbench.png)

**Step 9 新增前端文件**：`step9.css`、`step9.js`（在 `index.html` 中于 `app.js` 后加载；读取 `window.OFO_STEP9` 的实时状态，调用证据 / 审批 / 运行 / 任务 API；不改写旧 DOM 契约）。Step9 面板全部由真实 state / API 渲染：未运行显示“尚无数据”，没有运行时指标也显示 0 / 待审批 0，不虚构。

### Step 9 页面增量

| 页面 | 新增面板 |
| --- | --- |
| 01 工作台 | 全球指挥中心（启动 / 暂停 / 继续 / 停止 / 重试 + 进度）；7 指标；Agent 节点详情（点击 / Enter）；治理层：风险中心、市场情报 / 证据库（评分 + 合规证据链）、Agent 调度中心、人工审批中心 |
| 02 任务与素材 | 14 项专业简报；资料上传（文档 → 待人工核验）；任务版本管理（保存 / 差异 / 恢复 / 删除） |
| 03 独立站与营销 | 本地化配置条（国家 / 语言 / 人群 / 渠道 / 品牌语气 / 价格定位 / 品牌风格，与任务底稿同步）；本地化对照表；Hero / CTA 人工修订 → v3 草稿；全球营销中心 6 视图（SEO / 广告 / 社媒 / 短视频 / 邮件 / 14 天日历） |
| 04 报价与线索 | 询盘管理表；扩展敏感性（原料 / 账期 / 数量）；人工审批与本地放行门禁 |
| 05 长期记忆 | 记忆智能中心（搜索 / 分类 / 6 种过滤 / 本轮 why_referenced / 编辑 / 归档 / 申请删除审批） |

---

## 一、五页结构

使用 Hash 路由，默认进入 `#/workbench`；页面切换只切换 `.page-view`，**不重建应用、不重启 SSE**。

| 路由 | 页面 | 职责 | 主要元素 |
| --- | --- | --- | --- |
| `#/workbench` | 协同工作台 | 实时过程与核心结果 | 快捷操作（A/B 场景、一键 Demo、亮点速览、长期记忆入口）、全局/局部运行状态、五 Agent 团队、六段流水线、合规辩论条、实时时间线、工具调用、结果速览、商机雷达、下一步入口 |
| `#/setup` | 任务与素材 | 输入配置与品牌资产 | 场景预设、产品名/描述、成本、重量、目标市场、渠道、演示模式、买家询盘（清空/自动生成）、Logo/产品图上传/预览/切换/回退、输入完整度、9 市场提示、素材使用说明 |
| `#/studio` | 独立站与营销 | 对外展示与获客 | 独立站 v1/v2、桌面/移动预览、07 真实留资表单、v1→v2 修正条、营销包（五平台、四渠道、关键词、冷启动、平台审核、邮件）、复制/下载、发布前 8 问、版本逻辑、渠道节奏 |
| `#/deals` | 报价与线索 | 商务成交与客户跟进 | 100 件 CIF / 独立站锚点 / B2B 净利率 / 线索数 KPI、阶梯报价与成本/利润/邮件、线索列表、下一步建议、CSV/JSON 导出、8 步首单跟进 SOP |
| `#/memory` | 长期记忆 | 复盘与复用 | 本轮复盘沉淀（`memory_insight`）、长期账本（品牌基因、市场偏好、踩坑、策略、历史、原始 JSON）、逐条 `reuse_advice`、记忆重置、返回工作台 |

顶部保留：品牌标识、模式徽章、全局运行状态（待命 / 协同运行中 / 已完成 / 需人工介入）、启动 / 停止 / 重置、五页导航。桌面端顶栏吸附；390px 顶栏改为静态以免遮挡内容，导航收为 5 列。

**跨页规则：**

- 启动 / 停止 / 重置 / `Ctrl/⌘+Enter` 在任意页面可用；
- 运行中切页不 abort SSE；`state` 中的事件、产物、输入 snapshot、驳回/通过信息保持；
- `market_radar` 挂到工作台、`quotation_sheet` 挂到成交页、`memory_insight` 挂到记忆页，`landing_page` / `marketing_pack` 留在 studio；
- 深链（`#/studio`、`#/deals` 等）可直达；未知 Hash 回退 `#/workbench`；刷新页面会重置内存态（这是浏览器刷新，不是路由切换）；
- 旧线索弹窗、旧记忆抽屉、旧 5 Tab 已移除；「亮点速览」作为评审覆盖层保留。

---

## 二、文件与依赖

```text
frontend/
├── index.html                  # 顶栏 + 5 个 page-view + 内联 SVG symbols + Pitch + toast
├── styles.css                  # Step 3–6 组件设计系统（辅助字号已整体上调）
├── pages.css                   # Step 7 多页面布局、字体 @font-face、字号/留白、390 响应式
├── app.js                      # 路由、SSE、产物挂载、输入/素材/线索/记忆/导出
├── assets/fonts/               # 本地字体 + Noto 子集 + README + 许可
├── vendor/                     # marked / DOMPurify 本地全量加载 + licenses
├── vendor/licenses/            # 字体与库许可（含 noto-sans-sc / noto-serif-sc OFL）
├── favicon.svg
└── README.md
```

- **无构建**：纯 HTML / CSS / JS；`marked`、`DOMPurify` 全部本地加载，**运行时无 CDN 请求**，断网仍可完整演示。
- **作品品牌与隐私口径**：顶栏仅展示「融境智航——全球跨境 OPC 智能决策与执行平台」+ `RongJing Agent · Global Cross-Border OPC Decision & Execution Platform`；页头恢复中性 `PAGE FOCUS`；页面 title / meta 只保留作品名；界面不含非产品身份信息。
- **缓存破坏**：`styles.css?v=7`、`pages.css?v=1`、`app.js?v=7`（以 `index.html` 实际引用为准）；更新后若仍显示旧样式请强刷。
- **沙箱**：独立站 iframe 仍为 `sandbox="allow-scripts allow-forms"`（无同源权限），表单经 `postMessage` 交给父页面校验后写入 `/api/leads`。

---

## 三、字体与排版

### 字体栈

| 变量 | 栈 | 用途 |
| --- | --- | --- |
| `--display` | Instrument Serif → Noto Serif SC Local → 系统中文衬线 | 英文大标题、品牌词、数字 |
| `--display-cn` | Noto Serif SC Local → Noto / 思源宋体 → 系统宋体 | 中文页面标题、卡片标题 |
| `--ui` | Manrope → Noto Sans SC Local → Noto / 苹方 / 微软雅黑 | 正文、表单、按钮、表格 |
| `--mono` | IBM Plex Mono → Noto Sans SC Local → 系统等宽 | 编号、数据、代码、标签 |

- 新增本地 **Noto Sans SC** 子集（约 1.2 MB）与 **Noto Serif SC** 子集（约 1.6 MB）：项目全部中文 + GB2312 一级字 3755 + 常用标点；由系统 Noto 可变字体用 `fonttools` 生成；缺失的生僻字按字体栈回退。
- 既有 Instrument Serif / Manrope / IBM Plex Mono 本地 woff2 全部保留；许可与子集来源见 [assets/fonts/README.md](assets/fonts/README.md) 与 `vendor/licenses/noto-*-OFL.txt`。

### 字号层级

- 页面大标题：`clamp(34px, 4.1vw, 57px)`；移动端 `clamp(29px, 8.2vw, 39px)`；
- 章节 / 卡片标题：20–34px；正文 14.5px / 行高 1.75；Markdown 正文 15px / 行高 1.84；表格 13px；
- 表单、输入与下拉：14.5–15px，输入框高度 48px；主按钮 40–44px；
- 旧版 6–9px 辅助字号统一提升，**标签最小 10.5px**；顶栏模式/状态 11–12px；导航 12px（390）–14px（1440）；
- 页面正文宽度约 880px；卡片内边距 18–26px；页面底部留白 58px；两栏间距 16–20px；390px 全部切单列。

### 响应式

- 390px 五页（`test_multipage_ui.py`）均断言 `document.documentElement.scrollWidth <= innerWidth`；导航 5 列全部可见；
- 顶栏 390px：品牌 + 模式一行、全局运行区一行、5 列导航一行；启动按钮保留文字，停止/重置收为带 `aria-label` 的图标；
- 长表格只在 `.table-wrap` 内横向滚动；不在页面上制造横向溢出；
- 亮点速览弹窗保持 `role=dialog` / `aria-modal` / 背景 inert / 焦点陷阱与 Esc 恢复；其他页面不再是模态；
- 全部动效尊重 `prefers-reduced-motion`。

---

## 四、OPC 实用面板

- **输入完整度**：核心字段 4 项（产品、描述、成本/重量、市场/渠道）+ 可选素材 2 项；动态提示还缺什么，不阻塞运行；
- **目标市场提示**：美国 / 德国 / 法国 / 英国 / 日本 / 澳大利亚 / 加拿大 / 新加坡 / 阿联酋；随目标市场切换准入、披露、语言与付款提示；
- **发布前 8 问**：标题/参数一致性、绝对化、认证背书、医疗/前后对比、促销库存、对比依据、UGC、隐私退换；
- **版本逻辑**：v1 保留真实会被打回的问题；v2 补齐披露、修正宣称；对照不复述被驳回原文；
- **首单 8 步 SOP**：24h 回复 → 资质文件 → 样品试单 → 报价有效期 → 30% 定金/尾款 → 产前/尾期验货 → 单证 → 复盘入库；
- **线索下一步**：按留言中的认证/样品关键词与数量，生成可执行的跟进建议；
- **工作台下一步入口**：雷达 / studio / deals / memory 的状态与直达链接；线索、记忆计数全局同步。

---

## 五、交互与状态（保留与升级）

- **全局运行**：`#startBtn` / `#stopBtn` / `#resetTaskBtn` 在顶栏；`#globalRunBadge` 同步运行态；`Ctrl/⌘+Enter` 启动；运行中禁用重复启动；
- **场景 / Demo**：工作台快捷 A/B 与 setup 场景预设双向同步；切换场景清空旧结果并回到待命；一键 Demo 载入当前场景；
- **输入变更**：修改成本/重量/产品/市场/渠道/询盘/素材会触发全局旧结果提示；可恢复上次输入或用当前输入重跑；改回自动隐藏；
- **重置分离**：顶栏「重置当前任务」只清当前时间线/产物、恢复场景输入；「长期记忆」页「重置演示记忆」只回种子 1 / 3 / 3，二者互不影响；
- **亮点速览**：工作台入口；实时拼装；复制全文 / 30 秒稿；未运行不虚构实测；
- **线索**：工作台线索计数 → 报价与线索页；表单经父页面 `postMessage` → `/api/leads`；CSV（BOM + 公式注入防护）/ JSON；
- **素材**：`#logoUpload` / `#productUpload`、预览、下拉、改用内置；缺省 01 / SVG；素材进入输入 snapshot；
- **平台门禁**：reject / pass 卡显示 `PLATFORM GATE` 区块、条数与平台审核放行；
- **复制/下载**：studio（独立站/营销）、工作台雷达、报价与线索（报价单/CSV/JSON）、长期记忆（复盘）各自有入口；中文安全文件名。

---

## 六、验收与截图

| 测试 | 结果 | 覆盖 |
| --- | --- | --- |
| **`test_step9_ui.py`** | **47 / 47** | 指挥中心、暂停/继续、SSE 重连、审批阻断与本地放行、证据链、Agent 详情、本地化 / v3 / 营销、询盘 / 敏感性、记忆智能、任务版本、资料上传、1440·1280·1024·768·390·360 响应式、键盘、console / pageerror / 失败响应为空；截图 63–77 |
| `test_multipage_ui.py` | **68 / 68** | 五页路由、深链、页面职责、作品品牌、全页隐私扫描、跨页 SSE、页面产物挂载、390px 五页、复制/下载、错误为空；截图 43–52 |
| `test_step5_ui.py` | **36 / 36** | 亮点速览（含设计原则与隐私断言）、A 闭环、旧结果提示/恢复/重跑、场景 B、v1/v2、营销/报价页、记忆、重置；截图 53–62 |
| `test_step6_ui.py` | **26 / 26** | 素材、平台门禁、线索/导出、390 记忆账本/重置、法国/日本；截图 37–42 |
| `test_step3_ui.py` | **17 / 17** | 历史核心契约（多页面适配）：初始种子、A 闭环、v1/v2、营销、报价、记忆、重置分离 |
| 后端 | 83 Step9 + 125 Step5 + 45 Step6 + 182 Step4 + 113 Step2 | 均全绿；见根 [README.md](../README.md) 与 [docs/ACCEPTANCE.md](../docs/ACCEPTANCE.md) |

- 两套浏览器回归都断言 `PAGE ERRORS: []`、`CONSOLE errors/warnings: []`、`FAILED RESPONSES: []`；
- 所有 UI 测试默认启动临时服务与临时记忆/线索/素材目录，不触碰真实运行数据。
- 旧单页 86 项（5 Tab / 抽屉 DOM）因架构迁移已重写为 17 项历史核心契约 + 68 项多页面测试；旧命名截图已移出交付目录。

**Step 9 当前截图（63–77）：**

- 1440 五页：`63-step9-workbench.png` · `64-step9-setup.png` · `65-step9-studio-localization.png` · `66-step9-deals.png` · `67-step9-memory.png`
- 390 五页：`68-step9-390-workbench.png` · `69-step9-390-setup.png` · `70-step9-390-studio.png` · `71-step9-390-deals.png` · `72-step9-390-memory.png`
- 治理：`63b-step9-risk.png` · `73-step9-approvals-pending.png` · `73b-step9-approvals-released.png` · `74-step9-scheduler.png` · `75-step9-evidence-chain.png` · `76-step9-agent-detail.png` · `77-step9-v3-draft.png`

**历史截图（37–62）：**

- 五页初始：`43-multipage-workbench.png` · `44-multipage-setup.png` · `45-multipage-studio.png` · `46-multipage-deals.png` · `47-multipage-memory.png`
- 390px 五页：`48`–`52`
- Step 7 交互：`53` 工作台 A 完成 · `54` 旧结果提示 · `55` 营销 B · `56` 亮点速览 · `57` 记忆 reuse_advice B · `58` 390 重置 · `59` 工作台 B 完成 · `60` 驳回卡 · `61` 报价明细 · `62` 760px 记忆账本
- Step 6：`37` 素材 · `38` 线索 · `39` 法国 · `40` 日本 · `41` 390 记忆 · `42` 390 重置

完整验收与部署说明见根目录 [README.md](../README.md)。
