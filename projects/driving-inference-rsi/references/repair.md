# 诊断、返修和交付

## 定位失败

```bash
python -B "$DRIVE" status --job JOB
python -B "$DRIVE" diagnose --job JOB
python -B "$DRIVE" diagnose --job JOB --generation 1
python -B "$DRIVE" trace --job JOB --generation 1 --sample 0 --pattern "^backbone[.]0" --limit-mb 64 --out NEW_DIAG
```

`diagnose` 汇报首个失败样本、比较字段和建议。结合 `gNNN/步骤/failure.txt` 与 `log.txt` 中的实际异常定位。数值偏差先查原始输入、权重键、eval 状态、预处理、HF32、混合精度和后处理，再追溯中间层。遇到设备缺失先核对运行环境，禁止自动降为 CPU。

`trace` 仅用于 PyTorch。按样本索引从 0 开始。参考进程和候选进程独立运行，使用模块名、调用次数和返回张量序号配对。正则过滤 `named_modules()`，仅保留容量上限内的输出。默认每一侧 128 MiB。先圈定大分支，再细化到子层。`comparison.json` 列出首个观察到超差的模块、超差元素数、配对数及未保存项。首个观测到的差异可能来自上游函数、代码路径变化或共享模块，不能直接认定根因。融合或改名导致无法配对时加同义探针。诊断容差不影响验收。诊断数组可能包含敏感数据，保存在授权目录，不随交付自动打包。

## 故障与恢复

- `BLOCKED` 表示没有已通过的可用版本。按错误定位到最早失效步骤。修改外部候选后执行 `python -B "$DRIVE" repair --job JOB --candidate FIX.py --change "复现依据和最小修复"`。只修环境时省略 `--candidate`。程序保留旧代，核验上游回执并重探设备。冻结通过后每次返修都从 03 重探并重建输入，参考也会重新计算。
- `--fallback FIX.py` 在首次运行时预先指定一个不同的备选版本。候选的输入、自测、正式运行或验收失败且原因允许时自动尝试一次。不会对设备缺失、未知提交、参考故障或判据错误无限重试。复杂修复由 Agent 根据日志编写候选后执行 `repair`。
- `RUNNING` 且无 pending 的中断任务可执行 `resume --job JOB`。有未决步骤时先核对工作进程 ID、主机、容器、执行日志及退出状态。原提交仍在运行就继续观察，不能重发。确认进程已结束后执行 `reconcile --job JOB --stop-evidence "核对事实"`，再 `repair`。不得编造退出记录。
- `JOB_IN_USE` 表示持有互斥锁，使用 `status` 只读观察。原件、输入集、判据或程序版本变化重新建任务，无法通过 `repair` 洗掉摘要变化。
- 仅当通过后又需要修正实现时，用 `revise --job JOB --candidate FIX.py --hypothesis "修改依据" --change "改动"` 从已验收代继续。重新检查完整流程。任一必测项失败、已测 mIoU 下降或某个样本字段超差数增长均保留原代。ROLLED_BACK 保留所有证据。时延不参与候选排序，用户明确设置的上限只作验收条件。
- `learn --job JOB --out lessons/case.json` 重新校验已采用代，输出有摘要的经验。`suggest --job OTHER_JOB --from-dir lessons` 仅查找模型、判据和设备类别相符的记录。审核来源、适用范围和软件版本，再在新任务独立实测。经验不包含可自动套用的代码，也不能代替新任务验收。

## 持续返修

运行 `python -B "$DRIVE" next --job JOB` 查看原因、处理建议、实际 Skill 路径、已试候选摘要及剩余次数。查看原始失败回执后读对应 Skill。若已有可信候选池，可按下面格式在任务外写 plan.json，路径相对计划文件。

```json
{
  "schema": 1,
  "candidates": [
    {"when":"operator","candidate":"equivalent.py","hypothesis":"原核依赖 CUDA","change":"以等价张量实现替换"},
    {"when":"precision","candidate":"fix.py","hypothesis":"网格半像素偏移","change":"按原版恢复采样坐标"}
  ]
}
```

```bash
python -B "$DRIVE" loop --job JOB --plan plan.json
python -B "$DRIVE" repair --job JOB --candidate NEW.py --hypothesis "第一处分歧和预期" --change "本轮改动"
```

- `loop` 在每次失败后重新分类，选择计划中第一个条件匹配且内容未试过的候选。可用类别为 input、operator、model、precision、quality、coverage、regression。已有通过版本时自动停止，保留已验收代。代码内容相同的方案会被跳过。
- NEED_CANDIDATE 表示当前 Agent 应依据实际证据直接编写新候选，运行 repair，继续观察至无有据可试的变更。每次命令可跨进程接续。程序不会启动常驻服务或自行生成未知模型实现。
- CHECK_ENVIRONMENT 需要先处理依赖、设备或中断。STOP_CONTRACT 回到原始来源，STOP_MEASUREMENT 只报告门槛差距，BUDGET_EXHAUSTED 交回已有证据。不得静默重置预算或放宽要求。
- `changes.diff` 记录与本轮父代的区别，`from_reference.diff` 保留当前代相对参考代码的差异。每轮 index.html 根据状态重新写入，浏览器刷新后查看。报告含代码、失败信息及样本名称，外发前按授权范围检查。

## 交付和复跑

复跑完成后运行 `next --job JOB` 核验当前交付目录及复跑回执。COMPLETE 表示当前采用代已复跑并通过，不要重复导出。REPLAY_FAILED 表示应检查交付目录、日志和运行行为，修正后在新目录复验。`status` 只读取本地账本，不能替代核验。

```bash
python -B "$DRIVE" verify --job JOB
python -B "$DRIVE" report --job JOB
python -B "$DRIVE" export --job JOB --out NEW_RELEASE
python -B "$DRIVE" replay --job JOB --delivery NEW_RELEASE --out NEW_REPLAY
python -B NEW_RELEASE/skill/scripts/drive.py predict --delivery NEW_RELEASE --weights ORIGINAL_WEIGHTS --samples INPUTS --repo ORIGINAL_REPO --out NEW_RESULTS
```

`replay` 使用交付包内解释入口再次执行原样本，检查原始 CPU 参考和上一份正式输出。结果保存在 `NEW_REPLAY/replay.json`。新样本由 `predict` 单独处理。原任务没有 `--repo` 就省略这个参数。复跑依赖相同权重、原源树内容和兼容的运行环境。预测目录包含 `run.json` 和逐样本结果。对相同样本复跑，使用 `np.load(...,allow_pickle=False)`，按 ID、字段、类型、形状、连续容差与离散一致性逐项复核。换了样本的推理属于新预测，不能自动取得验收资格。导出的 `history.html` 是静态摘要。完整的 `index.html` 和回执留在原任务。将 `manifest.json` 的 SHA-256 与交付件分开保管。

记录前向中位数、P95、样本数、预热和线程数。前向仅含模型调用与完成同步。`pipeline_ms` 从预备好的输入数组开始，含传输和后处理，不含首次加载、原始预处理、预热和写盘。模型后处理内部的额外解码计入该项。缺少任务标签或性能门槛时明确标记。相同代码、相同设备下的通过能证明流程可复跑，不能代替跨设备迁移。
