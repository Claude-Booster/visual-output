"""Small SVG helpers shared by the Tier 1 scripts (standard library only)."""
import math
import re
from xml.sax.saxutils import escape

PALETTE = ["#0B5FA5", "#C2410C", "#15803D", "#7E22CE", "#B45309", "#0E7490"]
INK = "#1F2937"
MUTED = "#4B5563"
BG = "#FFFFFF"
GRID = "#E5E7EB"
FONT = "Arial, Helvetica, sans-serif"
MARKERS = ["circle", "square", "diamond", "triangle", "circle", "square"]
DASHES = ["", "6 3", "2 3", "8 3 2 3", "", "6 3"]

_HIDDEN = "[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\ud800-\udfff\ufffe\uffff]"


def strip_text(text, maxlen=60):
    """Strip control and bidi characters, collapse whitespace, truncate (not escaped)."""
    s = re.sub(_HIDDEN, "", str(text))
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) > maxlen:
        s = s[: maxlen - 3] + "..."
    return s


def clean(text, maxlen=60):
    """strip_text plus XML escaping."""
    return escape(strip_text(text, maxlen), {'"': "&quot;", "'": "&#39;"})


def fmt(value):
    """Stable short number format."""
    if abs(value) >= 1e15 or (value != 0 and abs(value) < 1e-6):
        return "%.3g" % value
    text = ("%.2f" % value).rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def tw(text, size):
    """Estimated text width in px, by character class (wide scripts count as full-width)."""
    total = 0.0
    for ch in str(text):
        code = ord(ch)
        if code >= 0x2E80:
            total += 1.05
        elif ch.isupper() or ch in "MW@%":
            total += 0.70
        elif ch in "il.,:;'|!ft ":
            total += 0.36
        else:
            total += 0.58
    return total * size


def fit(text, px, size):
    """Shorten text with an ellipsis until its estimated width fits px."""
    text = str(text)
    if tw(text, size) <= px:
        return text
    k = len(text)
    while k > 1 and tw(text[:k] + "...", size) > px:
        k -= 1
    return text[:k] + "..."


def wrap(text, width, max_lines=3):
    words = str(text).split()
    lines, cur = [], ""
    for word in words:
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1][: max(1, width - 3)] + "..."
    return lines or [""]


def _lum(hex_color):
    h = hex_color.lstrip("#")
    chans = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        chans.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def contrast(fg, bg):
    a, b = _lum(fg), _lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def nice_ticks(lo, hi, count=5):
    """Return (axis_min, axis_max, step) with round numbers."""
    if not (math.isfinite(lo) and math.isfinite(hi) and math.isfinite(hi - lo)):
        raise ValueError("axis range is not finite")
    if hi == lo:
        hi = lo + 1.0
    raw = (hi - lo) / count
    mag = 10 ** math.floor(math.log10(raw))
    step = mag
    for mult in (1, 2, 2.5, 5, 10):
        step = mult * mag
        if step >= raw:
            break
    return math.floor(lo / step) * step, math.ceil(hi / step) * step, step


def open_svg(width, height, title, desc, vtype, extra=""):
    width, height = int(width), int(height)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
        'role="img" aria-labelledby="vo-t vo-d" data-vo-type="%s"%s>\n'
        '<title id="vo-t">%s</title>\n<desc id="vo-d">%s</desc>\n'
        '<rect class="vo-bg" x="0" y="0" width="%d" height="%d" fill="%s"/>\n'
        % (width, height, width, height, vtype, extra, title, desc, width, height, BG)
    )


def text_el(x, y, content, size=12, fill=INK, anchor="start", weight="normal", cls=""):
    c = (' class="%s"' % cls) if cls else ""
    return ('<text%s x="%s" y="%s" font-family="%s" font-size="%d" font-weight="%s" '
            'fill="%s" text-anchor="%s">%s</text>\n'
            % (c, fmt(x), fmt(y), FONT, size, weight, fill, anchor, content))
