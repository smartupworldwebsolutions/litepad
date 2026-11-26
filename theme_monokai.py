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

SUPPORTED_LANGUAGES = [
    "plain", "php", "html", "css", "javascript", "python",
    "json", "sql", "xml", "markdown", "yaml", "cpp"
]

LANG_TO_LEXER = {
    "php": QsciLexerHTML,
    "html": QsciLexerHTML,
    "css": QsciLexerCSS,
    "javascript": QsciLexerJavaScript,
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
        "OtherInTag": FG,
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


def get_editor_font(size=10):
    font = QFont("Consolas", size)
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
    base_font = get_editor_font(10)
    italic_font = get_editor_font(10)
    italic_font.setItalic(True)

    lexer.setDefaultFont(base_font)
    lexer.setDefaultPaper(BG)
    lexer.setDefaultColor(FG)
    for style in range(256):
        lexer.setPaper(BG, style)
        lexer.setFont(base_font, style)
        lexer.setColor(FG, style)

    color_map = STYLE_COLORS.get(lexer_cls, {})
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
