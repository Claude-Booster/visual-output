"""Bar, line and pie charts as static SVG (standard library only).

Usage: python3 scripts/svg_chart.py KIND DATA_PATH OUT_SVG [TITLE]
KIND is bar, line or pie. Paths are relative to the working folder.
"""
import math
import sys

import dataparse
import safe_io
import svgkit
from svgkit import PALETTE, INK, MUTED, GRID, BG, clean, fmt, tw, text_el


class ChartError(Exception):
    pass


def _series(table, limits):
    label_i, series_i = table.chart_columns()
    warnings = []
    rows = table.rows
    if len(rows) > limits["max_chart_points"]:
        warnings.append("truncated from %d to %d points" % (len(rows), limits["max_chart_points"]))
        rows = rows[: limits["max_chart_points"]]
    if len(series_i) > limits["max_chart_series"]:
        warnings.append("only the first %d series are drawn" % limits["max_chart_series"])
        series_i = series_i[: limits["max_chart_series"]]
    cats = [r[label_i] for r in rows]
    data = [[dataparse.to_number(r[i]) for r in rows] for i in series_i]
    names = [table.header[i] for i in series_i]
    if any(abs(v) > 1e15 for s in data for v in s):
        raise ChartError("values beyond 1e15 in size cannot be drawn on a chart; rescale the data or use a table")
    return cats, names, data, warnings


def _defs(nseries):
    out = "<defs>\n"
    for i in range(1, min(nseries, 6)):
        col = PALETTE[i]
        if i % 3 == 1:
            mark = '<path d="M0 8 L8 0" stroke="#FFFFFF" stroke-width="2"/>'
        elif i % 3 == 2:
            mark = '<circle cx="4" cy="4" r="1.5" fill="#FFFFFF"/>'
        else:
            mark = '<path d="M0 0 L8 8 M8 0 L0 8" stroke="#FFFFFF" stroke-width="1.5"/>'
        out += ('<pattern id="vo-pat-%d" width="8" height="8" patternUnits="userSpaceOnUse">'
                '<rect width="8" height="8" fill="%s"/>%s</pattern>\n' % (i, col, mark))
    return out + "</defs>\n"


def _fill(i):
    return PALETTE[0] if i == 0 else "url(#vo-pat-%d)" % i


def _marker(shape, x, y, col, cls):
    if shape == "square":
        return '<rect class="%s" x="%s" y="%s" width="9" height="9" fill="%s"/>\n' % (cls, fmt(x - 4.5), fmt(y - 4.5), col)
    if shape == "diamond":
        return '<path class="%s" d="M%s %s l5 5 l-5 5 l-5 -5 z" fill="%s"/>\n' % (cls, fmt(x), fmt(y - 5), col)
    if shape == "triangle":
        return '<path class="%s" d="M%s %s l5 9 h-10 z" fill="%s"/>\n' % (cls, fmt(x), fmt(y - 5), col)
    return '<circle class="%s" cx="%s" cy="%s" r="4.5" fill="%s"/>\n' % (cls, fmt(x), fmt(y), col)


def _entry_width(name):
    return 20 + tw(svgkit.strip_text(name, 24), 12) + 22


def _legend_layout(names, avail):
    """Greedy row wrapping: returns ([(x_offset, row)], row_count)."""
    spots, cx, row = [], 0.0, 0
    for name in names:
        w = _entry_width(name)
        if cx > 0 and cx + w > avail:
            row += 1
            cx = 0.0
        spots.append((cx, row))
        cx += w
    return spots, row + 1


def _legend(names, x, y, shapes, avail):
    out = '<g class="vo-legend">\n'
    spots, _ = _legend_layout(names, avail)
    for i, name in enumerate(names):
        cx, row = x + spots[i][0], y + 20 * spots[i][1]
        label = clean(name, 24)
        if shapes == "bar":
            out += '<rect x="%s" y="%s" width="14" height="14" fill="%s" stroke="%s"/>\n' % (fmt(cx), fmt(row - 11), _fill(i), PALETTE[i])
        else:
            out += _marker(svgkit.MARKERS[i], cx + 7, row - 4, PALETTE[i], "vo-legend-key")
        out += text_el(cx + 20, row, label, 12, INK)
    return out + "</g>\n"


def _axes_chart(kind, table, title, scale, limits):
    cats, names, data, warnings = _series(table, limits)
    n, ns = len(cats), len(names)
    ml, mr, mt, mb = 70, 30, 70 if ns > 1 else 56, 70
    plot_w = max(480, n * (56 if kind == "bar" else 48) * max(1, ns if kind == "bar" else 1)) * scale
    plot_h = 300 * scale
    if ns > 1:
        plot_w = max(plot_w, max(_entry_width(nm) for nm in names))
        mt += 20 * (_legend_layout(names, plot_w)[1] - 1)
    width, height = ml + plot_w + mr, mt + plot_h + mb
    allv = [v for s in data for v in s]
    lo = min(0.0, min(allv)) if kind == "bar" else min(allv)
    hi = max(0.0, max(allv)) if kind == "bar" else max(allv)
    if kind == "line" and lo > 0 and lo > 0.6 * hi:
        lo = lo - (hi - lo) * 0.2
    amin, amax, step = svgkit.nice_ticks(lo, hi)

    def ypos(v):
        return mt + plot_h - (v - amin) / (amax - amin) * plot_h

    marks = n * ns
    t = clean(title, 80)
    out = svgkit.open_svg(width, height, t, "%s chart of %d series by %d categories. Data as supplied." % (kind, ns, n),
                          kind, ' data-vo-marks="%d" data-vo-series="%d" data-vo-legend="%d"' % (marks, ns, 1 if ns > 1 else 0))
    out += _defs(ns)
    out += text_el(ml, 28, t, 18, INK, weight="bold", cls="vo-title")
    if ns > 1:
        out += _legend(names, ml, 52, kind, plot_w)
    v = amin
    while v <= amax + step / 2:
        y = ypos(v)
        out += '<line x1="%d" y1="%s" x2="%s" y2="%s" stroke="%s"/>\n' % (ml, fmt(y), fmt(ml + plot_w), fmt(y), GRID)
        out += text_el(ml - 8, y + 4, fmt(v), 11, MUTED, "end")
        v += step
    zero = ypos(0) if amin <= 0 <= amax else ypos(amin)
    out += '<line class="vo-axis" x1="%d" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="1.5"/>\n' % (ml, fmt(zero), fmt(ml + plot_w), fmt(zero), INK)
    out += '<line class="vo-axis" x1="%d" y1="%d" x2="%d" y2="%s" stroke="%s" stroke-width="1.5"/>\n' % (ml, mt, ml, fmt(mt + plot_h), INK)
    if ns == 1:
        out += text_el(14, mt - 12, clean(names[0], 30), 12, MUTED)
    slot = plot_w / n
    maxch = max(4, int(slot / 6.5))
    for i, cat in enumerate(cats):
        cx = ml + slot * (i + 0.5)
        for j, line in enumerate(svgkit.wrap(svgkit.strip_text(cat, 60), maxch, 2)):
            shown = svgkit.fit(line, max(slot - 6, 20), 12)
            out += text_el(cx, mt + plot_h + 18 + 14 * j, clean(shown, 80), 12, INK, "middle")
    if kind == "bar":
        bw = slot * 0.7 / ns
        for s in range(ns):
            for i in range(n):
                val = data[s][i]
                x = ml + slot * i + slot * 0.15 + bw * s
                y0, y1 = ypos(max(val, 0)), ypos(min(val, 0))
                out += ('<rect class="vo-mark" x="%s" y="%s" width="%s" height="%s" fill="%s" stroke="%s">'
                        '<title>%s: %s</title></rect>\n' % (fmt(x), fmt(y0), fmt(bw), fmt(max(y1 - y0, 0.5)), _fill(s), PALETTE[s],
                                                          clean(names[s], 30), fmt(val)))
                if bw >= tw(fmt(val), 11) - 4:
                    ty = y0 - 5 if val >= 0 else y1 + 14
                    out += text_el(x + bw / 2, ty, fmt(val), 11, INK, "middle")
    else:
        for s in range(ns):
            pts = [(ml + slot * (i + 0.5), ypos(data[s][i])) for i in range(n)]
            dash = (' stroke-dasharray="%s"' % svgkit.DASHES[s]) if svgkit.DASHES[s] else ""
            out += '<polyline class="vo-line" fill="none" stroke="%s" stroke-width="2.5"%s points="%s"/>\n' % (
                PALETTE[s], dash, " ".join("%s,%s" % (fmt(px), fmt(py)) for px, py in pts))
            for i, (px, py) in enumerate(pts):
                out += _marker(svgkit.MARKERS[s], px, py, PALETTE[s], "vo-mark")
                if ns == 1 and n <= 12:
                    out += text_el(px, py - 10, fmt(data[s][i]), 11, INK, "middle")
    return out + "</svg>\n", {"visual_type": kind, "series": ns, "points": n, "warnings": warnings}


def _pie(table, title, scale, limits):
    cats, names, data, warnings = _series(table, limits)
    vals = data[0]
    if len(data) > 1:
        warnings.append("pie uses the first numeric column only: " + names[0])
    if len(vals) > limits["max_pie_slices"]:
        raise ChartError("pie supports at most %d slices; use a bar chart" % limits["max_pie_slices"])
    if any(v <= 0 for v in vals):
        raise ChartError("pie needs strictly positive values; use a bar chart")
    total = sum(vals)
    r = 130 * scale
    cx, cy = 40 + r, 70 + r
    legend_w = 260
    width, height = 40 + 2 * r + 40 + legend_w, 70 + 2 * r + 40
    t = clean(title, 80)
    out = svgkit.open_svg(width, height, t, "Pie chart of %s across %d slices. Data as supplied." % (clean(names[0], 30), len(vals)),
                          "pie", ' data-vo-marks="%d" data-vo-series="1" data-vo-legend="1"' % len(vals))
    out += text_el(40, 34, t, 18, INK, weight="bold", cls="vo-title")
    ang = -math.pi / 2
    for i, v in enumerate(vals):
        share = v / total
        end = ang + share * 2 * math.pi
        label = "%s: %s (%s%%)" % (clean(cats[i], 30), fmt(v), fmt(share * 100))
        if len(vals) == 1:
            out += '<circle class="vo-mark" cx="%s" cy="%s" r="%s" fill="%s"><title>%s</title></circle>\n' % (fmt(cx), fmt(cy), fmt(r), PALETTE[0], label)
        else:
            x0, y0 = cx + r * math.cos(ang), cy + r * math.sin(ang)
            x1, y1 = cx + r * math.cos(end), cy + r * math.sin(end)
            large = 1 if share > 0.5 else 0
            out += ('<path class="vo-mark" d="M%s %s L%s %s A%s %s 0 %d 1 %s %s Z" fill="%s" stroke="#FFFFFF" stroke-width="2">'
                    '<title>%s</title></path>\n' % (fmt(cx), fmt(cy), fmt(x0), fmt(y0), fmt(r), fmt(r), large, fmt(x1), fmt(y1), PALETTE[i], label))
        if share >= 0.08:
            mid = ang + share * math.pi
            out += text_el(cx + 0.65 * r * math.cos(mid), cy + 0.65 * r * math.sin(mid) + 4, fmt(share * 100) + "%", 13, "#FFFFFF", "middle", "bold")
        ang = end
    out += '<g class="vo-legend">\n'
    for i, v in enumerate(vals):
        y = 90 + i * 28
        lx = 40 + 2 * r + 40
        out += '<rect x="%s" y="%s" width="14" height="14" fill="%s"/>\n' % (fmt(lx), fmt(y - 11), PALETTE[i])
        out += text_el(lx + 22, y, "%s  %s (%s%%)" % (clean(cats[i], 22), fmt(v), fmt(v / total * 100)), 12, INK)
    return out + "</g>\n</svg>\n", {"visual_type": "pie", "series": 1, "points": len(vals), "warnings": warnings}


def render_chart(table, kind, title="Chart", scale=1.0, limits=None):
    lim = limits or safe_io.load_patterns()["limits"]
    if kind == "pie":
        return _pie(table, title, scale, lim)
    if kind in ("bar", "line"):
        return _axes_chart(kind, table, title, scale, lim)
    raise ChartError("unknown chart kind: " + str(kind))


def main(argv):
    if len(argv) < 4:
        print("usage: svg_chart.py KIND DATA_PATH OUT_SVG [TITLE]")
        return 2
    pats = safe_io.load_patterns()
    try:
        text, warns, _ = safe_io.read_input(argv[2], pats)
        table = dataparse.parse_text(text, pats["limits"]["max_cells"])
        svg, info = render_chart(table, argv[1], argv[4] if len(argv) > 4 else "Chart", 1.0, pats["limits"])
        safe_io.write_text(argv[3], svg, False, pats)
    except (safe_io.SafeIOError, dataparse.DataError, ChartError) as exc:
        print("error: " + str(exc))
        return 2
    except Exception as exc:  # last resort: clean message, distinct exit code
        print("internal error: " + type(exc).__name__)
        return 3
    print("wrote " + argv[3] + " " + str(info))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
