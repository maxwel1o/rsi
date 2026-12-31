# RSI 方法与开发工具

[projects/](projects/) 收录面向具体任务的 RSI 方法和执行 Skill。[dev-tools/](dev-tools/) 收录编写、评审和演示这些方法时使用的工具。各目录可以单独取用。

## 执行 RSI 方法

| 任务 | 入口 | 验收与复跑 |
| --- | --- | --- |
| [智驾模型推理适配](projects/driving-inference-rsi/) | [主控 Skill](projects/driving-inference-rsi/SKILL.md) 协调模型在 CPU 或昇腾 NPU 上运行、定位精度差异并组织返修 | [工作流](projects/driving-inference-rsi/sop/workflow.json) · [执行手册](projects/driving-inference-rsi/references/standalone.md) |

第一次体验可按[快速体验](projects/driving-inference-rsi/README.md#快速体验)运行五轮合成演练，查看每轮的故障、改动和采用依据。使用真实模型时，向 Agent 提供输入资产、目标环境和验收要求。

## 开发 Skill 和 SOP

| 要做什么 | 辅助工具 | 从哪里开始 |
| --- | --- | --- |
| 在 Codex 中改写需求、评审方案、验证技能效果 | [PStack for Codex](dev-tools/pstack/) | [中文使用指南](dev-tools/pstack/README.md) · [RSI 实战](dev-tools/pstack/README.md#rsi-实战) · [技能速查](dev-tools/pstack/docs/zh-CN/README.md) · [离线版下载](https://raw.githubusercontent.com/maxwel1o/rsi/main/dev-tools/pstack/docs/zh-CN/index.html) |
| 从专家实践提炼步骤，检查交接、验收和返修 | [SOP 开发与经验复用](dev-tools/sop-development/) | [Skill](dev-tools/sop-development/SKILL.md) · [一页工作表](dev-tools/sop-development/references/review.md) |
| 用交互式大图和离线报告展示流程、证据与对照 | [流程图与技术报告](dev-tools/flow-report/) | [Skill](dev-tools/flow-report/SKILL.md) · [示例图](dev-tools/flow-report/assets/parallel.svg) · [输入格式](dev-tools/flow-report/references/format.md) |

[SOP 演练与报告示例](dev-tools/README.md#从演练生成报告)展示了如何把一次合成试验的记录转为离线报告。

## 独立打包

在仓库根目录运行以下命令，导出当前提交中的单个项目。打包独立 Skill 时，将目录名和路径换成对应的工具，例如 `dev-tools/flow-report`。PStack 通过仓库根目录的[插件市场清单](.agents/plugins/marketplace.json)安装。

```bash
git archive --format=zip --prefix=driving-inference-rsi/ --output=../driving-inference-rsi.zip HEAD:projects/driving-inference-rsi
```

## 新增内容

- 直接交付某项业务结果的 RSI 方法放到 `projects/<名称>/`。专用 SOP、岗位 Skill、脚本和测试跟随对应项目。
- 可跨项目复用的开发、评审与可视化工具放到 `dev-tools/<名称>/`。
- 目录名用小写英文和连字符。在各自的 README 里说明入口、依赖、输入输出和验收方法。用相对路径引用文件，独立验证后更新上方索引。
- 权重、私有样本、凭据、实验数据及生成的报告留在源码目录之外。
