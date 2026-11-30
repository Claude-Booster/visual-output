"""Isometric SVG preview of a triangle mesh (back-face culling plus painter's sort, standard library only)."""
import math

import svgkit
from svgkit import INK, MUTED, clean, fmt, text_el


def _normal(a, b, c):
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    return (n[0] / ln, n[1] / ln, n[2] / ln)


def _proj(pt):
    x, y, z = pt
    return ((x - y) * math.cos(math.pi / 6), (x + y) * 0.5 - z)


def render_preview(tris, p, title="3D model preview"):
    faces = []
    for a, b, c in tris:
        n = _normal(a, b, c)
        if n[0] + n[1] + n[2] <= 0.0:
            continue
        depth = sum(v[0] + v[1] + v[2] for v in (a, b, c)) / 3.0
        light = max(0.0, (n[0] * 0.3 + n[1] * 0.5 + n[2] * 0.8) / 1.0)
        faces.append((depth, [_proj(a), _proj(b), _proj(c)], light))
    faces.sort(key=lambda f: f[0])
    xs = [pt[0] for f in faces for pt in f[1]]
    ys = [pt[1] for f in faces for pt in f[1]]
    scale = 520.0 / max(max(xs) - min(xs), 1e-6)
    scale = min(scale, 520.0 / max(max(ys) - min(ys), 1e-6))
    width, height = 600, int((max(ys) - min(ys)) * scale + 130)
    ox, oy = 40 - min(xs) * scale, 70 - min(ys) * scale
    t = clean(title, 80)
    caption = "%s x %s x %s mm, %d hole(s)" % (fmt(p["length"]), fmt(p["width"]), fmt(p["height"]), p["holes"])
    if p["holes"]:
        caption += ", diameter %s mm" % fmt(p["diameter"])
    out = svgkit.open_svg(width, height, t, "Isometric preview of a box. " + clean(caption, 120), "3d-model",
                          ' data-vo-marks="%d"' % len(faces))
    out += text_el(30, 34, t, 18, INK, weight="bold", cls="vo-title")
    for _, pts, light in faces:
        shade = 0.35 + 0.65 * light
        col = "#%02X%02X%02X" % (int(11 + (255 - 11) * (1 - shade) * 0.6), int(95 + (255 - 95) * (1 - shade) * 0.6),
                                 int(165 + (255 - 165) * (1 - shade) * 0.6))
        d = " ".join("%s,%s" % (fmt(x * scale + ox), fmt(y * scale + oy)) for x, y in pts)
        out += '<polygon class="vo-mark" points="%s" fill="%s" stroke="%s" stroke-width="0.6"/>\n' % (d, col, col)
    out += text_el(30, height - 24, clean(caption, 120), 13, MUTED)
    return out + "</svg>\n"
