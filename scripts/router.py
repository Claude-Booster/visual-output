"""Intent routing and dispatch for visual-output (standard library only).

It classifies the request, calls one of the bundled renderers directly (static imports),
validates the result, retries a bounded number of times, falls back down the ladder
(chart -> table SVG -> Markdown text) and writes the artifact to ONE validated argv path.
It never starts another program, reads no environment variables and uses no network.

Usage:
  python3 scripts/router.py --intent TEXT [--text TEXT | --data PATH] --out FILE
         [--type bar|line|pie|table|flowchart|architecture|3d-model] [--format auto|svg|stl]
         [--title TEXT] [--overwrite]
Prints one JSON line. Exit codes: 0 ok (possibly with warnings), 2 refused input or guard
(unusable data, bad path, existing file), 3 internal error, 4 needs a clarifying answer.
"""
import argparse
import json
import os
import re
import sys
import time

import dataparse
import safe_io
import stl_write
import svg_chart
import svg_flow
import svg_table
import validate_artifact

PRIORITY = ["3d-model", "architecture", "flowchart", "pie", "line", "table", "bar"]
SCALES = [1.0, 1.25, 1.5, 1.75]
FULL_TIME_WORDS = {"january", "february", "march", "april", "june", "july", "august", "september", "sept", "october",
                   "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
                   "week", "weeks", "day", "days"}


def _is_time_label(label, time_labels):
    """True for a month/day/quarter/year style label; whole leading word only (Dayton is not a day)."""
    if re.match(r"^(19|20)\d\d([-/]\d\d)?", label):
        return True
    m = re.match(r"[a-z]+\d*", label)
    if not m:
        return False
    tok = m.group(0)
    return tok in time_labels or tok.rstrip("0123456789") in FULL_TIME_WORDS


def classify(intent, text, fmt, override, pats):
    """Return (visual_type, reason) or (None, clarifying_question)."""
    if override:
        return override, "explicit type"
    if fmt == "stl":
        return "3d-model", "format hint stl"
    blob = (intent + " " + text[:3000]).lower()
    scores = dict((t, sum(1 for kw in kws if kw in blob)) for t, kws in pats["routing"].items())
    dims = re.search(r"\d+(?:\.\d+)?\s*(?:mm|cm)?\s*[x\u00d7*]\s*\d+(?:\.\d+)?\s*(?:mm|cm)?\s*[x\u00d7*]\s*\d+", blob)
    if dims and scores["3d-model"] > 0:
        return "3d-model", "dimensions and 3D keyword"
    scores["3d-model"] = 0
    if re.search(r"\u2192|->|=>", text):
        scores["flowchart"] += 2
    if re.search(r"^\s*group\s+[^:]+:", text, re.I | re.M):
        scores["architecture"] += 3
    table = None
    try:
        if not re.search(r"\u2192|->|=>", text):
            table = dataparse.parse_text(text, pats["limits"]["max_cells"])
    except dataparse.DataError:
        table = None
    if table is not None:
        try:
            label_i, _ = table.chart_columns()
            labels = [r[label_i].strip().lower() for r in table.rows]
            temporal = all(_is_time_label(l, pats["time_labels"]) for l in labels)
            scores["line"] += 2 if temporal else 0
            scores["bar"] += 1
        except dataparse.DataError:
            scores["table"] += 1
    best = max(scores.values())
    if best == 0:
        return None, "What should the visual show: a trend over time, a comparison, a share of a total, a process, or a system?"
    top = [t for t in PRIORITY if scores[t] == best]
    if "pie" in top and "line" in top:
        return None, "Do you want a trend over time (line chart) or the share of a total (pie chart)?"
    return top[0], "keyword and data-shape scores " + json.dumps(dict((k, v) for k, v in scores.items() if v))


def _unique(path, siblings):
    """First output name where the file and every sibling file name are free."""
    stem, ext = os.path.splitext(path)
    for i in range(1, 50):
        base = stem if i == 1 else "%s_%d" % (stem, i)
        if not any(os.path.lexists(base + s) for s in [ext] + list(siblings)):
            return base + ext, i > 1
    raise safe_io.SafeIOError("no free output name")


def _markdown_table(table):
    rows = ["| " + " | ".join(table.header) + " |", "| " + " | ".join("---" for _ in table.header) + " |"]
    rows += ["| " + " | ".join(r) + " |" for r in table.rows[:200]]
    return "\n".join(rows) + "\n"


def run(intent, text, data_path, fmt, out, vtype, title, overwrite, pats=None):
    pats = pats or safe_io.load_patterns()
    lim = pats["limits"]
    started = time.time()
    warnings, retries, fallback = [], 0, False
    result = {"status": "ok", "artifact_path": None, "visual_type": None, "renderer": None, "provenance": "", "warnings": warnings}
    intent = re.sub("[\ud800-\udfff]", "", intent)
    text = re.sub("[\ud800-\udfff]", "", text)
    try:
        if data_path:
            body, w, nbytes = safe_io.read_input(data_path, pats)
            warnings.extend(w)
            source = "file " + os.path.basename(data_path)
        else:
            body = text if text else intent
            nbytes = len(body.encode("utf-8"))
            if nbytes > lim["max_input_bytes"]:
                body = body.encode("utf-8")[: lim["max_input_bytes"]].decode("utf-8", errors="ignore")
                warnings.append("inline input truncated to %d bytes" % lim["max_input_bytes"])
            source = "inline text"
        for marker in pats["injection_markers"]:
            if re.search(marker, intent + "\n" + body, re.I):
                warnings.append("instruction-like or link-like text found in the input; it was treated as data and not acted on")
                break
        kind, reason = classify(intent, body, fmt, vtype, pats)
        if kind is None:
            result.update(status="needs_clarification", question=reason)
            return result
        title = title or intent[:60] or "Visual"
        out = out or ("visual-output-artifacts/" + kind + ".svg")
        if kind == "3d-model":
            out = os.path.splitext(out)[0] + ".stl"
        elif not out.lower().endswith(".svg") and out.lower().endswith(safe_io.OUT_SUFFIXES):
            out = os.path.splitext(out)[0] + ".svg"
            warnings.append("output suffix changed to .svg")
        sib = [".scad", "_preview.svg", "_provenance.txt"] if kind == "3d-model" else [".md", "_provenance.txt"]
        out, renamed = (out, False) if overwrite else _unique(out, sib)
        if renamed:
            warnings.append("output name existed; wrote " + os.path.basename(out) + " instead (overwrite needs user confirmation)")
        renderer, extra = "stdlib-svg", ""
        if kind == "3d-model":
            params = stl_write.parse_request(body if text or data_path else intent, pats)
            tris = stl_write.build_triangles(params)
            stem = os.path.splitext(out)[0]
            stl_path = out
            stl_body = stl_write.stl_text(tris, "part")
            check = validate_artifact.validate_stl(stl_body.encode("ascii"))
            files = [(stl_path, stl_body), (stem + ".scad", stl_write.scad_source(params)),
                     (stem + "_preview.svg", stl_write.iso_svg.render_preview(tris, params, title))]
            warnings.extend(params["warnings"])
            artifact, renderer = stl_path, "stdlib-stl-writer"
            extra = "parameters: %g x %g x %g mm, %d hole(s) d=%g mm; also wrote .scad source and an isometric preview SVG" % (
                params["length"], params["width"], params["height"], params["holes"], params["diameter"])
            result["validation"] = check
            if not check["ok"]:
                result["status"] = "warning"
        else:
            svg, info = None, None
            if kind in ("flowchart", "architecture"):
                g = svg_flow.parse_flow(body, lim, pats["stopwords"])
                svg, info = svg_flow.render_flow(g, title)
                check = validate_artifact.validate_svg(svg, pats)
                if not check["ok"]:
                    fallback = True
                    warnings.append("diagram failed validation (%s); wrote a Markdown edge list instead" % "; ".join(check["issues"][:2]))
                    out = out[:-4] + ".md" if out.lower().endswith(".svg") else out
                    svg = "\n".join("- %s -> %s %s" % (e["src"], e["dst"], e["label"]) for e in g.edges) + "\n"
                    info = {"visual_type": kind, "warnings": []}
                    renderer = "markdown-fallback"
                warnings.extend(g.warnings)
                extra = "%s nodes, %s edges; direction %s; steps taken from the input only" % (info.get("nodes"), info.get("edges"), info.get("direction"))
            else:
                table = dataparse.parse_text(body, lim["max_cells"])
                warnings.extend(table.warnings)
                chart_kind = kind
                for attempt in range(lim["max_retries"] + 1):
                    try:
                        if kind == "table":
                            svg, info = svg_table.render_table(table, title, SCALES[attempt], lim)
                        else:
                            svg, info = svg_chart.render_chart(table, chart_kind, title, SCALES[attempt], lim)
                    except svg_chart.ChartError as exc:
                        warnings.append(str(exc))
                        fallback, chart_kind = True, "bar"
                        svg, info = svg_chart.render_chart(table, "bar", title, SCALES[attempt], lim)
                        kind = "bar"
                    check = validate_artifact.validate_svg(svg, pats)
                    if check["ok"]:
                        break
                    if attempt < lim["max_retries"]:
                        retries += 1
                if not check["ok"]:
                    fallback = True
                    warnings.append("render failed validation (%s); wrote a Markdown table instead" % "; ".join(check["issues"][:2]))
                    out = out[:-4] + ".md" if out.lower().endswith(".svg") else out
                    svg, renderer = _markdown_table(table), "markdown-fallback"
                warnings.extend(w for w in info.get("warnings", []) if w not in warnings)
                extra = "%d rows; data as supplied; no values inferred" % len(table.rows)
            files = [(out, svg)]
            artifact = out
        result.update(artifact_path=artifact, visual_type=kind, renderer=renderer)
        result["provenance"] = "Source: %s. Visual: %s. Renderer: %s. %s. Routing: %s." % (source, kind, renderer, extra, reason)
        files.append((os.path.splitext(artifact)[0] + "_provenance.txt", result["provenance"] + "\n"))
        safe_io.write_group(files, overwrite, pats)
        if kind != "3d-model" and renderer != "markdown-fallback":
            result["validation"] = validate_artifact.validate_file(out, pats)
            if not result["validation"]["ok"]:
                result["status"] = "warning"
        result["log"] = {"ts": int(started), "visual_type": kind, "renderer": renderer, "input_bytes": nbytes,
                         "output_bytes": os.path.getsize(artifact), "format": os.path.splitext(artifact)[1][1:],
                         "retries": retries, "fallback_used": fallback, "warnings": len(warnings),
                         "duration_ms": int((time.time() - started) * 1000)}
    except (safe_io.SafeIOError, dataparse.DataError, svg_flow.FlowError, stl_write.ModelError, svg_chart.ChartError) as exc:
        result.update(status="error", error_kind="refused", error=str(exc))
    except Exception as exc:  # last resort: a clean message instead of a traceback
        result.update(status="error", error_kind="internal", error="internal error (" + type(exc).__name__ + "); the input was not rendered")
    return result


def main(argv):
    ap = argparse.ArgumentParser(prog="router.py")
    ap.add_argument("--intent", required=True)
    ap.add_argument("--text", default="")
    ap.add_argument("--data", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--type", default="", choices=["", "bar", "line", "pie", "table", "flowchart", "architecture", "3d-model"])
    ap.add_argument("--format", default="auto", choices=["auto", "svg", "stl"])
    ap.add_argument("--title", default="")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args(argv[1:])
    res = run(args.intent, args.text, args.data, args.format, args.out, args.type, args.title, args.overwrite)
    print(json.dumps(res))
    if res["status"] == "error":
        return 3 if res.get("error_kind") == "internal" else 2
    return {"ok": 0, "warning": 0, "needs_clarification": 4}[res["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
