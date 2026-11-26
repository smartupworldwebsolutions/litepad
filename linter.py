import ast
import json
import re
from html.parser import HTMLParser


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
    return re.sub(r"<\?(?:php|=).*?\?>", replacer, text, flags=re.S)


def _check_brackets(text):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    errors = []
    for line_no, line in enumerate(text.splitlines(), 1):
        in_str = None
        escaped = False
        for ch in line:
            if escaped:
                escaped = False
                continue
            if ch == "\\" and in_str:
                escaped = True
                continue
            if ch in ("'", '"'):
                if in_str == ch:
                    in_str = None
                elif in_str is None:
                    in_str = ch
                continue
            if in_str:
                continue
            if ch in "([{":
                stack.append((ch, line_no))
            elif ch in ")]}":
                if not stack or stack[-1][0] != pairs[ch]:
                    errors.append((line_no, f"Unmatched '{ch}'"))
                else:
                    stack.pop()
    for ch, line_no in stack:
        errors.append((line_no, f"Unclosed '{ch}'"))
    return errors


def _check_php_blocks(text):
    errors = []
    if_stack = []
    while_stack = []
    for line_no, line in enumerate(text.splitlines(), 1):
        code_part = re.sub(r"(#|//).*$", "", line).strip()
        if re.search(r"\bif\s*\(.*\)\s*:", code_part):
            if_stack.append(line_no)
        if re.search(r"\bendif\s*;", code_part):
            if if_stack:
                if_stack.pop()
            else:
                errors.append((line_no, "Unexpected 'endif;' without matching 'if (...):'"))
        if re.search(r"\bwhile\s*\(.*\)\s*:", code_part):
            while_stack.append(line_no)
        if re.search(r"\bendwhile\s*;", code_part):
            if while_stack:
                while_stack.pop()
            else:
                errors.append((line_no, "Unexpected 'endwhile;' without matching 'while (...):'"))

    for ln in if_stack:
        errors.append((ln, "Unclosed PHP 'if (...):' block (missing endif;)"))
    for ln in while_stack:
        errors.append((ln, "Unclosed PHP 'while (...):' block (missing endwhile;)"))
    return errors


def check_errors(text, lang, neural_brain=None):
    lang = (lang or "plain").lower()
    errors = []
    if not text.strip():
        return errors

    if lang == "python":
        try:
            ast.parse(text)
        except SyntaxError as e:
            errors.append((e.lineno or 1, f"Python SyntaxError: {e.msg}"))
    elif lang == "json":
        try:
            json.loads(text)
        except json.JSONDecodeError as e:
            errors.append((e.lineno or 1, f"JSON Error: {e.msg}"))
    elif lang in ("html", "xml"):
        parser = _HTMLChecker()
        try:
            parser.feed(text)
            errors.extend(parser.errors)
            for tag, line_no in parser.stack:
                errors.append((line_no, f"Unclosed tag <{tag}>"))
        except Exception as e:
            errors.append((1, f"Markup Error: {e}"))
    elif lang == "php":
        php_only = []
        for line in text.splitlines():
            blocks = re.findall(r"<\?(?:php|=)(.*?)(?:\?>|$)", line)
            php_only.append(" ".join(blocks))
        errors.extend(_check_brackets("\n".join(php_only)))
        errors.extend(_check_php_blocks(text))

        cleaned_html = _strip_php_blocks_preserve_lines(text)
        parser = _HTMLChecker()
        try:
            parser.feed(cleaned_html)
            errors.extend(parser.errors)
            for tag, line_no in parser.stack:
                errors.append((line_no, f"Unclosed HTML tag <{tag}>"))
        except Exception:
            pass
    elif lang in ("javascript", "css", "cpp"):
        errors.extend(_check_brackets(text))

    if neural_brain is not None:
        errors.extend(neural_brain.detect_anomalies(lang, text))

    seen = set()
    unique = []
    for item in errors:
        if item not in seen:
            seen.add(item)
            unique.append(item)
    return unique
