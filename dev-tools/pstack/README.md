# PStack for Codex

这个插件把 Lauren Tan 的 [PStack 0.15.51](https://github.com/cursor/plugins/tree/572c11662fb2a377c3704d21a73bd0ab1034459f/pstack) 适配到 Codex。可以用它审查 SOP、比较设计方案、组织执行、验证交付和复盘改进。

**[中文技能速查表](docs/zh-CN/README.md)** · [下载离线交互版](https://raw.githubusercontent.com/maxwel1o/rsi/main/dev-tools/pstack/docs/zh-CN/index.html) · [技能源码](skills/) · [工作流源码](skills/poteto-mode/playbooks/)

下载离线版时将页面保存为 `index.html`，用浏览器打开即可搜索和复制提示词。仓库已在本地时，直接打开 `dev-tools/pstack/docs/zh-CN/index.html`。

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

确认列表里有 `pstack@rsi`，且状态为已安装、已启用。打开新会话，在聊天框输入 `$pstack:poteto-help` 并描述要解决的问题。需要检查本机工具时，使用 `$pstack:setup-pstack`。CLI 找不到 `plugin` 子命令时，请先核对 `codex --version` 和 [Codex 插件文档](https://developers.openai.com/plugins/build/plugins)。

## 第一次使用

在 Codex 中打开本仓库。下面的练习只读文件，预期得到各步骤的判断依据和可追溯的文件位置。

```text
$pstack:poteto-mode
在 dev-tools/sop-development/ 下阅读 references/demo.json 和 scripts/replay.py。
结合该工具的 README，解释为何 c2 需要复测、c4 已过期、c6 仍需独立复验。
给出每个判断对应的文件和判定条件。只读，不修改文件。
```

同一任务可以直接追问。换任务时再次点名技能。需要停止时，说“这次不用 PStack”。

## 选择合适的入口

| 想得到的结果 | 在 Codex 聊天框中使用 |
| --- | --- |
| 改写需求，保留原有范围并补上验收依据 | [`$pstack:sharpen`](skills/sharpen/SKILL.md) |
| 了解数据如何流动，或查设计决策的历史依据 | [`$pstack:how`](skills/how/SKILL.md)、[`$pstack:why`](skills/why/SKILL.md) |
| 分工检查多个模块，汇总各自的证据和缺口 | [`$pstack:swarm`](skills/swarm/SKILL.md) |
| 用同一任务比较多个候选方案并整合结果 | [`$pstack:arena`](skills/arena/SKILL.md) |
| 找可实际复现的缺陷，暂不修复 | [`$pstack:interrogate`](skills/interrogate/SKILL.md) |
| 建立项目级验收步骤，跑通实际使用路径 | [`$pstack:create-verification-skill`](skills/create-verification-skill/SKILL.md) |
| 评估一条 Skill 指令是否能提升交付质量 | `$pstack:poteto-mode 使用 Eval 工作流`，可先要求只给[评估方案](skills/poteto-mode/playbooks/eval.md) |

[功能技能、工作流和原则的完整示例](docs/zh-CN/README.md#分类索引)都可直接复制。涉及改动的请求可限定为“本轮只读”或“只改本地，不提交”。

## 适配范围

- **命令与模型**　[`CODEX.md`](CODEX.md) 说明宿主映射。插件用 `$pstack:<名称>` 显式调用，沿用当前会话和项目的模型设置。多个执行者使用同一模型时，结果不能算作跨模型验证。
- **执行与授权**　Cursor 专属云执行器、Bugbot 和 Automations 不随本版启用。不会因工作流提到发布、合并或外部服务而自动取得权限。只使用当前工作区可访问的相关记录。
- **脚本与依赖**　只查阅技能无需安装 Node.js。运行内置状态图和 PR 检查脚本建议用 Node.js 22.18+ 的 22.x 或 24 LTS。PR 查询需要已授权的 GitHub CLI，默认从 PATH 查找 `gh`，也可通过 `PSTACK_GH_PATH` 指定可执行文件。Windows 上用 Git Bash 运行 Shell 脚本。TLA+ 和 Lean 4 检查需要各自的工具链。

## 来源与许可

此目录保留了[上游原作的 MIT 许可](LICENSE)和 [Commander 14.0.0 的许可](skills/poteto-mode/scripts/vendor/commander/LICENSE)。[英文指南](docs/guide/README.md)描述上游宿主的用法。Codex 安装与调用以本页和 [Codex 适配规则](CODEX.md)为准。
