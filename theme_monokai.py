from PyQt6.QtGui import QColor, QFont
from PyQt6.Qsci import (
    QsciLexerCPP,
    QsciLexerCSS,
    QsciLexerHTML,
    QsciLexerJavaScript,
    QsciLexerJSON,
    QsciLexerMarkdown,
    QsciLexerPython,
    QsciLexerSQL,
    QsciLexerXML,
    QsciLexerYAML,
)

BG = QColor("#272822")
FG = QColor("#F8F8F2")
PINK = QColor("#F92672")
GREEN = QColor("#A6E22E")
YELLOW = QColor("#E6DB74")
CYAN = QColor("#66D9EF")
PURPLE = QColor("#AE81FF")
ORANGE = QColor("#FD971F")
COMMENT = QColor("#75715E")

# The stock QScintilla HTML lexer only knows HTML 4 tags. For any other tag (footer,
# section, header, nav, main, svg ...) it paints the WHOLE tag red, attributes and values
# included. These lists teach it HTML5 + SVG + common media/form tags.
HTML5_TAGS = (
    "a abbr acronym address applet area article aside audio b base basefont bdi bdo big "
    "blockquote body br button canvas caption center cite code col colgroup data datalist dd del "
    "details dfn dialog dir div dl dt em embed fieldset figcaption figure font footer form frame "
    "frameset h1 h2 h3 h4 h5 h6 head header hgroup hr html i iframe img input ins kbd label legend "
    "li link main map mark menu meta meter nav noframes noscript object ol optgroup option output p "
    "param picture pre progress q rp rt ruby s samp script section select slot small source span "
    "strike strong style sub summary sup table tbody td template textarea tfoot th thead time title "
    "tr track tt u ul var video wbr "
    "svg g path circle rect line polyline polygon ellipse text tspan defs use symbol image "
    "linearGradient radialGradient stop clipPath mask pattern filter foreignObject marker "
    "math"
)


class MonokaiHTMLLexer(QsciLexerHTML):
    def keywords(self, kwset):
        if kwset == 1:
            return HTML5_TAGS
        return super().keywords(kwset)


# Sublime Monokai draws these in italic cyan (storage), not pink like other keywords.
JS_STORAGE_WORDS = {"function", "var", "let", "const", "class"}


class MonokaiJavaScriptLexer(QsciLexerJavaScript):
    def keywords(self, kwset):
        if kwset == 1:
            base = super().keywords(1) or ""
            words = (base + " async await of yield static get set from as null undefined true false").split()
            return " ".join(w for w in words if w not in JS_STORAGE_WORDS)
        if kwset == 2:
            return (" ".join(sorted(JS_STORAGE_WORDS)) + " console document window Math JSON Object Array String Number Boolean Date RegExp "
                    "Promise Map Set Symbol Error localStorage sessionStorage navigator location "
                    "fetch setTimeout setInterval parseInt parseFloat this self globalThis require module exports")
        return super().keywords(kwset)


SUPPORTED_LANGUAGES = [
    "plain", "php", "html", "css", "javascript", "python",
    "json", "sql", "xml", "markdown", "yaml", "cpp"
]

LANG_TO_LEXER = {
    "php": MonokaiHTMLLexer,
    "html": MonokaiHTMLLexer,
    "css": QsciLexerCSS,
    "javascript": MonokaiJavaScriptLexer,
    "python": QsciLexerPython,
    "json": QsciLexerJSON,
    "sql": QsciLexerSQL,
    "xml": QsciLexerXML,
    "markdown": QsciLexerMarkdown,
    "yaml": QsciLexerYAML,
    "cpp": QsciLexerCPP,
}

STYLE_COLORS = {
    QsciLexerHTML: {
        "Default": FG,
        "Tag": PINK,
        "UnknownTag": PINK,
        "Attribute": GREEN,
        "UnknownAttribute": GREEN,
        "HTMLNumber": PURPLE,
        "HTMLDoubleQuotedString": YELLOW,
        "HTMLSingleQuotedString": YELLOW,
        "OtherInTag": PINK,
        "HTMLValue": YELLOW,
        "JavaScriptRegex": YELLOW,
        "JavaScriptUnclosedString": PINK,
        "PHPDefault": FG,
        "HTMLComment": COMMENT,
        "Entity": PURPLE,
        "XMLTagEnd": PINK,
        "XMLStart": PINK,
        "XMLEnd": PINK,
        "PHPStart": PINK,
        "PHPDefault": FG,
        "PHPDoubleQuotedString": YELLOW,
        "PHPSingleQuotedString": YELLOW,
        "PHPKeyword": PINK,
        "PHPNumber": PURPLE,
        "PHPVariable": FG,
        "PHPComment": COMMENT,
        "PHPCommentLine": COMMENT,
        "PHPDoubleQuotedVariable": ORANGE,
        "PHPComplexVariable": ORANGE,
        "PHPOperator": PINK,
        "JavaScriptDefault": FG,
        "JavaScriptComment": COMMENT,
        "JavaScriptCommentLine": COMMENT,
        "JavaScriptCommentDoc": COMMENT,
        "JavaScriptNumber": PURPLE,
        "JavaScriptWord": CYAN,
        "JavaScriptKeyword": PINK,
        "JavaScriptDoubleQuotedString": YELLOW,
        "JavaScriptSingleQuotedString": YELLOW,
        "JavaScriptSymbol": PINK,
        "CSSDefault": FG,
        "CSSTag": PINK,
        "CSSClassSelector": GREEN,
        "CSSIDSelector": GREEN,
        "CSSPseudoClass": GREEN,
        "CSSAttribute": CYAN,
        "CSS1Property": CYAN,
        "CSS2Property": CYAN,
        "CSS3Property": CYAN,
        "CSSValue": PURPLE,
        "CSSComment": COMMENT,
        "CSSDoubleQuotedString": YELLOW,
        "CSSSingleQuotedString": YELLOW,
        "CSSOperator": PINK,
    },
    QsciLexerPython: {
        "Default": FG,
        "Comment": COMMENT,
        "CommentBlock": COMMENT,
        "Number": PURPLE,
        "DoubleQuotedString": YELLOW,
        "SingleQuotedString": YELLOW,
        "TripleSingleQuotedString": YELLOW,
        "TripleDoubleQuotedString": YELLOW,
        "Keyword": PINK,
        "ClassName": GREEN,
        "FunctionMethodName": GREEN,
        "Operator": PINK,
        "Identifier": FG,
        "Decorator": GREEN,
        "HighlightedIdentifier": CYAN,
    },
    QsciLexerJavaScript: {
        "Default": FG,
        "Comment": COMMENT,
        "CommentLine": COMMENT,
        "CommentDoc": COMMENT,
        "Number": PURPLE,
        "Keyword": PINK,
        "KeywordSet2": CYAN,
        "DoubleQuotedString": YELLOW,
        "SingleQuotedString": YELLOW,
        "Operator": PINK,
        "Identifier": FG,
        "Regex": YELLOW,
    },
    QsciLexerCSS: {
        "Default": FG,
        "Tag": PINK,
        "ClassSelector": GREEN,
        "IDSelector": GREEN,
        "PseudoClass": GREEN,
        "PseudoElement": GREEN,
        "Attribute": CYAN,
        "CSS1Property": CYAN,
        "CSS2Property": CYAN,
        "CSS3Property": CYAN,
        "Value": PURPLE,
        "Comment": COMMENT,
        "DoubleQuotedString": YELLOW,
        "SingleQuotedString": YELLOW,
        "Operator": PINK,
        "Important": PINK,
        "AtRule": PINK,
    },
    QsciLexerJSON: {
        "Default": FG,
        "Number": PURPLE,
        "String": YELLOW,
        "UnclosedString": PINK,
        "Property": CYAN,
        "EscapeSequence": PURPLE,
        "Keyword": PINK,
        "Operator": FG,
        "CommentLine": COMMENT,
        "CommentBlock": COMMENT,
    },
    QsciLexerSQL: {
        "Default": FG,
        "Comment": COMMENT,
        "CommentLine": COMMENT,
        "Number": PURPLE,
        "Keyword": PINK,
        "KeywordSet5": CYAN,
        "DoubleQuotedString": YELLOW,
        "SingleQuotedString": YELLOW,
        "Operator": PINK,
        "Identifier": FG,
    },
    QsciLexerXML: {
        "Default": FG,
        "Tag": PINK,
        "UnknownTag": PINK,
        "Attribute": GREEN,
        "UnknownAttribute": GREEN,
        "HTMLDoubleQuotedString": YELLOW,
        "HTMLSingleQuotedString": YELLOW,
        "HTMLComment": COMMENT,
        "Entity": PURPLE,
        "XMLTagEnd": PINK,
        "XMLStart": PINK,
        "XMLEnd": PINK,
    },
    QsciLexerMarkdown: {
        "Default": FG,
        "Header1": PINK,
        "Header2": PINK,
        "Header3": GREEN,
        "Header4": GREEN,
        "StrongEmphasisAsterisks": ORANGE,
        "StrongEmphasisUnderscores": ORANGE,
        "EmphasisAsterisks": YELLOW,
        "EmphasisUnderscores": YELLOW,
        "CodeBlock": CYAN,
        "CodeBackticks": CYAN,
        "Link": CYAN,
        "BlockQuote": COMMENT,
    },
    QsciLexerYAML: {
        "Default": FG,
        "Comment": COMMENT,
        "Identifier": PINK,
        "Keyword": PURPLE,
        "Number": PURPLE,
        "Text": YELLOW,
        "Operator": PINK,
    },
    QsciLexerCPP: {
        "Default": FG,
        "Comment": COMMENT,
        "CommentLine": COMMENT,
        "CommentDoc": COMMENT,
        "Number": PURPLE,
        "Keyword": PINK,
        "KeywordSet2": CYAN,
        "DoubleQuotedString": YELLOW,
        "SingleQuotedString": YELLOW,
        "PreProcessor": PINK,
        "Operator": PINK,
        "Identifier": FG,
    },
}

ITALIC_STYLES = {
    "HTMLComment", "PHPComment", "PHPCommentLine", "Attribute", "UnknownAttribute",
    "Comment", "CommentBlock", "CommentLine", "CommentDoc", "KeywordSet2",
    "JavaScriptComment", "JavaScriptCommentLine", "JavaScriptCommentDoc",
    "CSSComment", "CSSAttribute",
}


_FONT_SIZE = 10


def set_editor_font_size(size):
    """Font size used for every new lexer (Preferences > font_size)."""
    global _FONT_SIZE
    try:
        _FONT_SIZE = max(6, min(48, int(size)))
    except (TypeError, ValueError):
        _FONT_SIZE = 10


def get_editor_font(size=None):
    font = QFont("Consolas", _FONT_SIZE if size is None else size)
    font.setFixedPitch(True)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    return font


def detect_language_from_content(text, file_path=None):
    if file_path:
        ext = file_path.rsplit(".", 1)[-1].lower() if "." in file_path else ""
        ext_map = {
            "php": "php", "html": "html", "htm": "html", "css": "css",
            "js": "javascript", "ts": "javascript", "jsx": "javascript", "tsx": "javascript",
            "py": "python", "json": "json", "sql": "sql", "xml": "xml",
            "md": "markdown", "yml": "yaml", "yaml": "yaml",
            "c": "cpp", "cpp": "cpp", "h": "cpp", "cs": "cpp", "java": "cpp",
        }
        if ext in ext_map:
            return ext_map[ext]

    sample = text.strip()[:2500]
    if not sample:
        return "plain"
    if "<?php" in sample or "<?=" in sample:
        return "php"
    if (sample.startswith("{") or sample.startswith("[")) and '"' in sample and ":" in sample:
        return "json"
    if any(tok in sample.lower() for tok in ("<!doctype", "<html", "<div", "<main", "<body", "<section", "<article", "<header")):
        return "html"
    if any(tok in sample for tok in ("def ", "import ", "from ", "elif ", "if __name__")):
        return "python"
    if any(tok in sample for tok in ("function ", "const ", "let ", "console.log", "=>", "document.")):
        return "javascript"
    if any(tok in sample.upper() for tok in ("SELECT ", "INSERT INTO ", "CREATE TABLE ", "UPDATE ", "DELETE FROM ")):
        return "sql"
    if "{" in sample and ":" in sample and ";" in sample:
        return "css"
    return "plain"


def build_monokai_lexer(lang, parent):
    lexer_cls = LANG_TO_LEXER.get(lang)
    if not lexer_cls:
        return None
    lexer = lexer_cls(parent)
    for setter, val in (("setFoldCompact", False), ("setFoldPreprocessor", True),
                        ("setFoldComments", True), ("setFoldScriptComments", True)):
        fn = getattr(lexer, setter, None)
        if fn:
            try:
                fn(val)
            except TypeError:
                pass
    base_font = get_editor_font()
    italic_font = get_editor_font()
    italic_font.setItalic(True)

    lexer.setDefaultFont(base_font)
    lexer.setDefaultPaper(BG)
    lexer.setDefaultColor(FG)
    for style in range(256):
        lexer.setPaper(BG, style)
        lexer.setFont(base_font, style)
        lexer.setColor(FG, style)

    color_map = {}
    for base_cls, cmap in STYLE_COLORS.items():
        if issubclass(lexer_cls, base_cls):
            color_map = cmap
            break
    for attr_name, color in color_map.items():
        style_id = getattr(lexer_cls, attr_name, None)
        if isinstance(style_id, int):
            lexer.setColor(color, style_id)
            if attr_name in ITALIC_STYLES:
                lexer.setFont(italic_font, style_id)
    for st in range(256):
        lexer.setPaper(BG, st)
        if st == 126:
            lexer.setColor(ORANGE, st)
            lexer.setFont(base_font, st)
    return lexer

def fix_monokai_php_styles(editor):
    bg_hex = "#272822"
    fg_hex = "#FD971F"
    bg_bgr = 0x222827
    fg_bgr = 0x1F97FD
    lex = editor.lexer()
    for st in (126, 127):
        if lex is not None:
            lex.setPaper(editor.paper(), st)
        editor.SendScintilla(2052, st, bg_bgr)
        editor.SendScintilla(2051, st, fg_bgr)
