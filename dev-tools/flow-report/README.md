# 大流程图与技术报告

从 SOP、源码说明或实验记录生成一套系统一张的大流程图。主图直接标出岗位、动作、分支和回路。节点详情与技术报告按需打开。适合单项目说明、多个框架对照和逐轮复盘。

![六阶段并行优化流程示意图](assets/parallel.svg)

## 交给 Agent

使用 [SKILL.md](SKILL.md) 作为入口，或将整个 `flow-report` 目录放入 Codex 的技能目录。可直接这样提需求。

> 用 $flow-report 阅读本项目工作流，先给完整大流程图，标清派工、验证、回退和再次尝试。把输入输出、来源和逐轮差异放在离线 HTML 报告里。

## 本地生成

进入本目录，使用 Python 3.9 或更高版本。核心生成器只用标准库。可复制 [并行流程模板](references/parallel.json) 或 [两套系统对照示例](references/example.json)，按 [输入格式](references/format.md) 替换文案和流程。模板包含示范性业务设置。

```sh
python -X utf8 scripts/render.py references/parallel.json --out outputs/parallel
python -X utf8 scripts/render.py references/example.json --out outputs/demo
python -m unittest discover -s tests
```

打开输出目录里的 `report.html`，检查标签切换、点击岗位、整图、放大、保存 SVG 和技术报告。每套系统另有 `flow-01.svg` 等独立矢量图。每次推荐使用不同目录，同名文件会更新。

## 高清图和 PDF

已有 Node.js、Playwright 与 Chromium 时，可运行下面的命令。使用系统浏览器时，将环境变量 `CHROME_PATH` 设为对应的 Chrome 或 Chromium 可执行文件路径。渲染机应安装所用语言的字体。

```sh
node scripts/export.cjs outputs/demo
```

导出脚本检查图中文字，生成每张 3200 像素宽的 PNG、每页一套流程的 `flows.pdf`，以及有报告章节时的 `report.pdf`。连线和排版仍需逐图检查。仅分享交互报告时，单独发送 `report.html` 即可。
