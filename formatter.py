import json
import re

VOID_HTML = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr"
}


def _format_braces(text, indent_size=4):
    lines = text.splitlines()
    out = []
    level = 0
    for raw in lines:
        s = raw.strip()
        if not s:
            if out and out[-1] != "":
                out.append("")
            continue
        if s.startswith(("}", "]", ")")):
            level = max(0, level - 1)
        out.append((" " * (level * indent_size)) + s)
        opens = s.count("{") - s.count("}")
        if opens > 0 and not s.startswith("}"):
            level += opens
        elif s.endswith("{") and opens == 0:
            level += 1
    return "\n".join(out).rstrip() + "\n"


def _format_css(text, indent_size=4):
    # Expand single-line CSS rules cleanly
    text = re.sub(r"\s*\{\s*", " {\n", text)
    text = re.sub(r";\s*(?=\S)", ";\n", text)
    text = re.sub(r"\s*\}\s*", "\n}\n", text)
    return _format_braces(text, indent_size=indent_size)


def _format_html(text, indent_size=2):
    tokens = re.split(r"(<[^>]+>)", text)
    out = []
    level = 0
    for tok in tokens:
        s = tok.strip()
        if not s:
            continue
        if s.startswith("</"):
            level = max(0, level - 1)
            out.append((" " * (level * indent_size)) + s)
        elif s.startswith("<") and not s.startswith(("<!", "<?")) and not s.endswith("/>"):
            tag_m = re.findall(r"^<([A-Za-z0-9\-]+)", s)
            out.append((" " * (level * indent_size)) + s)
            if tag_m and tag_m[0].lower() not in VOID_HTML:
                level += 1
        else:
            out.append((" " * (level * indent_size)) + s)
    return "\n".join(out).rstrip() + "\n"


def _format_php(text, indent_size=4):
    lines = text.splitlines()
    out = []
    level = 0
    for raw in lines:
        s = raw.strip()
        if not s:
            if out and out[-1] != "":
                out.append("")
            continue

        # Decrease indent before closing blocks/tags
        dec_before = (
            s.startswith(("}", "</"))
            or re.match(r"^(endif|endwhile|endforeach|endfor|else|elseif)\b", s)
        )
        if dec_before:
            level = max(0, level - 1)

        out.append((" " * (level * indent_size)) + s)

        # Increase indent after opening blocks/tags
        inc_after = False
        if re.match(r"^(if|while|foreach|for|else|elseif)\b.*:\s*$", s):
            inc_after = True
        elif s.endswith("{"):
            inc_after = True
        elif s.startswith("<") and not s.startswith(("</", "<!", "<?")) and not s.endswith("/>"):
            tag_m = re.findall(r"^<([A-Za-z0-9\-]+)", s)
            if tag_m:
                tag = tag_m[0].lower()
                if tag not in VOID_HTML and f"</{tag}>" not in s.lower():
                    inc_after = True

        if inc_after:
            level += 1

    return "\n".join(out).rstrip() + "\n"


def _format_python(text):
    lines = [line.replace("\t", "    ").rstrip() for line in text.splitlines()]
    return "\n".join(lines).rstrip() + "\n"


def _format_sql(text):
    keywords = [
        "SELECT", "FROM", "WHERE", "INNER JOIN", "LEFT JOIN", "RIGHT JOIN",
        "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "INSERT INTO", "VALUES",
        "UPDATE", "SET", "DELETE FROM", "CREATE TABLE"
    ]
    formatted = " ".join(text.split())
    for kw in keywords:
        formatted = re.sub(rf"\b{kw}\b", f"\n{kw}", formatted, flags=re.I)
    lines = [ln.strip() for ln in formatted.splitlines() if ln.strip()]
    return "\n".join(lines) + "\n"


def format_code(text, lang):
    lang = (lang or "plain").lower()
    if lang == "json":
        return json.dumps(json.loads(text), indent=4) + "\n"
    if lang in ("html", "xml"):
        return _format_html(text, indent_size=2)
    if lang == "php":
        return _format_php(text, indent_size=4)
    if lang == "css":
        return _format_css(text, indent_size=4)
    if lang in ("javascript", "cpp"):
        return _format_braces(text, indent_size=4)
    if lang == "python":
        return _format_python(text)
    if lang == "sql":
        return _format_sql(text)
    return "\n".join(line.rstrip() for line in text.splitlines()).rstrip() + "\n"
