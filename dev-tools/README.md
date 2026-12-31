# Skill 与 SOP 开发辅助工具

| 工具 | 适用场景 | 入口 |
| --- | --- | --- |
| [pstack](pstack/) | 在 Codex 中组织调查、开发、验证和复盘 | [中文使用指南](pstack/README.md) · [相近技能怎么选](pstack/README.md#相近技能怎么选) · [技能速查](pstack/docs/zh-CN/README.md) · [技能源码](pstack/skills/) |
| [sop-development](sop-development/) | 梳理专家决策、返修条件和验收证据，复盘多轮试验 | [操作说明](sop-development/README.md) · [Skill](sop-development/SKILL.md) |
| [flow-report](flow-report/) | 从流程 JSON 生成可交互的 HTML 报告与独立 SVG | [操作说明](flow-report/README.md) · [Skill](flow-report/SKILL.md) |

## 从演练生成报告

在仓库根目录用 Python 3.9 或更高版本运行，两个命令都只需标准库。将输出写入新的目录。

```bash
python -B -X utf8 dev-tools/sop-development/scripts/lab.py --out outputs/sop-lab
python -B -X utf8 dev-tools/flow-report/scripts/render.py outputs/sop-lab/flow.json --out outputs/sop-lab
```

打开 `outputs/sop-lab/report.html`，点击节点查看岗位、分支和试验记录。查看同目录下的 `snapshot.json`，确认演练保留了候选版本 `c6`，仍需独立复验。示例只使用合成数据。

## 回归测试

```bash
python -B -X utf8 -m unittest discover -s dev-tools/sop-development/tests -v
python -B -X utf8 -m unittest discover -s dev-tools/flow-report/tests -v
```

直接执行具体领域的 RSI 方法，请看[项目目录](../projects/)。
