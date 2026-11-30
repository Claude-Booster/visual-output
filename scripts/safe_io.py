"""Path safety, size limits and guarded text I/O (standard library only).

Reads only the path it is given. Writes only to one validated argv path.
No environment reads, no network, no process spawning.
"""
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
PATTERNS_PATH = os.path.join(os.path.dirname(_HERE), "data", "patterns.json")
OUT_SUFFIXES = (".svg", ".stl", ".dot", ".mmd", ".scad", ".png", ".txt", ".md")


class SafeIOError(Exception):
    """Raised for any rejected path, oversized or mismatched input."""


def load_patterns():
    with open(PATTERNS_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def check_relative(path):
    """Reject absolute paths, drive letters, traversal and NUL bytes."""
    if not isinstance(path, str) or not path.strip():
        raise SafeIOError("empty path")
    if "\x00" in path:
        raise SafeIOError("NUL byte in path")
    norm = path.replace("\\", "/")
    if norm.startswith("/") or (len(norm) > 1 and norm[1] == ":"):
        raise SafeIOError("absolute paths are rejected: use a path relative to the working folder")
    if ".." in norm.split("/"):
        raise SafeIOError("path traversal ('..') is rejected")
    return norm


def confine(path):
    """Resolve symlinks and require the result to stay under the working folder."""
    root = os.path.realpath(os.getcwd())
    real = os.path.realpath(path)
    if real != root and not real.startswith(root + os.sep):
        raise SafeIOError("path resolves outside the working folder")
    return real


def read_input(path, patterns=None, max_bytes=None):
    """Return (text, warnings, byte_count) for a guarded read of one text file."""
    pats = patterns or load_patterns()
    limit = max_bytes if max_bytes is not None else pats["limits"]["max_input_bytes"]
    check_relative(path)
    low = path.lower()
    for suffix in pats["blocked_input_suffixes"]:
        if low.endswith(suffix):
            raise SafeIOError("credential-style file type is never read: " + suffix)
    if low.endswith(".xlsx") or low.endswith(".xls"):
        raise SafeIOError("spreadsheet binaries are not parsed here; export the sheet to CSV and pass that")
    if not low.endswith(tuple(pats["text_input_suffixes"])):
        raise SafeIOError("unsupported input type; allowed: " + " ".join(pats["text_input_suffixes"]))
    real = confine(path)
    if not os.path.isfile(real):
        raise SafeIOError("input file not found")
    warnings = []
    with open(real, "rb") as fh:
        raw = fh.read(limit + 1)
    if len(raw) > limit:
        raw = raw[:limit]
        cut = raw.rfind(b"\n")
        if cut > 0:
            raw = raw[:cut]
        warnings.append("input truncated to " + str(limit) + " bytes")
    return decode_bytes(raw, pats, warnings), warnings, len(raw)


def decode_bytes(raw, pats, warnings):
    head = raw[:8].hex()
    for name, magic in pats["binary_magic"].items():
        if head.startswith(magic):
            raise SafeIOError("content looks like a " + name + " file, not text; extension mismatch")
    if b"\x00" in raw[:4096]:
        raise SafeIOError("binary content (NUL bytes) rejected")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("utf-8", errors="replace")
        warnings.append("input was not valid UTF-8; undecodable bytes replaced")
    if text.startswith("\ufeff"):
        text = text[1:]
    return text


def check_out_path(path, overwrite=False, patterns=None):
    """Validate an output path: relative, confined, suffix allowlist, no silent overwrite."""
    check_relative(path)
    if not path.lower().endswith(OUT_SUFFIXES):
        raise SafeIOError("output suffix not allowed; use one of " + " ".join(OUT_SUFFIXES))
    parent = os.path.dirname(path) or "."
    confine(parent)
    real = confine(path)
    if os.path.isdir(real):
        raise SafeIOError("output path is a directory")
    if os.path.lexists(real) and not overwrite:
        raise SafeIOError("output exists; ask the user to confirm overwrite or choose a new name")
    return real


def write_text(path, text, overwrite=False, patterns=None):
    pats = patterns or load_patterns()
    if len(text.encode("utf-8")) > pats["limits"]["max_svg_bytes"]:
        raise SafeIOError("output exceeds the size limit")
    real = check_out_path(path, overwrite, pats)
    try:
        parent = os.path.dirname(real)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        mode = "w" if overwrite else "x"
        with open(real, mode, encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    except OSError as exc:
        raise SafeIOError("cannot write output: " + type(exc).__name__)
    return len(text.encode("utf-8"))


def write_group(items, overwrite=False, patterns=None):
    """Write several (path, text) outputs together: check every name first, remove what was written on failure."""
    pats = patterns or load_patterns()
    for path, text in items:
        if len(text.encode("utf-8")) > pats["limits"]["max_svg_bytes"]:
            raise SafeIOError("output exceeds the size limit")
        check_out_path(path, overwrite, pats)
    made = []
    try:
        for path, text in items:
            existed = os.path.lexists(path)
            write_text(path, text, overwrite, pats)
            if not existed:
                made.append(path)
    except SafeIOError:
        for path in made:
            if os.path.isfile(path):
                os.remove(path)
        raise
