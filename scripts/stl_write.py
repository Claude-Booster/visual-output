"""Parametric box with a row of round through-holes as ASCII STL (standard library only).

Also returns OpenSCAD source text (.scad) for the user to open in their own tools.

Usage: python3 scripts/stl_write.py "REQUEST TEXT" OUT_STL
  e.g. "40x20x10 mm bracket with two 4 mm holes, 20 mm apart"
Writes OUT_STL, a matching .scad file and a top/isometric preview SVG next to it.
"""
import math
import re
import sys

import iso_svg
import safe_io

SEGMENTS = 32


class ModelError(Exception):
    """The request is missing a value or cannot be built; the message says what to supply."""


def _num(s):
    return float(s)


def parse_request(text, patterns):
    lim = patterns["limits"]
    words = patterns["number_words"]
    low = text.lower()
    if re.search(r"(?<![\w.])[-+]\s?\.?\d", low) or re.search(r"\d\.?\d*e\s?[-+]?\d", low):
        raise ModelError("signs and exponent notation are not accepted next to numbers; write plain positive sizes such as 40x20x10 mm")
    m = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(mm|cm)?\s*[x\u00d7*]\s*(\d+(?:\.\d+)?)\s*(mm|cm)?\s*[x\u00d7*]\s*(\d+(?:\.\d+)?)\s*(mm|cm)?", low)
    if not m:
        raise ModelError("give length x width x height, for example 40x20x10 mm; no size is assumed")
    units = (m.group(2), m.group(4), m.group(6))
    if "cm" not in units:
        factors = (1.0, 1.0, 1.0)
    elif units[0] is None and units[1] is None:
        factors = (10.0, 10.0, 10.0)  # "4 x 2 x 1 cm": one trailing unit covers all three
    elif None not in units:
        factors = tuple(10.0 if u == "cm" else 1.0 for u in units)  # each dimension has its own unit
    else:
        raise ModelError("mixed units: write a unit after every dimension, for example 40 mm x 2 cm x 10 mm")
    length, width, height = (_num(m.group(i)) * f for i, f in zip((1, 3, 5), factors))
    for v in (length, width, height):
        if not (lim["min_dim_mm"] <= v <= lim["max_dim_mm"]):
            raise ModelError("each dimension must be between %g and %d mm" % (lim["min_dim_mm"], lim["max_dim_mm"]))
    rest = low[: m.start()] + " " + low[m.end():]
    count, dia = 0, 0.0
    hm = re.search(r"(?<![\w.])(\d+|%s)(?:\s+|\s*x\s*)(\d+(?:\.\d+)?)\s*(mm|cm)?\s*(?:diameter\s*)?holes?" % "|".join(words), rest)
    if not hm and "hole" in rest:
        raise ModelError("could not read the hole count and diameter; write for example: two 4 mm holes")
    if hm:
        count = int(hm.group(1)) if hm.group(1).isdigit() else words[hm.group(1)]
        dia = _num(hm.group(2)) * (10.0 if hm.group(3) == "cm" else 1.0)
    warnings = []
    spacing = 0.0
    sm = re.search(r"(\d+(?:\.\d+)?)\s*(mm|cm)?\s*apart", rest) or re.search(r"spaced\s+(\d+(?:\.\d+)?)\s*(mm|cm)?", rest)
    if sm:
        spacing = _num(sm.group(1)) * (10.0 if sm.group(2) == "cm" else 1.0)
    if count > lim["max_holes"]:
        raise ModelError("at most %d holes" % lim["max_holes"])
    if count and dia <= 0:
        raise ModelError("give the hole diameter in mm")
    if count and dia < lim["min_hole_mm"]:
        raise ModelError("hole diameter must be at least %g mm" % lim["min_hole_mm"])
    if count > 1 and spacing <= 0:
        spacing = length / count
        warnings.append("hole spacing not given; holes spread evenly (%s mm pitch)" % ("%.2f" % spacing))
    params = {"length": length, "width": width, "height": height, "holes": count, "diameter": dia, "spacing": spacing}
    centers = hole_centers(params)
    wall = lim["min_wall_mm"]
    r = dia / 2
    if count:
        if width / 2 - r < wall:
            raise ModelError("holes are too large for the width: wall under %.1f mm" % wall)
        if centers[0] - r < wall or length - centers[-1] - r < wall:
            raise ModelError("holes do not fit inside the length with a %.1f mm wall" % wall)
        if count > 1 and spacing - dia < wall:
            raise ModelError("holes too close together: wall under %.1f mm" % wall)
    params["warnings"] = warnings
    return params


def hole_centers(p):
    n = p["holes"]
    if not n:
        return []
    return [p["length"] / 2 + (i - (n - 1) / 2.0) * p["spacing"] for i in range(n)]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _tri(tris, a, b, c, want):
    n = _cross(_sub(b, a), _sub(c, a))
    if n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0:
        b, c = c, b
    tris.append((a, b, c))


def _quad(tris, a, b, c, d, want):
    _tri(tris, a, b, c, want)
    _tri(tris, a, c, d, want)


def build_triangles(p):
    length, width, h = p["length"], p["width"], p["height"]
    centers = hole_centers(p)
    r = p["diameter"] / 2
    n = SEGMENTS
    edges = [0.0] + [(centers[i] + centers[i + 1]) / 2 for i in range(len(centers) - 1)] + [length]
    tris = []
    cells = max(1, len(centers))
    for ci in range(cells):
        xl, xr = edges[ci], edges[ci + 1]
        ne, se, sw, nw = (xr, width), (xr, 0.0), (xl, 0.0), (xl, width)
        for z, want in ((h, (0, 0, 1)), (0.0, (0, 0, -1))):
            def P(pt):
                return (pt[0], pt[1], z)
            if not centers:
                _quad(tris, P(ne), P(se), P(sw), P(nw), want)
                continue
            cx, cy = centers[ci], width / 2
            ring = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
            ring.append(ring[0])
            q = n // 4
            for corner, lo in ((ne, 0), (nw, q), (sw, 2 * q), (se, 3 * q)):
                for k in range(lo, lo + q):
                    _tri(tris, P(corner), P(ring[k]), P(ring[k + 1]), want)
            _tri(tris, P(ne), P(se), P(ring[0]), want)
            _tri(tris, P(nw), P(ne), P(ring[q]), want)
            _tri(tris, P(sw), P(nw), P(ring[2 * q]), want)
            _tri(tris, P(se), P(sw), P(ring[3 * q]), want)
        _quad(tris, (xl, 0.0, 0.0), (xr, 0.0, 0.0), (xr, 0.0, h), (xl, 0.0, h), (0, -1, 0))
        _quad(tris, (xl, width, 0.0), (xr, width, 0.0), (xr, width, h), (xl, width, h), (0, 1, 0))
        if centers:
            cx, cy = centers[ci], width / 2
            for k in range(n):
                a, b = k, (k + 1) % n
                pa = (cx + r * math.cos(2 * math.pi * a / n), cy + r * math.sin(2 * math.pi * a / n))
                pb = (cx + r * math.cos(2 * math.pi * b / n), cy + r * math.sin(2 * math.pi * b / n))
                mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
                want = (cx - mid[0], cy - mid[1], 0)
                _quad(tris, (pa[0], pa[1], 0.0), (pb[0], pb[1], 0.0), (pb[0], pb[1], h), (pa[0], pa[1], h), want)
    _quad(tris, (0.0, 0.0, 0.0), (0.0, width, 0.0), (0.0, width, h), (0.0, 0.0, h), (-1, 0, 0))
    _quad(tris, (length, 0.0, 0.0), (length, width, 0.0), (length, width, h), (length, 0.0, h), (1, 0, 0))
    return tris


def expected_volume(p):
    area = 0.5 * SEGMENTS * (p["diameter"] / 2) ** 2 * math.sin(2 * math.pi / SEGMENTS)
    return p["height"] * (p["length"] * p["width"] - p["holes"] * area)


def stl_text(tris, name="part"):
    out = ["solid " + re.sub(r"[^a-z0-9_]", "_", name.lower())]
    for a, b, c in tris:
        nx, ny, nz = _cross(_sub(b, a), _sub(c, a))
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        out.append("  facet normal %.6f %.6f %.6f" % (nx / ln, ny / ln, nz / ln))
        out.append("    outer loop")
        for v in (a, b, c):
            out.append("      vertex %.6f %.6f %.6f" % v)
        out.append("    endloop")
        out.append("  endfacet")
    out.append("endsolid " + re.sub(r"[^a-z0-9_]", "_", name.lower()))
    return "\n".join(out) + "\n"


def scad_source(p):
    lines = ["// Parametric box with through-holes. Open in OpenSCAD yourself.",
             "length = %s;" % ("%g" % p["length"]), "width = %s;" % ("%g" % p["width"]),
             "height = %s;" % ("%g" % p["height"]), "hole_d = %s;" % ("%g" % p["diameter"]),
             "$fn = 64;", "difference() {", "  cube([length, width, height]);"]
    for cx in hole_centers(p):
        lines.append("  translate([%s, width / 2, -1]) cylinder(d = hole_d, h = height + 2);" % ("%g" % cx))
    return "\n".join(lines + ["}"]) + "\n"


def main(argv):
    if len(argv) < 3:
        print("usage: stl_write.py REQUEST_TEXT OUT_STL")
        return 2
    pats = safe_io.load_patterns()
    try:
        p = parse_request(argv[1], pats)
        tris = build_triangles(p)
        stem = argv[2][: -len(".stl")] if argv[2].lower().endswith(".stl") else argv[2]
        safe_io.write_group([(stem + ".stl", stl_text(tris, "part")), (stem + ".scad", scad_source(p)),
                             (stem + "_preview.svg", iso_svg.render_preview(tris, p))], False, pats)
    except (safe_io.SafeIOError, ModelError) as exc:
        print("error: " + str(exc))
        return 2
    except Exception as exc:  # last resort: clean message, distinct exit code
        print("internal error: " + type(exc).__name__)
        return 3
    print("wrote %s.stl (+ .scad, _preview.svg); %d triangles; %s" % (stem, len(tris), "; ".join(p["warnings"])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
