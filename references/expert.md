# 独立模式与原专家系统的接口

单 Agent 模式使用本地 `contract.json`、`gNNN/*/receipt.json` 和 `state.json`。原始输入、候选、文件清单和上游依赖由摘要关联。`R` 是机械校验和原始参考的规则冻结，Agent 需先审查业务依据。验收在新进程读取正式输出，`verify` 再从原数组重算。这些措施用于本地复核，不能替代平台的身份、授权、审计或独立人员评审。

如已接入专家系统，原流程应照常运行。执行以下命令把七个岗位及工作流原件展开至新目录。

```bash
python -B "$DRIVE" expert --out Q41
python -B "$DRIVE" expert --step-input INPUT.json --out Q41_FOR_STEP
```

检查 `identity.step_id` 与返回的 `entry`，读取岗位原始 `SKILL.md`，遵循真实执行上下文。`HANDOFF_ONLY` 且 `executed=false` 表示仅完成交接。没有真实任务时禁止生成平台成功回执。流程文件位于 `dsl/workflows/driving-inference-adaptation.yaml`，版本 2.2.0。原包 `assets/q41.zip` 包含 111 份岗位文件和工作流。独立运行时会核验封装摘要，并逐字核对复用的 4 份验收源文件。

## 查阅原岗位

相对前述展开目录中的 `skills/driving-inference-岗位名/` 阅读。先按问题选择资料，避免全量加载不相关上下文。

| 步骤 | 岗位名 | 有关资料 |
| --- | --- | --- |
| 01、03 | prepare | `references/assets-and-environment.md`、`references/failure-diagnosis.md` |
| 02 | assess | `references/source-investigation.md`、`references/data-analysis.md` |
| R | criteria-review | `references/criterion-formation.md` |
| 04 | data | `references/implementation-guide.md`、`references/model-input-validation.md` |
| 05 | adapt | `references/adaptation-method.md`、`references/operator-case-contract.md`、`references/diagnosis-and-return.md` |
| 06 | run | `references/tool-contract.md` |
| 07 | accept | `references/reference-and-task-evaluation.md`、`references/tool-contract.md` |

原工作流的跨岗调度、总工批准、受信远端执行和签收归平台负责。独立模式由 Agent 在授权环境运行，使用本地流程与显式设备。不得把同一份输入通过两种模式同时提交。
