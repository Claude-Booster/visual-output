"""Rewrite the golden test fixtures. Deliberate, reviewed use only.

Run from the skill folder:  python -B tests/make_golden.py --write
The golden tests read these files as fixed inputs; regenerate them only after you have
reviewed an intended change to a renderer, and commit the diff for review.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import dataparse  # noqa: E402
import safe_io  # noqa: E402
import stl_write  # noqa: E402
import svg_chart  # noqa: E402

PATS = safe_io.load_patterns()


def main(argv):
    if "--write" not in argv:
        print("refusing to rewrite golden fixtures without --write")
        return 2
    os.chdir(ROOT)
    table = dataparse.parse_text("Region,Sales\nEMEA,120\nAPAC,98\nAMS,145\nLATAM,76")
    bar, _ = svg_chart.render_chart(table, "bar", "Sales by region")
    safe_io.write_text("tests/fixtures/golden/sales_bar.svg", bar, True, PATS)
    p = stl_write.parse_request("40x20x10 mm bracket with two 4 mm holes, 20 mm apart", PATS)
    safe_io.write_text("tests/fixtures/golden/bracket.stl", stl_write.stl_text(stl_write.build_triangles(p), "part"), True, PATS)
    print("golden fixtures written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
