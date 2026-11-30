"""Regenerate the four before/after example visuals in assets/screenshots.

Run from the skill folder:  python -B tests/make_examples.py
Uses only the bundled renderers and synthetic data. It does not touch the golden test
fixtures; those are only written by tests/make_golden.py with an explicit flag.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import dataparse  # noqa: E402
import safe_io  # noqa: E402
import stl_write  # noqa: E402
import svg_chart  # noqa: E402
import svg_flow  # noqa: E402
import svgkit  # noqa: E402

PATS = safe_io.load_patterns()

FLOW_TEXT = "user submits form, service validates, on error returns to form, on success writes to db"
ARCH_TEXT = """React SPA -> API gateway
API gateway -> Auth service
API gateway -> Orders service
Orders service -> Postgres : reads and writes
Orders service -> Event queue : publish
group Edge: React SPA, API gateway
group Services: Auth service, Orders service
group Data: Postgres, Event queue"""
CSV_TEXT = "Region,Sales\nEMEA,120\nAPAC,98\nAMS,145\nLATAM,76"
BRACKET = "40x20x10 mm bracket with two 4 mm holes, 20 mm apart"


def composite(title, before_lines, after_svg):
    m = re.search(r'width="(\d+)" height="(\d+)"', after_svg)
    w, h = int(m.group(1)), int(m.group(2))
    nw = min(560, w)
    nh = int(h * nw / w)
    inner = after_svg.replace('width="%d" height="%d"' % (w, h), 'x="440" y="90" width="%d" height="%d"' % (nw, nh), 1)
    inner = re.sub(r"^<svg xmlns=\"[^\"]+\"", "<svg xmlns=\"http://www.w3.org/2000/svg\"", inner)
    total_h = max(nh, 40 + 20 * len(before_lines)) + 150
    out = ('<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="%d" viewBox="0 0 1040 %d" role="img" '
           'aria-label="Before and after: %s">\n' % (total_h, total_h, svgkit.clean(title)))
    out += '<rect width="1040" height="%d" fill="#FFFFFF"/>\n' % total_h
    out += svgkit.text_el(20, 36, svgkit.clean(title, 80), 20, svgkit.INK, weight="bold")
    out += svgkit.text_el(20, 76, "BEFORE: input as given", 13, svgkit.MUTED, weight="bold")
    out += svgkit.text_el(440, 76, "AFTER: file written by the bundled renderer", 13, svgkit.MUTED, weight="bold")
    out += '<rect x="20" y="90" width="390" height="%d" rx="6" fill="#F3F4F6" stroke="#E5E7EB"/>\n' % (nh if nh > 40 + 20 * len(before_lines) else 40 + 20 * len(before_lines))
    for i, line in enumerate(before_lines):
        out += ('<text x="34" y="%d" font-family="Consolas, Menlo, monospace" font-size="12" fill="#1F2937">%s</text>\n'
               % (116 + 20 * i, svgkit.clean(line, 60)))
    out += '<path d="M414 %d h18" stroke="#1F2937" stroke-width="2"/>\n' % (110 + nh // 2)
    out += inner + "\n"
    return out + "</svg>\n"


def put(rel, text):
    safe_io.write_text(rel, text, True, PATS)


def main():
    os.chdir(ROOT)
    table = dataparse.parse_text(CSV_TEXT)
    bar, _ = svg_chart.render_chart(table, "bar", "Sales by region")
    put("assets/screenshots/example-1-bar.svg", composite("Example 1: messy CSV to bar chart", ["Chart this: Region,Sales", "EMEA,120", "APAC,98", "AMS,145", "LATAM,76"], bar))
    g = svg_flow.parse_flow(FLOW_TEXT, PATS["limits"], PATS["stopwords"])
    flow, _ = svg_flow.render_flow(g, "Form submission flow")
    put("assets/screenshots/example-2-flowchart.svg", composite("Example 2: paragraph to flowchart", svgkit.wrap(FLOW_TEXT, 44, 6), flow))
    g = svg_flow.parse_flow(ARCH_TEXT, PATS["limits"], PATS["stopwords"])
    arch, _ = svg_flow.render_flow(g, "Orders platform")
    put("assets/screenshots/example-3-architecture.svg", composite("Example 3: component lines to architecture diagram", ARCH_TEXT.splitlines(), arch))
    p = stl_write.parse_request(BRACKET, PATS)
    tris = stl_write.build_triangles(p)
    prev = stl_write.iso_svg.render_preview(tris, p, "Bracket preview")
    put("assets/screenshots/example-4-bracket.svg", composite("Example 4: one-line request to STL and preview", svgkit.wrap(BRACKET, 44, 3), prev))
    print("examples written")


if __name__ == "__main__":
    main()
