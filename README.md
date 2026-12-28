# rsi

智驾模型推理适配 RSI 独立版 v2.0.0。由一个主控 Skill 协调八个专业 Skill，围绕模型运行、精度一致性、完整性与回归执行多轮返修。每轮保留修改、实测结果、采用或回退依据，并生成本地 HTML 看板。

## 快速体验

使用 Python 3.10 或更新版本，在仓库根目录运行以下命令。演练只需 NumPy，无需下载模型。

```bash
python -m pip install numpy
python -B scripts/exercise.py --out ../rsi-demo
```

在浏览器打开 `../rsi-demo/dashboard.html`，切换五个代次，查看故障、代码差异和最终采用版本。再次演练时使用新的输出目录。

## 适配真实模型

将仓库交给 Agent 并从 [SKILL.md](SKILL.md) 开始。按[执行手册](references/standalone.md)准备权重、源码、输入样本、目标设备和验收要求。自定义模型需提供独立的消费字段与样本清单，详见[适配器接口](references/adapters.md)。

- [工作流与专业分工](sop/workflow.json)列出各步骤的输入、输出和返修路由。
- [返修与交付](references/repair.md)说明如何继续失败任务、核对已验收版本和复跑交付包。
- 需要运行离线回归测试时，执行 `python -B tests/self_test.py`。

默认支持单设备、无隐式跨帧状态的 FP32 推理。真实模型需要匹配的框架和设备环境。已准备的候选可按故障自动尝试，新的适配方案由 Agent 根据证据编写。性能仅测量或按明确要求验收。没有独立标注时，输出一致性不能证明业务精度达标。
