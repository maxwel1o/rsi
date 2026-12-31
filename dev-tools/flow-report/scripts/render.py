"""Render a self-contained report and one portable SVG per workflow."""
import argparse
import json
from html import escape
from pathlib import Path

from flow import Graph, check

ROOT = Path(__file__).resolve().parents[1]


def details(g):
    items = []
    for key, n in g.nodes.items():
        if not n.get("detail"):
            continue
        lines = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>"
                        for k, v in n["detail"].items())
        items.append(f'<article data-key="{key}"><h2>{escape(n["title"])}</h2>'
                     f'<dl>{lines}</dl></article>')
    return "".join(items)


def section(s):
    html = f'<section><h2>{escape(s["title"])}</h2>'
    if s.get("text"):
        html += f'<p>{escape(s["text"])}</p>'
    if "rows" in s or "columns" in s:
        cols = s["columns"]
        check(cols and s["rows"], "No table content")
        html += '<div class="table"><table><thead><tr>'
        html += "".join(f'<th>{escape(str(v))}</th>' for v in cols)
        html += '</tr></thead><tbody>'
        for row in s["rows"]:
            check(len(row)==len(cols), f'Inconsistent column count in {s["title"]}')
            html += "<tr>"+"".join(f"<td>{escape(str(v))}</td>" for v in row)+"</tr>"
        html += '</tbody></table></div>'
    return html + "</section>"


def build(data, out):
    title = escape(data["title"])
    check(data["charts"], "Provide at least one chart")
    graphs = [Graph(spec, i) for i, spec in enumerate(data["charts"])]
    tabs, sheets, vectors = [], [], {}
    for i,g in enumerate(graphs):
        hidden = " hidden" if i else ""
        name = escape(g.spec["name"])
        filename = f"flow-{i+1:02}.svg"
        vectors[filename] = g.svg()
        tabs.append(f'<button class="tab" data-i="{i}">{i+1:02}　{name}</button>')
        sheets.append(f'<div class="sheet" data-file="{filename}" style="--ratio:{1600/g.height};'
                      f'--ink:{g.color};--pale:{g.pale}"{hidden}><div class="canvas">{vectors[filename]}'
                      f'</div><div class="notes" hidden>{details(g)}</div></div>')
    report = "".join(section(s) for s in data.get("sections", []))
    html = (ROOT/"assets"/"report.html").read_text(encoding="utf-8")
    before, after = html.split("<!--CONTENT-->")
    page = (before.replace("<!--TITLE-->",title).replace("<!--TABS-->","".join(tabs))
            .replace("<!--HEIGHT-->",str(max(g.height for g in graphs))) + "".join(sheets)
            + f'<section id="report" hidden><h1>{title}</h1>{report}</section>' + after)
    out.mkdir(exist_ok=True, parents=True)
    for filename, source in {**vectors, "report.html":page}.items():
        (out/filename).write_text(source, encoding="utf-8")
    return list(vectors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path, help="A dedicated output directory")
    args = parser.parse_args()
    try:
        files = build(json.loads(args.input.read_text(encoding="utf-8-sig")), args.out)
    except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
        parser.error(f"Check input or output path: {exc}")
    print(args.out / "report.html", *files)


if __name__ == "__main__":
    main()
