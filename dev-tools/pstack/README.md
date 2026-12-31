# PStack for Codex 使用指南

PStack 是给 Codex 用的一组工程技能。你可以让它带你读懂代码，让多个 Agent 分别设计方案，或用对照实验检查一条 SOP 规则是否真的有用。

**日常只需记住 `$pstack:poteto-mode`。** 在 Codex 聊天框里接着写「我要解决什么问题、哪些地方不能动、怎样证明做到了」。它会按任务选择工作流。

[安装](#安装) · [第一次使用](#第一次使用) · [相近技能怎么选](#相近技能怎么选) · [RSI 实战](#rsi-实战) · [36 个功能技能](#36-个功能技能) · [22 套工作流](#22-套工作流) · [24 条原则](#工程原则)

想直接复制提示词，可以用[中文速查表](docs/zh-CN/README.md)或[下载离线交互版](https://raw.githubusercontent.com/maxwel1o/rsi/main/dev-tools/pstack/docs/zh-CN/index.html)。离线版保存为 `index.html` 后用浏览器打开。

## 第一次使用

[安装插件](#安装)后，在 Codex 中打开任意项目。想知道项目怎么启动，就发这一句。

```text
$pstack:poteto-mode 找出本项目的启动命令，核对 README 和实际入口是否一致。告诉我成功后能看到什么。只读，先不启动服务。
```

### 在 RSI 仓库做一次能核对答案的练习

在本仓库的 [SOP 演练](../sop-development/)里，候选版本 `c4` 的三档耗时都比 `c3` 低。为什么流程没有接受它？

在 Codex 里打开 [RSI 仓库](https://github.com/maxwel1o/rsi)，把下面这段话发到聊天框。

```text
$pstack:poteto-mode
在 dev-tools/sop-development/ 里，用 scripts/replay.py 回放 references/demo.json。
c4 的耗时比 c3 低，为什么这一轮仍保留 c3？下一轮应该怎么做？
只读，不改文件。请给出输入字段、触发判断的代码，以及回放输出中能核对的值。
```

### 怎么核对回答

看回答有没有把[输入记录](../sop-development/references/demo.json)、[代码判断](../sop-development/scripts/replay.py)和实际输出连起来。

| 要核对什么 | 本例中能查到的证据 |
| --- | --- |
| 当时以谁为准 | 第三轮的 `decision` 是 `ACCEPT`，当前保留版本变为 `c3`。 |
| 第四轮拿谁做比较 | `c4.parent` 仍是 `base`。它用的是旧基线。 |
| 为什么没有算收益 | `evaluate()` 先核对父版本。版本不匹配时直接返回 `STALE`。这一轮的 `metrics` 是空对象，`retained` 仍是 `c3`。 |
| 下一步做什么 | 把候选改动应用到 `c3` 上，按相同协议重新做成对测量。 |

在仓库根目录用 Python 3.9 或更高版本可自行核对这次合成演练。

```bash
python -B -X utf8 dev-tools/sop-development/scripts/replay.py dev-tools/sop-development/references/demo.json
```

接着在同一会话里追问，省略技能名就行。

> 如果只把 c4 的 parent 从 base 改成 c3，程序会怎么判？这能证明 c4 在 c3 的基础上有收益吗？只在内存里试，保留原始样例。

**这一步最容易误判。** 改标签后脚本会给出 `ACCEPT`，但测量数据仍来自和 `base` 的比较。由于当前版本变成了 `c4`，原本基于 `c3` 的 `c5`、`c6` 也都会被标成 `STALE`。交接时应检查生成测量记录时使用的实际版本。

换新任务时，重新写上 `$pstack:poteto-mode`。要停止沿用它，直接说「这次不用 PStack」。

## 相近技能怎么选

### 分头检查、比较方案，还是找出问题

假设你要改进上面的版本检查。先想清楚最后要拿到什么，再挑一个入口。

| 你要的结果 | 该用哪个 | 可直接发给 Codex 的请求 |
| --- | --- | --- |
| 一份覆盖清单 | [`swarm`](skills/swarm/SKILL.md) | `$pstack:swarm 分头检查 dev-tools/sop-development 的输入样例、回放代码和测试。汇总哪些字段有来源证据，哪些缺少核对。只读。` |
| 一套综合方案 | [`arena`](skills/arena/SKILL.md) | `$pstack:arena 针对 dev-tools/sop-development，独立设计两种将测量记录绑定到父版本的办法。按误判风险、接入成本和可复跑性比较，合成一份建议。先不改仓库。` |
| 一份可复现的问题清单 | [`interrogate`](skills/interrogate/SKILL.md) | `$pstack:interrogate 审查 dev-tools/sop-development/scripts/replay.py。尝试让旧数据冒充新结果。只报告能复现且违反现有约定的问题，不修复。` |

`swarm` 也能让多个执行者竞速。如果只要首个通过验收的结果，事先说明即可。需要比较各方案的取舍并吸收各自优点时，选 `arena`。还没有候选方案或明确的分工，就先用 `poteto-mode`。

### 其他常见选择

| 你卡在哪里 | 怎么选 |
| --- | --- |
| 需求说不清 | 想确认对方有没有听懂，用 `in-your-own-words`。想补验收标准，用 `sharpen`。想知道行业里怎么称呼这个问题，用 `reframe`。 |
| 读不懂项目 | 问「哪行代码把 c4 标为过期」用 `how`。问「当初为何引入父版本检查」用 `why`，需要历史证据。想让人带着样例讲，用 `teach`。 |
| 担心改动出问题 | 找当前改动能触发的失败，用 `interrogate`。查旧模板、下游脚本或其他项目是否会被影响，用 `blast-radius`。 |
| 想知道效果 | 验证程序能否完成动作，用 `create-verification-skill`。判断加一条指令能否让 Agent 做得更好，用 `poteto-mode` 的 Eval 工作流。 |
| 同类问题反复发生 | 从一次对话提炼技能改进建议，用 `reflect`。用仓库检查拦住重复错误，用 `correct`。逐条审视已有指令的必要性，用 `no-prose`。 |

## RSI 实战

### 从一条有争议的记录到一份能复验的 SOP

沿用开头的例子。你希望接手人能区分「父版本标签一致」和「确实基于该版本重新测过」。根据手头已有的材料，选下表里需要的步骤即可。

| 现在的任务 | 可用入口 | 这一轮要拿到什么 |
| --- | --- | --- |
| 1. 明确目标 | `sharpen` | 把“防止误判”写成两项要求。过期结果不能采纳，合法结果不能误拒。 |
| 2. 确认术语 | `reframe` | 解释父版本、测量基线和证据来源，标出三者可能不一致的场景。 |
| 3. 设计交接 | `architect` | 说明谁生成测量记录、谁核对版本，证据缺失时交还给谁。 |
| 4. 比较方案 | `arena` | 比较在任务提交时校验和在采纳时校验。用相同的过期样例和合法样例检验。 |
| 5. 并行核对 | `swarm` | 分别检查输入、判定脚本和报告，列出缺少的证据。 |
| 6. 尝试反例 | `interrogate` | 给出只改标签、缺少证据或沿用旧测量值时的可复现结果。 |
| 7. 固化验收 | `create-verification-skill` | 让下一位执行者能复跑正常与异常路径，核对保留版本和下一步动作。 |
| 8. 评估指令 | `poteto-mode` + Eval | 分清整份 SOP 的作用和其中一条规则带来的变化。 |
| 9. 复盘错误 | `reflect`、`correct` | 前者提出技能修订建议，后者用自动检查拦住重复错误。 |
| 10. 精简规则 | `no-prose` | 找出已由程序保证的内容，保留仍需要人工判断的部分。 |

要把这些决定写进正式 SOP，可以接着用 [sop-development 的交接工作表](../sop-development/references/review.md)。要向团队展示判断过程，可以按[演练与报告示例](../README.md#从演练生成报告)生成离线流程图。

### 用 Eval 判断一条规则值不值得保留

用开头的 `c4` 练习理解规则。评估时换一批没有公布答案的新任务，避免把记住示例答案算成能力提升。

```text
$pstack:poteto-mode 使用 Eval 工作流。
我想知道，在 SOP 中写明“父版本过期时，先把改动应用到当前版本上再重测”，能否减少错误采纳。
先给实验设计，不运行评估，不修改文件。

A 组只看任务和输入，B 组读完整 SOP，C 组读仅删掉这条规则的同一份 SOP。
三组使用相同模型、工具权限和任务，各自使用独立工作目录。
准备新的样本，覆盖父版本过期、父版本有效、证据缺失和无需比较版本的任务。
不要向执行者提供示例答案、组名或打分规则。
事先约定误采纳、误拒绝、下一步建议和耗时的判定方式。
说明要重复几次、怎样排查答案泄漏，以及什么结果才值得保留这条规则。
```

看结果时分开回答两个问题。**B 与 A** 比较整份 SOP 的效果。**B 与 C** 比较在其余内容不变时，这一条规则带来的影响。如果两组都能完全依赖同一个脚本得出正确结论，就要换成需要独立核对证据的任务，或明确写下本次无法判断。

## 36 个功能技能

表中省略了 `$pstack:` 前缀。比如，想让 Codex 把一句模糊需求改成可验收的任务，可以发送 `$pstack:sharpen 让流程图更易读。请只改写需求，保留现有功能范围。`

点击技能名跳到可复制的中文示例，也可以直接浏览[技能源码](skills/)。

[提问](#需求理解与提示词) · [读代码](#理解代码与恢复进度) · [多 Agent 协作](#架构设计与多-agent-协作) · [开发与审查](#编程调试与审查) · [验收](#自动化验收与形式化验证) · [写作与复盘](#写作与改进工作习惯)

### 需求理解与提示词

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`poteto-mode`](docs/zh-CN/README.md#开始一项任务) | 把整项任务交给 Codex | 按任务选择流程，交付结果和可复核的证据。 |
| [`poteto-help`](docs/zh-CN/README.md#不知道选哪个技能) | 不确定该选哪一个 | 推荐入口，给一条可复制的请求和出处。 |
| [`setup-pstack`](docs/zh-CN/README.md#检查本机准备情况) | 换电脑后检查环境 | 列出所需工具、缺失依赖及未检查项。 |
| [`in-your-own-words`](docs/zh-CN/README.md#先让-ai-复述目标) | 确认 AI 理解了目标 | 先复述想解决的问题，便于你纠正理解。 |
| [`sharpen`](docs/zh-CN/README.md#把模糊要求写成可验证的任务) | 把“优化一下”写清楚 | 改写提示词，补上原始材料、专业方法和验收证据。 |
| [`reframe`](docs/zh-CN/README.md#找准问题的专业说法) | 给模糊概念找准确名称 | 用项目实例和可核实的资料解释相关术语，再改写描述。 |

### 理解代码与恢复进度

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`how`](docs/zh-CN/README.md#追踪现在如何运行) | 从哪里开始读代码 | 跟踪入口、调用顺序、数据流和模块职责。 |
| [`why`](docs/zh-CN/README.md#找出当初的理由) | 当初为何这样设计 | 查提交和评审记录，区分原作者的理由与推断。 |
| [`teach`](docs/zh-CN/README.md#用例子讲清机制和取舍) | 希望有人带着样例讲 | 把运行机制和设计取舍连起来，按需深入。 |
| [`bro`](docs/zh-CN/README.md#把上次回答说得更直白) | 上一条回答术语太多 | 用简短的日常语言重述刚才的结论。 |
| [`recall`](docs/zh-CN/README.md#找回某个主题的近期进展) | 上次这个项目做到哪了 | 按主题恢复当前工作区允许访问的历史和产物，标明记录缺口。 |
| [`ketchup`](docs/zh-CN/README.md#看本轮新进展) | 离开期间进展如何 | 总结本聊天里自你上条消息后的变化，列出待决定事项。 |
| [`ketchup-video`](docs/zh-CN/README.md#用短视频看本轮变化) | 想直观看到变化 | 用已有证据生成带字幕的无声短片，另列待决定事项。需要渲染工具。 |

### 架构设计与多 Agent 协作

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`architect`](docs/zh-CN/README.md#定数据结构和模块边界) | 大改之前先定接口 | 对比数据结构、状态归属和模块边界，给出选择依据。 |
| [`swarm`](docs/zh-CN/README.md#把工作分给多个执行者) | 多个模块要并行检查 | 分配范围，汇总结果、覆盖情况和遗漏。也可指定竞速规则。 |
| [`arena`](docs/zh-CN/README.md#让多个方案做同一道题) | 有几条可行路线 | 独立完成同一任务，按统一标准比较、择优整合并验证。 |
| [`figure-it-out`](docs/zh-CN/README.md#组织没有现成流程的大任务) | 跨模块工作没有现成流程 | 设计分阶段的执行方法，优先检验风险最大的假设。 |
| [`show-me-your-work`](docs/zh-CN/README.md#为长任务留决策记录) | 长任务需要交接 | 用一份本地 TSV 记录决定、理由、证据位置和结果。 |

### 编程、调试与审查

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`tdd`](docs/zh-CN/README.md#用回归测试修缺陷) | 修一个能低成本复现的缺陷 | 先证明回归测试会失败，修复后重跑同一测试。 |
| [`typescript-best-practices`](docs/zh-CN/README.md#检查-typescript-类型设计) | 检查 TypeScript 代码 | 检查非法状态、输入校验和类型断言，适用于 .ts 和 .tsx。 |
| [`interrogate`](docs/zh-CN/README.md#主动找出能复现的问题) | 挑战方案或改动 | 用命令、预期和实际输出说明真实故障，只报告已验证的问题。 |
| [`blast-radius`](docs/zh-CN/README.md#查改动会波及哪里) | 担心影响其他调用方 | 追到改动范围之外，用真实输入检验兼容性假设。 |
| [`no-comments`](docs/zh-CN/README.md#审查可删注释和隐藏约束) | 注释写满了绕路的原因 | 检查冗余注释及其背后的代码问题。只想审计时注明不改文件。 |
| [`benchmark-checklist`](docs/zh-CN/README.md#判断性能结论是否可信) | 判断“快了很多”是否可信 | 核对输入、计时范围、瓶颈、错误和多次结果的波动。 |

### 自动化验收与形式化验证

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`create-verification-skill`](docs/zh-CN/README.md#把真实操作变成可复用验收) | 希望每次交付都能验收 | 创建项目级验证技能、操作脚本和功能清单，跑通实际使用路径。 |
| [`maintain-verification-skill`](docs/zh-CN/README.md#更新已有验收步骤) | 程序已变，验收步骤可能过时 | 核对功能清单，区分说明过期、脚本失效和产品回归。 |
| [`create-formal-verification-skill`](docs/zh-CN/README.md#检查并发或重试下的约束) | 担心并发或重试破坏规则 | 选一条约束，在明确的状态或输入范围内检查，说明假设和边界。 |
| [`maintain-formal-verification-skill`](docs/zh-CN/README.md#让验证模型跟上实现) | 代码重构后原模型还能用吗 | 更新模型并复验，区分模型偏离和程序违反约束。 |
| [`statechart`](docs/zh-CN/README.md#看清状态与证明路径) | 想看懂状态变化或反例 | 检查 TLA+ 模型或 Lean 4 证明，生成 Mermaid 图，展示失败路径或证明缺口。 |

### 写作与改进工作习惯

| 技能 | 什么时候用 | 会得到什么 |
| --- | --- | --- |
| [`unslop`](docs/zh-CN/README.md#精简已有文字) | 已有文稿需要精简 | 删套话和重复表述，保留事实、条件和不确定性。 |
| [`technical-writing`](docs/zh-CN/README.md#写清楚技术文档) | 要写 README、教程或设计提案 | 按读者要完成的任务组织步骤、示例和预期结果。 |
| [`reflect`](docs/zh-CN/README.md#从本次对话改进现有技能) | 从本次对话吸取教训 | 列出值得更新的已有技能及理由，等你确认后再修改。 |
| [`correct`](docs/zh-CN/README.md#阻止项目里反复出现的错误) | 同一种错误反复出现 | 通过结构、类型、静态检查或测试防止复发，用旧错误验证。 |
| [`no-prose`](docs/zh-CN/README.md#审计写给-ai-的规则) | 给 Agent 的规则越来越长 | 将可执行规则转成检查，必要时用盲测决定保留哪些文字。完整流程会改文件。 |
| [`automate-me`](docs/zh-CN/README.md#起草个人工作模式) | 想让 AI 沿用自己的习惯 | 根据授权材料起草个人工作模式，供后续任务复用。 |
| [`make-bot-ui`](docs/zh-CN/README.md#设计触发外部机器人的页面) | 需要按钮触发外部机器人 | 上游用于 Grok Bot 和 webhook。实际连接依赖外部服务与授权。 |

## 22 套工作流

工作流是 [`poteto-mode`](skills/poteto-mode/SKILL.md) 内部的一组步骤。通常说清任务即可。需要指定流程时，写 `$pstack:poteto-mode 使用 Eval 工作流`。工作流没有独立的技能命令。点击名称查看完整提示词。

### 调查与开发

| 工作流 | 适合的任务 |
| --- | --- |
| [`Investigation`](docs/zh-CN/README.md#只调查不动代码) | 只读调查，给出证据和未知项。 |
| [`Multi-phase or multi-PR plan`](docs/zh-CN/README.md#设计分阶段交付计划) | 安排多阶段项目的依赖和验收，交付计划后停止。 |
| [`Prototype`](docs/zh-CN/README.md#比较能运行的原型) | 用可运行的原型回答设计问题。 |
| [`Feature`](docs/zh-CN/README.md#实现新功能) | 实现新行为，同时验证旧用法。 |
| [`Bug fix`](docs/zh-CN/README.md#复现并修复缺陷) | 先复现故障，再查根因、修复并复测。 |
| [`Refactoring`](docs/zh-CN/README.md#重构但保持行为) | 先记录现有行为，重构后核对输出。 |
| [`Visual parity`](docs/zh-CN/README.md#核对视觉一致性) | 在相同输入和界面状态下比较截图。 |

### 性能与诊断

| 工作流 | 适合的任务 |
| --- | --- |
| [`Perf issue`](docs/zh-CN/README.md#定位真实瓶颈) | 从真实慢操作采集基线和瓶颈。 |
| [`Hillclimb`](docs/zh-CN/README.md#逐轮试验优化) | 固定指标，每轮只改一个变量，测完决定取舍。 |
| [`Runtime forensics`](docs/zh-CN/README.md#现场采集运行证据) | 问题还在发生，现场采集运行证据。 |
| [`Trace forensics`](docs/zh-CN/README.md#分析已有记录) | 已有日志、快照或性能记录，离线分析原始材料。 |

### 开发与评估技能

| 工作流 | 适合的任务 |
| --- | --- |
| [`Authoring or modifying a skill`](docs/zh-CN/README.md#新建或修改技能) | 创建或修改 Skill，检查元数据、引用和适用的测试。 |
| [`Eval`](docs/zh-CN/README.md#验证一条规则是否有用) | 用对照任务和盲评判断一条指令有没有帮助。 |

### 长任务与交接

| 工作流 | 适合的任务 |
| --- | --- |
| [`Session pickup`](docs/zh-CN/README.md#从断点接手任务) | 对照分支、产物与记录，定位恢复点。 |
| [`Pause safely`](docs/zh-CN/README.md#安全暂停) | 停在可以恢复的位置，写下一步操作。 |
| [`Autonomous run`](docs/zh-CN/README.md#按完成条件持续执行) | 在授权范围内持续执行，达到可检查的完成条件时停止。 |
| [`Worktree and simulator cleanup`](docs/zh-CN/README.md#盘点临时工作区) | 盘点工作树，核实使用状态再决定保留或清理。 |

### 合并请求与交付

| 工作流 | 适合的任务 |
| --- | --- |
| [`Opening a PR`](docs/zh-CN/README.md#准备合并请求) | 整理改动、动机和证据，获授权后发布合并请求。 |
| [`Babysit`](docs/zh-CN/README.md#检查或跟进-pr) | 单次查状态、跟进评论，或推进到可合并。 |
| [`Shipping`](docs/zh-CN/README.md#按依赖顺序交付) | 逐项核实验证结果，按依赖顺序合并。 |
| [`Autopilot-stack`](docs/zh-CN/README.md#批量推进至待合并) | 批量推进至已验证的待合并状态，交给人决策。 |
| [`Autopilot-full`](docs/zh-CN/README.md#规划包含合并的队列) | 在明确授权的队列内，连同独立验证和合并一起推进。 |

## 工程原则

技能决定要做的任务，工作流安排步骤。想强调验收要求时，也可以直接点名一条原则。例如，Codex 说“报告已生成”时，你可以追问「应用 Prove It Works。离线打开报告，点击一个岗位，告诉我看到了什么，同时说明没验证什么。」

| 遇到的情况 | 可以直接补充的话 |
| --- | --- |
| 只有构建成功的消息 | [Prove It Works](docs/zh-CN/README.md#用真实结果证明)　用真实输入走一遍，给我看最终结果。 |
| 同类修改试了几次都没用 | [Attack the Premise](docs/zh-CN/README.md#直接检验共同假设)　先列出这些尝试共有的假设，单独验证它。 |
| 改动太大，无法逐项检查 | [Sequence Work into Verifiable Units](docs/zh-CN/README.md#每一步都能验收)　每完成一步就用样例验收，再推进下一步。 |
| 多个执行者互相覆盖产物 | [Separate Before Serializing Shared State](docs/zh-CN/README.md#先隔离并发写入)　先给每个执行者独立输出目录，再汇总。 |
| 同一个错误需要反复提醒 | [Encode Lessons in Structure](docs/zh-CN/README.md#把反复提醒变成检查)　能否用一条自动检查拦住它？请用旧错误验证。 |

[查看全部 24 条原则和用法](docs/zh-CN/README.md#工程原则-工程判断)

## 安装

需要支持 `codex plugin` 的 Codex CLI。已安装其他来源的同名 PStack 时，先用 `codex plugin list` 确认来源，避免重复启用。以下两种方式选一种。

**从 GitHub 安装**，可在任意目录运行。

```bash
codex plugin marketplace add maxwel1o/rsi --ref main
codex plugin add pstack@rsi
codex plugin list --marketplace rsi
```

**从本地安装**，在克隆后的 RSI 仓库根目录运行。插件市场清单位于 [`.agents/plugins/marketplace.json`](../../.agents/plugins/marketplace.json)，源路径指向本目录。

```bash
codex plugin marketplace add .
codex plugin add pstack@rsi
codex plugin list --marketplace rsi
```

确认 `pstack@rsi` 对应的状态为 `installed, enabled`。打开新会话，在聊天框输入 `$pstack:poteto-help` 并描述要解决的问题。需要检查本机工具时，使用 `$pstack:setup-pstack`。CLI 找不到 `plugin` 子命令时，请先核对 `codex --version` 和 [Codex 插件文档](https://developers.openai.com/plugins/build/plugins)。

## 适配范围

- **命令与模型**　[`CODEX.md`](CODEX.md) 说明宿主映射。插件用 `$pstack:<名称>` 显式调用，沿用当前会话和项目的模型设置。多个执行者使用同一模型时，结果不能算作跨模型验证。
- **执行与授权**　Cursor 专属云执行器、Bugbot 和 Automations 不随本版启用。不会因工作流提到发布、合并或外部服务而自动取得权限。只使用当前工作区可访问的相关记录。
- **脚本与依赖**　只查阅技能无需安装 Node.js。运行内置状态图和 PR 检查脚本建议用 Node.js 22.18+ 的 22.x 或 24 LTS。PR 查询需要已授权的 GitHub CLI，默认从 PATH 查找 `gh`，也可通过 `PSTACK_GH_PATH` 指定可执行文件。Windows 上用 Git Bash 运行 Shell 脚本。TLA+ 和 Lean 4 检查需要各自的工具链。

## 来源与许可

本版基于 Lauren Tan 的 [PStack 0.15.51](https://github.com/cursor/plugins/tree/572c11662fb2a377c3704d21a73bd0ab1034459f/pstack)，保留了[上游原作的 MIT 许可](LICENSE)和 [Commander 14.0.0 的许可](skills/poteto-mode/scripts/vendor/commander/LICENSE)。[英文指南](docs/guide/README.md)描述上游宿主的用法。Codex 安装与调用以本页和 [Codex 适配规则](CODEX.md)为准。
