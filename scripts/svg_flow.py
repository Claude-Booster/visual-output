"""Flowchart / architecture diagram to static SVG with a simple deterministic layered layout.

Also returns Graphviz (.dot) and Mermaid (.mmd) SOURCE text for the user to render
with their own tools. Nothing here starts another program.

Usage: python3 scripts/svg_flow.py DATA_PATH OUT_SVG [TITLE] [--sources]
Input syntax: lines such as  A -> B : label   (chains allowed), and
  group NAME: node one, node two      (architecture grouping)
or plain prose clauses (comma separated steps, with  on error returns to form  branches).
"""
import math
import re
import sys

import safe_io
import svgkit
from svgkit import PALETTE, INK, MUTED, clean, strip_text, fmt, tw, text_el

ARROW = r"\s*(?:-{1,2}>|=>|\u2192)\s*"
PREFIX = r"^\s*(?:diagram|flowchart|draw|visuali[sz]e|map)\b[^:\n]*:\s*"
COND = r"^(?:on|if|when)\s+([\w-]+)(?:\s+(.*))?$"
BACK = r"^(?:returns?|goes?|loops?|jumps?|routes?)(?:\s+back)?\s+to\s+(.+)$"
TINTS = ["#EAF2FB", "#FDEBDD", "#E3F4E8", "#F1E8FB", "#FBF0DA", "#DFF3F6"]


class FlowError(Exception):
    pass


class Graph:
    def __init__(self, lim):
        self.lim = lim
        self.nodes = []
        self.edges = []
        self.groups = []
        self.warnings = []

    def key(self, label):
        return re.sub(r"\s+", " ", label.strip().lower())

    def find(self, label):
        k = self.key(label)
        for n in self.nodes:
            if n["id"] == k:
                return n
        return None

    def add_node(self, label):
        label = strip_text(label, self.lim["max_label_chars"])
        if not label:
            raise FlowError("empty node label")
        label = label[0].upper() + label[1:]
        found = self.find(label)
        if found:
            return found
        if len(self.nodes) >= self.lim["max_diagram_nodes"]:
            raise FlowError("too many nodes (limit %d); split the diagram" % self.lim["max_diagram_nodes"])
        node = {"id": self.key(label), "label": label, "group": None}
        self.nodes.append(node)
        return node

    def add_edge(self, a, b, label=""):
        label = strip_text(label, 30)
        for e in self.edges:
            if e["src"] == a["id"] and e["dst"] == b["id"] and e["label"] == label:
                return
        if len(self.edges) >= self.lim["max_diagram_edges"]:
            raise FlowError("too many edges (limit %d)" % self.lim["max_diagram_edges"])
        self.edges.append({"src": a["id"], "dst": b["id"], "label": label})


def _match_node(g, text):
    stop = set(g.lim_stop)
    want = set(w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in stop)
    best, score = None, 0
    for n in g.nodes:
        have = set(re.findall(r"[a-z0-9]+", n["label"].lower()))
        s = len(want & have)
        if s > score:
            best, score = n, s
    return best


def _natural(g, text):
    body = re.sub(PREFIX, "", text, count=1, flags=re.I)
    parts = re.split(r"[,;\n]|\.\s|\.$|\band then\b|\bthen\b", body, flags=re.I)
    clauses = []
    for c in parts:
        c = re.sub(r"^\s*(?:and|or|else)\s+", "", c.strip(), flags=re.I)
        if c:
            clauses.append(c)
    last = decision = pending = None
    for cl in clauses:
        cond = act = None
        m = re.match(COND, cl, re.I)
        if pending:
            cond, act, pending = pending, cl, None
        elif m:
            if m.group(2) is None:
                pending = m.group(1)
                continue
            cond, act = m.group(1), m.group(2)
        if cond:
            if decision is None:
                decision = last
            if decision is not None:
                b = re.match(BACK, act, re.I)
                if b:
                    target = _match_node(g, b.group(1)) or g.add_node(b.group(1))
                    g.add_edge(decision, target, cond)
                else:
                    node = g.add_node(act)
                    g.add_edge(decision, node, cond)
                    last = node
                continue
        node = g.add_node(cl)
        if last is not None:
            g.add_edge(last, node)
        last, decision = node, None


def parse_flow(text, lim, stop):
    if not text or not text.strip():
        raise FlowError("empty input; describe the steps or components")
    g = Graph(lim)
    g.lim_stop = stop
    if not re.search(ARROW, text):
        _natural(g, text)
        if len(g.nodes) < 2:
            raise FlowError("could not find at least two steps; use  A -> B  lines")
        g.warnings.append("prose parsed with simple clause rules; check the result against your intent")
        return g
    group_lines = []
    for raw in text.splitlines():
        line = re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", raw).strip()
        if not line:
            continue
        gm = re.match(r"^group\s+([^:]+):\s*(.+)$", line, re.I)
        if gm:
            group_lines.append((gm.group(1), gm.group(2)))
            continue
        if not re.search(ARROW, line):
            if re.match(r"^(?:diagram|flowchart|architecture)\b.*:\s*$", line, re.I):
                continue
            g.add_node(line)
            continue
        label = ""
        idx = line.rfind(":")
        if idx > 0 and not re.search(ARROW, line[idx:]):
            label, line = line[idx + 1:].strip(), line[:idx]
        parts = [p.strip() for p in re.split(ARROW, line) if p.strip()]
        nodes = [g.add_node(p) for p in parts]
        for i in range(len(nodes) - 1):
            g.add_edge(nodes[i], nodes[i + 1], label if i == len(nodes) - 2 else "")
    for name, members in group_lines:
        gname = strip_text(name, 24)
        if gname not in g.groups:
            g.groups.append(gname)
        for m in members.split(","):
            n = g.find(m.strip())
            if n:
                if n["group"] is not None and n["group"] != gname:
                    g.warnings.append("node '%s' is listed in groups '%s' and '%s'; the last one is used" % (n["label"], n["group"], gname))
                n["group"] = gname
            elif m.strip():
                g.warnings.append("group member not in any edge, ignored: " + strip_text(m, 30))
    return g


def _size(node, shape):
    lines = svgkit.wrap(node["label"], 18, 3)
    w = max(max(tw(x, 13) for x in lines) + 32, 110)
    h = max(14 * len(lines) + 24, 44)
    if shape == "diamond":
        w, h = w * 1.5, h * 1.8
    return w, h, lines


def layout(g, direction):
    ids = [n["id"] for n in g.nodes]
    out = dict((i, []) for i in ids)
    for ei, e in enumerate(g.edges):
        out[e["src"]].append(ei)
    state, eff = {}, []
    for s in ids:
        if s in state:
            continue
        state[s] = 1
        stack = [(s, 0)]
        while stack:
            u, k = stack[-1]
            if k < len(out[u]):
                stack[-1] = (u, k + 1)
                ei = out[u][k]
                v = g.edges[ei]["dst"]
                if v == u:
                    continue
                st = state.get(v)
                if st == 1:
                    eff.append((v, u, ei, True))
                else:
                    eff.append((u, v, ei, False))
                    if st is None:
                        state[v] = 1
                        stack.append((v, 0))
            else:
                state[u] = 2
                stack.pop()
    indeg = dict((i, 0) for i in ids)
    adj = dict((i, []) for i in ids)
    for u, v, _, _ in eff:
        adj[u].append(v)
        indeg[v] += 1
    layer = dict((i, 0) for i in ids)
    queue = [i for i in ids if indeg[i] == 0]
    while queue:
        u = queue.pop(0)
        for v in adj[u]:
            layer[v] = max(layer[v], layer[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    paths, order, counter = {}, list(ids), 0
    for u, v, ei, rev in eff:
        path = [u]
        for lv in range(layer[u] + 1, layer[v]):
            did = "~d%d" % counter
            counter += 1
            layer[did] = lv
            order.append(did)
            path.append(did)
        path.append(v)
        paths[ei] = (path, rev)
    top = max(layer.values()) if layer else 0
    layers = dict((lv, [n for n in order if layer[n] == lv]) for lv in range(top + 1))
    up = dict((n, []) for n in order)
    down = dict((n, []) for n in order)
    for path, _ in paths.values():
        for a, b in zip(path, path[1:]):
            down[a].append(b)
            up[b].append(a)

    def sweep(lv, ref, nbrs):
        pos = dict((n, i) for i, n in enumerate(layers[ref]))
        cur = dict((n, i) for i, n in enumerate(layers[lv]))
        layers[lv] = sorted(layers[lv], key=lambda n: (sum(pos[m] for m in nbrs[n]) / len(nbrs[n])) if nbrs[n] else cur[n])

    for _ in range(4):
        for lv in range(1, top + 1):
            sweep(lv, lv - 1, up)
        for lv in range(top - 1, -1, -1):
            sweep(lv, lv + 1, down)
    nout = dict((i, 0) for i in ids)
    for e in g.edges:
        if e["label"]:
            nout[e["src"]] += 1
    geo = {}
    for n in g.nodes:
        shape = "diamond" if (nout[n["id"]] >= 2 and not g.groups) else "rect"
        w, h, lines = _size(n, shape)
        geo[n["id"]] = {"w": w, "h": h, "shape": shape, "lines": lines}
    for n in order[len(ids):]:
        geo[n] = {"w": 8, "h": 8, "shape": "rect", "lines": []}
    tb = direction == "TB"
    gap_c, gap_m = (36, 56) if tb else (24, 96)
    sizes = dict((n, ((geo[n]["w"], geo[n]["h"]) if tb else (geo[n]["h"], geo[n]["w"]))) for n in order)
    totals = dict((lv, sum(sizes[n][0] for n in layers[lv]) + gap_c * (len(layers[lv]) - 1)) for lv in layers)
    widest = max(totals.values())
    pos, main = {}, 0.0
    for lv in range(top + 1):
        depth = max(sizes[n][1] for n in layers[lv])
        cur = (widest - totals[lv]) / 2
        for n in layers[lv]:
            cc = cur + sizes[n][0] / 2
            cur += sizes[n][0] + gap_c
            pos[n] = (cc, main + depth / 2)
        main += depth + gap_m
    mx, my = 30, 70
    for n in order:
        c, m = pos[n]
        geo[n]["cx"], geo[n]["cy"] = (mx + c, my + m) if tb else (mx + m, my + c)
    return geo, paths


def _inside(geo, x, y):
    dx, dy = abs(x - geo["cx"]), abs(y - geo["cy"])
    hw, hh = geo["w"] / 2, geo["h"] / 2
    if geo["shape"] == "diamond":
        return dx / hw + dy / hh <= 1.0
    return dx <= hw and dy <= hh


def _exit(geo, a, b):
    """Point where the segment a->b leaves the node shape (a starts inside)."""
    if not _inside(geo, a[0], a[1]):
        return a
    lo, hi = 0.0, 1.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if _inside(geo, a[0] + (b[0] - a[0]) * mid, a[1] + (b[1] - a[1]) * mid):
            lo = mid
        else:
            hi = mid
    return a[0] + (b[0] - a[0]) * hi, a[1] + (b[1] - a[1]) * hi


def _label_svg(boxes, cx, cy, text, left_anchor):
    """Edge label with a white backing box; moved down in steps until it overlaps no earlier label."""
    lab = clean(text, 30)
    lw = tw(strip_text(text, 30), 11) + 10
    x = cx if left_anchor else cx - lw / 2
    y = cy - 9
    for _ in range(10):
        if not any(x < bx + bw and bx < x + lw and y < by + 16 and by < y + 16 for bx, by, bw in boxes):
            break
        y += 18
    boxes.append((x, y, lw))
    return ('<g class="vo-edge-label"><rect x="%s" y="%s" width="%s" height="16" fill="#FFFFFF" fill-opacity="0.9"/>%s</g>\n'
            % (fmt(x), fmt(y), fmt(lw), text_el(x + lw / 2, y + 12, lab, 11, INK, "middle")))


def _self_loop(geo):
    x, y = geo["cx"] + geo["w"] / 2, geo["cy"]
    return "M%s %s C%s %s %s %s %s %s" % (fmt(x), fmt(y - 8), fmt(x + 22), fmt(y - 22), fmt(x + 22), fmt(y + 22), fmt(x), fmt(y + 8)), x + 24, y


def render_flow(g, title="Diagram", direction=None, scale=1.0):
    kind = "architecture" if g.groups else "flowchart"
    direction = direction or ("LR" if kind == "architecture" else "TB")
    if not g.nodes:
        raise FlowError("no nodes")
    geo, paths = layout(g, direction)
    real = [n["id"] for n in g.nodes]
    maxx = max(geo[i]["cx"] + geo[i]["w"] / 2 for i in geo) + 30
    maxy = max(geo[i]["cy"] + geo[i]["h"] / 2 for i in geo) + 30
    legend_h = 34 if g.groups else 0
    t = clean(title, 80)
    legend_w = 30 + sum(22 + tw(strip_text(n, 24), 12) + 24 for n in g.groups)
    loops = any(e["src"] == e["dst"] for e in g.edges)
    width = int(max(maxx + (60 if loops else 0), 40 + tw(t, 18), legend_w))
    height = int(maxy + legend_h)
    drawn = len(g.edges)
    out = svgkit.open_svg(width, height, t, "%s with %d nodes and %d edges." % (kind, len(real), drawn), kind,
                          ' data-vo-nodes="%d" data-vo-edges="%d"' % (len(real), drawn))
    out += ('<defs><marker id="vo-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" '
            'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="%s"/></marker></defs>\n' % INK)
    out += text_el(30, 34, t, 18, INK, weight="bold", cls="vo-title")
    labels, boxes = "", []
    pairs = set((e["src"], e["dst"]) for e in g.edges)
    for ei, e in enumerate(g.edges):
        if e["src"] == e["dst"]:
            d, lx, ly = _self_loop(geo[e["src"]])
            out += '<path class="vo-edge" d="%s" fill="none" stroke="%s" stroke-width="1.6" marker-end="url(#vo-arrow)"/>\n' % (d, INK)
            if e["label"]:
                labels += _label_svg(boxes, lx, ly, e["label"], True)
            continue
        path, rev = paths[ei]
        pts = [(geo[n]["cx"], geo[n]["cy"]) for n in path]
        if rev:
            pts.reverse()
            path = list(reversed(path))
        if (e["dst"], e["src"]) in pairs:
            dx, dy = pts[-1][0] - pts[0][0], pts[-1][1] - pts[0][1]
            ln = math.sqrt(dx * dx + dy * dy) or 1.0
            ox, oy = dy / ln * 11, -dx / ln * 11
            pts = [(x + ox, y + oy) for x, y in pts]
        pts[0] = _exit(geo[path[0]], pts[0], pts[1])
        pts[-1] = _exit(geo[path[-1]], pts[-1], pts[-2])
        d = "M" + " L".join("%s %s" % (fmt(x), fmt(y)) for x, y in pts)
        out += '<path class="vo-edge" d="%s" fill="none" stroke="%s" stroke-width="1.6" marker-end="url(#vo-arrow)"/>\n' % (d, INK)
        if e["label"]:
            si = (len(pts) - 2) // 2
            frac = 0.3 if (e["dst"], e["src"]) in pairs else 0.5
            lx = pts[si][0] + (pts[si + 1][0] - pts[si][0]) * frac
            ly = pts[si][1] + (pts[si + 1][1] - pts[si][1]) * frac
            labels += _label_svg(boxes, lx, ly, e["label"], False)
    gi = dict((n, i) for i, n in enumerate(g.groups))
    for n in g.nodes:
        o = geo[n["id"]]
        x, y, w, h = o["cx"] - o["w"] / 2, o["cy"] - o["h"] / 2, o["w"], o["h"]
        if o["shape"] == "diamond":
            fill, stroke, dash = "#FFF7E0", "#B45309", ""
        elif n["group"] is not None:
            i = gi[n["group"]]
            fill, stroke, dash = TINTS[i % 6], PALETTE[i % 6], svgkit.DASHES[i % 6]
        else:
            fill, stroke, dash = ("#FFFFFF", INK, "") if g.groups else (TINTS[0], PALETTE[0], "")
        da = (' stroke-dasharray="%s"' % dash) if dash else ""
        out += '<g class="vo-node" data-box="%s,%s,%s,%s"><title>%s</title>\n' % (fmt(x), fmt(y), fmt(w), fmt(h), clean(n["label"]))
        if o["shape"] == "diamond":
            out += '<path d="M%s %s L%s %s L%s %s L%s %s Z" fill="%s" stroke="%s" stroke-width="1.6"/>\n' % (
                fmt(o["cx"]), fmt(y), fmt(x + w), fmt(o["cy"]), fmt(o["cx"]), fmt(y + h), fmt(x), fmt(o["cy"]), fill, stroke)
        else:
            out += '<rect x="%s" y="%s" width="%s" height="%s" rx="8" fill="%s" stroke="%s" stroke-width="1.6"%s/>\n' % (
                fmt(x), fmt(y), fmt(w), fmt(h), fill, stroke, da)
        n_l = len(o["lines"])
        for k, ln in enumerate(o["lines"]):
            out += text_el(o["cx"], o["cy"] + 4 + (k - (n_l - 1) / 2) * 15, clean(ln, 24), 13, INK, "middle")
        out += "</g>\n"
    out += labels
    if g.groups:
        out += '<g class="vo-legend">\n'
        lx = 30
        for i, name in enumerate(g.groups):
            da = (' stroke-dasharray="%s"' % svgkit.DASHES[i % 6]) if svgkit.DASHES[i % 6] else ""
            out += '<rect x="%s" y="%s" width="16" height="14" rx="3" fill="%s" stroke="%s"%s/>\n' % (
                fmt(lx), fmt(maxy + 6), TINTS[i % 6], PALETTE[i % 6], da)
            out += text_el(lx + 22, maxy + 18, clean(name, 24), 12, INK)
            lx += 22 + tw(name, 12) + 24
        out += "</g>\n"
    out += "</svg>\n"
    info = {"visual_type": kind, "nodes": len(real), "edges": drawn, "warnings": list(g.warnings), "direction": direction}
    return out, info


def _q(text):
    return str(text).replace("\\", "").replace('"', "'")


def dot_source(g, direction="TB"):
    lines = ["digraph G {", "  rankdir=%s;" % direction, "  node [shape=box, style=rounded];"]
    for n in g.nodes:
        lines.append('  "%s" [label="%s"];' % (_q(n["id"]), _q(n["label"])))
    for e in g.edges:
        lab = (' [label="%s"]' % _q(e["label"])) if e["label"] else ""
        lines.append('  "%s" -> "%s"%s;' % (_q(e["src"]), _q(e["dst"]), lab))
    return "\n".join(lines + ["}"]) + "\n"


def mermaid_source(g, direction="TB"):
    ids = dict((n["id"], "n%d" % i) for i, n in enumerate(g.nodes))
    lines = ["flowchart %s" % ("LR" if direction == "LR" else "TD")]
    for n in g.nodes:
        lines.append('  %s["%s"]' % (ids[n["id"]], _q(n["label"])))
    for e in g.edges:
        arrow = ("-->|%s|" % _q(e["label"]).replace("|", "/")) if e["label"] else "-->"
        lines.append("  %s %s %s" % (ids[e["src"]], arrow, ids[e["dst"]]))
    return "\n".join(lines) + "\n"


def main(argv):
    args = [a for a in argv[1:] if a != "--sources"]
    if len(args) < 2:
        print("usage: svg_flow.py DATA_PATH OUT_SVG [TITLE] [--sources]")
        return 2
    pats = safe_io.load_patterns()
    try:
        text, _, _ = safe_io.read_input(args[0], pats)
        g = parse_flow(text, pats["limits"], pats["stopwords"])
        svg, info = render_flow(g, args[2] if len(args) > 2 else "Diagram")
        safe_io.write_text(args[1], svg, False, pats)
        if "--sources" in argv:
            stem = args[1][: -len(".svg")] if args[1].lower().endswith(".svg") else args[1]
            safe_io.write_text(stem + ".dot", dot_source(g, info["direction"]), False, pats)
            safe_io.write_text(stem + ".mmd", mermaid_source(g, info["direction"]), False, pats)
    except (safe_io.SafeIOError, FlowError) as exc:
        print("error: " + str(exc))
        return 2
    except Exception as exc:  # last resort: clean message, distinct exit code
        print("internal error: " + type(exc).__name__)
        return 3
    print("wrote " + args[1] + " " + str(info))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
