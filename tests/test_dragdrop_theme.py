"""Drag-and-drop and HTML highlight checks (headless Qt)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6.Qsci")

from PyQt6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl  # noqa: E402
from PyQt6.QtGui import QDragEnterEvent, QDropEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402
from PyQt6.Qsci import QsciScintilla  # noqa: E402

import litepad  # noqa: E402
import theme_monokai as tm  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def app(qapp):
    with open(litepad.SESSION_FILE, "w", encoding="utf-8") as f:
        f.write("{}")
    w = litepad.LitePadApp()
    w.show()
    yield w
    w.lint_timer.stop()
    w.close()


def _mime(paths):
    m = QMimeData()
    m.setUrls([QUrl.fromLocalFile(p) for p in paths])
    return m


def _drop(widget, mime):
    pt = QPointF(5, 5)
    enter = QDragEnterEvent(QPoint(5, 5), Qt.DropAction.CopyAction, mime,
                            Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, enter)
    ev = QDropEvent(pt, Qt.DropAction.CopyAction, mime,
                    Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, ev)
    QApplication.processEvents()
    return enter.isAccepted(), ev.isAccepted()


def test_drop_file_on_editor_opens_tab(app, tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("hello", encoding="utf-8")
    ed = app.current_editor()
    acc_enter, acc_drop = _drop(ed.viewport(), _mime([str(f)]))
    assert acc_enter and acc_drop
    QApplication.processEvents()
    paths = [c.editor.file_path for _, _, c in app.iter_all_containers() if hasattr(c, "editor")]
    assert os.path.normpath(str(f)) in [os.path.normpath(p) for p in paths if p]


def test_drop_folder_adds_to_sidebar(app, tmp_path):
    (tmp_path / "x.txt").write_text("1", encoding="utf-8")
    _drop(app.current_editor().viewport(), _mime([str(tmp_path)]))
    QApplication.processEvents()
    assert os.path.normpath(str(tmp_path)) in [os.path.normpath(p) for p in app.sidebar.folder_paths]


def test_sidebar_drag_mime_has_file_url(app, tmp_path):
    f = tmp_path / "b.txt"
    f.write_text("x", encoding="utf-8")
    app.sidebar.add_folder(str(tmp_path), emit_signal=False)
    root = app.sidebar.model.item(0)
    child = root.child(0)
    md = app.sidebar.model.mimeData([child.index()])
    assert md is not None and md.urls()[0].toLocalFile().endswith("b.txt")


def test_html5_footer_tag_has_separate_attribute_colors(qapp):
    ed = QsciScintilla()
    ed.setText('<footer class="site-footer" id="x">\n</footer>')
    lx = tm.build_monokai_lexer("html", ed)
    ed.setLexer(lx)
    ed.SendScintilla(ed.SCI_COLOURISE, 0, -1)
    text = ed.text()
    tag_style = ed.SendScintilla(ed.SCI_GETSTYLEAT, text.index("footer"))
    attr_style = ed.SendScintilla(ed.SCI_GETSTYLEAT, text.index("class"))
    val_style = ed.SendScintilla(ed.SCI_GETSTYLEAT, text.index("site-footer"))
    assert lx.color(tag_style).name() == "#f92672"
    assert lx.color(attr_style).name() == "#a6e22e"
    assert lx.color(val_style).name() == "#e6db74"


# ---- file safety ----
def test_utf16_roundtrip_keeps_encoding(app, tmp_path):
    f = tmp_path / "u16.txt"
    f.write_bytes("héllo wörld\nline2".encode("utf-16"))
    ed = app.open_path(str(f))
    assert "héllo" in ed.text() and ed._file_encoding == "utf-16"
    ed.insert("X")
    assert ed.save_file()
    assert f.read_bytes().startswith((b"\xff\xfe", b"\xfe\xff"))
    assert f.read_bytes().decode("utf-16").endswith("line2X")


def test_binary_file_not_opened(app, tmp_path, monkeypatch):
    f = tmp_path / "x.bin"
    f.write_bytes(b"\x00\x01\x02abc\x00")
    monkeypatch.setattr(litepad.QMessageBox, "warning", lambda *a, **k: None)
    assert app.open_path(str(f)) is None
    assert all(getattr(c, "editor", None) is None or c.editor.file_path != str(f)
               for _, _, c in app.iter_all_containers())


def test_cp1252_file_with_emoji_saves_as_utf8(app, tmp_path):
    f = tmp_path / "c.txt"
    f.write_bytes("caf\xe9".encode("latin-1"))
    ed = app.open_path(str(f))
    assert ed._file_encoding == "cp1252"
    ed.append("😀")
    assert ed.save_file()
    assert "😀" in f.read_text(encoding="utf-8")


def test_replace_whole_text_is_undoable(app):
    ed = app.current_editor()
    ed.setText("a\nb\nc\n")
    ed.setModified(False)
    assert ed.replace_whole_text("A\nB\nC\n")
    assert ed.text() == "A\nB\nC\n"
    ed.undo()
    assert ed.text() == "a\nb\nc\n"


def test_replace_all_regex_and_case(app):
    ed = app.current_editor()
    ed.setText("Foo foo FOO")
    app.find_input.setText("foo")
    app.replace_input.setText("x")
    app.replace_all()
    assert ed.text() == "x x x"
    ed.setText("Foo foo")
    app.find_case.setChecked(True)
    app.replace_all()
    assert ed.text() == "Foo x"
    app.find_case.setChecked(False)


def test_close_with_unsaved_can_be_cancelled(app, monkeypatch):
    ed = app.current_editor()
    ed.setText("changed")
    monkeypatch.setattr(litepad.QMessageBox, "question",
                        lambda *a, **k: litepad.QMessageBox.StandardButton.Cancel)
    assert app._confirm_close_all() is False


def test_external_change_reloads_unmodified(app, tmp_path):
    f = tmp_path / "e.txt"
    f.write_text("one", encoding="utf-8")
    ed = app.open_path(str(f))
    f.write_text("two", encoding="utf-8")
    os.utime(f, (ed._disk_mtime + 5, ed._disk_mtime + 5))
    app._check_external_changes()
    assert ed.text() == "two"


def test_font_size_setting_survives_lexer_rebuild(app):
    app.settings["font_size"] = 14
    ed = app.current_editor()
    app.apply_editor_settings(ed)
    ed.set_language_manual("html")
    assert ed.lexer().font(0).pointSize() == 14
    app.settings["font_size"] = 10
    app.apply_editor_settings(ed)


# ---- image editor ----
def _make_png(path, color="#336699", size=(40, 30)):
    from PyQt6.QtGui import QImage, QColor
    im = QImage(size[0], size[1], QImage.Format.Format_ARGB32)
    im.fill(QColor(color))
    assert im.save(str(path))


def test_image_brightness_contrast_and_blur(app, tmp_path):
    from PyQt6.QtGui import QColor
    f = tmp_path / "i.png"
    _make_png(f)
    app.open_path(str(f))
    c = app.current_container()
    base = QColor(c.canvas.image.pixel(5, 5)).red()
    c.canvas.adjust_brightness_contrast(50, 0)
    assert QColor(c.canvas.image.pixel(5, 5)).red() > base
    assert QColor(c.canvas.image.pixel(5, 5)).alpha() == 255
    c.canvas.undo()
    assert QColor(c.canvas.image.pixel(5, 5)).red() == base
    c.canvas.apply_blur(4)
    assert c.canvas.image.width() == 40


def test_image_save_jpeg_flattens_transparency(app, tmp_path):
    from PyQt6.QtGui import QImage, QColor
    f = tmp_path / "t.png"
    im = QImage(10, 10, QImage.Format.Format_ARGB32)
    im.fill(QColor(0, 0, 0, 0))
    im.save(str(f))
    app.open_path(str(f))
    c = app.current_container()
    out = tmp_path / "t.jpg"
    assert c.canvas.save_file(str(out))
    px = QColor(QImage(str(out)).pixel(5, 5))
    assert px.red() > 240 and px.green() > 240  # white, not black


def test_css_comment_uses_block_comment(app):
    ed = app.current_editor()
    ed.setText("a { color: red; }")
    ed.set_language_manual("css")
    ed.setCursorPosition(0, 0)
    ed.toggle_comment()
    assert ed.text().strip() == "/* a { color: red; } */"
    ed.toggle_comment()
    assert ed.text().strip() == "a { color: red; }"


def test_gutter_stays_dark_after_lexer_rebuild(app):
    ed = app.current_editor()
    ed.setText("<?php\nif (1) {\n}\n")
    ed.set_language_manual("php")
    app.apply_editor_settings(ed)
    assert ed.SendScintilla(2482, 33) == 0x222827  # line-number back colour #272822 (BGR)
    ed.set_language_manual("html")
    assert ed.SendScintilla(2482, 33) == 0x222827


def test_phase1_visual_settings(app):
    ed = app.current_editor()
    app.settings["rulers"] = [80, 120]
    app.apply_editor_settings(ed)
    assert ed.SendScintilla(2362) == 3  # SCI_GETEDGEMODE == EDGE_MULTILINE
    app.settings["rulers"] = []
    app.apply_editor_settings(ed)
    assert ed.SendScintilla(2362) == 0
    before = int(app.settings.get("font_size", 10))
    app.change_font_size(2)
    assert app.settings["font_size"] == before + 2
    app.change_font_size(-2)
    assert ed.SendScintilla(2189) == 1  # SCI_GETCARETWIDTH
    assert "font_decrease" in app.actions_map


# ---- basic editing round ----
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtGui import QKeySequence  # noqa: E402


def _ed(app, text="", lang="plain"):
    ed = app.current_editor()
    ed.setText(text)
    ed.set_language_manual(lang)
    ed.setCursorPosition(0, 0)
    ed.setFocus()
    return ed


def test_ctrl_d_duplicates_line_and_chords_exist(app):
    assert app.actions_map["duplicate_line"].shortcut() == QKeySequence("Ctrl+D")
    assert app.actions_map["select_next"].shortcut() == QKeySequence("Ctrl+Shift+D")
    assert app.actions_map["toggle_sidebar"].shortcut() == QKeySequence("Ctrl+K, Ctrl+B")
    assert app.actions_map["save_as"].shortcut() == QKeySequence("Ctrl+Shift+S")
    ed = _ed(app, "one\ntwo\n")
    ed.duplicate_line()
    assert ed.text().startswith("one\none\ntwo")


def test_old_saved_hotkeys_are_migrated(app, tmp_path, monkeypatch):
    f = tmp_path / "kb.json"
    f.write_text('{"duplicate_line": "Ctrl+Shift+D", "save_file": "Ctrl+Alt+Q"}', encoding="utf-8")
    monkeypatch.setattr(litepad, "KEYBINDINGS_FILE", str(f))
    hk = app.load_hotkeys()
    assert hk["duplicate_line"] == "Ctrl+D" and hk["save_file"] == "Ctrl+Alt+Q"


def test_auto_close_and_overtype(app):
    ed = _ed(app)
    QTest.keyClicks(ed, "foo(")
    assert ed.text() == "foo()"
    QTest.keyClicks(ed, ")")
    assert ed.text() == "foo()" and ed.getCursorPosition() == (0, 5)
    ed = _ed(app)
    QTest.keyClicks(ed, '"a')
    assert ed.text() == '"a"'
    ed = _ed(app, "don")
    ed.setCursorPosition(0, 3)
    QTest.keyClicks(ed, "'t")
    assert ed.text() == "don't"


def test_backspace_deletes_pair_and_wrap_selection(app):
    ed = _ed(app)
    QTest.keyClicks(ed, "[")
    assert ed.text() == "[]"
    QTest.keyClick(ed, Qt.Key.Key_Backspace)
    assert ed.text() == ""
    ed = _ed(app, "word")
    ed.setSelection(0, 0, 0, 4)
    QTest.keyClicks(ed, "(")
    assert ed.text() == "(word)"


def test_enter_indents_after_brace_and_between_braces(app):
    ed = _ed(app, "if (a) {", "php")
    ed.setCursorPosition(0, 8)
    QTest.keyClick(ed, Qt.Key.Key_Return)
    assert ed.text() == "if (a) {\n    "
    ed = _ed(app, "{}", "php")
    ed.setCursorPosition(0, 1)
    QTest.keyClick(ed, Qt.Key.Key_Return)
    assert ed.text() == "{\n    \n}" and ed.getCursorPosition() == (1, 4)


def test_html_close_tag_on_slash(app):
    ed = _ed(app, "<div><span>hi", "html")
    ed.setCursorPosition(0, 13)
    QTest.keyClicks(ed, "</")
    assert ed.text() == "<div><span>hi</span>"


def test_matching_tag_is_highlighted(app):
    ed = _ed(app, "<footer id='a'>\n<?php if ($x < 2) {} ?>\n</footer>", "html")
    ed.setCursorPosition(0, 3)
    ed.update_highlights()
    # indicator 9 must cover both "footer" names
    assert ed.SendScintilla(2506, 1) & (1 << ed.TAG_INDICATOR)  # SCI_INDICATORALLONFOR
    last = ed.text().encode().rindex(b"footer")
    assert ed.SendScintilla(2506, last) & (1 << ed.TAG_INDICATOR)


def test_selected_word_highlights_other_copies(app):
    ed = _ed(app, "alpha beta alpha")
    ed.setSelection(0, 0, 0, 5)
    ed.update_highlights()
    assert ed.SendScintilla(2506, 11) & (1 << ed.WORD_INDICATOR)


def test_cut_of_folded_line_takes_hidden_lines(app):
    ed = _ed(app, "<div>\n<p>\nx\n</p>\n</div>\nafter\n", "html")
    ed.SendScintilla(ed.SCI_COLOURISE, 0, -1)
    ed.SendScintilla(2231, 0)  # SCI_TOGGLEFOLD: collapse the <div> block
    assert not ed.SendScintilla(2230, 0)
    ed.setCursorPosition(0, 0)
    ed.cut()
    assert ed.text() == "after\n"
    assert QApplication.clipboard().text().replace("\r\n", "\n") == "<div>\n<p>\nx\n</p>\n</div>\n"


def test_misc_line_commands(app):
    ed = _ed(app, "b\na\nc\n")
    ed.sort_lines()
    assert ed.text().startswith("a\nb\nc")
    ed = _ed(app, "    x", "php")
    ed.setCursorPosition(0, 5)
    ed.insert_line(True)
    assert ed.text() == "    x\n    "
    ed = _ed(app, "abc")
    ed.setSelection(0, 0, 0, 3)
    ed.change_case(True)
    assert ed.text() == "ABC"
    ed = _ed(app, "a\nb")
    ed.setSelection(0, 0, 1, 1)
    ed.indent_lines(True)
    assert ed.text() == "    a\n    b"
    ed.indent_lines(False)
    assert ed.text() == "a\nb"
    ed = _ed(app, "x\ny\nz")
    ed.setCursorPosition(1, 0)
    ed.toggle_bookmark()
    ed.setCursorPosition(0, 0)
    ed.goto_bookmark(True)
    assert ed.getCursorPosition()[0] == 1


def test_preview_tabs(tmp_path):
    import litepad
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    w = litepad.LitePadApp()
    files = []
    for n in ("a.txt", "b.txt", "c.txt"):
        p = tmp_path / n
        p.write_text("x\n")
        files.append(str(p))
    count = lambda: sum(1 for _ in w.iter_all_containers())
    w.preview_path(files[0]); n1 = count()
    w.preview_path(files[1])                       # replaces preview
    assert count() == n1
    paths = [w._container_path(c) for _, _, c in w.iter_all_containers()]
    assert files[0] not in paths and files[1] in paths
    w.open_path(files[1])                          # double click locks
    assert w._preview is None
    w.preview_path(files[2])                       # new preview next to locked one
    assert count() == n1 + 1
    ed = w.current_editor(); ed.insertAt("zz", 0, 0)   # edit locks
    assert w._preview is None
    w.preview_path(files[0])
    assert w._preview is not None and count() == n1 + 2
    w.preview_path(files[1])                       # already open: switch, no new tab
    assert count() == n1 + 2 and w._preview is not None
    w.preview_path(files[2])                       # still locked tab c
    assert count() == n1 + 2


def test_error_marker_and_no_php_semicolon_false_positive():
    import litepad
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    w = litepad.LitePadApp(); ed = w.current_editor()
    ed.setText("a\nb\nc\n"); ed.highlight_errors([(2, "x")])
    assert ed.markersAtLine(1) & (1 << ed.ERROR_DOT_MARKER)
    assert not ed.markersAtLine(0) & (1 << ed.ERROR_DOT_MARKER)
    ed.clear_error_highlights()
    assert not ed.markersAtLine(1) & (1 << ed.ERROR_DOT_MARKER)
    src = "<?php if (x() > 1) : // Are there comments? ?>\n<?php echo 1 ?>\n"
    errs = w.neural.detect_anomalies("php", src, active_packages={"php"})
    assert not [e for e in errs if "missing ';' before" in e[1]]


def test_fold_badge_click_unfolds():
    import litepad
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest
    from PyQt6.QtCore import Qt, QPoint
    app = QApplication.instance() or QApplication([])
    w = litepad.LitePadApp(); w.resize(520, 200); w.show(); ed = w.current_editor()
    ed.setText("<div>\n  <p>\n  </p>\n</div>\n<p>x</p>\n"); ed.set_language_manual("html")
    ed.SendScintilla(ed.SCI_COLOURISE, 0, -1); app.processEvents()
    ed.toggle_fold_line(0)
    assert ed.SendScintilla(2230, 0) == 0
    ex = ed.SendScintilla(2164, ed.SendScintilla(2136, 0))
    QTest.mouseClick(ed.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(ex + 12, 10))
    assert ed.SendScintilla(2230, 0) == 1


def test_bracket_underline_not_for_angle_brackets():
    import litepad
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    w = litepad.LitePadApp(); ed = w.current_editor()
    ed.setText("<a (b)>"); ed.set_language_manual("html")
    ed.setCursorPosition(0, 1); ed.update_highlights()
    assert ed._bracket_pair_at_cursor() is None          # '<' never matched
    ed.setCursorPosition(0, 4); ed.update_highlights()
    assert ed._bracket_pair_at_cursor() == (3, 5)


def test_bracket_matcher_survives_non_ascii_text():
    import litepad
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    w = litepad.LitePadApp(); ed = w.current_editor()
    ed.setText("é(ü) বাংলা •"); ed.set_language_manual("php")
    for col in range(0, 12):
        ed.setCursorPosition(0, col); ed.update_highlights(); ed.jump_to_matching_bracket()
