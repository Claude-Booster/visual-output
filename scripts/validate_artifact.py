"""Quality gate for generated artifacts (standard library only, read-only).

Usage: python3 scripts/validate_artifact.py PATH      (prints one JSON line, exit 1 if not ok)
"""
import json
import math
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

import safe_io
import svgkit


def _result(issues, info):
    return {"ok": not issues, "issues": issues, "info": info}


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _int_attr(root, name, default, issues):
    raw = root.get(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        issues.append("attribute %s is not an integer" % name)
        return default


def validate_svg(text, patterns):
    issues, info = [], {}
    if len(text.encode("utf-8")) > patterns["limits"]["max_svg_bytes"]:
        issues.append("svg too large")
        return _result(issues, info)
    for pat in patterns["svg_forbidden"]:
        if re.search(pat, text, re.I):
            issues.append("forbidden svg content: " + pat)
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.I):
        issues.append("DTD/entity declarations are not allowed")
        return _result(issues, info)
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        issues.append("not well-formed XML: " + str(exc)[:80])
        return _result(issues, info)
    if _local(root.tag) != "svg":
        issues.append("root element is not svg")
        return _result(issues, info)
    for dim in ("width", "height"):
        try:
            v = float(root.get(dim, "nan"))
            if not (math.isfinite(v) and 0 < v <= 20000):
                raise ValueError
        except ValueError:
            issues.append("missing or invalid " + dim)
    vtype = root.get("data-vo-type", "")
    info["visual_type"] = vtype
    els = list(root.iter())
    cls = lambda e: (e.get("class") or "").split()
    marks = [e for e in els if "vo-mark" in cls(e)]
    texts = [e for e in els if _local(e.tag) == "text"]
    drawn = [e for e in els if _local(e.tag) in ("rect", "path", "circle", "polygon", "polyline", "line")]
    info["marks"], info["text_elements"] = len(marks), len(texts)
    if len(drawn) < 3 or not texts:
        issues.append("near-blank: too little ink or no text")
    declared = _int_attr(root, "data-vo-marks", None, issues)
    if declared is not None and declared != len(marks):
        issues.append("data/visual mismatch: declared %s marks, drawn %d" % (declared, len(marks)))
    if vtype in ("bar", "line") and not any("vo-axis" in cls(e) for e in els):
        issues.append("chart has no axes")
    if root.get("data-vo-legend") == "1" and not any("vo-legend" in cls(e) for e in els):
        issues.append("multi-series chart has no legend")
    if vtype in ("flowchart", "architecture"):
        nodes = [e for e in els if "vo-node" in cls(e)]
        edges = [e for e in els if "vo-edge" in cls(e)]
        if not nodes:
            issues.append("diagram has no nodes")
        if (_int_attr(root, "data-vo-nodes", -1, issues) != len(nodes)
                or _int_attr(root, "data-vo-edges", -1, issues) != len(edges)):
            issues.append("diagram node/edge count mismatch")
        boxes = []
        for n in nodes:
            try:
                box = [float(v) for v in n.get("data-box", "").split(",")]
                if len(box) != 4 or not all(math.isfinite(v) for v in box):
                    raise ValueError
                boxes.append(box)
            except ValueError:
                issues.append("bad node box")
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]:
                    issues.append("overlapping nodes %d and %d" % (i, j))
        info["nodes"], info["edges"] = len(nodes), len(edges)
    if vtype == "table":
        rows = [e for e in els if "vo-row" in cls(e)]
        if _int_attr(root, "data-vo-rows", -1, issues) != len(rows):
            issues.append("table row count mismatch")
    low_contrast = []
    for t in texts:
        fill = (t.get("fill") or "").upper()
        if re.match(r"^#[0-9A-F]{6}$", fill):
            if fill == "#FFFFFF":
                if min(svgkit.contrast(c, "#FFFFFF") for c in svgkit.PALETTE) < 4.5:
                    low_contrast.append(fill)
            elif svgkit.contrast(fill, svgkit.BG) < 4.5:
                low_contrast.append(fill)
    if low_contrast:
        issues.append("text contrast below WCAG AA 4.5:1")
    return _result(issues, info)


def _stl_triangles(data):
    if data[:5].lower() == b"solid" and b"facet" in data[:2000]:
        verts = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data)
        if len(verts) % 3:
            raise ValueError("vertex count not a multiple of 3")
        pts = [tuple(float(x) for x in v) for v in verts]
        return [tuple(pts[i:i + 3]) for i in range(0, len(pts), 3)]
    if len(data) >= 84:
        (count,) = struct.unpack("<I", data[80:84])
        if len(data) != 84 + 50 * count:
            raise ValueError("binary STL size does not match its triangle count")
        tris = []
        for i in range(count):
            f = struct.unpack("<12fH", data[84 + 50 * i: 134 + 50 * i])
            tris.append((tuple(f[3:6]), tuple(f[6:9]), tuple(f[9:12])))
        return tris
    raise ValueError("not an STL file")


def validate_stl(data):
    issues, info = [], {}
    try:
        tris = _stl_triangles(data)
    except (ValueError, struct.error) as exc:
        return _result(["STL parse error: " + str(exc)[:80]], info)
    if not tris:
        return _result(["STL has no triangles"], info)
    info["triangles"] = len(tris)
    edges, vol = {}, 0.0
    for tri in tris:
        for v in tri:
            if not all(math.isfinite(c) for c in v):
                return _result(["STL has NaN or infinite vertices"], info)
        keys = [tuple(round(c, 4) for c in v) for v in tri]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            edges[(keys[a], keys[b])] = edges.get((keys[a], keys[b]), 0) + 1
        a, b, c = tri
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6.0
    bad = [e for e, n in edges.items() if n != 1 or edges.get((e[1], e[0])) != 1]
    if bad:
        issues.append("not watertight: %d edge(s) are not shared by exactly two opposite facets" % len(bad))
    if vol <= 0:
        issues.append("non-positive volume (inverted normals)")
    info["volume"] = round(vol, 3)
    return _result(issues, info)


def validate_png(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return _result(["not a PNG"], {})
    if len(data) < 33:
        return _result(["PNG too short"], {})
    w, h = struct.unpack(">II", data[16:24])
    issues = []
    if not data.rstrip(b"\x00").endswith(b"IEND\xaeB`\x82") or not (0 < w <= 20000 and 0 < h <= 20000):
        issues.append("PNG incomplete or invalid size")
    pos, bad_crc = 8, False
    while pos + 12 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        end = pos + 8 + length
        if end + 4 > len(data):
            break
        (crc,) = struct.unpack(">I", data[end:end + 4])
        if zlib.crc32(data[pos + 4:end]) & 0xFFFFFFFF != crc:
            bad_crc = True
            break
        pos = end + 4
    if bad_crc:
        issues.append("PNG chunk checksum mismatch")
    return _result(issues, {"width": w, "height": h})


def validate_pdf(data):
    issues = []
    if not data.startswith(b"%PDF"):
        issues.append("missing PDF header")
    if b"%%EOF" not in data[-1024:]:
        issues.append("missing PDF EOF marker")
    return _result(issues, {})


def validate_file(path, patterns=None):
    pats = patterns or safe_io.load_patterns()
    safe_io.check_relative(path)
    low = path.lower()
    if not low.endswith((".svg", ".stl", ".png", ".pdf", ".dot", ".mmd", ".scad", ".md", ".txt")):
        return _result(["unsupported artifact type"], {})
    real = safe_io.confine(path)
    with open(real, "rb") as fh:
        data = fh.read(pats["limits"]["max_svg_bytes"] + 1)
    if not data:
        return _result(["file is empty"], {})
    if len(data) > pats["limits"]["max_svg_bytes"]:
        return _result(["file exceeds size limit"], {})
    if low.endswith(".svg"):
        return validate_svg(data.decode("utf-8", errors="replace"), pats)
    if low.endswith(".stl"):
        return validate_stl(data)
    if low.endswith(".png"):
        return validate_png(data)
    if low.endswith(".pdf"):
        return validate_pdf(data)
    if low.endswith((".dot", ".mmd", ".scad", ".md", ".txt")):
        return _result([], {"note": "source text file; non-empty"})
    return _result(["unsupported artifact type"], {})


def main(argv):
    if len(argv) != 2:
        print("usage: validate_artifact.py PATH")
        return 2
    try:
        res = validate_file(argv[1])
    except Exception as exc:  # report every failure as an issue, never a traceback
        res = _result(["cannot validate: " + type(exc).__name__ + " " + str(exc)[:100]], {})
    print(json.dumps(res))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
