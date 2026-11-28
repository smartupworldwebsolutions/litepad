import ast
import json
import os
import re
import shutil
import subprocess
from html.parser import HTMLParser


_PHP_BIN_CACHE = None
MAX_LINT_CHARS = 500_000
MAX_LINT_LINES = 10_000

_CSS_KNOWN_PROPERTIES = {
    "accent-color", "align-content", "align-items", "align-self", "animation",
    "animation-delay", "animation-direction", "animation-duration", "animation-fill-mode",
    "animation-iteration-count", "animation-name", "animation-play-state", "animation-timing-function",
    "aspect-ratio", "backdrop-filter", "backface-visibility", "background", "background-attachment",
    "background-blend-mode", "background-clip", "background-color", "background-image",
    "background-origin", "background-position", "background-repeat", "background-size",
    "border", "border-bottom", "border-bottom-color", "border-bottom-left-radius",
    "border-bottom-right-radius", "border-bottom-style", "border-bottom-width", "border-collapse",
    "border-color", "border-image", "border-left", "border-left-color", "border-left-style",
    "border-left-width", "border-radius", "border-right", "border-right-color", "border-right-style",
    "border-right-width", "border-spacing", "border-style", "border-top", "border-top-color",
    "border-top-left-radius", "border-top-right-radius", "border-top-style", "border-top-width",
    "border-width", "bottom", "box-shadow", "box-sizing", "caption-side", "caret-color", "clear",
    "clip", "clip-path", "color", "column-count", "column-gap", "columns", "content", "cursor",
    "direction", "display", "empty-cells", "filter", "flex", "flex-basis", "flex-direction",
    "flex-flow", "flex-grow", "flex-shrink", "flex-wrap", "float", "font", "font-family",
    "font-size", "font-style", "font-variant", "font-weight", "gap", "grid", "grid-area",
    "grid-auto-columns", "grid-auto-flow", "grid-auto-rows", "grid-column", "grid-column-end",
    "grid-column-gap", "grid-column-start", "grid-row", "grid-row-end", "grid-row-gap",
    "grid-row-start", "grid-template", "grid-template-areas", "grid-template-columns",
    "grid-template-rows", "height", "inset", "isolation", "justify-content", "justify-items",
    "justify-self", "left", "letter-spacing", "line-height", "list-style", "list-style-image",
    "list-style-position", "list-style-type", "margin", "margin-bottom", "margin-left",
    "margin-right", "margin-top", "max-height", "max-width", "min-height", "min-width",
    "mix-blend-mode", "object-fit", "object-position", "opacity", "order", "outline",
    "outline-color", "outline-offset", "outline-style", "outline-width", "overflow",
    "overflow-x", "overflow-y", "padding", "padding-bottom", "padding-left", "padding-right",
    "padding-top", "page-break-after", "page-break-before", "page-break-inside", "perspective",
    "place-content", "place-items", "place-self", "pointer-events", "position", "quotes",
    "resize", "right", "rotate", "row-gap", "scale", "scroll-behavior", "scroll-margin",
    "scroll-padding", "tab-size", "table-layout", "text-align", "text-decoration",
    "text-decoration-color", "text-decoration-line", "text-decoration-style", "text-indent",
    "text-overflow", "text-shadow", "text-transform", "top", "transform", "transform-origin",
    "transition", "transition-delay", "transition-duration", "transition-property",
    "transition-timing-function", "translate", "user-select", "vertical-align", "visibility",
    "white-space", "width", "will-change", "word-break", "word-spacing", "word-wrap",
    "writing-mode", "z-index",
}

_CSS_VALID_UNITS = (
    "px", "em", "rem", "%", "vh", "vw", "vmin", "vmax", "dvh", "svh", "lvh",
    "ch", "ex", "cm", "mm", "in", "pt", "pc", "deg", "rad", "grad", "turn",
    "s", "ms", "fr",
)

_CSS_KEYWORDS_AND_FUNCS = {
    "auto", "inherit", "initial", "unset", "revert", "none", "normal", "bold", "bolder",
    "lighter", "italic", "oblique", "underline", "line-through", "overline", "uppercase",
    "lowercase", "capitalize", "center", "left", "right", "top", "bottom", "block", "inline",
    "inline-block", "flex", "inline-flex", "grid", "inline-grid", "table", "table-cell",
    "table-row", "relative", "absolute", "fixed", "sticky", "static", "hidden", "visible",
    "scroll", "clip", "solid", "dashed", "dotted", "double", "groove", "ridge", "inset",
    "outset", "nowrap", "pre", "pre-wrap", "pre-line", "wrap", "row", "column", "row-reverse",
    "column-reverse", "space-between", "space-around", "space-evenly", "stretch", "start",
    "end", "flex-start", "flex-end", "self-start", "self-end", "cover", "contain", "fill",
    "scale-down", "repeat", "no-repeat", "repeat-x", "repeat-y", "var", "calc", "clamp",
    "min", "max", "rgb", "rgba", "hsl", "hsla", "url", "linear-gradient", "radial-gradient",
    "conic-gradient", "cubic-bezier", "ease", "ease-in", "ease-out", "ease-in-out", "linear",
    "step-start", "step-end", "currentcolor", "transparent", "attr", "env",
}


def _find_php_binary():
    global _PHP_BIN_CACHE
    if _PHP_BIN_CACHE is not None:
        return _PHP_BIN_CACHE or None
    candidates = [
        shutil.which("php"),
        r"D:\xampp\php\php.exe",
        r"C:\xampp\php\php.exe",
        r"C:\php\php.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            _PHP_BIN_CACHE = path
            return path
    _PHP_BIN_CACHE = ""
    return None


def _run_php_cli_lint(text):
    php_bin = _find_php_binary()
    if not php_bin:
        return None
    try:
        kwargs = {
            "input": text.encode("utf-8", errors="replace"),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "timeout": 1.5,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run([php_bin, "-l", "-d", "display_errors=1"], **kwargs)
        output = (res.stdout + b"\n" + res.stderr).decode("utf-8", errors="replace")
        if res.returncode == 0:
            return []
        errors = []
        for line in output.splitlines():
            s = line.strip()
            if not s or s.startswith("Errors parsing") or s.startswith("No syntax errors"):
                continue
            m = re.search(r"^(?:PHP\s+)?(Parse error|Fatal error|Syntax error):\s*(.+?)\s+in\s+.+?\s+on\s+line\s+(\d+)", s, re.I)
            if m:
                errors.append((int(m.group(3)), f"PHP {m.group(1)}: {m.group(2)}"))
        return errors
    except Exception:
        return None


class _HTMLChecker(HTMLParser):
    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"
    }

    def __init__(self):
        super().__init__()
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t not in self.VOID_TAGS:
            self.stack.append((t, self.getpos()[0]))

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in self.VOID_TAGS:
            return
        if not self.stack:
            self.errors.append((self.getpos()[0], f"Unexpected closing tag </{t}>"))
            return
        last_tag, _ = self.stack[-1]
        if last_tag == t:
            self.stack.pop()
        else:
            self.errors.append((self.getpos()[0], f"Mismatched closing tag </{t}>, expected </{last_tag}>"))


def _strip_php_blocks_preserve_lines(text):
    def replacer(match):
        block = match.group(0)
        return "".join("\n" if ch == "\n" else " " for ch in block)
    return re.sub(r"<\?(?:php|=).*?(?:\?>|$)", replacer, text, flags=re.S)


def _extract_php_only_preserve_lines(text):
    out = []
    pos = 0
    for m in re.finditer(r"<\?(?:php|=)(.*?)(?:\?>|$)", text, flags=re.S):
        outside = text[pos:m.start()]
        out.append("".join("\n" if ch == "\n" else " " for ch in outside))
        open_len = m.start(1) - m.start(0)
        out.append(" " * open_len)
        out.append(m.group(1))
        tail_len = m.end(0) - m.end(1)
        out.append(" " * tail_len)
        pos = m.end(0)
    if pos < len(text):
        out.append("".join("\n" if ch == "\n" else " " for ch in text[pos:]))
    return "".join(out)


def _check_brackets(text):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    errors = []
    in_block_comment = False
    for line_no, line in enumerate(text.splitlines(), 1):
        in_str = None
        escaped = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            nxt = line[i + 1] if i + 1 < n else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 2
                    continue
                i += 1
                continue
            if escaped:
                escaped = False
                i += 1
                continue
            if ch == "\\" and in_str:
                escaped = True
                i += 1
                continue
            if in_str:
                if ch == in_str:
                    in_str = None
                i += 1
                continue
            if ch == "/" and nxt == "*":
                in_block_comment = True
                i += 2
                continue
            if (ch == "/" and nxt == "/") or ch == "#":
                break
            if ch in ("'", '"'):
                in_str = ch
                i += 1
                continue
            if ch in "([{":
                stack.append((ch, line_no))
            elif ch in ")]}":
                if not stack or stack[-1][0] != pairs[ch]:
                    errors.append((line_no, f"Unmatched '{ch}'"))
                else:
                    stack.pop()
            i += 1
    if in_block_comment:
        errors.append((max(1, len(text.splitlines())), "Unclosed block comment '/*'"))
    for ch, line_no in stack:
        errors.append((line_no, f"Unclosed '{ch}'"))
    return errors


def _check_php_blocks_and_rules(php_text):
    errors = []
    block_pairs = [
        ("if", "endif"),
        ("while", "endwhile"),
        ("for", "endfor"),
        ("foreach", "endforeach"),
        ("switch", "endswitch"),
    ]
    stacks = {open_kw: [] for open_kw, _ in block_pairs}
    lines = php_text.splitlines()

    for line_no, line in enumerate(lines, 1):
        code_part = re.sub(r"(#|//).*$", "", line).strip()
        if not code_part:
            continue

        if re.search(r"\$\d+[A-Za-z_]*", code_part):
            errors.append((line_no, "PHP: Variable names cannot start with a number"))

        for open_kw, close_kw in block_pairs:
            if re.search(rf"\b{open_kw}\s*\(.*\)\s*:\s*$", code_part):
                stacks[open_kw].append(line_no)
            if re.search(rf"\b{close_kw}\s*;", code_part):
                if stacks[open_kw]:
                    stacks[open_kw].pop()
                else:
                    errors.append((line_no, f"PHP: Unexpected '{close_kw};' without matching '{open_kw} (...):'"))

        if re.match(r"^(?:echo|print|return|require|require_once|include|include_once|break|continue|throw|unset)\b", code_part):
            if not code_part.endswith((";", "{", "}", ":", ",", ".", "(", "[", "&&", "||", "?", "=>")):
                next_line = lines[line_no].strip() if line_no < len(lines) else ""
                if not next_line.startswith((".", "->", "?->", "&&", "||", "?", ":", ")", "]", "?>")):
                    errors.append((line_no, "PHP: Possible missing ';' at end of statement"))

    for open_kw, close_kw in block_pairs:
        for ln in stacks[open_kw]:
            errors.append((ln, f"PHP: Unclosed '{open_kw} (...):' block (missing {close_kw};)"))

    return errors


def _strip_css_comments_preserve_lines(text):
    def repl(m):
        return "".join("\n" if ch == "\n" else " " for ch in m.group(0))
    return re.sub(r"/\*.*?\*/", repl, text, flags=re.S)


def _is_valid_css_token(tok):
    t = tok.strip().rstrip(",")
    if not t:
        return True
    if t.startswith("--"):
        return True
    if re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})", t):
        return True
    if (t.startswith('"') and t.endswith('"')) or (t.startswith("'") and t.endswith("'")):
        return True
    if re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)(%|[a-zA-Z]+)?", t):
        m = re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)([a-zA-Z%]+)?", t)
        unit = (m.group(1) or "").lower() if m else ""
        if unit == "" or unit in _CSS_VALID_UNITS:
            return True
        return False
    low = t.lower()
    if low in _CSS_KEYWORDS_AND_FUNCS:
        return True
    if "(" in low:
        fn_name = low.split("(", 1)[0].strip()
        if fn_name in _CSS_KEYWORDS_AND_FUNCS or fn_name.startswith("--"):
            return True
    return False


def lint_css(text):
    errors = list(_check_brackets(text))
    cleaned = _strip_css_comments_preserve_lines(text)
    depth = 0
    for line_no, raw_line in enumerate(cleaned.splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("@"):
            depth += raw_line.count("{") - raw_line.count("}")
            continue
        if "{" in line and not line.endswith("{"):
            depth += raw_line.count("{") - raw_line.count("}")
            continue
        if line.endswith("{"):
            depth += raw_line.count("{") - raw_line.count("}")
            continue
        if "}" in line:
            depth += raw_line.count("{") - raw_line.count("}")
            line = line.replace("}", "").strip()
            if not line:
                continue
        if depth > 0 and ":" in line:
            prop_part, val_part = line.split(":", 1)
            prop = prop_part.strip().lower()
            if not re.fullmatch(r"--[a-zA-Z0-9_-]+|[a-zA-Z-]+", prop):
                errors.append((line_no, f"CSS: Invalid property name '{prop_part.strip()}'"))
                continue
            if not prop.startswith("--") and prop not in _CSS_KNOWN_PROPERTIES:
                errors.append((line_no, f"CSS: Unknown property '{prop}'"))
            if val_part.count(";") > 1 or (";" in val_part and not val_part.rstrip().endswith(";")):
                errors.append((line_no, "CSS: Check semicolon placement between declarations"))
            val_clean = val_part.replace("!important", "").strip().rstrip(";").strip()
            if not val_clean:
                errors.append((line_no, f"CSS: Missing value for '{prop}'"))
                continue
            tokens = []
            buf = []
            paren = 0
            for ch in val_clean:
                if ch == "(":
                    paren += 1
                    buf.append(ch)
                elif ch == ")":
                    paren = max(0, paren - 1)
                    buf.append(ch)
                elif ch.isspace() and paren == 0:
                    if buf:
                        tokens.append("".join(buf))
                        buf = []
                else:
                    buf.append(ch)
            if buf:
                tokens.append("".join(buf))
            for tok in tokens:
                if not _is_valid_css_token(tok):
                    errors.append((line_no, f"CSS: Invalid value '{tok}' for '{prop}'"))
    return errors


def _extract_embedded_blocks(text, tag_name):
    blocks = []
    for m in re.finditer(rf"<{tag_name}\b[^>]*>(.*?)</{tag_name}>", text, flags=re.S | re.I):
        start_line = text[:m.start(1)].count("\n")
        blocks.append((start_line, m.group(1)))
    return blocks


def lint_python(text):
    errors = []
    try:
        ast.parse(text)
    except SyntaxError as e:
        errors.append((e.lineno or 1, f"Python SyntaxError: {e.msg}"))
    return errors


def lint_json(text):
    errors = []
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        errors.append((e.lineno or 1, f"JSON Error: {e.msg}"))
    return errors


def lint_markup(text):
    errors = []
    cleaned = _strip_php_blocks_preserve_lines(text)
    parser = _HTMLChecker()
    try:
        parser.feed(cleaned)
        errors.extend(parser.errors)
        for tag, line_no in parser.stack:
            errors.append((line_no, f"Unclosed tag <{tag}>"))
    except Exception as e:
        errors.append((1, f"Markup Error: {e}"))
    return errors


def lint_php(text):
    cli_errors = _run_php_cli_lint(text)
    if cli_errors is not None:
        return cli_errors

    php_only = _extract_php_only_preserve_lines(text)
    errors = []
    errors.extend(_check_brackets(php_only))
    errors.extend(_check_php_blocks_and_rules(php_only))
    return errors


def lint_c_like(text):
    return _check_brackets(text)


def _is_too_large_for_lint(text, neural_brain=None):
    if neural_brain is not None and hasattr(neural_brain, "is_large_text"):
        return bool(neural_brain.is_large_text(text))
    return len(text) > MAX_LINT_CHARS or text.count("\n") >= MAX_LINT_LINES


def check_errors(text, lang, neural_brain=None, file_path=None, editor_key=None):
    lang = (lang or "plain").lower()
    if not text or not text.strip():
        if neural_brain is not None and editor_key is not None and hasattr(neural_brain, "cache_editor_errors"):
            neural_brain.cache_editor_errors(editor_key, [], lang=lang, file_path=file_path, text="")
        return []

    if _is_too_large_for_lint(text, neural_brain=neural_brain):
        if neural_brain is not None and editor_key is not None and hasattr(neural_brain, "cache_editor_errors"):
            neural_brain.cache_editor_errors(editor_key, [], lang=lang, file_path=file_path, text=text)
        return []

    if neural_brain is not None and hasattr(neural_brain, "detect_active_error_packages"):
        active_packages = neural_brain.detect_active_error_packages(
            text, lang, file_path=file_path, editor_key=editor_key
        )
    else:
        active_packages = [lang] if lang != "plain" else []

    errors = []

    if "php" in active_packages:
        errors.extend(lint_php(text))

    if "python" in active_packages:
        errors.extend(lint_python(text))

    if "json" in active_packages:
        errors.extend(lint_json(text))

    if "html" in active_packages:
        errors.extend(lint_markup(text))

    if "css" in active_packages:
        if lang == "css":
            errors.extend(lint_css(text))
        else:
            for offset, block in _extract_embedded_blocks(text, "style"):
                for ln, msg in lint_css(block):
                    errors.append((ln + offset, msg))

    if "javascript" in active_packages:
        if lang == "javascript":
            errors.extend(lint_c_like(text))
        else:
            for offset, block in _extract_embedded_blocks(text, "script"):
                for ln, msg in lint_c_like(block):
                    errors.append((ln + offset, msg))

    if "cpp" in active_packages:
        errors.extend(lint_c_like(text))

    if neural_brain is not None:
        errors.extend(
            neural_brain.detect_anomalies(
                lang, text, active_packages=active_packages, file_path=file_path, editor_key=editor_key
            )
        )

    seen = set()
    unique = []
    for item in sorted(errors, key=lambda x: (x[0], x[1])):
        if item not in seen:
            seen.add(item)
            unique.append(item)

    if neural_brain is not None and editor_key is not None and hasattr(neural_brain, "cache_editor_errors"):
        neural_brain.cache_editor_errors(editor_key, unique, lang=lang, file_path=file_path, text=text)

    return unique