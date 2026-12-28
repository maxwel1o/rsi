---
name: driving-inference-rsi
description: 独立将智驾推理模型迁移到指定 CPU 或昇腾 NPU，检查原始输入与业务输出，迭代修复算子、模型和精度差异，复跑并交付适配器和演进看板。支持接续失败任务。性能仅记录或按明确门槛验收。
---

# 智驾模型推理适配 RSI

由当前 Agent 负责思考、写候选和解释结果。执行器负责受控实测、冻结、比较和回退。解压后使用本目录下的文件，专业 Skill 按路径加载，不需要另外安装、启动服务或调度其他 Agent。下文 DRIVE 指本目录的 `scripts/drive.py`，命令使用同一目标 Python 解释器，示例用 `python -B DRIVE` 表示。

## 按任务开始

- 先读[执行手册](references/standalone.md)。已有任务先运行 `status --job JOB`，核对目录和原版本。首轮或已有故障时读下表中对应的专业文件。工作目录、源码、样本、交付目录相互独立。只用本次授权的可信本地代码、权重和设备，遵守排除路径。
- 仅演练用 `python -B DRIVE demo --job NEW_JOB`，或执行 `python -B scripts/exercise.py --out NEW_DIR` 体验多轮返修。演练结果不能证明真实模型迁移成功。已有专家系统任务按[原始岗位交接](references/expert.md)走原平台，禁止混用回执。
- 真实适配需要追到原始消费方，检查仓库、环境和真实数据。遇到陌生模型，按[接口](references/adapters.md)主动编写参考和目标实现，依据业务要求另写样本与输出清单。缺少专用指标或状态处理时补齐实现与反例测试，无法验证就报告缺口。不能通过缩小范围、替换模型、修改阈值或切回 CPU 消除失败。

## 专业文件与阶段

| 何时加载 | 文件 | 交回主控的结果 |
|---|---|---|
| 01、02 | [模型分析](skills/model-analysis/SKILL.md) | 原始入口、模型结构、输入输出来源和风险 |
| R、07、08 | [判据与验收](skills/acceptance/SKILL.md) | 判据、独立测量、回归与覆盖范围 |
| 03 | [环境准备](skills/env-prepare/SKILL.md) | 真实目标设备、依赖与探针 |
| 04 或输入不一致 | [数据适配](skills/data-adapt/SKILL.md) | 预处理、输入档案、顺序和域 |
| 05 | [模型适配](skills/model-adapt/SKILL.md) | 可执行候选、完整自测 |
| 不支持算子、算子语义偏差 | [算子适配](skills/operator-adapt/SKILL.md) | 最小用例、等价替代和边界检查 |
| 05.ref、06 或重复性异常 | [推理执行](skills/inference-run/SKILL.md) | 原始参考、正式结果和运行记录 |
| 数值、业务质量或决策不一致 | [精度定位](skills/precision/SKILL.md) | 首处差异、修复证据与回归结果 |

## 必须把一次任务做完

1. `python -B DRIVE workflow` 输出[唯一流程定义](sop/workflow.json)。新任务执行 `python -B DRIVE task --file TASK.json`。从每轮返回的 `next` 读取问题、预算和专业文件。看板中的路由表示职责归属，不能证明人工阅读或外部评审。
2. 失败即读[返修手册](references/repair.md)，运行 `diagnose --job JOB`，核查失败证据。可修复时在任务目录外写一个有明确假设的新实现，立即执行 `repair`。同一流程内继续诊断下一轮，不能把可解决的故障交还用户。已有数个可信实现时用 `loop` 按故障选择。没有匹配候选时由当前 Agent 继续写代码。不得依赖 Python 自行发明新方案。
3. 三类问题可相互回流。每轮检查输入、参考、全量自测、正式执行、独立评估和从原始样本复跑。停止条件为通过、预算耗尽、判据或原始资产失效、外部阻塞或已无有据可试的方法。不得因速度波动继续调参或开启性能寻优。
4. 通过后依次 `verify`、`export`、`replay`、`next`。已有 COMPLETE 时复用原交付物。只交付复跑成功的活动版本。报告适配改动、未采纳尝试、样本/字段数、失败原因、各轴覆盖与未测项，附 JOB/index.html、交付路径和复跑回执。若回退，明确指出仍采用哪一代。没有真实标注时不得声称业务精度通过。
