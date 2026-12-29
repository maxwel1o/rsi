# RSI · 项目 SOP 集合

每个项目在 [projects/](projects/) 下独立维护自己的流程、Skill、执行工具、测试和版本。先按任务选择项目，再从该项目的入口开始。只需要某个 SOP 时，可以单独取出它的目录。

## 项目索引

| 项目 | 适用场景 | Agent 入口 | 流程与验收 |
| --- | --- | --- | --- |
| [智驾模型推理适配](projects/driving-inference-rsi/README.md) | 将推理模型迁移至 CPU 或昇腾 NPU，定位运行和精度问题，复跑验证交付结果 | [主控 Skill](projects/driving-inference-rsi/SKILL.md) | [工作流](projects/driving-inference-rsi/sop/workflow.json) · [执行手册](projects/driving-inference-rsi/references/standalone.md) |
| [大流程图与技术报告](projects/flow-report/README.md) | 每套系统一张大流程图，点击查看岗位、证据和技术对照，支持离线报告 | [flow-report](projects/flow-report/SKILL.md) | [示例图](projects/flow-report/assets/parallel.svg) · [输入格式](projects/flow-report/references/format.md) |
| [SOP 开发与经验复用](projects/sop-development/README.md) | 设计与审查固定流程、探索式 RSI 和混合任务，验证交接、试验裁决和恢复 | [sop-development](projects/sop-development/SKILL.md) | [岗位与循环](projects/sop-development/references/rsi.md) · [实验判定](projects/sop-development/references/evaluation.md) |

## 使用一个项目

**交给 Agent** 时，指定上表中的入口、输入资产、目标环境和验收要求。例如，可让 Agent 读取 `projects/driving-inference-rsi/SKILL.md`，先运行五轮合成演练并返回可视化看板。

**独立打包** 时，在仓库根目录运行下面的命令。它只包含当前提交中该项目的文件，解压后保留项目目录名。

```bash
git archive --format=zip --prefix=driving-inference-rsi/ --output=../driving-inference-rsi.zip HEAD:projects/driving-inference-rsi
```

## 新增项目

1. 在 `projects/<project-id>/` 新建目录，使用稳定的小写英文名称，单词间用连字符分隔。
2. 在项目的 `README.md` 中说明用途、输入输出、依赖、入口和验证方法。由 Agent 执行的项目提供自己的 `SKILL.md`，按需组织专业 Skill 和 SOP。目录结构可随项目调整。
3. 使用项目相对路径引用资源。将权重、私有样本、凭据、实验目录和交付产物放在源码目录之外。
4. 从独立目录验证项目能够运行或按文档执行，再在上方索引增加一行。其他项目的运行环境和验收规则保持独立。
