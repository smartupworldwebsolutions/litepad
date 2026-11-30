"""Pure-python helpers for tag matching and tag auto-close (no Qt, easy to test).

Everything works on UTF-8 BYTES so offsets equal Scintilla positions.
PHP blocks, HTML comments and <script>/<style> bodies are blanked out (same length) first,
so '<' inside them is never mistaken for a tag.
"""
import re

VOID_TAGS = {
    b"area", b"base", b"br", b"col", b"embed", b"hr", b"img", b"input", b"link",
    b"meta", b"param", b"source", b"track", b"wbr", b"!doctype",
}
_TAG_RE = re.compile(rb'<(/?)([A-Za-z][\w:.-]*)((?:"[^"]*"|\'[^\']*\'|[^>"\'])*)>', re.S)
_PHP_RE = re.compile(rb"<\?.*?(?:\?>|\Z)", re.S)
_COMMENT_RE = re.compile(rb"<!--.*?(?:-->|\Z)", re.S)
_BODY_RE = re.compile(rb"(<(script|style)\b[^>]*>)(.*?)(</\2\s*>|\Z)", re.S | re.I)


def _blank(m_bytes):
    return re.sub(rb"[^\r\n]", b" ", m_bytes)


def mask(data):
    data = _PHP_RE.sub(lambda m: _blank(m.group(0)), data)
    data = _COMMENT_RE.sub(lambda m: _blank(m.group(0)), data)
    data = _BODY_RE.sub(lambda m: m.group(1) + _blank(m.group(3)) + m.group(4), data)
    return data


def tokens(masked):
    out = []
    for m in _TAG_RE.finditer(masked):
        name = m.group(2).lower()
        out.append({
            "start": m.start(), "end": m.end(),
            "name_start": m.start(2), "name_end": m.end(2),
            "name": name,
            "close": bool(m.group(1)),
            "selfclose": m.group(3).rstrip().endswith(b"/") or name in VOID_TAGS,
        })
    return out


def _pair(toks):
    pairs = {}
    stack = []
    for i, t in enumerate(toks):
        if t["close"]:
            for j in range(len(stack) - 1, -1, -1):
                if toks[stack[j]]["name"] == t["name"]:
                    pairs[stack[j]] = i
                    pairs[i] = stack[j]
                    del stack[j:]
                    break
        elif not t["selfclose"]:
            stack.append(i)
    return pairs


def find_tag_pair(data, pos):
    """If byte offset `pos` is inside a tag, return ((s1, e1), (s2, e2)) = the NAME ranges of
    that tag and its partner; None when there is no partner."""
    masked = mask(data)
    toks = tokens(masked)
    for i, t in enumerate(toks):
        if t["start"] <= pos <= t["end"]:
            pairs = _pair(toks)
            j = pairs.get(i)
            if j is None:
                return None
            o = toks[j]
            return (t["name_start"], t["name_end"]), (o["name_start"], o["name_end"])
        if t["start"] > pos:
            break
    return None


def unclosed_before(data, pos):
    """Name (str) of the nearest tag opened before `pos` and not yet closed, or None."""
    masked = mask(data[:pos])
    stack = []
    for t in tokens(masked):
        if t["close"]:
            for j in range(len(stack) - 1, -1, -1):
                if stack[j] == t["name"]:
                    del stack[j:]
                    break
        elif not t["selfclose"]:
            stack.append(t["name"])
    return stack[-1].decode("ascii", "ignore") if stack else None
