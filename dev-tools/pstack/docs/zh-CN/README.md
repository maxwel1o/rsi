# PStack 中文速查表

适用于 [PStack for Codex 0.15.51](../../README.md)。[安装插件](../../README.md#安装)后，按下面的场景找示例，也可以[下载单文件 HTML](https://raw.githubusercontent.com/maxwel1o/rsi/main/dev-tools/pstack/docs/zh-CN/index.html)，保存后在浏览器中打开，按关键词搜索并复制提示词。

| 我现在想做什么 | 从这里开始 |
| --- | --- |
| 跑一次有标准答案的练习 | [为什么 c4 的耗时更低，却没被采纳](../../README.md#第一次使用) |
| 决定让几个 Agent 怎么协作 | [用同一个问题比较 swarm、arena 和 interrogate](../../README.md#相近技能怎么选) |
| 检验 SOP 改写是否有用 | [用 Eval 比较无 SOP、完整 SOP 和删掉一条规则的版本](../../README.md#用-eval-判断一条规则值不值得保留) |
| 想看具体调用写法 | [跳到分类索引](#分类索引) |

- **36 个功能技能**可以用 `$pstack:技能名` 直接调用，后面写任务。新任务重新点名。
- **22 套工作流**在 `poteto-mode` 内。描述任务就能选择，也能在话里点名。工作流没有独立的技能命令。
- **24 条工程原则**也有各自的技能文件。可以在任务里指定一条原则，再写明你要看到的证据。

以下命令都在 Codex 聊天框使用。按实际情况替换练习里的项目、样例、模型或 PR。示例不代表已经发现相应故障。涉及修改的任务可先加上“本轮只读，先给清单”。Codex 适配版使用当前模型，不能假定有多个不同模型或 Cursor 专属云服务。外部操作需要明确授权。

## 分类索引

- 功能技能　[入口与提问](#功能技能-入口与提问)　[读懂项目与跟进进度](#功能技能-读懂项目与跟进进度)　[方案与协作](#功能技能-方案与协作)　[开发与评审](#功能技能-开发与评审)　[真实验证与形式化验证](#功能技能-真实验证与形式化验证)　[写作与改进工作习惯](#功能技能-写作与改进工作习惯)
- 工作流　[调查、设计和开发](#工作流-调查设计和开发)　[性能与诊断](#工作流-性能与诊断)　[技能开发与评估](#工作流-技能开发与评估)　[长任务与接手](#工作流-长任务与接手)　[代码托管与交付](#工作流-代码托管与交付)
- 工程原则　[工程判断](#工程原则-工程判断)　[架构与状态](#工程原则-架构与状态)　[验证与诊断](#工程原则-验证与诊断)　[协作与经验](#工程原则-协作与经验)

## 功能技能 入口与提问

### 开始一项任务

[`$pstack:poteto-mode`](../../skills/poteto-mode/SKILL.md) · 说清目标、边界和验收证据。它根据任务选择工作流，同一任务可以直接追问。

```text
$pstack:poteto-mode 只读分析 dev-tools/flow-report。说明 parallel.json 如何生成 report.html，列出对应的文件和函数。
```

### 不知道选哪个技能

[`$pstack:poteto-help`](../../skills/poteto-help/SKILL.md) · 说明手头的问题，得到适合的入口、提示词和出处。它只帮你选用法。

```text
$pstack:poteto-help 我想确认旧 JSON 还能不能生成正确的报告。应该选哪个技能？先给一个可复制的提问，不执行任务。
```

### 检查本机准备情况

[`$pstack:setup-pstack`](../../skills/setup-pstack/SKILL.md) · 核对技能、所需工具和项目验证入口。Codex 使用当前模型配置，检查本身不升级插件。

```text
$pstack:setup-pstack 检查这台 Windows 电脑能否用 PStack 跑 flow-report 验证。区分可用、缺失和未验证，不改设置。
```

### 先让 AI 复述目标

[`$pstack:in-your-own-words`](../../skills/in-your-own-words/SKILL.md) · 需求混杂时，先对齐想解决的问题。适合动手前发现理解偏差。

```text
$pstack:in-your-own-words 我需要同事离线打开报告后能看清分支和回退。请复述用户目标和验收条件，先不设计方案。
```

### 把模糊要求写成可验证的任务

[`$pstack:sharpen`](../../skills/sharpen/SKILL.md) · 保留原有范围，补上原始材料、方法、工具和独立判断标准。交付改写后的提示词。

```text
$pstack:sharpen 把“优化大流程图的可读性”改成能验收的提示词。以现有 parallel.json 为输入，不增加功能，先不执行。
```

### 找准问题的专业说法

[`$pstack:reframe`](../../skills/reframe/SKILL.md) · 对照原始材料，区分相近概念，给出跨领域术语、可查证的来源和改写。需要查资料。

```text
$pstack:reframe 结合 projects/driving-inference-rsi/sop/workflow.json，解释“失败后返回前一步再试”有哪些不同含义。给术语、来源和改写。
```

## 功能技能 读懂项目与跟进进度

### 追踪现在如何运行

[`$pstack:how`](../../skills/how/SKILL.md) · 查入口、数据流和模块职责。适合刚接手项目，或想知道一段新逻辑应该放在哪里。

```text
$pstack:how 从 dev-tools/flow-report/scripts/render.py 追到 report.html 写盘，指出读取输入、生成 SVG 和写文件的位置。
```

### 找出当初的理由

[`$pstack:why`](../../skills/why/SKILL.md) · 查提交、评审与讨论记录。把作者明确说过的原因、合理推断和缺失证据分开。

```text
$pstack:why 查 flow-report 的提交记录，为什么同时输出 HTML 和 SVG？没有记录就说未知，不要从现状猜动机。
```

### 用例子讲清机制和取舍

[`$pstack:teach`](../../skills/teach/SKILL.md) · 把运行路径与历史理由串起来。适合想理解一段设计，后续可按步骤追问。

```text
$pstack:teach 用 parallel.json 里一个真实节点，教我它怎样出现在离线报告里。先讲最短路径，再解释设计取舍。
```

### 把上次回答说得更直白

[`$pstack:bro`](../../skills/bro/SKILL.md) · 只改写刚才的回答，适合术语太多、读不懂结论的时候。

```text
$pstack:bro 把上一条回复改成给项目负责人看的三句话，保留结论和未知项。
```

### 找回某个主题的近期进展

[`$pstack:recall`](../../skills/recall/SKILL.md) · 按主题查当前工作区可访问的历史和产物，指出停在哪。无法读取的聊天需要标明。

```text
$pstack:recall 根据当前工作区可用的记录，整理上次做流程图报告停在哪里。区分已经交付、待验证和缺少的记录。
```

### 看本轮新进展

[`$pstack:ketchup`](../../skills/ketchup/SKILL.md) · 只总结本聊天自你上一条消息后的变化、证据和待决定事项。适合离开一会儿再回来。

```text
$pstack:ketchup 告诉我刚才做完了什么、还缺哪些证据、哪些事必须由我决定。只总结，不继续执行。
```

### 用短视频看本轮变化

[`$pstack:ketchup-video`](../../skills/ketchup-video/SKILL.md) · 把已有截图、差异和结果做成带字幕的无声短片。依赖本地渲染工具，待决定项仍用文字列出。

```text
$pstack:ketchup-video 用已有截图和结果做本轮进度短片，列出待决定项。没有截图就说明，不补造画面。
```

## 功能技能 方案与协作

### 定数据结构和模块边界

[`$pstack:architect`](../../skills/architect/SKILL.md) · 比较两种结构，明确谁持有状态、接口收什么和返回什么。适合跨模块改动前使用。

```text
$pstack:architect 如果 flow-report 要支持第二种输入格式，比较两个适配方案。说明数据归谁管理、调用方改哪里。先不实现。
```

### 把工作分给多个执行者

[`$pstack:swarm`](../../skills/swarm/SKILL.md) · 可以分片检查，也能让多个执行者竞速。先定成功标准，最后合并覆盖结果和缺口。

```text
$pstack:swarm 分别只读检查 dev-tools/sop-development 和 dev-tools/flow-report，并行核对 README 中的入口和示例路径。按工具汇总证据及未检查项。
```

### 让多个方案做同一道题

[`$pstack:arena`](../../skills/arena/SKILL.md) · 独立尝试同一目标，按一致标准比较，选一份作基础，吸收其他方案的优点并复核。

```text
$pstack:arena 为流程图的长节点标题做两种独立排版原型。用同一个示例比较遮挡、可读性和导出效果。只写临时目录。
```

### 组织没有现成流程的大任务

[`$pstack:figure-it-out`](../../skills/figure-it-out/SKILL.md) · 把跨模块工作拆成能验证的阶段。优先验证风险最高的假设，持续记录决定。

```text
$pstack:figure-it-out 为 SOP 演练和流程报告设计统一的离线验收流程。只给分阶段方案、最大未知项和每步通过条件，不实施。
```

### 为长任务留决策记录

[`$pstack:show-me-your-work`](../../skills/show-me-your-work/SKILL.md) · 用本地 TSV 表记录每次决定、理由、证据位置和结果，便于接手者检查。

```text
$pstack:show-me-your-work 为接下来的流程图改造建立本地决策日志，每次取舍附证据路径和验证结果。不要提交到 Git。
```

## 功能技能 开发与评审

### 用回归测试修缺陷

[`$pstack:tdd`](../../skills/tdd/SKILL.md) · 用低成本测试先重现失败，再修复并重跑。如果没有可靠测试入口，说明替代的验证方式。

```text
$pstack:tdd 针对我提供的失败输入，先写能复现的最小回归测试，展示失败后再修复并复跑。无法复现就说明。
```

### 检查 TypeScript 类型设计

[`$pstack:typescript-best-practices`](../../skills/typescript-best-practices/SKILL.md) · 用于 .ts 和 .tsx，检查非法状态、外部输入校验、类型断言和重复定义。

```text
$pstack:typescript-best-practices 只读检查我提供的 TypeScript 文件，找出会让非法状态通过类型检查的写法，给最小改写示例。
```

### 主动找出能复现的问题

[`$pstack:interrogate`](../../skills/interrogate/SKILL.md) · 以不同角度挑战设计或改动，只保留实际运行能证明的失败，列出被排除的发现。默认只报告。

```text
$pstack:interrogate 审查当前分支的改动。每个问题给出复现命令、预期和实际结果。只报告，不修复，也不发 PR。
```

### 查改动会波及哪里

[`$pstack:blast-radius`](../../skills/blast-radius/SKILL.md) · 沿调用方、数据格式和跨模块依赖追踪影响。用真实代码验证改动安全所依赖的关键条件。

```text
$pstack:blast-radius 针对我提供的 JSON 字段变更，检查旧模板和离线报告是否兼容。用旧样例验证关键假设，未验证的风险单列。
```

### 审查可删注释和隐藏约束

[`$pstack:no-comments`](../../skills/no-comments/SKILL.md) · 检查修改范围里的注释、规避逻辑和例外。正常流程可能改代码，学习时限定只读。

```text
$pstack:no-comments 仅审计 flow-report 的注释，区分重复代码、外部约束和应该用测试证明的规则。本次不删除或修改任何内容。
```

### 判断性能结论是否可信

[`$pstack:benchmark-checklist`](../../skills/benchmark-checklist/SKILL.md) · 检查计时范围、工作量、错误、瓶颈、缓存与多次结果。单次变快不足以判断优化有效。

```text
$pstack:benchmark-checklist 审核我提供的两组报告生成耗时，检查输入规模、预热、失败次数、输出正确性和波动。证据不足时不要判定胜负。
```

## 功能技能 真实验证与形式化验证

### 把真实操作变成可复用验收

[`$pstack:create-verification-skill`](../../skills/create-verification-skill/SKILL.md) · 生成项目内的 verify 技能、操作脚本和功能清单。实际跑通至少一项，保留操作及结果证据。

```text
$pstack:create-verification-skill 为 dev-tools/flow-report 创建项目级验证技能。用内置示例生成报告，离线打开并点击一个岗位，保留前后截图。只在本地操作。
```

### 更新已有验收步骤

[`$pstack:maintain-verification-skill`](../../skills/maintain-verification-skill/SKILL.md) · 对照源码和实际行为检查功能清单，区分文档过期、脚本故障和产品回归。需要现有验证技能。

```text
$pstack:maintain-verification-skill 核对现有 verify 技能中的入口和每个用户操作。只改验证目录，产品缺陷只报告，不创建 PR。
```

### 检查并发或重试下的约束

[`$pstack:create-formal-verification-skill`](../../skills/create-formal-verification-skill/SKILL.md) · 选一条关键性质，在明确的模型、输入范围或假设内检查，留下可重跑的技能。依赖验证工具链。

```text
$pstack:create-formal-verification-skill 为我提供的任务队列检查“同一任务最多完成一次”。覆盖中断与重试，说明模型假设和未覆盖情况。
```

### 让验证模型跟上实现

[`$pstack:maintain-formal-verification-skill`](../../skills/maintain-formal-verification-skill/SKILL.md) · 对照最近改动，更新已有模型或检查程序。区分模型落后、代码违反约束、已同步和无法运行。

```text
$pstack:maintain-formal-verification-skill 核对最近的队列重构和已有验证模型，复跑检查，说明失败是模型过期还是实现违反约束。
```

### 看清状态与证明路径

[`$pstack:statechart`](../../skills/statechart/SKILL.md) · 检查 TLA+ 模型或 Lean 4 证明并画 Mermaid 图。模型可显示反例路径，证明可显示依赖和缺口。

```text
$pstack:statechart 检查我提供的 TLA+ 模型，画状态转移图。如有反例，标出最短失败路径和违反的规则。
```

## 功能技能 写作与改进工作习惯

### 精简已有文字

[`$pstack:unslop`](../../skills/unslop/SKILL.md) · 删套话、空泛评价和重复表述，保留事实、条件和不确定性。

```text
$pstack:unslop 精简我粘贴的技术总结，保留原始数字、适用范围和未验证的结论，不补新事实。
```

### 写清楚技术文档

[`$pstack:technical-writing`](../../skills/technical-writing/SKILL.md) · 按读者目标选择教程、操作指南、参考或原理说明。适合 README、设计提案与变更说明。

```text
$pstack:technical-writing 根据 flow-report 的实际入口，写一页第一次生成离线报告的指南。给命令、预期文件和失败排查。只在聊天里输出。
```

### 从本次对话改进现有技能

[`$pstack:reflect`](../../skills/reflect/SKILL.md) · 筛出长期有效的教训，提出已有技能的具体修改。先给提案并等待批准，保留缓存原件。

```text
$pstack:reflect 复盘本次对话，列出哪些纠正值得写进已有技能、哪些应变成检查。只给提案，先不改文件。
```

### 阻止项目里反复出现的错误

[`$pstack:correct`](../../skills/correct/SKILL.md) · 从重复出错的记录找证据。优先通过结构、类型、静态检查或测试阻止复发，再用旧错误验证。

```text
$pstack:correct 查当前项目是否反复出现示例路径失效。先给历史证据和能拦住错误的检查方案，没有复发证据就说明。只读。
```

### 审计写给 AI 的规则

[`$pstack:no-prose`](../../skills/no-prose/SKILL.md) · 逐条区分已有代码能说明的事实、可自动检查的规则和需要判断的经验。完整流程可能删改文件并进行盲测。

```text
$pstack:no-prose 只读审计 dev-tools/flow-report/SKILL.md。列出已由工具保证、可以自动检查、需要人判断的规则。给依据，不改文件，不跑盲测。
```

### 起草个人工作模式

[`$pstack:automate-me`](../../skills/automate-me/SKILL.md) · 从授权的材料归纳稳定偏好，写成个人模式草案。适合想让后续任务沿用自己的工作习惯。

```text
$pstack:automate-me 仅根据本次对话，把“中文回复、先给证据、区分已验证与推测”写成个人模式草稿。不安装，不读其他聊天。
```

### 设计触发外部机器人的页面

[`$pstack:make-bot-ui`](../../skills/make-bot-ui/SKILL.md) · 上游面向 Grok Bot 和 webhook。实际接入依赖外部服务及授权，本仓库的 Codex 适配版跳过 Cursor 专属服务。

```text
$pstack:make-bot-ui 只画一个按钮触发任务的本地静态页面草图，标明依赖。不要创建、调用或公开任何 webhook。
```

## 工作流 调查、设计和开发

### 只调查，不动代码

[`Investigation`](../../skills/poteto-mode/playbooks/investigation.md) · 沿源码和证据解释现象、机制、位置及仍未知的部分。

```text
$pstack:poteto-mode 使用 Investigation 工作流。调查 dev-tools/flow-report 如何把图嵌到离线页面，指出文件和函数。只读。
```

### 设计分阶段交付计划

[`Multi-phase or multi-PR plan`](../../skills/poteto-mode/playbooks/multi-phase-plan.md) · 处理跨阶段的工作，列依赖、变更范围、验收和需决策项。交付计划后停止。

```text
$pstack:poteto-mode 使用 Multi-phase or multi-PR plan 工作流。规划 SOP 演练与流程报告共用的 JSON 格式迁移，标明依赖、验证方法和兼容性风险。只出计划，先不实施。
```

### 比较能运行的原型

[`Prototype`](../../skills/poteto-mode/playbooks/prototype.md) · 先做成本低的候选方案，用实际结果消除设计分歧。

```text
$pstack:poteto-mode 使用 Prototype 工作流。用同一份 parallel.json 试两种长标题布局，在临时目录输出截图，比较遮挡和易读性。
```

### 实现新功能

[`Feature`](../../skills/poteto-mode/playbooks/feature.md) · 先查受影响模块及接口，再实现功能并检查旧用法和新增行为。

```text
$pstack:poteto-mode 使用 Feature 工作流。给 flow-report 的离线报告增加按岗位名称查找节点的功能。用现有样例验证命中、无结果和清空搜索。仅本地修改。
```

### 复现并修复缺陷

[`Bug fix`](../../skills/poteto-mode/playbooks/bug-fix.md) · 从实际失败追到根因，同一复现方式修复前后各跑一次。

```text
$pstack:poteto-mode 使用 Bug fix 工作流。用我提供的失败样例复现导出错误，找到根因后做最小修复。给前后输出和回归检查。不要提交。
```

### 重构但保持行为

[`Refactoring`](../../skills/poteto-mode/playbooks/refactoring.md) · 改之前固定对外行为。每一步对照，功能需求和缺陷另列。

```text
$pstack:poteto-mode 使用 Refactoring 工作流。重构我指定的渲染函数，先记录两个内置样例的输出，修改后逐项核对 HTML 与 SVG。不要改变功能。
```

### 核对视觉一致性

[`Visual parity`](../../skills/poteto-mode/playbooks/visual-parity.md) · 先捕获参考状态，再在同尺寸和同数据下比较截图差异。

```text
$pstack:poteto-mode 使用 Visual parity 工作流。对比我给的两个页面版本，在相同窗口下检查初始状态、展开详情和放大效果，给差异图。只比较。
```

## 工作流 性能与诊断

### 定位真实瓶颈

[`Perf issue`](../../skills/poteto-mode/playbooks/perf-issue.md) · 从一次有代表性的慢操作采集基线，定位消耗，再检查改动效果。

```text
$pstack:poteto-mode 使用 Perf issue 工作流。定位我给的大图样例生成缓慢的原因。先采集基线，区分布局、序列化和写盘，只输出证据。
```

### 逐轮试验优化

[`Hillclimb`](../../skills/poteto-mode/playbooks/hillclimb.md) · 固定数据、指标和测量方式。每轮只改一个变量，验证收益后再决定是否保留。

```text
$pstack:poteto-mode 使用 Hillclimb 工作流。用同一份输入优化报告生成耗时。先锁定正确性与耗时标准，最多三轮，每轮记录改动和结果，不提交。
```

### 现场采集运行证据

[`Runtime forensics`](../../skills/poteto-mode/playbooks/runtime-forensics.md) · 问题正在发生时，采集 CPU、内存或界面数据，把异常定位到具体调用。

```text
$pstack:poteto-mode 使用 Runtime forensics 工作流。在本地复现我描述的卡顿并采集性能记录。给出最耗时调用和证据，先不要修改产品代码。
```

### 分析已有记录

[`Trace forensics`](../../skills/poteto-mode/playbooks/trace-forensics.md) · 对现成的性能记录、堆快照或采样文件做离线分析，保留原数据。

```text
$pstack:poteto-mode 使用 Trace forensics 工作流。只分析我附上的 CPU profile，列出耗时路径和证据。不要重跑采集，也不要修改项目。
```

## 工作流 技能开发与评估

### 新建或修改技能

[`Authoring or modifying a skill`](../../skills/poteto-mode/playbooks/authoring-a-skill.md) · 用当前宿主的技能编写工具，检查名称、描述、引用和适用的测试。

```text
$pstack:poteto-mode 使用 Authoring or modifying a skill 工作流。为“核对 README 示例路径”起草项目技能。检查引用，给出正反例。只交草案，不安装、不发布。
```

### 验证一条规则是否有用

[`Eval`](../../skills/poteto-mode/playbooks/eval.md) · 预先约定评分方式，用干净的对照组与变体做匿名评估。报告误差、泄漏和验证盲点。

```text
$pstack:poteto-mode 使用 Eval 工作流。为“要求标注证据路径”设计盲测。列出对照任务、通过标准和泄漏检查。先交实验设计，不启动评测。
```

## 工作流 长任务与接手

### 从断点接手任务

[`Session pickup`](../../skills/poteto-mode/playbooks/session-pickup.md) · 针对指定分支或会话核对已完成项、剩余工作和恢复位置，避免从头重做。

```text
$pstack:poteto-mode 使用 Session pickup 工作流。接手当前分支，核对已有产物和未完成项。先告诉我从哪里继续，本轮只读。
```

### 安全暂停

[`Pause safely`](../../skills/poteto-mode/playbooks/pause-safely.md) · 停在可恢复的位置，留下状态、已验证内容、文件位置和恢复步骤。

```text
$pstack:poteto-mode 使用 Pause safely 工作流。暂停当前任务，不再开启新步骤。给我续做说明和下一条检查命令。保留现有改动，不提交、不推送。
```

### 按完成条件持续执行

[`Autonomous run`](../../skills/poteto-mode/playbooks/autonomous-run.md) · 明确可判定的成功条件、检查范围和停止边界。Codex 只在授权的会话范围内执行。

```text
$pstack:poteto-mode 使用 Autonomous run 工作流。本轮最多尝试三次，让指定样例生成可离线打开的报告。验证成功就停止，受阻时列出失败证据。不提交。
```

### 盘点临时工作区

[`Worktree and simulator cleanup`](../../skills/poteto-mode/playbooks/worktree-cleanup.md) · 核对 Git 工作树、合并状态和未提交文件。Cursor 活动记录无法证明 Codex 工作树可以删除。

```text
$pstack:poteto-mode 使用 Worktree and simulator cleanup 工作流。只列出当前仓库的 Git 工作树、未提交状态和仍需核实的使用情况。禁止删除、移动或重置。
```

## 工作流 代码托管与交付

### 准备合并请求

[`Opening a PR`](../../skills/poteto-mode/playbooks/opening-a-pr.md) · 整理范围、变更动机、证据和风险。真正发布 PR 需要明确授权。

```text
$pstack:poteto-mode 使用 Opening a PR 工作流。根据当前差异起草 PR 标题和正文，列出还缺的验证证据。只在聊天里草拟，不提交、不推送、不发布。
```

### 检查或跟进 PR

[`Babysit`](../../skills/poteto-mode/playbooks/babysit.md) · 有单次检查、仅处理评论和推进到可合并三种方式。先限定需要哪种。

```text
$pstack:poteto-mode 使用 Babysit 工作流。对我给出的 PR 做一次 check，只读报告最新提交的 CI、未解决评论和阻塞项。不要发言或合并。
```

### 按依赖顺序交付

[`Shipping`](../../skills/poteto-mode/playbooks/shipping.md) · 逐个核对变更及独立验证结果，按依赖顺序合并。实际操作需要用户明确授权。

```text
$pstack:poteto-mode 使用 Shipping 工作流。只审查这组 PR 的依赖顺序、最新检查和验证缺口。列出建议顺序，禁止写入远端和合并。
```

### 批量推进至待合并

[`Autopilot-stack`](../../skills/poteto-mode/playbooks/autopilot-stack.md) · 跟进一组 PR 到验证完成，交给用户决定是否合并。推送和发布仍需授权。

```text
$pstack:poteto-mode 使用 Autopilot-stack 工作流。只规划我列出的 PR 队列如何推进至待合并，列出每项负责人、验证条件和阻塞。不要写入远端，不合并。
```

### 规划包含合并的队列

[`Autopilot-full`](../../skills/poteto-mode/playbooks/autopilot-full.md) · 完整流程含独立验收与合并，依赖托管平台、权限和可用的执行者。示例只预演。

```text
$pstack:poteto-mode 使用 Autopilot-full 工作流。只预演我给出的队列如何逐项验证和合并。标出本环境无法执行的步骤，不创建、不推送、不合并任何 PR。
```

## 工程原则 工程判断

### 缩小改动范围

[`$pstack:principle-laziness-protocol`](../../skills/principle-laziness-protocol/SKILL.md) · 满足当前目标所需的最小改动是什么？

```text
$pstack:poteto-mode 应用 Laziness Protocol 原则。检查这份方案，指出哪些抽象和新增文件对当前目标没有帮助。
```

### 先定数据结构

[`$pstack:principle-foundational-thinking`](../../skills/principle-foundational-thinking/SKILL.md) · 在编写处理逻辑前明确数据、读取方式和所有权。

```text
$pstack:poteto-mode 应用 Foundational Thinking 原则。先列出渲染器输入、输出和共享状态，再讨论数据应该怎样组织。
```

### 从完整需求重新设计

[`$pstack:principle-redesign-from-first-principles`](../../skills/principle-redesign-from-first-principles/SKILL.md) · 把新要求视为最初就存在的条件，重新审视旧结构。

```text
$pstack:poteto-mode 应用 Redesign From First Principles 原则。如果离线和多系统对照从第一天就存在，报告生成模块该怎样划分？
```

### 直接检验共同假设

[`$pstack:principle-attack-the-premise`](../../skills/principle-attack-the-premise/SKILL.md) · 不同修复反复失败时，先验证它们共同依赖的前提。

```text
$pstack:poteto-mode 应用 Attack the Premise 原则。把前两次尝试共有的假设写出来，设计最小实验验证它，暂时不再打补丁。
```

### 先做减法

[`$pstack:principle-subtract-before-you-add`](../../skills/principle-subtract-before-you-add/SKILL.md) · 在引入新代码前识别废弃分支、无效引用和重复校验。

```text
$pstack:poteto-mode 应用 Subtract Before You Add 原则。列出添加第二种输入格式前可以移除的冗余处理，先只给证据。
```

### 降低阅读负担

[`$pstack:principle-minimize-reader-load`](../../skills/principle-minimize-reader-load/SKILL.md) · 减少要追踪的层级、隐含状态和无意义的转发。

```text
$pstack:poteto-mode 应用 Minimize Reader Load 原则。找出从命令行到渲染输出最难跟踪的调用，给出简化建议。
```

### 按最终目标安排迁移

[`$pstack:principle-outcome-oriented-execution`](../../skills/principle-outcome-oriented-execution/SKILL.md) · 阶段直接推进目标架构，避免只用一次的过渡设计。

```text
$pstack:poteto-mode 应用 Outcome-Oriented Execution 原则。检查迁移计划，标出只为暂时过渡而写的代码，给出替代顺序。
```

### 从用户操作判断取舍

[`$pstack:principle-experience-first`](../../skills/principle-experience-first/SKILL.md) · 用用户能否完成任务来评价功能范围和交互细节。

```text
$pstack:poteto-mode 应用 Experience First 原则。从首次打开离线报告的读者视角，找出最影响定位节点的障碍。
```

### 先比较不同设计

[`$pstack:principle-exhaust-the-design-space`](../../skills/principle-exhaust-the-design-space/SKILL.md) · 没有先例时先用少量不同原型验证，再决定采用哪一个。

```text
$pstack:poteto-mode 应用 Exhaust the Design Space 原则。在临时目录试两种节点详情交互，用同一任务比较完成步骤和误操作。
```

### 让检查可以重跑

[`$pstack:principle-build-the-lever`](../../skills/principle-build-the-lever/SKILL.md) · 需要批量处理或反复证明时，留下可复用的脚本或工具。

```text
$pstack:poteto-mode 应用 Build the Lever 原则。把检查所有 README 示例路径做成可重跑的脚本，用一条失效路径证明它能报错。
```

## 工程原则 架构与状态

### 用结构表达业务规则

[`$pstack:principle-model-the-domain`](../../skills/principle-model-the-domain/SKILL.md) · 用状态机、表或合适的集合承载规则，减少重复分支。

```text
$pstack:poteto-mode 应用 Model the Domain 原则。把工作流中允许的回退和重试画成状态转换表，标出禁止的转换。
```

### 在边界校验

[`$pstack:principle-boundary-discipline`](../../skills/principle-boundary-discipline/SKILL.md) · 把外部数据检查集中在输入处，让内部逻辑依赖已经验证的数据。

```text
$pstack:poteto-mode 应用 Boundary Discipline 原则。找出 JSON 输入第一次进入程序的位置，建议在那里验证哪些约束。
```

### 让类型表达有效状态

[`$pstack:principle-type-system-discipline`](../../skills/principle-type-system-discipline/SKILL.md) · 使用明确的变体和经过验证的值，减少不可能的组合。

```text
$pstack:poteto-mode 应用 Type System Discipline 原则。用 TypeScript 表达任务成功与失败的互斥结果，给合法与非法例子。
```

### 让重试具有幂等性

[`$pstack:principle-make-operations-idempotent`](../../skills/principle-make-operations-idempotent/SKILL.md) · 重复执行或中断恢复后，最终状态应与成功执行一次相同。

```text
$pstack:poteto-mode 应用 Make Operations Idempotent 原则。检查同一任务执行两遍会不会产生重复节点，用隔离目录验证。
```

### 迁移调用方后移除旧接口

[`$pstack:principle-migrate-callers-then-delete-legacy-apis`](../../skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md) · 更换内部接口时，先统计并迁移使用处，再清除遗留入口。

```text
$pstack:poteto-mode 应用 Migrate Callers Then Delete Legacy APIs 原则。梳理旧接口在代码、样例和文档中的引用，给出同一轮迁移完成的检查项。
```

### 先隔离并发写入

[`$pstack:principle-separate-before-serializing-shared-state`](../../skills/principle-separate-before-serializing-shared-state/SKILL.md) · 优先让并发任务各写自己的文件。确实需要时才排队写共享数据。

```text
$pstack:poteto-mode 应用 Separate Before Serializing Shared State 原则。为两次并行生成分配独立输出位置，指出哪些资源仍会互相覆盖。
```

## 工程原则 验证与诊断

### 用真实结果证明

[`$pstack:principle-prove-it-works`](../../skills/principle-prove-it-works/SKILL.md) · 检查用户真正关心的终态，明确列出没能验证的部分。

```text
$pstack:poteto-mode 应用 Prove It Works 原则。用内置样例在临时目录生成报告。离线打开 HTML，点击一个岗位并给出显示内容的证据。
```

### 修到出错的源头

[`$pstack:principle-fix-root-causes`](../../skills/principle-fix-root-causes/SKILL.md) · 沿失败路径找到状态最早出错的位置，区分根因和后果。

```text
$pstack:poteto-mode 应用 Fix Root Causes 原则。追踪哪个步骤最先产生错误的节点位置，说明如何排除后续绘制过程。
```

### 每一步都能验收

[`$pstack:principle-sequence-verifiable-units`](../../skills/principle-sequence-verifiable-units/SKILL.md) · 把工作分成独立可检查的小步，通过后再继续。

```text
$pstack:poteto-mode 应用 Sequence work into verifiable units 原则。把迁移分成可独立验收的小步，每步写明输入、检查命令及成功条件。
```

### 检查可见行为

[`$pstack:principle-test-behavior-not-implementation`](../../skills/principle-test-behavior-not-implementation/SKILL.md) · 对用户能观察的结果做断言，让内部重构不影响测试。

```text
$pstack:poteto-mode 应用 Test Behavior, Not Implementation 原则。为点击节点显示岗位详情设计测试，检查用户看到的内容，避免依赖内部函数名。
```

### 解释性能数字

[`$pstack:principle-explain-the-number`](../../skills/principle-explain-the-number/SKILL.md) · 问清测了什么、瓶颈在哪里、是否真的执行了目标工作。

```text
$pstack:poteto-mode 应用 Explain the Number 原则。审查这组渲染耗时，检查是否跳过了写盘、输入是否相同、输出是否正确。
```

## 工程原则 协作与经验

### 控制上下文用量

[`$pstack:principle-guard-the-context-window`](../../skills/principle-guard-the-context-window/SKILL.md) · 大材料分批处理，在主对话保留结论和证据指针。

```text
$pstack:poteto-mode 应用 Guard the Context Window 原则。对长日志按阶段归纳，每个异常只给一段关键证据和原始位置。
```

### 授权内的可逆步骤继续做

[`$pstack:principle-never-block-on-the-human`](../../skills/principle-never-block-on-the-human/SKILL.md) · 能安全验证的选择先自行调查，遇到权限和不可逆决定再停下。

```text
$pstack:poteto-mode 应用 Never Block on the Human 原则。在当前授权范围内自行检查可读文件。给出采用的假设，涉及外部写入时停下。
```

### 把反复提醒变成检查

[`$pstack:principle-encode-lessons-in-structure`](../../skills/principle-encode-lessons-in-structure/SKILL.md) · 同类错误反复发生时，用静态检查、脚本或测试承载规则。

```text
$pstack:poteto-mode 应用 Encode Lessons in Structure 原则。将“示例路径必须存在”转成一条自动检查建议，给出能捕获旧错误的反例。
```

## 核对本仓库的条目数量

在仓库根目录用 PowerShell 运行以下命令。False 行是功能技能，True 行是原则，最后一行是工作流数量。

```powershell
$p = "dev-tools/pstack"
Get-ChildItem "$p\skills\*\SKILL.md" | Group-Object { $_.Directory.Name.StartsWith('principle-') } | Select-Object Name,Count
(Get-ChildItem "$p\skills\poteto-mode\playbooks\*.md" -File).Count
```
