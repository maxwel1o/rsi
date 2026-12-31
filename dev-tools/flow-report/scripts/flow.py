"""Vector layout for flow-report. All coordinates are in a 1600-unit canvas."""
import re
from html import escape
from math import isfinite

PALETTE = [
    ("#135794", "#e8f2fe", "#bfd7f2"),
    ("#006653", "#e2f5ee", "#a4d8cb"),
    ("#66419a", "#f1eafd", "#d5c3ed"),
]
INK, MUTED, LINE = "#102f45", "#37586d", "#546e82"
WHITE, GREEN, AMBER = "#ffffff", "#087454", "#ac510e"
TYPES = {"step", "focus", "terminal", "role", "worker", "decision", "pass", "reject"}
DIRECTIONS = {"l": (-1, 0), "r": (1, 0), "t": (0, -1), "b": (0, 1)}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def number(x):
    check(type(x) in (int, float) and isfinite(x), f"Expected a coordinate, got {x!r}")
    return x


def width(s):
    return sum(1 if ord(c) > 255 else .35 if c in " iljt.,:|" else .63 for c in s)


def text(x, y, string, z=19, color=INK, weight=550, limit=0, align="middle"):
    s = str(string)
    if limit:
        z = round(min(z, limit / max(1, width(s))), 1)
        check(z >= 14, f"Shorten the main-graph label or widen its node: {s}")
    return (f'<text x="{x}" y="{y}" font-size="{z}" font-weight="{weight}" text-anchor="{align}" '
            f'fill="{color}" data-limit="{limit}">{escape(s)}</text>')


def rect(x, y, w, h, fill, stroke="none", radius=9):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>')


def wire(points, color=LINE, dash=False, tip=True):
    coords = " ".join(f"{x},{y}" for x, y in points)
    pattern = "7 6" if dash else "none"
    s = (f'<polyline points="{coords}" stroke="{color}" stroke-width="2.5" '
         f'stroke-linejoin="round" stroke-dasharray="{pattern}" fill="none"/>')
    if tip:
        (u, v), (x, y) = points[-2:]
        rotate = 0 if u < x else 180 if u > x else 90 if v < y else -90
        s += (f'<path d="M0 0 l-11 -5.4 v10.8 Z" fill="{color}" '
              f'transform="translate({x} {y}) rotate({rotate})"/>')
    return s


def overlap(a, b):
    x, y, w, h = a
    u, v, p, q = b
    return abs(x-u)*2 < w+p and abs(y-v)*2 < h+q


def identifier(s):
    check(isinstance(s, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", s),
          f"Use an ASCII ID starting with a letter: {s!r}")
    return s


class Graph:
    def __init__(self, spec, index):
        self.spec, self.index = spec, index
        self.color, self.pale, self.border = PALETTE[index % len(PALETTE)]
        self.box, self.nodes, self.edges = {}, {}, []
        self.bg, self.lines, self.fg, self.labels = [], [], [], []
        self.height = 0
        self.lanes = []
        self.layout()
        for node in spec["nodes"]:
            self.node(node)
        for edge in spec["edges"]:
            self.edge(edge)
        self.verify()

    def layout(self):
        c, bg = self.color, self.bg
        bg.extend([rect(26, 22, 6, 32, c, radius=2),
                   text(49, 49, self.spec["name"], 31, c, 750, 387, "start"),
                   text(459, 48, self.spec.get("subtitle", ""), 22, INK, 650, 516, "start"),
                   rect(1002, 29, 24, 17, c, radius=3),
                   text(1035, 45, "岗位 / Skill", 17, MUTED, 500, align="start"),
                   '<path d="M1162 26 l17 12 -17 12 -17 -12 Z" fill="#fff4d9" stroke="#a7741c" stroke-width="1.6"/>',
                   text(1187, 45, "判断", 17, MUTED, 500, align="start"),
                   wire([(1259, 38), (1296, 38)]), text(1325, 45, "执行", 17, MUTED),
                   wire([(1377, 38), (1419, 38)], AMBER, True),
                   text(1492, 45, "重试 / 下一轮", 17, MUTED)])
        top = 72
        for i, lane in enumerate(self.spec["lanes"], 1):
            name, sub, bottom = lane
            check(number(bottom) - top >= 112, f"Lane {i} too short")
            cy = (top + bottom) / 2
            if i % 2 == 0:
                bg.append(rect(12, top, 1576, bottom-top, "#f6f9fc", radius=0))
            bg.extend([f'<path d="M18 {top}H1582 M127 {top}V{bottom}" stroke="#d8e3eb"/>',
                       text(69, cy-(11 if sub else 2), f"{i:02}", 23, c, 750),
                       text(69, cy+(17 if sub else 27), name, 19, INK, 730, 103),
                       text(69, cy+42, sub, 16, MUTED, 560, 113)])
            self.lanes.append((top, bottom))
            top = bottom
        check(self.lanes, "No stages")
        self.height = top + 12

    def node(self, n):
        k = identifier(n["id"])
        check(k not in self.nodes, f"Duplicate node {k}")
        kind = n.get("kind", "step")
        check(kind in TYPES, f"Unknown kind {kind}")
        check(1 <= n["lane"] <= len(self.lanes), f"{k}: invalid lane")
        top, bottom = self.lanes[n["lane"]-1]
        x, y = number(n["x"]), number(n.get("y", (top+bottom)/2))
        w = number(n.get("w", 218))
        h = number(n.get("h", {"worker": 126, "decision": 96}.get(kind, 78)))
        check(w >= 80 and h >= (118 if kind == "worker" else 64), f"{k}: box too small")
        check(x-w/2 >= 132 and x+w/2 <= 1584 and y-h/2 >= top and y+h/2 <= bottom,
              f"{k}: node outside lane {n['lane']}")
        for other, box in self.box.items():
            check(not overlap((x,y,w+4,h+4), box), f"Overlapping nodes: {k}, {other}")
        self.box[k] = x, y, w, h
        self.nodes[k] = n
        title, sub = n["title"], n.get("sub", "")
        check(isinstance(title, str) and title.strip(), f"{k}: empty title")
        detail = n.get("detail", {})
        check(isinstance(detail, dict), f"{k}: detail should be a map of labels to paragraphs")
        if kind in ("worker", "role"):
            check(detail, f"{k}: provide role details")
        group = f'<g data-node="{k}" aria-label="{escape(title)}">'
        left, t = x-w/2, y-h/2
        c, pale, bd = self.color, self.pale, self.border
        if kind == "decision":
            check(not sub, f"{k}: put decision details in detail")
            group += (f'<path d="M{x} {t}L{x+w/2} {y} {x} {y+h/2} {left} {y}Z" '
                      'fill="#fff6dd" stroke="#bd8633" stroke-width="1.95"/>')
            group += text(x, y+7, title, 20, "#855509", 730, w*.73)
        elif kind == "worker":
            check(isinstance(sub, list) and len(sub)==2, f"{k}: use two action lines")
            group += rect(left,t,w,h,pale,bd)+rect(left,t,w,45,c)+rect(left,t+25,w,20,c,radius=0)
            group += text(x,t+30,title,20,WHITE,700,w-10)
            for j, s in enumerate(sub):
                group += text(x,t+76+27*j,s,18.5,INK,550,w-12)
        else:
            fill, edge, head, small = {
                "step": (WHITE, "#b7cad7", INK, MUTED),
                "focus": (pale, bd, c, c),
                "terminal": (INK, INK, WHITE, "#e6eff7"),
                "role": (c, c, WHITE, "#f6faff"),
                "pass": ("#e5f6ee", "#82c5a9", "#086647", "#215d49"),
                "reject": ("#fff0e2", "#eab384", "#924105", "#8b4513")
            }[kind]
            group += rect(left,t,w,h,fill,edge,h/2 if kind=="terminal" else 10)
            group += text(x,y-6 if sub else y+7,title,21,head,710,w-16)
            if sub:
                group += text(x,y+22,sub,18,small,500,w-18)
        self.fg.append(group + "</g>")

    def port(self, k, side):
        x,y,w,h = self.box[k]
        dx,dy = DIRECTIONS[side]
        return x+dx*w/2, y+dy*h/2

    def segment(self, points, color, dashed=False, tip=True):
        for x,y in points:
            check(128 <= number(x) <= 1580 and 73 <= number(y) <= self.height-10,
                  f"Edge outside chart at {(x,y)}")
        for (x,y),(u,v) in zip(points,points[1:]):
            check((x==u) != (y==v), f"Expected a nonzero orthogonal edge: {points}")
            for key, (a,b,w,h) in self.box.items():
                check(not (min(x,u) < a+w/2 and max(x,u) > a-w/2 and
                           min(y,v) < b+h/2 and max(y,v) > b-h/2),
                      f"Edge passes through {key}: {points}")
        if tip:
            (x,y),(u,v) = points[-2:]
            check(abs(x-u)+abs(y-v) >= 12, f"No room for arrow: {points}")
        self.lines.append(wire(points,color,dashed,tip))

    def bus(self, hub, children, bus, join):
        check(len(children) >= 2 and len(set(children)) == len(children), "Bad fan-out or fan-in")
        x,y = self.port(hub,"t" if join else "b")
        ends = [self.port(k,"b" if join else "t") for k in children]
        gap = min(abs(y-v) for _,v in ends)
        level = number(bus) if bus is not None else y+(-1 if join else 1)*gap/2
        xs = [x]+[u for u,_ in ends]
        check(all(v < level < y if join else y < level < v for _,v in ends), "Bus must be between rows")
        self.segment([(min(xs),level),(max(xs),level)],LINE,tip=False)
        for (u,v) in [(x,y)]+ends:
            points = [(u,v),(u,level)]
            tip = (u,v)==(x,y) if join else (u,v)!=(x,y)
            self.segment(points[::-1] if tip else points,LINE,tip=tip)
        for u in sorted(set(xs)):
            if min(xs)<u<max(xs):
                self.lines.append(f'<circle cx="{u}" cy="{level}" r="4" fill="{LINE}"/>')

    def edge(self, e):
        if isinstance(e,list):
            check(len(e)==2, f"Use [from,to] for a simple edge: {e}")
            e = {"from":e[0],"to":e[1]}
        a,b = e["from"],e["to"]
        many = isinstance(a,list) or isinstance(b,list)
        if many:
            check(isinstance(a,list)!=isinstance(b,list), "Only one list per bus")
            check(not set(e).difference({"from","to","bus"}), "Use simple edges for labelled branches")
            join = isinstance(a,list)
            hub,children = (b,a) if join else (a,b)
            self.bus(hub,children,e.get("bus"),join)
            self.edges.extend((k,hub,"") if join else (hub,k,"") for k in children)
            return
        x,y = self.box[a][:2]
        u,v = self.box[b][:2]
        ports = e.get("ports",("rl" if u>x else "lr") if y==v else ("bt" if v>y else "tb"))
        check(len(ports)==2 and all(p in DIRECTIONS for p in ports), f"Invalid ports {ports}")
        style = e.get("style","normal")
        color = {"normal":LINE, "yes":GREEN, "no":AMBER, "retry":AMBER}[style]
        points = [self.port(a,ports[0]),*e.get("via",[]),self.port(b,ports[1])]
        self.segment(points,color,style=="retry")
        if e.get("label"):
            mid = [(points[0][0]+points[1][0])/2, (points[0][1]+points[1][1])/2]
            if points[0][0]==points[1][0]:
                mid[0]+=25
            else:
                mid[1]-=19
            x,y = map(number,e.get("at",mid))
            label = e["label"]
            w = width(label)*17+16
            check(129<=x-w/2 and x+w/2<=1585 and 85<=y<=self.height-15,
                  f"Branch label outside chart: {label}")
            for k,box in self.box.items():
                check(not overlap((x,y,w,26),box), f"Move branch label {label} away from {k}")
            self.labels.append(rect(x-w/2,y-13,w,26,WHITE if color==LINE else
                                    "#e5f6ee" if color==GREEN else "#fff2e5",radius=5))
            self.labels.append(text(x,y+6,label,17,color,650))
        self.edges.append((a,b,e.get("label","")))

    def verify(self):
        keys = set(self.nodes)
        check(keys and self.edges, "Provide a connected flow")
        for k,n in self.nodes.items():
            if n.get("kind")=="decision":
                branches = [(b,s) for a,b,s in self.edges if a==k]
                check(len({b for b,_ in branches})>=2 and all(s for _,s in branches)
                      and len({s for _,s in branches})==len(branches),
                      f"{k}: specify different labelled decision outcomes")
        # Multiple inputs and early exits are allowed. Every node must be part of one flow.
        def expand(seen, edges):
            while True:
                count = len(seen)
                seen.update(b for a,b in edges if a in seen)
                if len(seen)==count:
                    return seen
        pairs = [(a,b) for a,b,_ in self.edges]
        reverse = [(b,a) for a,b in pairs]
        seen = expand({next(iter(self.nodes))}, pairs+reverse)
        check(seen==keys, f"Disconnected nodes: {keys-seen}")
        outputs = keys - {a for a,b in pairs}
        done = expand(outputs,reverse)
        check(done==keys, f"No path to an exit: {keys-done}")

    def svg(self):
        title = escape(self.spec["name"])
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="{self.height}" '
                f'viewBox="0 0 1600 {self.height}" role="img" aria-label="{title}" '
                'style="font-family:Segoe UI,Microsoft YaHei,Noto Sans CJK SC,Arial,sans-serif">'
                f'<title>{title}</title>'+rect(0,0,1600,self.height,WHITE,radius=0)
                +''.join(self.bg+self.lines+self.fg+self.labels)+'</svg>')
