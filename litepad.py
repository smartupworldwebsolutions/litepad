import json
import os
import re
import sys
from PyQt6.QtCore import Qt, QEvent, QPoint, QTimer, QEasingCurve, QVariantAnimation, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from PyQt6.Qsci import QsciScintilla

from neural_engine import NeuralCodeBrain, tokenize_code
from linter import check_errors
from formatter import format_code
from plugin_loader import load_plugins
from theme_monokai import SUPPORTED_LANGUAGES, build_monokai_lexer, detect_language_from_content, get_editor_font, set_editor_font_size
from buffer_index import ProjectIndexer, fuzzy_score
from sidebar_widget import SidebarWidget
from settings_dialog import PreferencesDialog
from minimap import CodeMinimap
from storage import atomic_write_json, user_data_dir
import tag_match
from git_gutter import compute_git_diff_markers
from project_search import ProjectSearchPanel
from image_editor import ImageEditorContainer, is_image_file
from image_menus import ImageMenus

__version__ = "1.1.0"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = user_data_dir()

KEYBINDINGS_FILE = os.path.join(DATA_DIR, "keybindings.json")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")
SESSION_FILE = os.path.join(DATA_DIR, "session.json")
PACKAGES_DIR = os.path.join(BASE_DIR, "Packages")

for _legacy_name, _target_path in (
    ("keybindings.json", KEYBINDINGS_FILE),
    ("settings.json", SETTINGS_FILE),
    ("session.json", SESSION_FILE),
):
    _legacy_path = os.path.join(BASE_DIR, _legacy_name)
    if not os.path.exists(_target_path) and os.path.isfile(_legacy_path):
        try:
            with open(_legacy_path, "rb") as _src, open(_target_path, "wb") as _dst:
                _dst.write(_src.read())
        except OSError:
            pass

SCI_SETMARGINLEFT = 2155
SCI_SETMOUSEDWELLTIME = 2264
DEFINITION_HOVER_MS = 450
MAX_POPUP_DEFINITIONS = 8
SCI_SETMARGINRIGHT = 2157
SCI_SETMULTIPLESELECTION = 2563
SCI_SETADDITIONALSELECTIONTYPING = 2565
SCI_SETMULTIPASTE = 2614
SCI_GETSELECTIONS = 2570
SCI_GETSELECTIONNEND = 2580
SCI_ADDSELECTION = 2573

FILE_FILTERS = (
    "All Files (*.*);;"
    "PHP Files (*.php);;"
    "HTML Files (*.html *.htm);;"
    "CSS Files (*.css);;"
    "JavaScript / TypeScript (*.js *.ts *.jsx *.tsx);;"
    "Python Files (*.py);;"
    "JSON Files (*.json);;"
    "SQL Files (*.sql);;"
    "XML Files (*.xml);;"
    "Markdown Files (*.md);;"
    "YAML Files (*.yml *.yaml);;"
    "C / C++ / C# / Java (*.c *.cpp *.h *.cs *.java);;"
    "Plain Text (*.txt)"
)

DEFAULT_SETTINGS = {
    "font_size": 10,
    "tab_width": 4,
    "use_spaces": True,
    "word_wrap": False,
    "show_line_numbers": True,
    "indent_guides": True,
    "show_minimap": True,
    "rulers": [],
}

DEFAULT_HOTKEYS = {
    "font_increase": "Ctrl+=",
    "font_decrease": "Ctrl+-",
    "new_file": "Ctrl+N",
    "open_file": "Ctrl+O",
    "open_folder": "Ctrl+Shift+O",
    "reopen_closed": "Ctrl+Shift+T",
    "save_file": "Ctrl+S",
    "save_as": "Ctrl+Shift+S",
    "close_tab": "Ctrl+W",
    "undo": "Ctrl+Z",
    "redo": "Ctrl+Shift+Z",
    "duplicate_line": "Ctrl+D",
    "delete_line": "Ctrl+Shift+K",
    "move_line_up": "Ctrl+Shift+Up",
    "move_line_down": "Ctrl+Shift+Down",
    "select_line": "Ctrl+L",
    "join_lines": "Ctrl+J",
    "toggle_comment": "Ctrl+/",
    "toggle_block_comment": "Ctrl+Shift+/",
    "format_code": "Ctrl+Alt+F",
    "find_replace": "Ctrl+F",
    "find_in_files": "Ctrl+Shift+F",
    "select_next": "Ctrl+Shift+D",
    "neural_complete": "Ctrl+Space",
    "goto_anything": "Ctrl+P",
    "goto_symbol": "Ctrl+R",
    "goto_definition": "F12",
    "command_palette": "Ctrl+Shift+P",
    "toggle_sidebar": "Ctrl+K, Ctrl+B",
    "toggle_minimap": "Ctrl+Alt+M",
    "goto_line": "Ctrl+G",
    "insert_line_after": "Ctrl+Return",
    "insert_line_before": "Ctrl+Shift+Return",
    "sort_lines": "F9",
    "upper_case": "Ctrl+K, Ctrl+U",
    "lower_case": "Ctrl+K, Ctrl+L",
    "jump_bracket": "Ctrl+M",
    "toggle_bookmark": "Ctrl+F2",
    "next_bookmark": "F2",
    "prev_bookmark": "Shift+F2",
    "fold": "Ctrl+Shift+[",
    "unfold": "Ctrl+Shift+]",
    "unfold_all": "Ctrl+K, Ctrl+J",
    "indent": "Ctrl+]",
    "unindent": "Ctrl+[",
    "find_next": "F3",
    "find_prev": "Shift+F3",
    "next_tab": "Ctrl+PgDown",
    "prev_tab": "Ctrl+PgUp",
    "toggle_wrap": "Alt+Z",
    "toggle_fullscreen": "F11",
    "toggle_errors": "Ctrl+Shift+E",
    "layout_single": "Alt+Shift+1",
    "layout_cols_2": "Alt+Shift+2",
    "layout_cols_3": "Alt+Shift+3",
    "layout_grid_4": "Alt+Shift+5",
}


class QuickPalette(QDialog):
    """Unified Sublime Ctrl+P palette supporting file:line and @symbol operators."""

    def __init__(self, title, placeholder, items, on_select, symbols_provider=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(580, 390)
        self.items = items
        self.on_select = on_select
        self.symbols_provider = symbols_provider
        layout = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText(placeholder)
        self.list_widget = QListWidget()
        layout.addWidget(self.search)
        layout.addWidget(self.list_widget)
        self.search.textChanged.connect(self.filter_items)
        self.search.returnPressed.connect(self.run_current)
        self.list_widget.itemActivated.connect(self.run_item)
        self.filter_items("")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Up) and self.search.hasFocus():
            row = self.list_widget.currentRow()
            if event.key() == Qt.Key.Key_Down:
                row = min(self.list_widget.count() - 1, row + 1)
            else:
                row = max(0, row - 1)
            if self.list_widget.count() > 0:
                self.list_widget.setCurrentRow(row)
            event.accept()
            return
        super().keyPressEvent(event)

    def filter_items(self, text):
        self.list_widget.clear()
        raw = text.strip()

        if raw.startswith("@") and self.symbols_provider:
            sym_q = raw[1:]
            for name, ln in self.symbols_provider():
                sc = fuzzy_score(sym_q, name)
                if sc > 0:
                    item = QListWidgetItem(f"@{name}   (Line {ln})")
                    item.setData(Qt.ItemDataRole.UserRole, ("__CURRENT_LINE__", ln))
                    self.list_widget.addItem(item)
            if self.list_widget.count() > 0:
                self.list_widget.setCurrentRow(0)
            return

        if raw.startswith(":") and raw[1:].isdigit():
            ln = int(raw[1:])
            item = QListWidgetItem(f"Jump to Line {ln}")
            item.setData(Qt.ItemDataRole.UserRole, ("__CURRENT_LINE__", ln))
            self.list_widget.addItem(item)
            self.list_widget.setCurrentRow(0)
            return

        line_override = None
        file_q = raw
        if ":" in raw:
            parts = raw.rsplit(":", 1)
            if parts[1].isdigit():
                file_q = parts[0]
                line_override = int(parts[1])

        scored = []
        for label, payload in self.items:
            sc = fuzzy_score(file_q, label)
            if sc > 0:
                scored.append((sc, label, payload))
        scored.sort(key=lambda x: -x[0])
        for _, label, payload in scored[:60]:
            disp = f"{label}:{line_override}" if line_override else label
            item = QListWidgetItem(disp)
            item.setData(Qt.ItemDataRole.UserRole, (payload, line_override))
            self.list_widget.addItem(item)
        if self.list_widget.count() > 0:
            self.list_widget.setCurrentRow(0)

    def run_current(self):
        item = self.list_widget.currentItem()
        if item:
            self.run_item(item)

    def run_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        if self.on_select:
            self.on_select(data)


def fix_monokai_php_styles(editor):
    try:
        from theme_monokai import fix_monokai_php_styles as _impl
        if _impl is not fix_monokai_php_styles:
            _impl(editor)
            return
    except Exception:
        pass
    lex = editor.lexer()
    for st in (126, 127):
        if lex is not None:
            lex.setPaper(editor.paper(), st)
        editor.SendScintilla(2052, st, 0x222827)
        editor.SendScintilla(2051, st, 0x1F97FD)


class CodeEditor(QsciScintilla):
    ERROR_INDICATOR = 8
    ERROR_DOT_MARKER = 5    # red dot in the symbol margin
    ERROR_LINE_MARKER = 6   # faint red tint over the whole line
    MARKER_GIT_ADDED = 1
    MARKER_GIT_MODIFIED = 2
    MARKER_GIT_DELETED = 3

    def __init__(self, neural_brain, file_path=None):
        super().__init__()
        self.neural = neural_brain
        self.file_path = file_path
        self.current_lang = "plain"
        self.manual_lang = None
        self._file_encoding = "utf-8"
        self._eol_mode = QsciScintilla.EolMode.EolUnix
        self.setup_editor()
        if file_path:
            self.load_file(file_path)

    def setup_editor(self):
        font = get_editor_font()
        self.setFont(font)

        bg = QColor("#272822")
        fg = QColor("#F8F8F2")
        gutter_bg = QColor("#272822")
        gutter_fg = QColor("#8F908A")

        self.setPaper(bg)
        self.setColor(fg)
        self.setCaretForegroundColor(QColor("#F8F8F0"))
        self.setCaretLineVisible(True)
        self.setCaretLineBackgroundColor(QColor("#3E3D32"))
        self.setSelectionBackgroundColor(QColor("#49483E"))
        self.resetSelectionForegroundColor()
        self.SendScintilla(2478, 110)
        self.SendScintilla(2052, 126, int("272822", 16))
        self.SendScintilla(2051, 126, int("FD971F", 16))

        self.setIndentationsUseTabs(False)
        self.setTabWidth(4)
        self.setAutoIndent(True)
        self.setIndentationGuides(True)
        self.setIndentationGuidesForegroundColor(QColor("#3B3A32"))
        self.setIndentationGuidesBackgroundColor(bg)
        self.setBraceMatching(QsciScintilla.BraceMatch.NoBraceMatch)  # own matcher: only ()[]{}, never < > (see update_highlights)
        self.setMatchedBraceBackgroundColor(QColor("#3E3D32"))
        self.setMatchedBraceForegroundColor(QColor("#E6DB74"))
        self.setUnmatchedBraceBackgroundColor(QColor("#272822"))
        self.setUnmatchedBraceForegroundColor(QColor("#F92672"))
        self.setCaretWidth(1)
        self.setMarginsForegroundColor(QColor("#90908A"))
        self.setUtf8(True)

        # Margin 0: Line Numbers | Margin 1: Git Diff Gutter | Margin 2: Code Folding
        self.setMarginType(0, QsciScintilla.MarginType.NumberMargin)
        self.setMarginsFont(font)
        self.setMarginsBackgroundColor(gutter_bg)
        self.setMarginsForegroundColor(gutter_fg)

        self.setMarginType(1, QsciScintilla.MarginType.SymbolMargin)
        self.setMarginWidth(1, 10)
        self.markerDefine(QsciScintilla.MarkerSymbol.LeftRectangle, self.MARKER_GIT_ADDED)
        self.setMarkerBackgroundColor(QColor("#A6E22E"), self.MARKER_GIT_ADDED)
        self.setMarkerForegroundColor(QColor("#A6E22E"), self.MARKER_GIT_ADDED)

        self.markerDefine(QsciScintilla.MarkerSymbol.LeftRectangle, self.MARKER_GIT_MODIFIED)
        self.setMarkerBackgroundColor(QColor("#66D9EF"), self.MARKER_GIT_MODIFIED)
        self.setMarkerForegroundColor(QColor("#66D9EF"), self.MARKER_GIT_MODIFIED)

        self.markerDefine(QsciScintilla.MarkerSymbol.Circle, self.BOOKMARK_MARKER)
        self.setMarkerBackgroundColor(QColor("#66D9EF"), self.BOOKMARK_MARKER)
        self.setMarkerForegroundColor(QColor("#66D9EF"), self.BOOKMARK_MARKER)

        self.markerDefine(QsciScintilla.MarkerSymbol.Underline, self.MARKER_GIT_DELETED)
        self.setMarkerBackgroundColor(QColor("#F92672"), self.MARKER_GIT_DELETED)
        self.setMarkerForegroundColor(QColor("#F92672"), self.MARKER_GIT_DELETED)

        self.setMarginMarkerMask(
            1,
            (1 << self.MARKER_GIT_ADDED)
            | (1 << self.MARKER_GIT_MODIFIED)
            | (1 << self.MARKER_GIT_DELETED)
            | (1 << self.BOOKMARK_MARKER)
            | (1 << self.ERROR_DOT_MARKER),
        )
        # problems: red dot beside the line number + a very faint tint (no wavy underline)
        self.markerDefine(QsciScintilla.MarkerSymbol.Circle, self.ERROR_DOT_MARKER)
        self.setMarkerBackgroundColor(QColor("#F92672"), self.ERROR_DOT_MARKER)
        self.setMarkerForegroundColor(QColor("#F92672"), self.ERROR_DOT_MARKER)
        self.markerDefine(QsciScintilla.MarkerSymbol.Background, self.ERROR_LINE_MARKER)
        self.setMarkerBackgroundColor(QColor("#3A2A2E"), self.ERROR_LINE_MARKER)

        self.setFolding(QsciScintilla.FoldStyle.PlainFoldStyle, 2)
        self.setMarginWidth(2, 14)
        self.setFoldMarginColors(gutter_bg, gutter_bg)
        self.style_gutter()
        self.SendScintilla(SCI_SETMARGINLEFT, 0, 6)
        self.SendScintilla(SCI_SETMARGINRIGHT, 0, 6)
        self.update_line_number_width()
        self.linesChanged.connect(self.update_line_number_width)

        self.SendScintilla(SCI_SETMULTIPLESELECTION, 1)
        self.SendScintilla(SCI_SETADDITIONALSELECTIONTYPING, 1)
        self.SendScintilla(SCI_SETMULTIPASTE, 1)

        cmds = self.standardCommands()
        for combo in (
            int(Qt.KeyboardModifier.ControlModifier.value) | int(Qt.Key.Key_D.value),
            int(Qt.KeyboardModifier.ControlModifier.value) | int(Qt.Key.Key_Z.value),
            int(Qt.KeyboardModifier.ControlModifier.value) | int(Qt.KeyboardModifier.ShiftModifier.value) | int(Qt.Key.Key_Z.value),
        ):
            cmd = cmds.boundTo(combo)
            if cmd:
                cmd.setKey(0)

        self.indicatorDefine(
            QsciScintilla.IndicatorStyle.SquiggleIndicator, self.ERROR_INDICATOR
        )
        self.setIndicatorForegroundColor(QColor("#F92672"), self.ERROR_INDICATOR)
        for ind in range(8):
            self.setIndicatorForegroundColor(QColor("#75715E"), ind)
            self.setIndicatorOutlineColor(QColor("#75715E"), ind)
        self._init_highlight_indicators()

    def refresh_git_gutter(self):
        self.markerDeleteAll(self.MARKER_GIT_ADDED)
        self.markerDeleteAll(self.MARKER_GIT_MODIFIED)
        self.markerDeleteAll(self.MARKER_GIT_DELETED)
        if not self.file_path:
            return
        markers = compute_git_diff_markers(self.file_path)
        for ln, kind in markers.items():
            idx = max(0, min(ln - 1, self.lines() - 1))
            if kind == "added":
                self.markerAdd(idx, self.MARKER_GIT_ADDED)
            elif kind == "modified":
                self.markerAdd(idx, self.MARKER_GIT_MODIFIED)
            elif kind == "deleted":
                self.markerAdd(idx, self.MARKER_GIT_DELETED)

    def update_line_number_width(self):
        digits = max(3, len(str(max(1, self.lines()))))
        self.setMarginWidth(0, "0" * (digits + 1) + " ")

    def set_language_manual(self, lang):
        self.manual_lang = lang
        self.current_lang = lang
        self.setLexer(build_monokai_lexer(lang, self))
        fix_monokai_php_styles(self)
        self.style_gutter()

    def style_gutter(self):
        """Dark gutter + Sublime-style fold arrows. setLexer() resets the line-number style to
        light grey, so this must run after EVERY setLexer call."""
        gutter_bg = QColor("#272822")
        self.setMarginsBackgroundColor(gutter_bg)
        self.setMarginsForegroundColor(QColor("#90908A"))
        self.setFoldMarginColors(gutter_bg, gutter_bg)
        open_c, closed_c = 0x5E7175, 0x2EE2A6  # #75715E (expanded) / #A6E22E (collapsed) as BGR
        for num, sym, col in ((30, 2, closed_c), (31, 6, open_c), (25, 2, closed_c),
                              (26, 5, open_c), (27, 5, open_c), (28, 5, open_c), (29, 5, open_c)):
            # 30 closed fold = right arrow, 31 open fold = down arrow, the rest empty
            self.SendScintilla(2040, num, sym)       # SCI_MARKERDEFINE
            self.SendScintilla(2041, num, col)       # SCI_MARKERSETFORE
            self.SendScintilla(2042, num, col)       # SCI_MARKERSETBACK
        self.setMarginWidth(2, 14)
        # collapsed block shows a boxed "..." badge (like Sublime); clicking it unfolds
        self.SendScintilla(2722, 0, "\u2022\u2022\u2022".encode("utf-8"))   # SCI_SETDEFAULTFOLDDISPLAYTEXT
        self.SendScintilla(2701, 1)                              # SCI_FOLDDISPLAYTEXTSETSTYLE = standard (filled badge)
        self.SendScintilla(2051, 39, 0x2A2827)                   # STYLE_FOLDDISPLAYTEXT fore (dark dots)
        self.SendScintilla(2052, 39, 0x74DBE6)                   # back #E6DB74 (yellow badge)
        # indent guides: setLexer resets style 37, so re-dim them here (BGR ints)
        self.SendScintilla(2051, 37, 0x3F4041)                   # STYLE_INDENTGUIDE fore #41403F
        self.SendScintilla(2052, 37, 0x222827)                   # back = editor bg #272822
        self.SendScintilla(2663, 5)                              # SCI_SETAUTOMATICFOLD: show|change (clicks handled in _on_margin_click)

    def restyle(self):
        """Rebuild the colour lexer (after font-size changes) without touching the text."""
        lang = self.manual_lang or self.current_lang
        self.setLexer(build_monokai_lexer(lang, self))
        fix_monokai_php_styles(self)
        self.style_gutter()

    def replace_whole_text(self, new_text):
        """Swap the document text but keep undo history, caret line and scroll position."""
        if new_text == self.text():
            return False
        line, col = self.getCursorPosition()
        first = self.firstVisibleLine()
        data = new_text.encode("utf-8")
        self.beginUndoAction()
        self.SendScintilla(self.SCI_SETTARGETRANGE, 0, self.SendScintilla(self.SCI_GETLENGTH))
        self.SendScintilla(self.SCI_REPLACETARGET, len(data), data)
        self.endUndoAction()
        line = min(line, max(0, self.lines() - 1))
        self.setCursorPosition(line, min(col, len(self.text(line).rstrip("\r\n"))))
        self.setFirstVisibleLine(first)
        return True

    def auto_detect_and_style(self):
        if self.manual_lang:
            return self.manual_lang
        detected = detect_language_from_content(self.text(), self.file_path)
        if detected != self.current_lang:
            self.current_lang = detected
            self.setLexer(build_monokai_lexer(detected, self))
            self.style_gutter()
        fix_monokai_php_styles(self)
        return self.current_lang

    def encoding_label(self):
        enc = getattr(self, "_file_encoding", "utf-8")
        if enc == "utf-8-sig":
            return "UTF-8 BOM"
        if enc == "cp1252":
            return "CP1252"
        if enc == "utf-16":
            return "UTF-16"
        return "UTF-8"

    def eol_label(self):
        mode = getattr(self, "_eol_mode", self.eolMode())
        return "CRLF" if mode == QsciScintilla.EolMode.EolWindows else "LF"

    def duplicate_line(self):
        self.beginUndoAction()
        if self.hasSelectedText():
            l1, c1, l2, c2 = self.getSelection()
            sel = self.selectedText()
            self.setCursorPosition(l2, c2)
            self.insert(sel)
            self.setSelection(
                l2,
                c2,
                l2 + sel.count("\n"),
                len(sel.rsplit("\n", 1)[-1]) if "\n" in sel else c2 + len(sel),
            )
        else:
            line, col = self.getCursorPosition()
            line_txt = self.text(line)
            if not line_txt.endswith("\n"):
                self.setCursorPosition(line, len(line_txt))
                self.insert("\n" + line_txt)
            else:
                self.insertAt(line_txt, line + 1, 0)
            self.setCursorPosition(line + 1, col)
        self.endUndoAction()

    def delete_line(self):
        self.beginUndoAction()
        if self.hasSelectedText():
            l1, _, l2, _ = self.getSelection()
        else:
            l1, _ = self.getCursorPosition()
            l2 = l1
        end_line = min(self.lines() - 1, l2)
        end_col = len(self.text(end_line))
        if end_line == self.lines() - 1 and l1 > 0:
            prev_len = len(self.text(l1 - 1).rstrip("\r\n"))
            self.setSelection(l1 - 1, prev_len, end_line, end_col)
        else:
            self.setSelection(l1, 0, end_line, end_col)
        self.removeSelectedText()
        self.endUndoAction()

    def move_line(self, direction):
        line, col = self.getCursorPosition()
        target = line + direction
        if target < 0 or target >= self.lines():
            return
        self.beginUndoAction()
        curr_txt = self.text(line).rstrip("\r\n")
        targ_txt = self.text(target).rstrip("\r\n")
        self.setSelection(line, 0, line, len(curr_txt))
        self.replaceSelectedText(targ_txt)
        self.setSelection(target, 0, target, len(targ_txt))
        self.replaceSelectedText(curr_txt)
        self.setCursorPosition(target, min(col, len(curr_txt)))
        self.endUndoAction()

    def select_current_line(self):
        if self.hasSelectedText():
            l1, _, l2, _ = self.getSelection()
            next_l = min(self.lines() - 1, l2 + 1)
            self.setSelection(l1, 0, next_l, len(self.text(next_l)))
        else:
            line, _ = self.getCursorPosition()
            self.setSelection(line, 0, line, len(self.text(line)))

    def join_lines(self):
        if self.hasSelectedText():
            l1, _, l2, _ = self.getSelection()
        else:
            l1, _ = self.getCursorPosition()
            l2 = min(self.lines() - 1, l1 + 1)
        if l2 <= l1:
            return
        self.beginUndoAction()
        joined = " ".join(self.text(i).strip() for i in range(l1, l2 + 1))
        self.setSelection(l1, 0, l2, len(self.text(l2).rstrip("\r\n")))
        self.replaceSelectedText(joined)
        self.endUndoAction()

    def toggle_comment(self):
        lang = self.auto_detect_and_style()
        line_tokens = {
            "python": "#", "yaml": "#", "sql": "--",
            "php": "//", "javascript": "//", "css": "//", "cpp": "//", "plain": "//"
        }
        if self.hasSelectedText():
            l1, _, l2, c2 = self.getSelection()
            if c2 == 0 and l2 > l1:
                l2 -= 1
        else:
            l1, _ = self.getCursorPosition()
            l2 = l1

        self.beginUndoAction()
        if lang in ("html", "xml", "markdown", "css"):
            o_tok, c_tok = ("/*", "*/") if lang == "css" else ("<!--", "-->")
            for ln in range(l1, l2 + 1):
                raw = self.text(ln).rstrip("\r\n")
                stripped = raw.strip()
                if not stripped:
                    continue
                indent = raw[: len(raw) - len(raw.lstrip())]
                if stripped.startswith(o_tok) and stripped.endswith(c_tok) and len(stripped) >= len(o_tok) + len(c_tok):
                    unwrapped = stripped[len(o_tok):-len(c_tok)].strip()
                    self.setSelection(ln, 0, ln, len(raw))
                    self.replaceSelectedText(indent + unwrapped)
                else:
                    self.setSelection(ln, 0, ln, len(raw))
                    self.replaceSelectedText(f"{indent}{o_tok} {stripped} {c_tok}")
            self.endUndoAction()
            return

        tok = line_tokens.get(lang, "//")
        non_empty = [self.text(ln).strip() for ln in range(l1, l2 + 1) if self.text(ln).strip()]
        all_commented = bool(non_empty) and all(t.startswith(tok) for t in non_empty)

        for ln in range(l1, l2 + 1):
            raw = self.text(ln).rstrip("\r\n")
            if not raw.strip():
                continue
            indent = raw[: len(raw) - len(raw.lstrip())]
            body = raw[len(indent) :]
            if all_commented:
                new_body = body[len(tok) + 1 :] if body.startswith(tok + " ") else body[len(tok) :]
            else:
                new_body = f"{tok} {body}"
            self.setSelection(ln, 0, ln, len(raw))
            self.replaceSelectedText(indent + new_body)
        self.endUndoAction()

    def toggle_block_comment(self):
        lang = self.auto_detect_and_style()
        if lang in ("html", "xml", "markdown"):
            open_tok, close_tok = "<!-- ", " -->"
        elif lang == "python":
            open_tok, close_tok = '"""\n', '\n"""'
        else:
            open_tok, close_tok = "/* ", " */"

        self.beginUndoAction()
        if self.hasSelectedText():
            sel = self.selectedText()
            st = sel.strip()
            if st.startswith(open_tok.strip()) and st.endswith(close_tok.strip()):
                inner = st[len(open_tok.strip()) : -len(close_tok.strip())].strip()
                self.replaceSelectedText(inner)
            else:
                self.replaceSelectedText(f"{open_tok}{sel}{close_tok}")
        else:
            line, col = self.getCursorPosition()
            self.insert(f"{open_tok}{close_tok}")
            self.setCursorPosition(line, col + len(open_tok))
        self.endUndoAction()

    def select_next_occurrence(self):
        self.SendScintilla(SCI_SETMULTIPLESELECTION, 1)
        self.SendScintilla(SCI_SETMULTIPASTE, 1)
        text_bytes = self.text().encode("utf-8")
        if not self.hasSelectedText():
            line, col = self.getCursorPosition()
            word = self.wordAtLineIndex(line, col)
            if not word:
                return
            line_str = self.text(line)
            search_from = max(0, col - len(word))
            start = line_str.find(word, search_from)
            if start == -1:
                start = line_str.find(word)
            if start != -1:
                self.setSelection(line, start, line, start + len(word))
            return

        sel_text = self.selectedText().encode("utf-8")
        if not sel_text:
            return
        count = max(1, self.SendScintilla(SCI_GETSELECTIONS))
        existing = set()
        last_end = 0
        for i in range(count):
            a = self.SendScintilla(2579, i)
            e = self.SendScintilla(SCI_GETSELECTIONNEND, i)
            lo, hi = min(a, e), max(a, e)
            existing.add((lo, hi))
            if hi > last_end:
                last_end = hi

        pos = text_bytes.find(sel_text, last_end)
        if pos == -1:
            pos = text_bytes.find(sel_text, 0)
        checked = 0
        while pos != -1 and (pos, pos + len(sel_text)) in existing and checked < 500:
            pos = text_bytes.find(sel_text, pos + len(sel_text))
            if pos == -1:
                pos = text_bytes.find(sel_text, 0)
            checked += 1

        if pos != -1 and (pos, pos + len(sel_text)) not in existing:
            self.SendScintilla(SCI_ADDSELECTION, pos + len(sel_text), pos)

    # ---- folding helpers (cut/copy/delete/duplicate must take the hidden lines too) ----
    def fold_block_end(self, line):
        """Last line hidden under `line` when it is a collapsed fold header, else `line`."""
        lv = self.SendScintilla(2223, line)  # SCI_GETFOLDLEVEL
        if (lv & 0x2000) and not self.SendScintilla(2230, line):  # HEADERFLAG, SCI_GETFOLDEXPANDED
            return max(line, self.SendScintilla(2224, line, -1))  # SCI_GETLASTCHILD
        return line

    def _line_len(self, line):
        return len(self.text(line).rstrip("\r\n"))

    def expand_selection_over_folds(self, whole_line_if_empty=False):
        """Grow the selection so collapsed blocks inside it are fully included.
        Returns True when there is something selected afterwards."""
        if not self.hasSelectedText():
            if not whole_line_if_empty:
                return False
            line, _ = self.getCursorPosition()
            end = self.fold_block_end(line)
            if end + 1 < self.lines():
                self.setSelection(line, 0, end + 1, 0)
            else:
                self.setSelection(line, 0, end, len(self.text(end)))
            return True
        l1, c1, l2, c2 = self.getSelection()
        last = l2 - 1 if (c2 == 0 and l2 > l1) else l2
        new_last = last
        for ln in range(l1, last + 1):
            if ln == last and last == l2 and c2 < self._line_len(ln):
                continue  # selection stops in the middle of that line
            new_last = max(new_last, self.fold_block_end(ln))
        if new_last > last:
            if c2 == 0 and l2 > l1 and new_last + 1 < self.lines():
                self.setSelection(l1, c1, new_last + 1, 0)
            else:
                self.setSelection(l1, c1, new_last, self._line_len(new_last))
        return True

    def cut(self):
        self.expand_selection_over_folds(whole_line_if_empty=True)
        super().cut()

    def copy(self):
        if self.hasSelectedText():
            self.expand_selection_over_folds()
            super().copy()
        else:
            line, col = self.getCursorPosition()
            self.expand_selection_over_folds(whole_line_if_empty=True)
            super().copy()
            self.setCursorPosition(line, col)

    # ---- typing helpers ----
    PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'", "`": "`"}

    def _single_caret(self):
        return self.SendScintilla(SCI_GETSELECTIONS) <= 1

    def _indent_unit(self):
        return "\t" if self.indentationsUseTabs() else " " * max(1, self.tabWidth())

    def _handle_pair_typing(self, event):
        txt = event.text()
        if len(txt) != 1 or not self._single_caret():
            return False
        if event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            return False
        line, col = self.getCursorPosition()
        line_txt = self.text(line)
        before, after = line_txt[:col], line_txt[col:].rstrip("\r\n")
        nxt = after[:1]
        prev = before[-1:]
        if self.hasSelectedText() and txt in self.PAIRS:
            sel = self.selectedText()
            self.beginUndoAction()
            self.replaceSelectedText(txt + sel + self.PAIRS[txt])
            self.endUndoAction()
            return True
        if txt in (")", "]", "}", '"', "'", "`") and nxt == txt and not self.hasSelectedText():
            self.setCursorPosition(line, col + 1)
            return True
        if txt in self.PAIRS and not self.hasSelectedText():
            if txt in ('"', "'", "`"):
                if prev.isalnum() or prev == "\\" or (nxt and nxt.isalnum()):
                    return False
            elif nxt and nxt.isalnum():
                return False
            self.beginUndoAction()
            self.insert(txt + self.PAIRS[txt])
            self.setCursorPosition(line, col + 1)
            self.endUndoAction()
            return True
        if txt == "/" and prev == "<" and self.current_lang in ("html", "php", "xml"):
            data = self.text().encode("utf-8")
            pos = self.SendScintilla(2008)  # SCI_GETCURRENTPOS
            name = tag_match.unclosed_before(data, pos - 1)
            if name:
                self.beginUndoAction()
                self.insert("/" + name + ">")
                self.setCursorPosition(line, col + len(name) + 2)
                self.endUndoAction()
                return True
        return False

    def _handle_backspace_pair(self):
        if self.hasSelectedText() or not self._single_caret():
            return False
        line, col = self.getCursorPosition()
        t = self.text(line)
        if 0 < col < len(t) and t[col - 1] in self.PAIRS and self.PAIRS[t[col - 1]] == t[col]:
            self.beginUndoAction()
            self.setSelection(line, col - 1, line, col + 1)
            self.removeSelectedText()
            self.endUndoAction()
            return True
        return False

    def _handle_enter(self):
        if not self._single_caret():
            return False
        self.beginUndoAction()
        if self.hasSelectedText():
            self.removeSelectedText()
        line, col = self.getCursorPosition()
        t = self.text(line).rstrip("\r\n")
        before, after = t[:col], t[col:]
        indent = before[: len(before) - len(before.lstrip(" \t"))]
        unit = self._indent_unit()
        stripped = before.rstrip()
        opens = stripped.endswith(("{", "(", "["))
        if self.current_lang in ("python", "yaml") and stripped.endswith(":"):
            opens = True
        a = after.lstrip()
        closes = a[:1] in ("}", ")", "]")
        tagpair = stripped.endswith(">") and a.startswith("</") and self.current_lang in ("html", "php", "xml")
        if (opens and closes) or tagpair:
            self.insert("\n" + indent + unit + "\n" + indent)
            self.setCursorPosition(line + 1, len(indent + unit))
        else:
            new_indent = indent + (unit if opens else "")
            self.insert("\n" + new_indent)
            self.setCursorPosition(line + 1, len(new_indent))
        self.endUndoAction()
        return True

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        if key == Qt.Key.Key_Backtab or (key == Qt.Key.Key_Tab and shift):
            if self.try_expand_snippet():
                event.accept()
                return
        if ctrl and not alt and not shift and key in (Qt.Key.Key_X, Qt.Key.Key_C):
            (self.cut if key == Qt.Key.Key_X else self.copy)()
            event.accept()
            return
        if not ctrl and not alt and key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not self.isListActive():
            if self._handle_enter():
                event.accept()
                return
        if not ctrl and not alt and key == Qt.Key.Key_Backspace and self._handle_backspace_pair():
            event.accept()
            return
        if event.text() and not ctrl and not alt:
            if self._handle_pair_typing(event):
                event.accept()
                return
        super().keyPressEvent(event)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            win = self.window()
            if hasattr(win, "change_font_size"):
                win.change_font_size(1 if event.angleDelta().y() > 0 else -1)
                event.accept()
                return
        super().wheelEvent(event)

    # ---- line / text commands ----
    def insert_line(self, after=True):
        line, _ = self.getCursorPosition()
        t = self.text(line).rstrip("\r\n")
        indent = t[: len(t) - len(t.lstrip(" \t"))]
        self.beginUndoAction()
        if after:
            end = self.fold_block_end(line)
            self.setCursorPosition(end, self._line_len(end))
            self.insert("\n" + indent)
            self.setCursorPosition(end + 1, len(indent))
        else:
            self.insertAt(indent + "\n", line, 0)
            self.setCursorPosition(line, len(indent))
        self.endUndoAction()

    def indent_lines(self, more=True):
        if self.hasSelectedText():
            l1, _, l2, c2 = self.getSelection()
            if c2 == 0 and l2 > l1:
                l2 -= 1
        else:
            l1 = l2 = self.getCursorPosition()[0]
        unit = self._indent_unit()
        self.beginUndoAction()
        for ln in range(l1, l2 + 1):
            t = self.text(ln)
            if more:
                if t.strip():
                    self.insertAt(unit, ln, 0)
            elif t.startswith("\t"):
                self.setSelection(ln, 0, ln, 1)
                self.removeSelectedText()
            else:
                n = min(len(unit), len(t) - len(t.lstrip(" ")))
                if n:
                    self.setSelection(ln, 0, ln, n)
                    self.removeSelectedText()
        if l2 > l1 or self.hasSelectedText():
            self.setSelection(l1, 0, l2, self._line_len(l2))  # keep the block selected for repeats
        self.endUndoAction()

    def sort_lines(self):
        if self.hasSelectedText():
            l1, _, l2, c2 = self.getSelection()
            if c2 == 0 and l2 > l1:
                l2 -= 1
        else:
            l1, l2 = 0, self.lines() - 1
            while l2 > l1 and not self.text(l2).strip():
                l2 -= 1  # keep the trailing blank line where it is
        lines = [self.text(i).rstrip("\r\n") for i in range(l1, l2 + 1)]
        ordered = sorted(lines, key=lambda x: x.lower())
        if ordered == lines:
            ordered = sorted(lines, key=lambda x: x.lower(), reverse=True)
        self.beginUndoAction()
        self.setSelection(l1, 0, l2, self._line_len(l2))
        self.replaceSelectedText("\n".join(ordered))
        self.endUndoAction()

    def change_case(self, upper=True):
        if not self.hasSelectedText():
            line, col = self.getCursorPosition()
            word = self.wordAtLineIndex(line, col)
            if not word:
                return
            t = self.text(line)
            start = t.rfind(word, 0, col + 1)
            if start == -1:
                return
            self.setSelection(line, start, line, start + len(word))
        sel = self.selectedText()
        self.replaceSelectedText(sel.upper() if upper else sel.lower())

    def jump_to_matching_bracket(self):
        pos = self.SendScintilla(2008)
        for p in (pos, pos - 1):
            if p >= 0 and (self.SendScintilla(2007, p) & 0xFF) in b"()[]{}":
                m = self.SendScintilla(2353, p, 0)  # SCI_BRACEMATCH
                if m >= 0:
                    self.SendScintilla(2025, m)  # SCI_GOTOPOS
                    return True
        return False

    BOOKMARK_MARKER = 4

    def toggle_bookmark(self):
        line, _ = self.getCursorPosition()
        if self.markersAtLine(line) & (1 << self.BOOKMARK_MARKER):
            self.markerDelete(line, self.BOOKMARK_MARKER)
        else:
            self.markerAdd(line, self.BOOKMARK_MARKER)

    def goto_bookmark(self, forward=True):
        line, _ = self.getCursorPosition()
        mask_ = 1 << self.BOOKMARK_MARKER
        target = self.markerFindNext(line + 1, mask_) if forward else self.markerFindPrevious(line - 1, mask_)
        if target < 0:
            target = self.markerFindNext(0, mask_) if forward else self.markerFindPrevious(self.lines() - 1, mask_)
        if target >= 0:
            self.setCursorPosition(target, 0)
            self.ensureLineVisible(target)

    def goto_line_dialog(self):
        from PyQt6.QtWidgets import QInputDialog
        cur, _ = self.getCursorPosition()
        n, ok = QInputDialog.getInt(self, "Goto Line", f"Line (1-{self.lines()}):", cur + 1, 1, max(1, self.lines()))
        if ok:
            self.setCursorPosition(n - 1, 0)
            self.ensureLineVisible(n - 1)
            self.setFocus()

    def fold_current(self, expand):
        line, _ = self.getCursorPosition()
        # climb to the header that owns this line
        while line > 0 and not (self.SendScintilla(2223, line) & 0x2000):
            line -= 1
        if bool(self.SendScintilla(2230, line)) != expand:
            self.toggle_fold_line(line)

    def _fold_margin_hit(self, x):
        start = self.marginWidth(0) + self.marginWidth(1)
        return start <= x < start + self.marginWidth(2)

    def mousePressEvent(self, ev):
        # fold-arrow click: collapse with the "..." badge (QScintilla's own click has no badge text)
        if ev.button() == Qt.MouseButton.LeftButton and self._fold_margin_hit(int(ev.position().x())):
            y = int(ev.position().y())
            pos = self.SendScintilla(2022, 0, y)  # SCI_POSITIONFROMPOINT(x=0,y)
            if pos >= 0:
                line = self.SendScintilla(2166, pos)  # SCI_LINEFROMPOSITION
                if self.SendScintilla(2223, line) & 0x2000:  # SC_FOLDLEVELHEADERFLAG
                    self.toggle_fold_line(line)
                    ev.accept()
                    return
        elif ev.button() == Qt.MouseButton.LeftButton and self._click_on_fold_badge(ev):
            ev.accept()
            return
        super().mousePressEvent(ev)

    def _click_on_fold_badge(self, ev):
        """Clicking the yellow badge of a collapsed block unfolds it."""
        x, y = int(ev.position().x()), int(ev.position().y())
        pos = self.SendScintilla(2022, x, y)           # SCI_POSITIONFROMPOINT
        if pos < 0:
            return False
        line = self.SendScintilla(2166, pos)
        if not (self.SendScintilla(2223, line) & 0x2000) or self.SendScintilla(2230, line):
            return False                                # not a collapsed header
        end_x = self.SendScintilla(2164, self.SendScintilla(2136, line))   # POINTXFROMPOSITION(line end)
        if end_x <= x <= end_x + self.fontMetrics().horizontalAdvance("M") * 6:
            self.SendScintilla(2231, line)
            return True
        return False

    FOLD_BADGE = " \u2022\u2022\u2022 ".encode("utf-8")

    def toggle_fold_line(self, line):
        """Fold/unfold one block; folding also sets the yellow "..." badge text."""
        if not (self.SendScintilla(2223, line) & 0x2000):
            line = self.SendScintilla(2225, line)       # SCI_GETFOLDPARENT
            if line < 0:
                return
        if self.SendScintilla(2230, line):          # expanded -> collapse with badge
            self.SendScintilla(2700, line, self.FOLD_BADGE)   # SCI_TOGGLEFOLDSHOWTEXT
        else:
            self.SendScintilla(2231, line)          # SCI_TOGGLEFOLD (expand)

    def unfold_all(self):
        self.SendScintilla(2662, 1)  # SCI_FOLDALL, SC_FOLDACTION_EXPAND

    # ---- highlights: matching tag + other copies of the selected word ----
    TAG_INDICATOR = 9
    BRACKET_INDICATOR = 11
    WORD_INDICATOR = 10

    def _init_highlight_indicators(self):
        for ind, style, color, alpha in ((self.TAG_INDICATOR, 10, 0xF8F8F2, 255), (self.WORD_INDICATOR, 7, 0x74E6E6, 200)):
            self.SendScintilla(2080, ind, style)       # SCI_INDICSETSTYLE (10=DOTS, 7=ROUNDBOX; 1 is a squiggle, 4 a strike-through)
            self.SendScintilla(2082, ind, color)       # SCI_INDICSETFORE
            self.SendScintilla(2523, ind, alpha if ind == self.TAG_INDICATOR else 70)   # SETALPHA
            self.SendScintilla(2558, ind, 70)          # SCI_INDICSETOUTLINEALPHA
        self.SendScintilla(2080, self.BRACKET_INDICATOR, 0)    # INDIC_PLAIN underline
        self.SendScintilla(2082, self.BRACKET_INDICATOR, 0xF8F8F2)
        self.cursorPositionChanged.connect(self._schedule_highlights)
        self.selectionChanged.connect(self._schedule_highlights)
        self._hl_timer = QTimer(self)
        self._hl_timer.setSingleShot(True)
        self._hl_timer.setInterval(120)
        self._hl_timer.timeout.connect(self.update_highlights)

    def _schedule_highlights(self, *a):
        self._hl_timer.start()

    def _clear_indicator(self, ind):
        n = self.SendScintilla(2006)  # SCI_GETLENGTH
        self.SendScintilla(2500, ind)  # SCI_SETINDICATORCURRENT
        self.SendScintilla(2505, 0, n)  # SCI_INDICATORCLEARRANGE

    def _fill(self, ind, start, end):
        self.SendScintilla(2500, ind)
        self.SendScintilla(2504, start, end - start)  # SCI_INDICATORFILLRANGE

    def _bracket_pair_at_cursor(self):
        pos = self.SendScintilla(2008)
        for p in (pos - 1, pos):
            if p < 0:
                continue
            ch = self.SendScintilla(2007, p) & 0xFF     # SCI_GETCHARAT is signed: non-ASCII bytes are negative
            if ch in b"()[]{}":
                m = self.SendScintilla(2353, p, 0)      # SCI_BRACEMATCH
                if m >= 0:
                    return p, m
        return None

    def update_highlights(self):
        self._clear_indicator(self.TAG_INDICATOR)
        self._clear_indicator(self.WORD_INDICATOR)
        self._clear_indicator(self.BRACKET_INDICATOR)
        length = self.SendScintilla(2006)
        if length > 400000 or length == 0:
            return
        if not self.hasSelectedText():
            bp = self._bracket_pair_at_cursor()
            if bp:
                for p in bp:
                    self._fill(self.BRACKET_INDICATOR, p, p + 1)
        data = None
        if self.current_lang in ("html", "php", "xml") and not self.hasSelectedText():
            data = self.text().encode("utf-8")
            try:
                pair = tag_match.find_tag_pair(data, self.SendScintilla(2008))
            except Exception:
                pair = None
            if pair:
                for a, b in pair:
                    self._fill(self.TAG_INDICATOR, a, b)
        if self.hasSelectedText():
            sel = self.selectedText()
            if 2 <= len(sel) <= 60 and "\n" not in sel and sel.strip() == sel and sel.strip():
                if data is None:
                    data = self.text().encode("utf-8")
                needle = sel.encode("utf-8")
                pos, count = data.find(needle), 0
                while pos != -1 and count < 500:
                    self._fill(self.WORD_INDICATOR, pos, pos + len(needle))
                    pos = data.find(needle, pos + len(needle))
                    count += 1

    def try_expand_snippet(self):
        line, col = self.getCursorPosition()
        line_text = self.text(line)
        before = line_text[:col]
        match = re.search(r"([A-Za-z0-9_]+)$", before)
        if not match:
            return False
        trigger = match.group(1)
        lang = self.auto_detect_and_style()
        template = self.neural.expand_snippet(
            trigger, lang, text=self.text(), file_path=self.file_path
        )
        if not template:
            return False

        indent_match = re.match(r"^(\s*)", line_text)
        base_indent = indent_match.group(1) if indent_match else ""
        indented_lines = []
        for idx_l, raw_l in enumerate(template.split("\n")):
            indented_lines.append(raw_l if idx_l == 0 else (base_indent + raw_l))
        expanded = "\n".join(indented_lines)

        marker = "$1" if "$1" in expanded else ("$0" if "$0" in expanded else None)
        cursor_offset = expanded.find(marker) if marker else len(expanded)
        clean_text = expanded.replace("$1", "").replace("$2", "").replace("$3", "").replace("$4", "").replace("$0", "")

        start_col = col - len(trigger)
        self.setSelection(line, start_col, line, col)
        self.replaceSelectedText(clean_text)

        prefix_part = clean_text[:cursor_offset]
        added_lines = prefix_part.count("\n")
        if added_lines == 0:
            target_line = line
            target_col = start_col + len(prefix_part)
        else:
            target_line = line + added_lines
            target_col = len(prefix_part.rsplit("\n", 1)[-1])
        self.setCursorPosition(target_line, target_col)
        self.auto_detect_and_style()
        return True

    def trigger_neural_complete(self):
        line, col = self.getCursorPosition()
        line_text = self.text(line)[:col]
        match = re.search(r"([A-Za-z0-9_<$\.@\-]+)$", line_text)
        prefix = match.group(1) if match else ""
        before_prefix = line_text[: max(0, col - len(prefix))]
        ctx_tokens = tokenize_code(before_prefix)[-2:]
        lang = self.current_lang if self.current_lang != "plain" else "python"
        full_text = self.text()
        doc_tokens = set(tokenize_code(full_text))
        suggestions = self.neural.predict_next(
            lang, ctx_tokens, prefix, doc_tokens, doc_text=full_text, file_path=self.file_path
        )
        if suggestions:
            self.showUserList(1, suggestions)

    def clear_error_highlights(self):
        self.markerDeleteAll(self.ERROR_DOT_MARKER)
        self.markerDeleteAll(self.ERROR_LINE_MARKER)

    def highlight_errors(self, errors):
        self.clear_error_highlights()
        for line_no, _ in errors:
            idx = max(0, min(line_no - 1, self.lines() - 1))
            self.markerAdd(idx, self.ERROR_DOT_MARKER)
            self.markerAdd(idx, self.ERROR_LINE_MARKER)

    def _detect_encoding_and_eol(self, raw_bytes):
        eol_mode = (
            QsciScintilla.EolMode.EolWindows
            if b"\r\n" in raw_bytes
            else QsciScintilla.EolMode.EolUnix
        )
        if raw_bytes.startswith(b"\xef\xbb\xbf"):
            return "utf-8-sig", eol_mode
        if raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
            return "utf-16", eol_mode
        try:
            raw_bytes.decode("utf-8")
            return "utf-8", eol_mode
        except UnicodeDecodeError:
            return "cp1252", eol_mode

    def load_file(self, path):
        with open(path, "rb") as f:
            raw = f.read()
        if b"\x00" in raw[:8192] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise OSError("This looks like a binary file, not text (it contains NUL bytes).")
        encoding, eol_mode = self._detect_encoding_and_eol(raw)
        text = raw.decode(encoding, errors="replace")
        self._file_encoding = encoding
        self._eol_mode = eol_mode
        self.setEolMode(eol_mode)
        self.setText(text)
        self.convertEols(eol_mode)
        self.file_path = path
        self.manual_lang = None
        self.setModified(False)
        self.auto_detect_and_style()
        self.update_line_number_width()
        self.refresh_git_gutter()
        try:
            self._disk_mtime = os.path.getmtime(path)
        except OSError:
            self._disk_mtime = None

    def reload_from_disk(self):
        """Re-read the file (keeps caret line and undo history)."""
        path = self.file_path
        with open(path, "rb") as f:
            raw = f.read()
        encoding, eol_mode = self._detect_encoding_and_eol(raw)
        self._file_encoding = encoding
        self._eol_mode = eol_mode
        line, col = self.getCursorPosition()
        self.setEolMode(eol_mode)
        self.replace_whole_text(raw.decode(encoding, errors="replace"))
        self.convertEols(eol_mode)
        self.setModified(False)
        self.refresh_git_gutter()
        self._disk_mtime = os.path.getmtime(path)

    def save_file(self, path=None):
        target = path or self.file_path
        if not target:
            return False
        encoding = getattr(self, "_file_encoding", "utf-8")
        text = self.text()
        try:
            try:
                data = text.encode(encoding)
            except UnicodeEncodeError:
                # e.g. an emoji typed into a CP1252 file: switch the file to UTF-8 instead of failing
                encoding = "utf-8"
                data = text.encode(encoding)
                self._file_encoding = encoding
            tmp = target + ".litepad-tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, target)
        except (PermissionError, OSError) as e:
            try:
                if os.path.exists(target + ".litepad-tmp"):
                    os.remove(target + ".litepad-tmp")
            except OSError:
                pass
            QMessageBox.warning(self, "Save Failed", f"Cannot write to file:\n{target}\n\n{e}")
            return False
        self.file_path = target
        self._eol_mode = self.eolMode()
        self.setModified(False)
        try:
            self._disk_mtime = os.path.getmtime(target)
        except OSError:
            self._disk_mtime = None
        self.auto_detect_and_style()
        self.refresh_git_gutter()
        return True


class EditorTabContainer(QWidget):
    """Wraps CodeEditor + interactive right-side CodeMinimap inside each tab."""

    def __init__(self, neural_brain, file_path=None, show_minimap=True):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.editor = CodeEditor(neural_brain, file_path)
        self.minimap = CodeMinimap(self.editor, self)
        self.minimap.setVisible(show_minimap)

        layout.addWidget(self.editor, 1)
        layout.addWidget(self.minimap)


class IndexWorker(QThread):
    """Scans folders on a background thread so the window never freezes (no Qt widgets touched here)."""
    done = pyqtSignal(int, object, list)

    def __init__(self, generation, folders, parent=None):
        super().__init__(parent)
        self.generation = generation
        self.folders = list(folders)

    def run(self):
        indexer = ProjectIndexer()
        training = []
        try:
            indexer.index_folders(self.folders, neural_brain=None, training_paths=training)
        except Exception:
            pass
        self.done.emit(self.generation, indexer, training)


class DefinitionPopup(QFrame):
    """Sublime-style hover popup: 'Definitions:' with clickable file:line links."""

    def __init__(self, on_open, parent=None):
        super().__init__(parent, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setStyleSheet(
            "QFrame { background-color: #3E3D32; border: 1px solid #75715E; }"
            "QLabel { color: #F8F8F2; padding: 6px 10px; border: none; font-size: 12px; }"
        )
        self._on_open = on_open
        self.word = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setOpenExternalLinks(False)
        self.label.linkActivated.connect(self._link_clicked)
        lay.addWidget(self.label)

    def show_definitions(self, word, hits, global_pos):
        self._hide_timer.stop()
        rows = []
        for i, (fp, ln) in enumerate(hits[:MAX_POPUP_DEFINITIONS]):
            name = os.path.basename(fp).replace("&", "&amp;").replace("<", "&lt;")
            rows.append(f'<a href="{i}" style="color:#66D9EF;">{name}:{ln}</a>')
        more = len(hits) - MAX_POPUP_DEFINITIONS
        if more > 0:
            rows.append(f"... and {more} more (F12 lists all)")
        self._hits = hits[:MAX_POPUP_DEFINITIONS]
        self.word = word
        self.label.setText("<b>Definitions:</b><br>" + "<br>".join(rows))
        self.label.setToolTip("\n".join(fp for fp, _ in self._hits))
        self.adjustSize()
        self.move(global_pos)
        self.show()

    def show_core(self, word, rel, global_pos):
        """No local definition: show where WordPress core defines it (file only, not clickable)."""
        self._hide_timer.stop()
        self._hits = []
        self.word = word
        safe = rel.split(":")[0].replace("&", "&amp;").replace("<", "&lt;")
        self.label.setText(
            f"<b>WordPress core:</b><br>{safe}"
            "<br><span style='color:#A59F85;'>Add the full WordPress folder to open it.</span>"
        )
        self.label.setToolTip("")
        self.adjustSize()
        self.move(global_pos)
        self.show()

    def _link_clicked(self, href):
        try:
            fp, ln = self._hits[int(href)]
        except (ValueError, IndexError, AttributeError):
            return
        self.hide()
        self._on_open(fp, ln)

    def schedule_hide(self, ms=350):
        self._hide_timer.start(ms)

    def enterEvent(self, event):
        self._hide_timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.schedule_hide(150)
        super().leaveEvent(event)

    def hideEvent(self, event):
        self.word = None
        super().hideEvent(event)


class LitePadApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"LitePad v{__version__}")
        self.resize(1320, 820)
        self.neural = NeuralCodeBrain()
        self.indexer = ProjectIndexer()
        self._index_generation = 0
        self._index_workers = []
        self._train_queue = []
        self._train_timer = QTimer(self)
        self._train_timer.setInterval(30)
        self._train_timer.timeout.connect(self._train_step)
        self.settings = self.load_settings()
        self.hotkeys = self.load_hotkeys()
        self.actions_map = {}
        self.word_wrap_enabled = bool(self.settings.get("word_wrap", False))
        self.minimap_enabled = bool(self.settings.get("show_minimap", True))
        self.preview_tabs_enabled = bool(self.settings.get("preview_tabs", True))
        self._preview = None  # the one temporary (sidebar single-click) tab container
        self.error_panel_enabled = False
        self.closed_files_history = []
        self._sidebar_width = 240
        self._sidebar_anim = None

        self.tab_groups = []
        self.active_group = None
        self._def_popup = DefinitionPopup(self.open_path_at_line, self)
        self._lint_pending = set()  # id(container) of tabs edited since the last lint run

        self.apply_theme()
        self.setup_ui()
        self.setup_menus()
        self.loaded_plugins = load_plugins(PACKAGES_DIR, self)

        self.lint_timer = QTimer(self)
        self.lint_timer.setSingleShot(True)
        self.lint_timer.timeout.connect(self._run_pending_lint)

        self.restore_session()
        self.setAcceptDrops(True)
        QApplication.instance().installEventFilter(self)
        QApplication.instance().applicationStateChanged.connect(self._on_app_state_changed)

    # ---- Drag and drop (files/folders from Explorer or the sidebar) ----
    @staticmethod
    def _dropped_local_paths(mime):
        if mime is None or not mime.hasUrls():
            return []
        out = []
        for u in mime.urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if p and os.path.exists(p):
                    out.append(os.path.normpath(p))
        return out

    def _group_at_widget(self, w):
        while w is not None:
            for g in self.tab_groups:
                if w is g:
                    return g
            w = w.parentWidget()
        return None

    def eventFilter(self, obj, event):
        et = event.type()
        if et in (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop):
            if isinstance(obj, QWidget) and obj.window() is self:
                src = event.source()
                paths = self._dropped_local_paths(event.mimeData())
                if paths and not (src is not None and self.sidebar.isAncestorOf(src) and self.sidebar.isAncestorOf(obj)):
                    if et == QEvent.Type.Drop:
                        group = self._group_at_widget(obj)
                        event.setDropAction(Qt.DropAction.CopyAction)
                        event.accept()
                        QTimer.singleShot(0, lambda p=paths, g=group: self._open_dropped(p, g))
                    else:
                        event.setDropAction(Qt.DropAction.CopyAction)
                        event.accept()
                    return True
        return super().eventFilter(obj, event)

    def _open_dropped(self, paths, group=None):
        opened = 0
        for p in paths:
            try:
                if os.path.isdir(p):
                    self.sidebar.add_folder(p, emit_signal=True)
                    if not self.sidebar.isVisible():
                        self.toggle_sidebar()
                elif os.path.isfile(p):
                    if group is not None:
                        self.active_group = group
                    self.open_path(p)
                    opened += 1
            except Exception as e:
                QMessageBox.warning(self, "Drop Failed", f"Cannot open:\n{p}\n\n{e}")
        if opened:
            self.status.showMessage(f"Opened {opened} dropped file(s)", 4000)

    def dragEnterEvent(self, event):
        if self._dropped_local_paths(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event):
        paths = self._dropped_local_paths(event.mimeData())
        if paths:
            event.acceptProposedAction()
            QTimer.singleShot(0, lambda p=paths: self._open_dropped(p))

    def load_settings(self):
        if os.path.isfile(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    merged = dict(DEFAULT_SETTINGS)
                    merged.update(data)
                    return merged
            except Exception:
                pass
        return dict(DEFAULT_SETTINGS)

    def save_settings(self):
        try:
            atomic_write_json(SETTINGS_FILE, self.settings, indent=2)
        except OSError:
            pass

    def apply_editor_settings(self, ed):
        set_editor_font_size(self.settings.get("font_size", 10))
        font = get_editor_font()
        ed.setFont(font)
        ed.setMarginsFont(font)
        if ed.lexer():
            ed.restyle()
        ed.setTabWidth(int(self.settings.get("tab_width", 4)))
        ed.setIndentationsUseTabs(not bool(self.settings.get("use_spaces", True)))
        ed.setIndentationGuides(bool(self.settings.get("indent_guides", True)))
        ed.setWrapMode(
            QsciScintilla.WrapMode.WrapWord
            if self.word_wrap_enabled
            else QsciScintilla.WrapMode.WrapNone
        )
        ed.SendScintilla(2695)  # SCI_MULTIEDGECLEARALL
        rulers = self.settings.get("rulers") or []
        if isinstance(rulers, list) and rulers:
            ed.SendScintilla(2363, 3)  # SCI_SETEDGEMODE = EDGE_MULTILINE
            for col in rulers:
                if isinstance(col, int) and col > 0:
                    ed.SendScintilla(2694, col, 0x32313B)  # SCI_MULTIEDGEADDLINE, #3B3A32
        else:
            ed.SendScintilla(2363, 0)
        if bool(self.settings.get("show_line_numbers", True)):
            ed.update_line_number_width()
        else:
            ed.setMarginWidth(0, 0)

    # defaults changed on 2026-12-01 (Sublime keymap): a saved file still holding the old default
    # for these keys is upgraded; anything the user changed on purpose is left alone.
    CHANGED_DEFAULTS = {
        "save_as": "Ctrl+Alt+S",
        "duplicate_line": "Ctrl+Shift+D",
        "select_next": "Ctrl+D",
        "toggle_sidebar": "Ctrl+Shift+S",
        "toggle_minimap": "Ctrl+M",
    }

    def load_hotkeys(self):
        if os.path.isfile(KEYBINDINGS_FILE):
            try:
                with open(KEYBINDINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    merged = dict(DEFAULT_HOTKEYS)
                    merged.update(data)
                    for k, old in self.CHANGED_DEFAULTS.items():
                        if data.get(k) == old:
                            merged[k] = DEFAULT_HOTKEYS[k]
                    return merged
            except Exception:
                pass
        return dict(DEFAULT_HOTKEYS)

    def save_hotkeys(self):
        try:
            atomic_write_json(KEYBINDINGS_FILE, self.hotkeys, indent=2)
        except OSError:
            pass

    def _tab_close_icons(self):
        """Draw the grey/white tab close crosses once into the user data folder; returns QSS paths."""
        from PyQt6.QtGui import QPixmap, QPainter, QPen
        out = {}
        try:
            for name, col in (("tab_close", "#6E6F68"), ("tab_close_hover", "#F8F8F2")):
                path = os.path.join(DATA_DIR, name + ".png")
                if not os.path.isfile(path):
                    pm = QPixmap(16, 16)
                    pm.fill(Qt.GlobalColor.transparent)
                    pp = QPainter(pm)
                    pp.setRenderHint(QPainter.RenderHint.Antialiasing)
                    pp.setPen(QPen(QColor(col), 1.6))
                    pp.drawLine(5, 5, 11, 11)
                    pp.drawLine(11, 5, 5, 11)
                    pp.end()
                    pm.save(path)
                out[name] = path.replace("\\", "/")
        except Exception:
            pass
        return out

    def apply_theme(self):
        icons = self._tab_close_icons()
        close_qss = ""
        if icons.get("tab_close"):
            close_qss = (
                "QTabBar::close-button { image: url(%s); subcontrol-position: right; margin: 0 2px; }"
                "QTabBar::close-button:hover { image: url(%s); background: #3E3D32; border-radius: 3px; }"
                % (icons["tab_close"], icons["tab_close_hover"])
            )
        self.setStyleSheet(close_qss + """
            QMainWindow, QWidget, QDialog {
                background-color: #272822;
                color: #F8F8F2;
                font-family: "Segoe UI", sans-serif;
            }
            QTreeView, QListWidget {
                outline: 0;
                background-color: #1E1F1C;
                border: none;
                color: #CCCCCC;
                font-size: 12px;
            }
            QTreeView::item { padding: 2px 4px; border-radius: 2px; }
            QTreeView::item:hover { background-color: #2D2E2A; }
            QTreeView::item:selected, QListWidget::item:selected {
                background-color: #3E3D32;
                color: #FFFFFF;
            }
            QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
            QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,46); border-radius: 3px; min-height: 30px; margin: 2px 2px 2px 2px; }
            QScrollBar::handle:horizontal { background: rgba(255,255,255,46); border-radius: 3px; min-width: 30px; margin: 2px 2px 2px 2px; }
            QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover { background: rgba(255,255,255,90); }
            QScrollBar::handle:vertical:pressed, QScrollBar::handle:horizontal:pressed { background: rgba(255,255,255,128); }
            QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; background: none; border: none; }
            QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
            QTabWidget::pane { border: none; }
            QTabBar { background-color: #1B1C18; }
            QTabBar::tab {
                background-color: #1B1C18;
                color: #8F908A;
                padding: 8px 14px;
                min-width: 48px;
                max-width: 220px;
                border-right: 1px solid #2E2F29;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:hover { background-color: #22231E; color: #CFCFC2; }
            QTabBar::tab:selected { background-color: #272822; color: #F8F8F2; }
            QMenuBar { background-color: #1E1F1C; color: #F8F8F2; }
            QMenuBar::item:selected, QMenu::item:selected { background-color: #49483E; }
            QMenu { background-color: #272822; color: #F8F8F2; border: 1px solid #49483E; padding: 4px 0px; }
            QMenu::item { padding: 5px 28px 5px 16px; }
            QMenu::separator { height: 1px; background: #3E3D32; margin: 4px 8px; }
            QLineEdit {
                background-color: #3E3D32;
                color: #F8F8F2;
                border: 1px solid #555550;
                padding: 4px;
            }
            QPushButton {
                background-color: #49483E;
                color: #F8F8F2;
                border: none;
                padding: 5px 10px;
            }
            QPushButton:hover { background-color: #5E5D52; }
            QStatusBar { background-color: #1E1F1C; color: #8F908A; border-top: 1px solid #171815; min-height: 22px; font-size: 11px; }
            QStatusBar::item { border: none; }
        """)

    def _create_tab_group(self):
        tw = QTabWidget()
        tw.setTabsClosable(True)
        tw.setMovable(True)
        tw.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        tw.tabBar().customContextMenuRequested.connect(lambda pos, g=tw: self._tab_menu(g, pos))
        tw.tabCloseRequested.connect(lambda idx, g=tw: self.close_tab_in_group(g, idx))
        tw.currentChanged.connect(lambda idx, g=tw: self._set_active_group(g))
        self.tab_groups.append(tw)
        return tw

    def _schedule_lint(self, container):
        self._lint_pending.add(id(container))
        self.lint_timer.start(250)

    def _run_pending_lint(self):
        """Lint the active tab (full UI update) and any other edited tab (error marks + minimap only)."""
        pending = self._lint_pending
        self._lint_pending = set()
        active = self.current_container()
        self.analyze_current_tab()
        for _g, _i, c in self.iter_all_containers():
            if c is not active and id(c) in pending and isinstance(c, EditorTabContainer):
                self._lint_background(c)

    def _lint_background(self, container):
        """Refresh error marks and minimap ticks of a tab that is not the active one."""
        ed = container.editor
        key = id(ed)
        text = ed.text()
        if not text or not text.strip():
            self._reset_container_error_state(container)
            return
        errors = check_errors(
            text,
            ed.auto_detect_and_style(),
            neural_brain=self.neural,
            file_path=ed.file_path,
            editor_key=key,
        )
        ed.highlight_errors(errors)
        if hasattr(container, "minimap"):
            container.minimap.set_error_lines([ln for ln, _ in errors])

    def _reset_container_error_state(self, container):
        self._lint_pending.discard(id(container))
        if isinstance(container, EditorTabContainer):
            ed = container.editor
            self.neural.reset_editor_state(id(ed))
            ed.clear_error_highlights()
            if hasattr(container, "minimap"):
                container.minimap.clear_errors()
        elif isinstance(container, ImageEditorContainer):
            self.neural.reset_editor_state(id(container))

    def _set_active_group(self, group):
        if group in self.tab_groups:
            self.active_group = group
            self.update_title()
            self.update_editor_status_badges()
            self.analyze_current_tab()

    def setup_ui(self):
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)

        self.sidebar = SidebarWidget(self)
        self.sidebar.file_opened.connect(self.open_path)
        self.sidebar.file_previewed.connect(self.preview_path)
        self.sidebar.folders_changed.connect(self._on_sidebar_folders_changed)
        self.sidebar.setMinimumWidth(0)
        self.sidebar.hide()

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Find & Replace bar
        self.find_bar = QWidget()
        fb_layout = QHBoxLayout(self.find_bar)
        fb_layout.setContentsMargins(6, 4, 6, 4)
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Find...")
        self.find_input.returnPressed.connect(self.find_next)
        self.replace_input = QLineEdit()
        self.replace_input.setPlaceholderText("Replace...")
        btn_find = QPushButton("Find Next")
        btn_rep = QPushButton("Replace")
        btn_rep_all = QPushButton("Replace All")
        btn_close = QPushButton("×")
        btn_prev = QPushButton("Find Prev")
        btn_prev.clicked.connect(self.find_prev)
        self.find_case = QCheckBox("Aa")
        self.find_case.setToolTip("Match case")
        self.find_word = QCheckBox("Word")
        self.find_word.setToolTip("Whole word")
        self.find_regex = QCheckBox(".*")
        self.find_regex.setToolTip("Regular expression")
        self.replace_input.returnPressed.connect(self.replace_one)
        QShortcut(QKeySequence("Esc"), self.find_bar, activated=self.find_bar.hide)
        QShortcut(QKeySequence("Shift+Return"), self.find_input, activated=self.find_prev)
        btn_find.clicked.connect(self.find_next)
        btn_rep.clicked.connect(self.replace_one)
        btn_rep_all.clicked.connect(self.replace_all)
        btn_close.clicked.connect(self.find_bar.hide)
        for w in (self.find_input, self.replace_input, btn_prev, btn_find, self.find_case, self.find_word, self.find_regex, btn_rep, btn_rep_all, btn_close):
            fb_layout.addWidget(w)
        self.find_bar.hide()

        self.v_splitter = QSplitter(Qt.Orientation.Vertical)

        # Split editor layout host
        self.panes_host = QWidget()
        self.panes_layout = QVBoxLayout(self.panes_host)
        self.panes_layout.setContentsMargins(0, 0, 0, 0)
        self.panes_layout.setSpacing(0)

        first_group = self._create_tab_group()
        self.active_group = first_group
        self.panes_layout.addWidget(first_group)

        # Project-wide Find in Files drawer
        self.project_search = ProjectSearchPanel(self)
        self.project_search.setMaximumHeight(210)
        self.project_search.result_selected.connect(self.open_path_at_line)
        self.project_search.hide()

        # Optional Errors drawer
        self.problems_list = QListWidget()
        self.problems_list.setMaximumHeight(140)
        self.problems_list.itemClicked.connect(self.jump_to_problem)
        self.problems_list.hide()

        self.v_splitter.addWidget(self.panes_host)
        self.v_splitter.addWidget(self.project_search)
        self.v_splitter.addWidget(self.problems_list)

        right_layout.addWidget(self.find_bar)
        right_layout.addWidget(self.v_splitter)

        right_panel.setMinimumWidth(120)
        self.main_splitter.addWidget(self.sidebar)
        self.main_splitter.addWidget(right_panel)
        self.main_splitter.setCollapsible(0, True)
        self.main_splitter.setCollapsible(1, False)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 1)
        self.main_splitter.setSizes([0, 1320])

        self.setCentralWidget(self.main_splitter)
        self.status = QStatusBar()
        self.copyright_lbl = QLabel(f"LitePad v{__version__} · Smartupworld")
        self.copyright_lbl.setStyleSheet("color: #8F908A; font-size: 11px; padding: 0 6px;")
        self.status.addWidget(self.copyright_lbl)

        self.error_btn = QPushButton("● 0")
        self.error_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.error_btn.setToolTip("No errors — Click to toggle Error Panel (Ctrl+Shift+E)")
        self.error_btn.setStyleSheet("background: transparent; color: #8F908A; font-size: 11px; padding: 2px 8px;")
        self.error_btn.clicked.connect(self.toggle_error_panel)

        self.cursor_label = QLabel("Ln 1, Col 1  ")
        self.enc_label = QLabel("UTF-8")
        self.enc_label.setStyleSheet("color: #8F908A; font-size: 11px; padding: 0 6px;")
        self.eol_label = QLabel("LF")
        self.eol_label.setStyleSheet("color: #8F908A; font-size: 11px; padding: 0 6px;")
        self.fw_label = QLabel("")
        self.fw_label.setStyleSheet("color: #A6E22E; padding: 0 8px;")
        self.lang_btn = QPushButton("PLAIN")
        self.lang_btn.setStyleSheet("QPushButton { background: transparent; color: #8F908A; font-size: 11px; padding: 2px 8px; } QPushButton:hover { color: #F8F8F2; }")
        self.lang_btn.clicked.connect(self.choose_syntax_menu)

        self.status.addPermanentWidget(self.error_btn)
        self.status.addPermanentWidget(self.cursor_label)
        self.status.addPermanentWidget(self.enc_label)
        self.status.addPermanentWidget(self.eol_label)
        self.status.addPermanentWidget(self.fw_label)
        self.status.addPermanentWidget(self.lang_btn)
        self.setStatusBar(self.status)

    def update_editor_status_badges(self):
        ed = self.current_editor()
        if ed:
            self.enc_label.setText(ed.encoding_label())
            self.eol_label.setText(ed.eol_label())
        else:
            self.enc_label.setText("")
            self.eol_label.setText("")

    def set_editor_layout(self, mode):
        """Switches between 1, 2-col, 3-col, or 4-grid split editor panes."""
        target_count = {"single": 1, "cols_2": 2, "cols_3": 3, "grid_4": 4}[mode]

        while len(self.tab_groups) < target_count:
            g = self._create_tab_group()
            self.new_tab(group=g)

        while len(self.tab_groups) > target_count:
            extra = self.tab_groups.pop()
            while extra.count() > 0:
                w = extra.widget(0)
                lbl = extra.tabText(0)
                extra.removeTab(0)
                self._reset_container_error_state(w)
                self.tab_groups[0].addTab(w, lbl)
            extra.deleteLater()

        while self.panes_layout.count():
            item = self.panes_layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

        if mode == "single":
            self.panes_layout.addWidget(self.tab_groups[0])
        elif mode in ("cols_2", "cols_3"):
            sp = QSplitter(Qt.Orientation.Horizontal)
            for g in self.tab_groups:
                sp.addWidget(g)
            self.panes_layout.addWidget(sp)
        elif mode == "grid_4":
            v_sp = QSplitter(Qt.Orientation.Vertical)
            top_sp = QSplitter(Qt.Orientation.Horizontal)
            bot_sp = QSplitter(Qt.Orientation.Horizontal)
            top_sp.addWidget(self.tab_groups[0])
            top_sp.addWidget(self.tab_groups[1])
            bot_sp.addWidget(self.tab_groups[2])
            bot_sp.addWidget(self.tab_groups[3])
            v_sp.addWidget(top_sp)
            v_sp.addWidget(bot_sp)
            self.panes_layout.addWidget(v_sp)

        self.active_group = self.tab_groups[0]
        self.status.showMessage(f"Layout: {mode.replace('_', ' ').title()}")
        self.analyze_current_tab()

    def _add_action(self, menu, key, label, handler, checkable=False):
        act = QAction(label, self)
        act.setCheckable(checkable)
        if key in self.hotkeys and self.hotkeys[key]:
            act.setShortcut(QKeySequence(self.hotkeys[key]))
        act.triggered.connect(handler)
        menu.addAction(act)
        self.actions_map[key] = act
        return act

    def setup_menus(self):
        mb = self.menuBar()

        file_menu = mb.addMenu("File")
        self._add_action(file_menu, "new_file", "New File", self.new_tab)
        self._add_action(file_menu, "open_file", "Open File...", self.open_file_dialog)
        self._add_action(file_menu, "open_folder", "Add Folder to Project...", self.open_folder_dialog)
        self._add_action(file_menu, "reopen_closed", "Reopen Closed File", self.reopen_last_closed)
        file_menu.addSeparator()
        self._add_action(file_menu, "save_file", "Save", self.save_current)
        self._add_action(file_menu, "save_as", "Save As...", self.save_current_as)
        self._add_action(file_menu, "close_tab", "Close Tab", self.close_active_tab)

        edit_menu = mb.addMenu("Edit")
        self._add_action(edit_menu, "undo", "Undo", self.trigger_undo)
        act_redo = self._add_action(edit_menu, "redo", "Redo", self.trigger_redo)
        act_redo.setShortcuts([QKeySequence(self.hotkeys.get("redo", "Ctrl+Shift+Z")), QKeySequence("Ctrl+Y")])
        edit_menu.addSeparator()
        self._add_action(edit_menu, "duplicate_line", "Duplicate Line", lambda: self.current_editor() and self.current_editor().duplicate_line())
        self._add_action(edit_menu, "delete_line", "Delete Line", lambda: self.current_editor() and self.current_editor().delete_line())
        self._add_action(edit_menu, "move_line_up", "Move Line Up", lambda: self.current_editor() and self.current_editor().move_line(-1))
        self._add_action(edit_menu, "move_line_down", "Move Line Down", lambda: self.current_editor() and self.current_editor().move_line(1))
        self._add_action(edit_menu, "select_line", "Expand Selection to Line", lambda: self.current_editor() and self.current_editor().select_current_line())
        self._add_action(edit_menu, "join_lines", "Join Lines", lambda: self.current_editor() and self.current_editor().join_lines())
        edit_menu.addSeparator()
        E = lambda fn: (lambda: self.current_editor() and fn(self.current_editor()))
        self._add_action(edit_menu, "insert_line_after", "Insert Line After", E(lambda e: e.insert_line(True)))
        self._add_action(edit_menu, "insert_line_before", "Insert Line Before", E(lambda e: e.insert_line(False)))
        self._add_action(edit_menu, "indent", "Indent", E(lambda e: e.indent_lines(True)))
        self._add_action(edit_menu, "unindent", "Unindent", E(lambda e: e.indent_lines(False)))
        self._add_action(edit_menu, "sort_lines", "Sort Lines", E(lambda e: e.sort_lines()))
        self._add_action(edit_menu, "upper_case", "Convert to Upper Case", E(lambda e: e.change_case(True)))
        self._add_action(edit_menu, "lower_case", "Convert to Lower Case", E(lambda e: e.change_case(False)))
        edit_menu.addSeparator()
        self._add_action(edit_menu, "toggle_comment", "Toggle Comment", lambda: self.current_editor() and self.current_editor().toggle_comment())
        self._add_action(edit_menu, "toggle_block_comment", "Toggle Block Comment", lambda: self.current_editor() and self.current_editor().toggle_block_comment())
        self._add_action(edit_menu, "format_code", "Format Code", self.format_current)
        edit_menu.addSeparator()
        self._add_action(edit_menu, "select_next", "Select Next Occurrence", self.select_next_occurrence)
        self._add_action(edit_menu, "neural_complete", "Neural Autocomplete", self.trigger_complete)

        find_menu = mb.addMenu("Find")
        self._add_action(find_menu, "find_replace", "Find & Replace...", self.toggle_find_bar)
        self._add_action(find_menu, "find_in_files", "Find in Files...", self.open_find_in_files)
        self._add_action(find_menu, "find_next", "Find Next", self.find_next)
        self._add_action(find_menu, "find_prev", "Find Previous", self.find_prev)

        view_menu = mb.addMenu("View")
        self._add_action(view_menu, "toggle_sidebar", "Toggle Sidebar", self.toggle_sidebar)
        act_mm = self._add_action(view_menu, "toggle_minimap", "Show Minimap", self.toggle_minimap, checkable=True)
        act_mm.setChecked(self.minimap_enabled)
        self._add_action(view_menu, "toggle_wrap", "Word Wrap", self.toggle_word_wrap, checkable=True)
        self._add_action(view_menu, "toggle_fullscreen", "Toggle Full Screen", self.toggle_fullscreen)
        act_fi = self._add_action(view_menu, "font_increase", "Increase Font Size", lambda: self.change_font_size(1))
        act_fi.setShortcuts([QKeySequence(self.hotkeys.get("font_increase", "Ctrl+=")), QKeySequence("Ctrl++")])
        self._add_action(view_menu, "font_decrease", "Decrease Font Size", lambda: self.change_font_size(-1))
        layout_menu = view_menu.addMenu("Layout")
        self._add_action(layout_menu, "layout_single", "Single", lambda: self.set_editor_layout("single"))
        self._add_action(layout_menu, "layout_cols_2", "Columns: 2", lambda: self.set_editor_layout("cols_2"))
        self._add_action(layout_menu, "layout_cols_3", "Columns: 3", lambda: self.set_editor_layout("cols_3"))
        self._add_action(layout_menu, "layout_grid_4", "Grid: 4", lambda: self.set_editor_layout("grid_4"))

        goto_menu = mb.addMenu("Goto")
        self._add_action(goto_menu, "goto_anything", "Goto Anything...", self.open_goto_anything)
        self._add_action(goto_menu, "goto_symbol", "Goto Symbol...", self.open_goto_symbol)
        self._add_action(goto_menu, "goto_definition", "Goto Definition", self.goto_definition)
        self._add_action(goto_menu, "goto_line", "Goto Line...", E(lambda e: e.goto_line_dialog()))
        self._add_action(goto_menu, "jump_bracket", "Jump to Matching Bracket", E(lambda e: e.jump_to_matching_bracket()))
        goto_menu.addSeparator()
        self._add_action(goto_menu, "toggle_bookmark", "Toggle Bookmark", E(lambda e: e.toggle_bookmark()))
        self._add_action(goto_menu, "next_bookmark", "Next Bookmark", E(lambda e: e.goto_bookmark(True)))
        self._add_action(goto_menu, "prev_bookmark", "Previous Bookmark", E(lambda e: e.goto_bookmark(False)))
        goto_menu.addSeparator()
        self._add_action(goto_menu, "fold", "Fold", E(lambda e: e.fold_current(False)))
        self._add_action(goto_menu, "unfold", "Unfold", E(lambda e: e.fold_current(True)))
        self._add_action(goto_menu, "unfold_all", "Unfold All", E(lambda e: e.unfold_all()))
        goto_menu.addSeparator()
        self._add_action(goto_menu, "next_tab", "Next Tab", lambda: self.cycle_tab(1))
        self._add_action(goto_menu, "prev_tab", "Previous Tab", lambda: self.cycle_tab(-1))
        for n in range(1, 10):
            a = QAction(f"Tab {n}", self)
            a.setShortcut(QKeySequence(f"Alt+{n}"))
            a.triggered.connect(lambda _=False, i=n - 1: self.select_tab_index(i))
            self.addAction(a)
        self._add_action(goto_menu, "command_palette", "Command Palette...", self.open_command_palette)

        tools_menu = mb.addMenu("Tools")
        self._add_action(tools_menu, "toggle_errors", "Check Errors / Show Error Panel", self.toggle_error_panel, checkable=True)
        tools_menu.addSeparator()
        act_train = QAction("Train Neural Brain on Folder...", self)
        act_train.triggered.connect(self.train_brain_on_folder)
        tools_menu.addAction(act_train)

        pref_menu = mb.addMenu("Preferences")
        act_hk = QAction("Settings & Key Bindings...", self)
        act_hk.triggered.connect(self.customize_hotkeys)
        pref_menu.addAction(act_hk)

        act_json_km = QAction("Key Bindings (User JSON)", self)
        act_json_km.triggered.connect(self.open_user_keymap_json)
        pref_menu.addAction(act_json_km)

        act_plug = QAction("Open Packages Folder", self)
        act_plug.triggered.connect(lambda: os.startfile(PACKAGES_DIR))
        pref_menu.addAction(act_plug)

        help_menu = mb.addMenu("Help")
        act_about = QAction("About LitePad", self)
        act_about.triggered.connect(self.show_about_dialog)
        help_menu.addAction(act_about)

        # Photoshop-style Image / Layer / Select / Filter menus (visible on image tabs only)
        self.image_menus = ImageMenus(self, edit_menu, view_menu)
        self.image_menus.install()

    def show_about_dialog(self):
        QMessageBox.about(
            self,
            f"About LitePad v{__version__}",
            f"LitePad v{__version__}\n"
            "Lightweight code and text editor built with Python, PyQt6, and QScintilla.\n"
            "Developed by Smartupworld (https://smartupworld.com).",
        )

    def _on_sidebar_folders_changed(self, folders):
        self.neural.scan_workspace_frameworks(folders)
        self.project_search.set_folders(folders)
        self._start_indexing(folders)
        self.save_session()

    def _start_indexing(self, folders):
        """Index in the background; only the newest request is applied."""
        self._index_generation += 1
        folders = list(folders)
        if not folders:
            self.indexer = ProjectIndexer()
            self._train_queue = []
            self.status.showMessage("Workspace: no folders")
            return
        self.status.showMessage(f"Workspace: indexing {len(folders)} folder(s)...")
        w = IndexWorker(self._index_generation, folders, self)
        w.done.connect(self._on_index_done)
        w.finished.connect(lambda w=w: self._index_workers.remove(w) if w in self._index_workers else None)
        self._index_workers.append(w)
        w.start()

    def _on_index_done(self, generation, indexer, training_paths):
        if generation != self._index_generation:
            return  # a newer request is running; drop this stale result
        self.indexer = indexer
        self._train_queue = list(training_paths)
        if self._train_queue:
            self._train_timer.start()
        self.status.showMessage(
            f"Workspace: {len(self.sidebar.folder_paths)} folder(s), {len(indexer.files)} files listed, {len(indexer.definitions)} symbols indexed"
        )

    def _train_step(self):
        """Teach the autocomplete brain a few files per tick so typing stays smooth."""
        for _ in range(4):
            if not self._train_queue:
                self._train_timer.stop()
                self.neural.save()
                return
            path = self._train_queue.pop()
            try:
                lang = self.neural.lang_for_file(path, "plain")
                if lang != "plain" and os.path.getsize(path) <= 350_000:
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        self.neural.train_text(lang, f.read(), save=False)
            except OSError:
                pass

    def iter_all_containers(self):
        for g in self.tab_groups:
            for i in range(g.count()):
                w = g.widget(i)
                if isinstance(w, (EditorTabContainer, ImageEditorContainer)):
                    yield g, i, w

    def current_container(self):
        # NOTE: an empty QTabWidget is falsy in Python, so never use `or` on groups.
        g = self.active_group if self.active_group is not None else (self.tab_groups[0] if self.tab_groups else None)
        if not g:
            return None
        w = g.currentWidget()
        return w if isinstance(w, (EditorTabContainer, ImageEditorContainer)) else None

    def current_editor(self):
        c = self.current_container()
        return c.editor if isinstance(c, EditorTabContainer) else None

    def _find_empty_untitled_tab(self, group):
        if group.count() == 1:
            w = group.widget(0)
            if isinstance(w, EditorTabContainer):
                ed = w.editor
                if ed.file_path is None and not ed.isModified() and not ed.text():
                    return 0
        return -1

    def new_tab(self, file_path=None, group=None):
        target_group = group if group is not None else (self.active_group if self.active_group is not None else self.tab_groups[0])
        empty_untitled_idx = self._find_empty_untitled_tab(target_group) if file_path else -1

        if file_path and is_image_file(file_path):
            container = ImageEditorContainer(file_path, self)
            idx = target_group.addTab(container, os.path.basename(file_path))
            target_group.setCurrentIndex(idx)
            if empty_untitled_idx != -1:
                old_w = target_group.widget(empty_untitled_idx)
                target_group.removeTab(empty_untitled_idx)
                if old_w:
                    self._reset_container_error_state(old_w)
                    old_w.deleteLater()
            self.active_group = target_group
            self.neural.reset_editor_state(id(container))
            container.modificationChanged.connect(lambda mod, c=container: self.on_mod_changed(c, mod))
            self.update_title()
            self.update_editor_status_badges()
            self.lang_btn.setText("IMAGE")
            self.fw_label.setText("")
            self.error_btn.setVisible(False)
            self.problems_list.hide()
            return None

        container = EditorTabContainer(self.neural, file_path, show_minimap=self.minimap_enabled)
        ed = container.editor
        self.neural.reset_editor_state(id(ed))
        self.apply_editor_settings(ed)
        title = os.path.basename(file_path) if file_path else "untitled"
        idx = target_group.addTab(container, title)
        target_group.setCurrentIndex(idx)
        if empty_untitled_idx != -1:
            old_w = target_group.widget(empty_untitled_idx)
            target_group.removeTab(empty_untitled_idx)
            if old_w:
                self._reset_container_error_state(old_w)
                old_w.deleteLater()
        self.active_group = target_group

        ed.modificationChanged.connect(lambda mod, c=container: self.on_mod_changed(c, mod))
        ed.textChanged.connect(lambda c=container: self._schedule_lint(c))
        ed.SendScintilla(SCI_SETMOUSEDWELLTIME, DEFINITION_HOVER_MS)
        ed.SCN_DWELLSTART.connect(lambda pos, x, y, e=ed: self._on_hover_dwell(e, pos, x, y))
        ed.SCN_DWELLEND.connect(lambda pos, x, y: self._def_popup.schedule_hide())
        ed.textChanged.connect(self._def_popup.hide)
        ed.cursorPositionChanged.connect(self.update_cursor_status)
        ed.userListActivated.connect(self.on_user_list_selected)
        ed.SCN_FOCUSIN.connect(lambda g=target_group: self._set_active_group(g))

        self.update_title()
        self.update_editor_status_badges()
        self.analyze_current_tab()
        return ed

    def on_mod_changed(self, container, modified):
        if modified:
            self.lock_preview(container)       # editing makes a preview tab permanent
        for g in self.tab_groups:
            idx = g.indexOf(container)
            if idx != -1:
                fp = container.file_path if isinstance(container, ImageEditorContainer) else container.editor.file_path
                name = os.path.basename(fp) if fp else "untitled"
                g.setTabText(idx, f"{name} *" if modified else name)
                break
        self.update_title()

    def update_title(self):
        c = self.current_container()
        fp = c.file_path if isinstance(c, ImageEditorContainer) else (c.editor.file_path if c else None)
        self.setWindowTitle(f"{fp} - LitePad" if fp else "untitled - LitePad")

    def update_cursor_status(self, line, col):
        self.cursor_label.setText(f"Ln {line + 1}, Col {col + 1}  ")

    def on_user_list_selected(self, list_id, text):
        ed = self.current_editor()
        if not ed:
            return
        line, col = ed.getCursorPosition()
        line_text = ed.text(line)[:col]
        match = re.search(r"([A-Za-z0-9_<$\.@\-]+)$", line_text)
        if match:
            start_col = col - len(match.group(1))
            ed.setSelection(line, start_col, line, col)
            ed.replaceSelectedText(text)
        else:
            ed.insert(text)

    def select_next_occurrence(self):
        ed = self.current_editor()
        if ed:
            ed.select_next_occurrence()

    def trigger_complete(self):
        ed = self.current_editor()
        if ed:
            ed.trigger_neural_complete()

    def toggle_minimap(self):
        self.minimap_enabled = not self.minimap_enabled
        if "toggle_minimap" in self.actions_map:
            self.actions_map["toggle_minimap"].setChecked(self.minimap_enabled)
        for _, _, container in self.iter_all_containers():
            if hasattr(container, "minimap"):
                container.minimap.setVisible(self.minimap_enabled)
        self.settings["show_minimap"] = self.minimap_enabled
        self.save_settings()

    def toggle_sidebar(self):
        if self._sidebar_anim and self._sidebar_anim.state() == QVariantAnimation.State.Running:
            self._sidebar_anim.stop()
        total = max(self.width(), 600)
        sizes = self.main_splitter.sizes()
        current_w = sizes[0] if self.sidebar.isVisible() else 0
        hiding = self.sidebar.isVisible() and current_w > 10

        if hiding:
            self._sidebar_width = max(160, current_w)
            start_w, end_w = current_w, 0
        else:
            self.sidebar.show()
            start_w, end_w = 0, self._sidebar_width

        anim = QVariantAnimation(self)
        anim.setDuration(180)
        anim.setStartValue(start_w)
        anim.setEndValue(end_w)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.valueChanged.connect(lambda v: self.main_splitter.setSizes([int(v), max(200, total - int(v))]))
        if hiding:
            anim.finished.connect(self.sidebar.hide)
        self._sidebar_anim = anim
        anim.start()

    def cycle_tab(self, step):
        g = self.active_group if self.active_group is not None else self.tab_groups[0]
        n = g.count()
        if n:
            g.setCurrentIndex((g.currentIndex() + step) % n)

    def select_tab_index(self, i):
        g = self.active_group if self.active_group is not None else self.tab_groups[0]
        if 0 <= i < g.count():
            g.setCurrentIndex(i)

    def _tab_menu(self, group, pos):
        bar = group.tabBar()
        idx = bar.tabAt(pos)
        if idx < 0:
            return
        c = group.widget(idx)
        fp = c.file_path if isinstance(c, ImageEditorContainer) else getattr(getattr(c, "editor", None), "file_path", None)
        m = QMenu(self)
        a_close = m.addAction("Close")
        a_others = m.addAction("Close Others")
        a_right = m.addAction("Close to the Right")
        m.addSeparator()
        a_copy = m.addAction("Copy File Path")
        a_reveal = m.addAction("Reveal in Explorer")
        a_copy.setEnabled(bool(fp))
        a_reveal.setEnabled(bool(fp))
        chosen = m.exec(bar.mapToGlobal(pos))
        if chosen == a_close:
            self.close_tab_in_group(group, idx)
        elif chosen == a_others:
            for i in range(group.count() - 1, -1, -1):
                if i != idx:
                    self.close_tab_in_group(group, i)
        elif chosen == a_right:
            for i in range(group.count() - 1, idx, -1):
                self.close_tab_in_group(group, i)
        elif chosen == a_copy and fp:
            QApplication.clipboard().setText(fp)
        elif chosen == a_reveal and fp and sys.platform == "win32":
            import subprocess
            subprocess.Popen(["explorer", "/select,", os.path.normpath(fp)])

    def change_font_size(self, delta):
        size = max(6, min(36, int(self.settings.get("font_size", 10)) + delta))
        self.settings["font_size"] = size
        self.save_settings()
        for _, _, container in self.iter_all_containers():
            if hasattr(container, "editor"):
                self.apply_editor_settings(container.editor)
        self.status.showMessage(f"Font size {size}", 2000)

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_dark_titlebar()

    def _apply_dark_titlebar(self):
        """Windows 10/11: dark title bar in the app colours (ignored elsewhere)."""
        if sys.platform != "win32":
            return
        try:
            import ctypes
            hwnd = int(self.winId())
            dwm = ctypes.windll.dwmapi
            one = ctypes.c_int(1)
            dwm.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(one), 4)       # immersive dark mode
            cap = ctypes.c_int(0x1C1F1E)                                      # #1E1F1C as 0x00BBGGRR
            dwm.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap), 4)         # caption colour (Win11)
            txt = ctypes.c_int(0xF2F8F8)
            dwm.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(txt), 4)         # caption text colour
        except Exception:
            pass

    def toggle_word_wrap(self):
        self.word_wrap_enabled = not self.word_wrap_enabled
        mode = QsciScintilla.WrapMode.WrapWord if self.word_wrap_enabled else QsciScintilla.WrapMode.WrapNone
        for _, _, container in self.iter_all_containers():
            if hasattr(container, "editor"):
                container.editor.setWrapMode(mode)
        self.status.showMessage(f"Word Wrap: {'ON' if self.word_wrap_enabled else 'OFF'}")

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def toggle_error_panel(self):
        self.error_panel_enabled = not self.error_panel_enabled
        if "toggle_errors" in self.actions_map:
            self.actions_map["toggle_errors"].setChecked(self.error_panel_enabled)
        if not self.error_panel_enabled:
            self.problems_list.hide()
            self.status.showMessage("Error panel hidden (live error dot remains active)")
        else:
            self.analyze_current_tab()

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "Add Folder to Project")
        if folder:
            self.sidebar.add_folder(folder, emit_signal=True)
            if not self.sidebar.isVisible():
                self.sidebar.show()
                self.main_splitter.setSizes([self._sidebar_width, max(600, self.width() - self._sidebar_width)])

    # ---- preview (temporary) tabs, like Sublime's sidebar single click ----
    def _container_path(self, c):
        return c.file_path if isinstance(c, ImageEditorContainer) else c.editor.file_path

    def _set_preview_look(self, container, on):
        for g in self.tab_groups:
            i = g.indexOf(container)
            if i != -1:
                g.tabBar().setTabTextColor(i, QColor("#A6A69A") if on else QColor())
                g.setTabToolTip(i, "Preview tab: click another file to replace it, edit it to keep it" if on else "")

    def lock_preview(self, container=None):
        if self._preview is not None and (container is None or container is self._preview):
            self._set_preview_look(self._preview, False)
            self._preview = None

    def preview_path(self, path):
        if not self.preview_tabs_enabled:
            return self.open_path(path)
        for g, idx, container in self.iter_all_containers():
            cfp = self._container_path(container)
            if cfp and os.path.abspath(cfp) == os.path.abspath(path):
                g.setCurrentIndex(idx)          # already open (locked or preview): just switch
                self.active_group = g
                self.update_title()
                self.update_editor_status_badges()
                self.analyze_current_tab()
                return
        old = self._preview
        old_group = None
        if old is not None:
            for g in self.tab_groups:
                if g.indexOf(old) != -1:
                    old_group = g
        try:
            new_tab_ed = self.new_tab(path, group=old_group)
        except (PermissionError, OSError) as e:
            QMessageBox.warning(self, "Cannot Open File", f"Cannot open file:\n{path}\n\n{e}")
            return
        newc = None
        for g, idx, c in self.iter_all_containers():
            cfp = self._container_path(c)
            if cfp and os.path.abspath(cfp) == os.path.abspath(path):
                newc = c
        if old is not None and old_group is not None and old_group.indexOf(old) != -1:
            i = old_group.indexOf(old)
            self._reset_container_error_state(old)
            old_group.removeTab(i)
            old.deleteLater()
            j = old_group.indexOf(newc) if newc is not None else -1
            if j != -1 and j != i:
                old_group.tabBar().moveTab(j, i)   # take the old preview's place
        self._preview = newc
        if newc is not None:
            self._set_preview_look(newc, True)

    def open_path(self, path):
        for g, idx, container in self.iter_all_containers():
            cfp = container.file_path if isinstance(container, ImageEditorContainer) else container.editor.file_path
            if cfp and os.path.abspath(cfp) == os.path.abspath(path):
                self.lock_preview(container)    # double click / Open locks a preview tab
                g.setCurrentIndex(idx)
                self.active_group = g
                self.update_title()
                self.update_editor_status_badges()
                self.analyze_current_tab()
                return container.editor if isinstance(container, EditorTabContainer) else None
        try:
            return self.new_tab(path)
        except (PermissionError, OSError) as e:
            QMessageBox.warning(self, "Cannot Open File", f"Cannot open file:\n{path}\n\n{e}")
            return None

    def open_path_at_line(self, path, line_no):
        ed = self.open_path(path)
        if ed and line_no:
            ed.setCursorPosition(max(0, line_no - 1), 0)
            ed.ensureLineVisible(max(0, line_no - 1))
            ed.setFocus()

    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open File", "", FILE_FILTERS)
        if path:
            self.open_path(path)

    def reopen_last_closed(self):
        while self.closed_files_history:
            fp = self.closed_files_history.pop()
            if os.path.isfile(fp):
                self.open_path(fp)
                return

    def open_user_keymap_json(self):
        if not os.path.isfile(KEYBINDINGS_FILE):
            self.save_hotkeys()
        self.open_path(KEYBINDINGS_FILE)

    def save_current(self):
        c = self.current_container()
        if isinstance(c, ImageEditorContainer):
            if c.file_path and c.save_file():
                self.status.showMessage(f"Saved image: {c.file_path}")
                return True
            return self.save_current_as()
        ed = self.current_editor()
        if not ed:
            return False
        if ed.file_path:
            if ed.save_file():
                lang = ed.auto_detect_and_style()
                if lang != "plain":
                    self.neural.train_text(lang, ed.text(), save=True)
                if os.path.abspath(ed.file_path) == os.path.abspath(KEYBINDINGS_FILE):
                    self.hotkeys = self.load_hotkeys()
                    for k, act in self.actions_map.items():
                        if k in self.hotkeys:
                            act.setShortcut(QKeySequence(self.hotkeys[k]))
                self.update_editor_status_badges()
                self.analyze_current_tab()
                self.status.showMessage(f"Saved: {ed.file_path}")
                return True
            return False
        return self.save_current_as()

    IMAGE_SAVE_FILTERS = (
        "PNG Image (*.png);;JPEG Image (*.jpg *.jpeg);;WebP Image (*.webp);;"
        "BMP Image (*.bmp);;GIF Image (*.gif);;Icon (*.ico);;All Files (*.*)"
    )

    def _save_image_as(self, c, path=None):
        """Save As for image tabs (the text-editor path below ignores them)."""
        if path is None:
            start = c.file_path or ""
            path, _ = QFileDialog.getSaveFileName(self, "Save Image As", start, self.IMAGE_SAVE_FILTERS)
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += ".png"
        if not c.save_file(path):
            return False
        group = next((g for g, i, w in self.iter_all_containers() if w is c), None)
        if group is not None:
            idx = group.indexOf(c)
            if idx != -1:
                group.setTabText(idx, os.path.basename(path))
        self.update_title()
        self.status.showMessage(f"Saved image: {path}")
        return True

    def save_current_as(self):
        c = self.current_container()
        if isinstance(c, ImageEditorContainer):
            return self._save_image_as(c)
        ed = self.current_editor()
        if not ed:
            return False
        path, _ = QFileDialog.getSaveFileName(self, "Save File As", "", FILE_FILTERS)
        if path and ed.save_file(path):
            c = self.current_container()
            if c and self.active_group:
                idx = self.active_group.indexOf(c)
                if idx != -1:
                    self.active_group.setTabText(idx, os.path.basename(path))
            self.update_title()
            self.update_editor_status_badges()
            self.analyze_current_tab()
            lang = ed.auto_detect_and_style()
            if lang != "plain":
                self.neural.train_text(lang, ed.text(), save=True)
            self.status.showMessage(f"Saved: {path}")
            return True
        return False

    def format_current(self):
        ed = self.current_editor()
        if not ed:
            return
        lang = ed.auto_detect_and_style()
        try:
            formatted = format_code(ed.text(), lang)
            ed.setText(formatted)
            self.status.showMessage(f"Formatted ({lang.upper()})")
            self.analyze_current_tab()
        except Exception as e:
            QMessageBox.warning(self, "Format Error", str(e))

    def choose_syntax_menu(self):
        ed = self.current_editor()
        if not ed:
            return
        menu = QMenu(self)
        for lang in SUPPORTED_LANGUAGES:
            act = menu.addAction(lang.upper())
            act.triggered.connect(lambda checked=False, l=lang: (ed.set_language_manual(l), self.analyze_current_tab()))
        menu.exec(self.lang_btn.mapToGlobal(self.lang_btn.rect().topLeft()))

    def train_brain_on_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Code Folder to Train Neural Brain")
        if folder:
            count = self.neural.train_folder(folder)
            QMessageBox.information(self, "Neural Training Complete", f"Trained neural model on {count} files.")

    def analyze_current_tab(self):
        c = self.current_container()
        im = getattr(self, "image_menus", None)
        if im is not None:
            im.update()
        if not isinstance(c, EditorTabContainer):
            self._reset_container_error_state(c)
            self.error_btn.setVisible(False)
            self.problems_list.hide()
            return

        self.error_btn.setVisible(True)
        ed = c.editor
        ed_key = id(ed)
        lang = ed.auto_detect_and_style()
        self.lang_btn.setText(lang.upper())
        self.update_editor_status_badges()

        text = ed.text()
        if not text or not text.strip():
            self.neural.reset_editor_state(ed_key)
            ed.clear_error_highlights()
            if hasattr(c, "minimap"):
                c.minimap.clear_errors()
            self.fw_label.setText("")
            self.error_btn.setText("● 0")
            self.error_btn.setStyleSheet(
                "background: transparent; color: #8F908A; font-size: 11px; padding: 2px 8px;"
            )
            self.error_btn.setToolTip("No errors — Empty editor\nClick to toggle Error Panel")
            self.problems_list.clear()
            self.problems_list.hide()
            return

        fws = sorted(self.neural.detect_active_frameworks(text[:3000], ed.file_path))
        self.fw_label.setText(f"[{', '.join(fw.title() for fw in fws)}]" if fws else "")

        errors = check_errors(
            text,
            lang,
            neural_brain=self.neural,
            file_path=ed.file_path,
            editor_key=ed_key,
        )
        ed.highlight_errors(errors)

        if hasattr(c, "minimap"):
            c.minimap.set_error_lines([ln for ln, _ in errors])

        pkgs = self.neural.get_active_error_packages(ed_key)
        pkg_note = f"Active checkers: {', '.join(p.upper() for p in pkgs)}" if pkgs else "No active error checkers"

        if errors:
            self.error_btn.setText(f"● {len(errors)}")
            self.error_btn.setStyleSheet(
                "background: transparent; color: #F92672; font-weight: bold; font-size: 11px; padding: 2px 8px;"
            )
            self.error_btn.setToolTip(f"{len(errors)} error(s) — {pkg_note}\nClick to toggle Error Panel")
        else:
            self.error_btn.setText("● 0")
            self.error_btn.setStyleSheet(
                "background: transparent; color: #8F908A; font-size: 11px; padding: 2px 8px;"
            )
            self.error_btn.setToolTip(f"No errors — {pkg_note}\nClick to toggle Error Panel")

        self.problems_list.clear()
        if errors:
            for line_no, msg in errors:
                item = QListWidgetItem(f"Line {line_no}: {msg}")
                item.setData(Qt.ItemDataRole.UserRole, line_no)
                self.problems_list.addItem(item)
            if self.error_panel_enabled:
                self.problems_list.show()
            else:
                self.problems_list.hide()
        else:
            self.problems_list.hide()

    def jump_to_problem(self, item):
        ed = self.current_editor()
        line_no = item.data(Qt.ItemDataRole.UserRole)
        if ed and line_no:
            ed.setCursorPosition(max(0, line_no - 1), 0)
            ed.ensureLineVisible(max(0, line_no - 1))
            ed.setFocus()

    def toggle_find_bar(self):
        if self.find_bar.isVisible():
            self.find_bar.hide()
        else:
            self.find_bar.show()
            ed = self.current_editor()
            if ed and ed.hasSelectedText():
                self.find_input.setText(ed.selectedText())
            self.find_input.setFocus()
            self.find_input.selectAll()

    def open_find_in_files(self):
        self.project_search.set_folders(self.sidebar.folder_paths)
        ed = self.current_editor()
        sel = ed.selectedText() if (ed and ed.hasSelectedText()) else ""
        self.project_search.activate(sel)

    def find_next(self):
        ed = self.current_editor()
        q = self.find_input.text()
        if ed and q:
            if not self._find(ed, q, True):
                self.status.showMessage(f"Not found: {q}", 3000)

    def _find(self, ed, q, forward):
        if forward is False and ed.hasSelectedText():
            l1, c1, _, _ = ed.getSelection()
            ed.setCursorPosition(l1, c1)
        return ed.findFirst(q, self.find_regex.isChecked(), self.find_case.isChecked(),
                            self.find_word.isChecked(), True, forward)

    def find_prev(self):
        ed = self.current_editor()
        q = self.find_input.text()
        if ed and q and not self._find(ed, q, False):
            self.status.showMessage(f"Not found: {q}", 3000)

    def replace_one(self):
        ed = self.current_editor()
        if ed and ed.hasSelectedText():
            ed.replaceSelectedText(self.replace_input.text())
        self.find_next()

    def replace_all(self):
        ed = self.current_editor()
        q = self.find_input.text()
        rep = self.replace_input.text()
        if not ed or not q:
            return
        text = ed.text()
        flags = 0 if self.find_case.isChecked() else re.IGNORECASE
        pattern = q if self.find_regex.isChecked() else re.escape(q)
        if self.find_word.isChecked():
            pattern = r"\b(?:" + pattern + r")\b"
        try:
            rx = re.compile(pattern, flags | re.MULTILINE)
            repl = rep if self.find_regex.isChecked() else rep.replace("\\", "\\\\")
            new_text, count = rx.subn(repl, text)
        except re.error as e:
            self.status.showMessage(f"Bad search pattern: {e}", 5000)
            return
        if count > 0:
            ed.replace_whole_text(new_text)
            self.status.showMessage(f"Replaced {count} occurrence(s)")
        else:
            self.status.showMessage("Nothing to replace", 3000)

    def open_goto_anything(self):
        items = [(rel, full) for rel, full in self.indexer.files]
        ed = self.current_editor()

        def handle_choice(data):
            target, line_no = data
            if target == "__CURRENT_LINE__" and ed and line_no:
                ed.setCursorPosition(max(0, line_no - 1), 0)
                ed.ensureLineVisible(max(0, line_no - 1))
                ed.setFocus()
            elif target:
                self.open_path_at_line(target, line_no)

        dlg = QuickPalette(
            "Goto Anything (Ctrl+P)",
            "Type filename, file:line, or @symbol...",
            items,
            handle_choice,
            symbols_provider=(lambda: ProjectIndexer.extract_symbols(ed.text())) if ed else None,
            parent=self,
        )
        dlg.exec()

    def open_goto_symbol(self):
        ed = self.current_editor()
        if not ed:
            return
        symbols = ProjectIndexer.extract_symbols(ed.text())
        if not symbols:
            self.status.showMessage("No symbols found in current file")
            return
        items = [(f"{name}  (Line {ln})", ("__CURRENT_LINE__", ln)) for name, ln in symbols]
        dlg = QuickPalette(
            "Goto Symbol (Ctrl+R)",
            "Type function, class, or heading...",
            items,
            lambda data: (ed.setCursorPosition(max(0, data[1] - 1), 0), ed.setFocus()),
            parent=self,
        )
        dlg.exec()

    def _wp_core_symbols(self):
        """WordPress core function/class -> 'wp-includes/file.php:line' (bundled list, loaded once)."""
        if getattr(self, "_wp_core", None) is None:
            self._wp_core = {}
            try:
                with open(os.path.join(BASE_DIR, "data", "wp_core.json"), "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("symbols"), dict):
                    self._wp_core = data["symbols"]
            except (OSError, ValueError):
                pass
        return self._wp_core

    def _on_hover_dwell(self, ed, pos, x, y):
        """Mouse rests on a word: show where it is defined (Sublime-style popup)."""
        if pos < 0:
            return
        line, col = ed.lineIndexFromPosition(pos)
        word = ed.wordAtLineIndex(line, col)
        if not word:
            self._def_popup.hide()
            return
        here = os.path.abspath(ed.file_path) if ed.file_path else None
        hits = [
            (fp, ln) for fp, ln in self.indexer.lookup_definition(word)
            if not (here and os.path.abspath(fp) == here and ln == line + 1)
        ]
        if not hits:
            core = self._wp_core_symbols().get(word) if here and here.lower().endswith(".php") else None
            if not core:
                self._def_popup.hide()
                return
            if self._def_popup.isVisible() and self._def_popup.word == word:
                self._def_popup._hide_timer.stop()
                return
            self._def_popup.show_core(word, core, ed.mapToGlobal(QPoint(x, y + 22)))
            return
        if self._def_popup.isVisible() and self._def_popup.word == word:
            self._def_popup._hide_timer.stop()
            return
        self._def_popup.show_definitions(word, hits, ed.mapToGlobal(QPoint(x, y + 22)))

    def goto_definition(self):
        """F12: Jumps to the definition of the function or class under the cursor across the project."""
        ed = self.current_editor()
        if not ed:
            return
        line, col = ed.getCursorPosition()
        word = ed.wordAtLineIndex(line, col)
        if not word:
            return
        hits = self.indexer.lookup_definition(word)
        if not hits:
            self.status.showMessage(f"No definition found for '{word}'")
            return
        if len(hits) == 1:
            self.open_path_at_line(hits[0][0], hits[0][1])
        else:
            items = [(f"{os.path.basename(fp)}:{ln}  ({fp})", (fp, ln)) for fp, ln in hits]
            dlg = QuickPalette(
                f"Definitions for '{word}'",
                "Select definition...",
                items,
                lambda data: self.open_path_at_line(data[0], data[1]),
                parent=self,
            )
            dlg.exec()

    def open_command_palette(self):
        cmds = [
            ("File: New File", self.new_tab),
            ("File: Open File", self.open_file_dialog),
            ("File: Add Folder to Project", self.open_folder_dialog),
            ("File: Reopen Closed File (Ctrl+Shift+T)", self.reopen_last_closed),
            ("File: Save", self.save_current),
            ("Edit: Duplicate Line (Ctrl+D)", lambda: self.current_editor() and self.current_editor().duplicate_line()),
            ("Edit: Toggle Comment (Ctrl+/)", lambda: self.current_editor() and self.current_editor().toggle_comment()),
            ("Edit: Format Code (Ctrl+Alt+F)", self.format_current),
            ("Find: Find in Files (Ctrl+Shift+F)", self.open_find_in_files),
            ("Goto: Goto Anything (Ctrl+P)", self.open_goto_anything),
            ("Goto: Goto Definition (F12)", self.goto_definition),
            ("View: Toggle Sidebar (Ctrl+Shift+S)", self.toggle_sidebar),
            ("View: Toggle Minimap (Ctrl+M)", self.toggle_minimap),
            ("View: Layout Single (Alt+Shift+1)", lambda: self.set_editor_layout("single")),
            ("View: Layout 2 Columns (Alt+Shift+2)", lambda: self.set_editor_layout("cols_2")),
            ("View: Layout 3 Columns (Alt+Shift+3)", lambda: self.set_editor_layout("cols_3")),
            ("View: Layout 4 Grid (Alt+Shift+5)", lambda: self.set_editor_layout("grid_4")),
            ("Tools: Check Errors / Show Error Panel (Ctrl+Shift+E)", self.toggle_error_panel),
            ("Preferences: Settings & Key Bindings", self.customize_hotkeys),
            ("Help: About LitePad", self.show_about_dialog),
        ]
        dlg = QuickPalette("Command Palette", "Type a command...", cmds, lambda cb: cb(), parent=self)
        dlg.exec()

    def customize_hotkeys(self):
        dlg = PreferencesDialog(
            self.settings, DEFAULT_SETTINGS, self.hotkeys, DEFAULT_HOTKEYS, self.actions_map, self
        )
        if dlg.exec():
            self.settings, self.hotkeys = dlg.get_results()
            self.save_settings()
            self.save_hotkeys()
            self.word_wrap_enabled = bool(self.settings.get("word_wrap", False))
            for key, act in self.actions_map.items():
                if key in self.hotkeys:
                    act.setShortcut(QKeySequence(self.hotkeys[key]))
            for _, _, container in self.iter_all_containers():
                if hasattr(container, "editor"):
                    self.apply_editor_settings(container.editor)
            self.status.showMessage("Preferences & key bindings saved")

    def close_active_tab(self):
        g = self.active_group if self.active_group is not None else self.tab_groups[0]
        self.close_tab_in_group(g, g.currentIndex())

    def close_tab_in_group(self, group, index):
        if index < 0 or index >= group.count():
            return
        container = group.widget(index)
        ed = container if isinstance(container, ImageEditorContainer) else (container.editor if isinstance(container, EditorTabContainer) else None)
        if ed and ed.isModified():
            reply = QMessageBox.question(
                self,
                "Unsaved Changes",
                "Save changes before closing?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Save:
                group.setCurrentIndex(index)
                self.active_group = group
                if not self.save_current():
                    return
            elif reply == QMessageBox.StandardButton.Cancel:
                return
        if ed and ed.file_path:
            self.closed_files_history.append(ed.file_path)
        self._reset_container_error_state(container)
        if container is self._preview:
            self._preview = None
        group.removeTab(index)
        container.deleteLater()
        if group.count() == 0:
            self.new_tab(group=group)
        self.update_editor_status_badges()
        self.analyze_current_tab()

    def save_session(self):
        open_files = []
        for _, _, container in self.iter_all_containers():
            fp = container.file_path if isinstance(container, ImageEditorContainer) else container.editor.file_path
            if fp and os.path.isfile(fp):
                open_files.append(fp)
        data = {
            "folders": self.sidebar.folder_paths,
            "sidebar_visible": self.sidebar.isVisible(),
            "sidebar_width": self._sidebar_width,
            "open_files": open_files,
            "active_index": self.tab_groups[0].currentIndex() if self.tab_groups else 0,
        }
        try:
            atomic_write_json(SESSION_FILE, data, indent=2)
        except OSError:
            pass

    def restore_session(self):
        data = {}
        if os.path.isfile(SESSION_FILE):
            try:
                with open(SESSION_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
        if not isinstance(data, dict):
            data = {}
        try:
            self._sidebar_width = max(160, int(data.get("sidebar_width", 240)))
        except (TypeError, ValueError):
            self._sidebar_width = 240
        folders = data.get("folders", [])
        if not isinstance(folders, list):
            folders = []
        if not folders and isinstance(data.get("last_folder"), str) and data["last_folder"]:
            folders = [data["last_folder"]]
        folders = [fp for fp in folders if isinstance(fp, str) and fp]
        for fp in folders:
            self.sidebar.add_folder(fp, emit_signal=False)
        if self.sidebar.folder_paths:
            self.neural.scan_workspace_frameworks(self.sidebar.folder_paths)
            self._start_indexing(self.sidebar.folder_paths)
            self.project_search.set_folders(self.sidebar.folder_paths)
            if bool(data.get("sidebar_visible", True)):
                self.sidebar.show()
                self.main_splitter.setSizes([self._sidebar_width, max(600, self.width() - self._sidebar_width)])

        restored = 0
        open_files = data.get("open_files", [])
        if not isinstance(open_files, list):
            open_files = []
        for fp in open_files:
            if isinstance(fp, str) and os.path.isfile(fp):
                try:
                    self.new_tab(fp)
                    restored += 1
                except OSError:
                    pass
        if restored == 0:
            self.new_tab()
        else:
            idx = data.get("active_index", 0)
            if isinstance(idx, int) and 0 <= idx < self.tab_groups[0].count():
                self.tab_groups[0].setCurrentIndex(idx)

    def trigger_undo(self):
        c = self.current_container()
        if not c:
            return
        if isinstance(c, ImageEditorContainer):
            c.undo()
        elif hasattr(c, "editor"):
            c.editor.undo()

    def trigger_redo(self):
        c = self.current_container()
        if not c:
            return
        if isinstance(c, ImageEditorContainer):
            c.redo()
        elif hasattr(c, "editor"):
            c.editor.redo()

    def keyPressEvent(self, event):
        mods = event.modifiers()
        has_ctrl = bool(mods & Qt.KeyboardModifier.ControlModifier)
        has_shift = bool(mods & Qt.KeyboardModifier.ShiftModifier)
        has_alt = bool(mods & Qt.KeyboardModifier.AltModifier)
        if has_ctrl and has_shift and not has_alt and event.key() == Qt.Key.Key_Z:
            self.trigger_redo()
            event.accept()
            return
        if has_ctrl and has_alt and not has_shift and event.key() == Qt.Key.Key_Z:
            self.trigger_undo()
            event.accept()
            return
        super().keyPressEvent(event)

    def _confirm_close_all(self):
        """Ask about every modified tab. Returns False if the user cancels."""
        for g, idx, container in list(self.iter_all_containers()):
            ed = container if isinstance(container, ImageEditorContainer) else getattr(container, "editor", None)
            if ed is None or not ed.isModified():
                continue
            g.setCurrentIndex(idx)
            self.active_group = g
            name = g.tabText(idx).rstrip("*").strip() or "untitled"
            reply = QMessageBox.question(
                self, "Unsaved Changes", f"Save changes to {name} before closing?",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return False
            if reply == QMessageBox.StandardButton.Save and not self.save_current():
                return False
        return True

    def _on_app_state_changed(self, state):
        if state == Qt.ApplicationState.ApplicationActive:
            QTimer.singleShot(50, self._check_external_changes)

    def _check_external_changes(self):
        """Reload files changed by another program (silently if unsaved edits are absent)."""
        if getattr(self, "_checking_external", False):
            return
        self._checking_external = True
        try:
            for g, idx, container in list(self.iter_all_containers()):
                ed = getattr(container, "editor", None)
                if ed is None or not ed.file_path:
                    continue
                known = getattr(ed, "_disk_mtime", None)
                try:
                    now = os.path.getmtime(ed.file_path)
                except OSError:
                    continue
                if known is None or now == known:
                    continue
                ed._disk_mtime = now
                if ed.isModified():
                    reply = QMessageBox.question(
                        self, "File Changed on Disk",
                        f"{os.path.basename(ed.file_path)} was changed by another program.\n"
                        "Reload it and lose your unsaved edits?",
                    )
                    if reply != QMessageBox.StandardButton.Yes:
                        continue
                try:
                    ed.reload_from_disk()
                    self.status.showMessage(f"Reloaded (changed on disk): {ed.file_path}", 5000)
                except OSError:
                    pass
        finally:
            self._checking_external = False

    def closeEvent(self, event):
        if not self._confirm_close_all():
            event.ignore()
            return
        self.save_session()
        self._index_generation += 1
        for w in list(self._index_workers):
            w.wait(3000)
        super().closeEvent(event)


if __name__ == "__main__":
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("smartupworld.litepad.editor.1.0")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app_icon = None
    for name in ("icon.ico", "icon.png"):
        fp = os.path.join(BASE_DIR, name)
        if os.path.isfile(fp):
            ic = QIcon(fp)
            if not ic.isNull():
                app_icon = ic
                app.setWindowIcon(app_icon)
                break
    window = LitePadApp()
    if app_icon and not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.show()
    sys.exit(app.exec())