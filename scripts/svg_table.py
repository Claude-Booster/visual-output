"""Table to static SVG (standard library only).

Usage: python3 scripts/svg_table.py DATA_PATH OUT_SVG [TITLE]
"""
import sys

import dataparse
import safe_io
import svgkit
from svgkit import clean, fmt, tw, text_el, INK, GRID


def render_table(table, title="Table", scale=1.0, limits=None):
    lim = limits or safe_io.load_patterns()["limits"]
    warnings = list(table.warnings)
    header = table.header[: lim["max_table_cols"]]
    if len(table.header) > len(header):
        warnings.append("only the first %d columns are drawn" % len(header))
    rows = table.rows[: lim["max_table_rows"]]
    if len(table.rows) > len(rows):
        warnings.append("only the first %d rows are drawn" % len(rows))
    ncol = len(header)
    numeric = [i for i in table.numeric_columns() if i < ncol]
    cellmax = 36
    shown = [[clean(c, cellmax) for c in r[:ncol]] for r in rows]
    if any(len(str(c)) > cellmax for r in rows for c in r[:ncol]):
        warnings.append("long cell text shortened with an ellipsis")
    heads = [clean(h, cellmax) for h in header]
    widths = []
    for i in range(ncol):
        w = max([tw(heads[i], 13) + 6] + [tw(r[i], 13) for r in shown])
        widths.append(max(70, w + 28) * scale)
    rh = 30 * scale
    top = 60
    width = int(sum(widths) + 40)
    height = int(top + rh * (len(rows) + 1) + 30)
    t = clean(title, 80)
    out = svgkit.open_svg(width, height, t, "Table with %d rows and %d columns. Data as supplied." % (len(rows), ncol),
                          "table", ' data-vo-rows="%d" data-vo-cols="%d"' % (len(rows), ncol))
    out += text_el(20, 34, t, 18, INK, weight="bold", cls="vo-title")
    y = top
    x = 20
    out += '<rect class="vo-head" x="20" y="%s" width="%s" height="%s" fill="#0B5FA5"/>\n' % (fmt(y), fmt(sum(widths)), fmt(rh))
    for i in range(ncol):
        right = i in numeric
        out += text_el(x + (widths[i] - 14 if right else 14), y + rh / 2 + 5, heads[i], 13, "#FFFFFF",
                       "end" if right else "start", "bold")
        x += widths[i]
    for r_i, row in enumerate(shown):
        y += rh
        fill = "#F3F4F6" if r_i % 2 else "#FFFFFF"
        out += '<g class="vo-row"><rect x="20" y="%s" width="%s" height="%s" fill="%s" stroke="%s"/>\n' % (
            fmt(y), fmt(sum(widths)), fmt(rh), fill, GRID)
        x = 20
        for i in range(ncol):
            right = i in numeric
            out += text_el(x + (widths[i] - 14 if right else 14), y + rh / 2 + 5, row[i], 13, INK, "end" if right else "start")
            x += widths[i]
        out += "</g>\n"
    return out + "</svg>\n", {"visual_type": "table", "rows": len(rows), "cols": ncol, "warnings": warnings}


def main(argv):
    if len(argv) < 3:
        print("usage: svg_table.py DATA_PATH OUT_SVG [TITLE]")
        return 2
    pats = safe_io.load_patterns()
    try:
        text, _, _ = safe_io.read_input(argv[1], pats)
        table = dataparse.parse_text(text, pats["limits"]["max_cells"])
        svg, info = render_table(table, argv[3] if len(argv) > 3 else "Table", 1.0, pats["limits"])
        safe_io.write_text(argv[2], svg, False, pats)
    except (safe_io.SafeIOError, dataparse.DataError) as exc:
        print("error: " + str(exc))
        return 2
    except Exception as exc:  # last resort: clean message, distinct exit code
        print("internal error: " + type(exc).__name__)
        return 3
    print("wrote " + argv[2] + " " + str(info))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
