# 交付 ZIP 校验记录

- 文件：`RongJing_Agent_Step9_Complete.zip`
- 大小：`46,752,558` 字节（约 44.59 MB，含 12 页作品演示 PDF 与干净演示素材）
- SHA-256：`bbbfffc5239c117b812cad0084ced92920116c4c3dfa49477405ee91999bf92a`
- 成员数：`170`；唯一根目录 `RongJing_Agent_Step9/`
- `zipfile.testzip()`：`None`（无损坏 CRC）
- 生成时间：2026-12-19（Asia/Shanghai）
- 生成脚本：`scripts/build_release_zip.py`

## 已执行的校验

| 校验 | 结果 |
| --- | --- |
| ZIP 完整性 / 根目录 / 成员数 | 通过；170 members，全部以 `RongJing_Agent_Step9/` 开头；testzip=None |
| 运行时 / 密钥 / 缓存排除 | 通过；无 `.venv`、`__pycache__`、`memory_db.json`、`leads.json`、`assets.json`、`approvals.json`、`runs.json`、`tasks.json`、`uploads/`、真实 `.env`、根目录日志、`docs/demo/preview/`；`.env.example` 模板保留 |
| 文本隐私扫描（ZIP 内 94 个文本成员） | 0 命中：全部禁止身份 / 旧命名 token 均不存在 |
| Office / PDF 二进制文本扫描（PPTX / PDF / DOCX / HTML） | 0 命中；新作品演示 PDF 与路演 PDF 均只保留新平台名 |
| 解压后干净环境后端冒烟：`test_pipeline.py --temp-memory` | **113 / 113**（无需预置 `memory_db.json`；自动由 `memory_seed.json` 初始化） |
| 解压后 Step 9 后端冒烟：`test_step9.py --timeout 180` | **83 / 83**（证据 / 评分 / 证据链 / 调度 / 审批 / 重试 / 记忆 / 文档） |
| 前端语法：`node --check frontend/app.js`、`frontend/step9.js` | 均通过（exit 0） |
| 全套验收（源目录）：`scripts/verify_release.py` | **10 PASS / 0 FAIL / 0 NOT RUN**；详见 [ACCEPTANCE.md](ACCEPTANCE.md) |
| 新作品演示 PDF | 12 页；960 × 540 pt（16:9）；`docs/融境智航_Step9_作品演示.pdf`；9.5 MB；页内无溢出（构建自检）；文本无禁止 token |

## 内容概览（170 个成员）

- 源码：`backend/`（含 `evidence_registry.py`、`governance.py`、`approval_store.py`、`run_store.py`、`evidence_seed.json`、`memory_seed.json`）；`frontend/`（含 `step9.css`、`step9.js`、字体 / vendor）；`requirements.txt`、`Dockerfile`、`Procfile`、`.dockerignore`、`.env.example`。
- 测试：`test_pipeline.py`、`test_step4.py`、`test_step5.py`、`test_step6.py`、`test_step9.py`、`test_multipage_ui.py`、`test_step5_ui.py`、`test_step6_ui.py`、`test_step3_ui.py`、`test_step9_ui.py`。
- 文档：`README.md`、`CHANGELOG.md`、`交付包说明.md`、`frontend/README.md`、`docs/Step9_升级说明.md`、`docs/演示说明_Step9.md`、`docs/PITCH.md`、`docs/ACCEPTANCE.md`、`docs/acceptance_step9.json`、`docs/acceptance_logs/`、`docs/ZIP_VERIFICATION.md`（本文件不进入 ZIP，随源目录提供）。
- **作品演示 PDF**：`docs/融境智航_Step9_作品演示.pdf`（12 页 16:9）；源文件 `docs/demo/作品演示_Step9.html`；生成脚本 `build_demo_pdf.py`；干净演示截图 `docs/demo/assets/`；截图采集脚本 `capture_demo.py`。
- 路演材料：`docs/pitch/融境智航_产品路演_2026.pptx` / `.pdf`、`deck-overview.png`（已按 Step 9 重生成）；`docs/答辩稿_融境智航.docx` / `.pdf` / `.md` / `.html`（已按 Step 9 重生成并加入 Step 9 速答）。
- 截图：`docs/screenshots/37–62`（历史）+ `63–77`（Step 9 新界面）。
- 种子：只包含 `memory_seed.json` 与 `evidence_seed.json`；不包含真实运行库 / 线索 / 上传 / 审批 / 任务数据。

## 如实说明

- 本轮 **没有** 在 Docker 实机构建 / 运行；**没有** 真实 LLM Key 实测；**没有** 公网 HTTPS 部署实测；**没有** 接入真实数据源或外部发布 / 广告 / SMTP / CRM 平台。它们在 [ACCEPTANCE.md](ACCEPTANCE.md) 中标记为 **NOT RUN**，不视为通过。
- 解压后的完整浏览器回归未再次全部运行（已在源目录跑完 10 套）；从 ZIP 解压后实际执行的是干净环境后端 113 项、Step 9 后端 83 项与前端语法检查；完整 10 套结果见 `docs/ACCEPTANCE.md`。
- 作品演示 PDF 的界面截图来自一次隔离临时运行（seed 初始化、真实本地服务、真实浏览器），演示文案不写测试名；`docs/screenshots/63–77` 为自动化验收套件截图（同样为真实运行，仅用于回归）。
- 演示环境与验证机路径可能不同；请在本机创建 `.venv` 并按 `README.md` 运行。
