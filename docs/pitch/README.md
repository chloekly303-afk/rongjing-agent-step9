# 产品路演 PPT

面向产品演示、路演与答辩的 10 页 16:9 演示稿（Step 9 版本，2026-12-19）。对外口径只保留作品名与产品内容，不含非产品身份信息。

## 文件

| 文件 | 说明 |
| --- | --- |
| `融境智航_产品路演_2026.pptx` | 可编辑 PowerPoint；含每页演讲者备注 |
| `融境智航_产品路演_2026.pdf` | 已渲染 PDF，适合直接上传或投屏 |
| `deck-overview.png` | 10 页缩略总览，适合 README / 提案快速预览 |
| `build_deck.py` | 可复现生成脚本（python-pptx + Pillow；不属于运行时依赖） |
| `assets/` | 从真实运行截图裁切的幻灯片配图 |

> 另有 12 页 16:9 的 **Step 9 作品演示 PDF**：`docs/融境智航_Step9_作品演示.pdf`（源文件与生成脚本在 `docs/demo/`），适合作为作品说明 / 评审投屏；本目录的 10 页 PPTX/PDF 为产品路演简版。

## 10 页结构

1. 封面：融境智航——全球跨境 OPC 智能决策与执行平台（英文 RongJing Agent · Global Cross-Border OPC Decision & Execution Platform）
2. 痛点：合规盲区 / 报价失真 / 本地化=翻译 / 经验留不住
3. 方案全景：五 Agent 接力与确定性工具 / 双模（配合五页工作台取景）
4. 合规辩论：真实扫描打回 → v2 修订 → 复审通过；产品 × 国家专项
5. 报价模型：计费重、四档贸易术语、成本拆解、敏感性
6. 本地化与营销：五页 Hash 路由；独立站质量区 / 真实线索表单 / Logo 与产品素材上传；5 平台文案、4 渠道脚本、关键词、平台审核、冷启动获客
7. 记忆资产：长期记忆页上的标签、报价策略卡、首单履约卡、逐条 reuse_advice、下一轮 playbook
8. 实测与验收：**Step 9 后端 83 / Step 9 UI 47**；5 Agent / 7 真实任务、6 项阻断审批、故障重试 33→35；历史回溯 125 / 45 / 68 / 36 / 26 / 17 / 182 / 113；390 / 360
9. Step 9 价值与 30 秒路演稿：证据 / 审批 / 记忆三条记忆点
10. 结尾：让每一个 OPC，都有一支自己的首单团队

## 重新生成

```powershell
# 仅开发期可选；项目运行不需要 python-pptx / Pillow
python docs/pitch/build_deck.py
```

生成 PPTX 后，用 PowerPoint 另存为 PDF 或导出 PNG 即可。当前 PDF 与 `deck-overview.png` 基于同一版 PPTX 渲染。

## 内容来源

- 真实运行截图：Step 9 当前 `docs/screenshots/63–77`；历史多页面 `43–62`、Step 6 `37–42`。
- 真实数据：`docs/PITCH.md`、`docs/演示说明_Step9.md`、`docs/Step9_升级说明.md`、根目录 `README.md`、`docs/ACCEPTANCE.md`、`test_step9.py` / `test_step9_ui.py` 与历史回归记录。
- 重新生成命令（开发期可选，需要 `python-pptx`、`Pillow`；PDF 可在 PowerPoint 中另存，或使用本机 PowerPoint 导出）：

```powershell
python docs/pitch/build_deck.py
```
- 所有数字来自确定性工具与自动化验收；不引用无法追溯的外部市场数据
