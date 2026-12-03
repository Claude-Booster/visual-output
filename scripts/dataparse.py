"""Parse CSV / TSV / Markdown-table / JSON text into a simple table (standard library only)."""
import csv
import json
import math
import re


_SURROGATES = re.compile("[\ud800-\udfff]")  # lone surrogates (from JSON escapes) cannot be encoded


class DataError(Exception):
    """Unparseable or unusable data. The message names the problem; nothing is invented."""


def to_number(cell):
    s = str(cell).strip()
    if not s:
        return None
    s = re.sub(r"^[\$\u20ac\u00a3]\s*", "", s)
    s = re.sub(r"\s*%$", "", s)
    if re.match(r"^[-+]?\d{1,3}(,\d{3})+(\.\d+)?$", s):
        s = s.replace(",", "")
    if not re.match(r"^[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?$", s):
        return None
    value = float(s)
    return value if math.isfinite(value) else None


class Table:
    def __init__(self, header, rows, warnings):
        self.header = header
        self.rows = rows
        self.warnings = warnings

    def numeric_columns(self):
        cols = []
        for i in range(len(self.header)):
            vals = [to_number(r[i]) for r in self.rows]
            if vals and all(v is not None for v in vals):
                cols.append(i)
        return cols

    def chart_columns(self):
        """Return (label_index, [series_indexes]) or raise DataError."""
        num = self.numeric_columns()
        label = next((i for i in range(len(self.header)) if i not in num), 0)
        series = [i for i in num if i != label]
        if not series:
            raise DataError("no numeric column found; supply the numbers to plot (none are inferred)")
        return label, series


def _json_table(text):
    def _bad(name):
        raise DataError("JSON constant not allowed: " + name)
    try:
        obj = json.loads(text, parse_constant=_bad)
    except (ValueError, RecursionError) as exc:
        raise DataError("invalid JSON: " + str(exc)[:120])
    if isinstance(obj, dict) and isinstance(obj.get("series"), dict):
        labels = obj.get("labels") or obj.get("x") or obj.get("categories")
        if not isinstance(labels, list):
            raise DataError("JSON series needs a labels list")
        names = list(obj["series"].keys())
        for n in names:
            if not isinstance(obj["series"][n], list) or len(obj["series"][n]) != len(labels):
                raise DataError("series '" + str(n)[:30] + "' length differs from labels")
        rows = [[str(labels[i])] + [str(obj["series"][n][i]) for n in names] for i in range(len(labels))]
        return ["label"] + [str(n) for n in names], rows
    if isinstance(obj, list) and obj and all(isinstance(r, dict) for r in obj):
        keys = []
        for r in obj:
            for k in r:
                if k not in keys:
                    keys.append(k)
        return [str(k) for k in keys], [["" if r.get(k) is None else str(r.get(k)) for k in keys] for r in obj]
    if isinstance(obj, list) and obj and all(not isinstance(r, (dict, list)) for r in obj):
        return ["index", "value"], [[str(i + 1), str(v)] for i, v in enumerate(obj)]
    if isinstance(obj, dict) and obj and all(isinstance(v, list) for v in obj.values()):
        keys = list(obj.keys())
        n = len(obj[keys[0]])
        if any(len(obj[k]) != n for k in keys):
            raise DataError("JSON columns have different lengths")
        return [str(k) for k in keys], [[str(obj[k][i]) for k in keys] for i in range(n)]
    if isinstance(obj, dict) and obj and all(not isinstance(v, (dict, list)) for v in obj.values()):
        return ["key", "value"], [[str(k), str(v)] for k, v in obj.items()]
    raise DataError("JSON shape not supported: use a list of objects, a dict of lists, or labels plus series")


def _is_separator(line, second_line):
    """A Markdown table separator row. Directly under the header any dash-and-colon cells count;
    elsewhere only cells of three or more dashes do, so a data row of '-' cells is kept."""
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    cell = r"^:?-+:?$" if second_line else r"^:?-{3,}:?$"
    return bool(cells) and all(re.match(cell, c) for c in cells)


def _delimited(text):
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise DataError("empty input")
    first = lines[0]
    if first.rstrip().endswith(":"):
        lines = lines[1:]
    elif ":" in first and not re.search(r"[,\t|;]", first.split(":", 1)[0]):
        rest = first.split(":", 1)[1]
        if re.search(r"[,\t|;]", rest):
            lines[0] = rest.strip()
    if not lines:
        raise DataError("no data rows found")
    head = lines[0]
    if "\t" in head:
        delim = "\t"
    elif head.count("|") >= 1 and "," not in head:
        delim = "|"
    elif "," in head:
        delim = ","
    elif ";" in head:
        delim = ";"
    else:
        raise DataError("could not detect a delimiter (comma, tab, semicolon or pipe) in the first row")
    if delim == "|":
        body = [ln for i, ln in enumerate(lines) if not _is_separator(ln, i == 1)]
        rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in body]
    else:
        try:
            rows = [r for r in csv.reader(lines, delimiter=delim) if any(c.strip() for c in r)]
        except csv.Error as exc:
            raise DataError("CSV parse error: " + str(exc)[:120])
    return rows


def parse_text(text, max_cells=50000):
    if not text or not text.strip():
        raise DataError("empty input")
    warnings = []
    stripped = text.strip()
    if stripped[0] in "[{":
        header, rows = _json_table(stripped)
        header = [_SURROGATES.sub("", str(h)) for h in header]
        rows = [[_SURROGATES.sub("", c) for c in r] for r in rows]
    else:
        allrows = _delimited(text)
        header, rows = allrows[0], allrows[1:]
        if rows and all(to_number(c) is not None for c in header[1:]) and len(header) > 1:
            rows = allrows
            header = ["Label"] + ["Series %d" % i for i in range(1, len(header))]
            warnings.append("no header row detected; generic column names used")
    if not rows:
        raise DataError("header found but no data rows")
    width = len(header)
    bad = [r for r in rows if len(r) != width]
    if bad:
        raise DataError("%d row(s) do not have %d columns; first offending rows: %s"
                        % (len(bad), width, json.dumps(bad[:3])[:200]))
    if len(rows) * width > max_cells:
        keep = max(1, max_cells // width)
        warnings.append("truncated from %d to %d rows (cell limit)" % (len(rows), keep))
        rows = rows[:keep]
    return Table([h.strip() for h in header], rows, warnings)
