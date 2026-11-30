"""Headless Qt checks (skipped when PyQt6 / QScintilla are not installed)."""
import json
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6.Qsci")

from PyQt6.QtWidgets import QApplication  # noqa: E402

import litepad  # noqa: E402

BAD_PY = "def f(:\n    pass\n"
GOOD_PY = "def f():\n    pass\n"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _write_session(payload):
    with open(litepad.SESSION_FILE, "w", encoding="utf-8") as f:
        f.write(payload if isinstance(payload, str) else json.dumps(payload))


@pytest.fixture
def app(qapp):
    _write_session({})
    w = litepad.LitePadApp()
    yield w
    w.lint_timer.stop()
    w.close()


def _pump(app_window):
    """Fire the lint timer immediately instead of waiting 250 ms."""
    app_window.lint_timer.stop()
    app_window._run_pending_lint()


def _two_panes(app_window):
    app_window.set_editor_layout("cols_2")
    c1 = app_window.tab_groups[0].currentWidget()
    c2 = app_window.tab_groups[1].currentWidget()
    app_window.active_group = app_window.tab_groups[0]
    return c1, c2


def test_inactive_pane_edit_updates_its_minimap(app):
    c1, c2 = _two_panes(app)
    c2.editor.setText(BAD_PY)  # edit while pane 1 is the active pane
    assert app.current_container() is c1
    _pump(app)
    assert c2.minimap._error_lines, "inactive pane minimap must show the new error"
    assert not c1.minimap._error_lines


def test_inactive_pane_fix_clears_stale_ticks(app):
    c1, c2 = _two_panes(app)
    c2.editor.setText(BAD_PY)
    _pump(app)
    assert c2.minimap._error_lines
    c2.editor.setText(GOOD_PY)
    _pump(app)
    assert not c2.minimap._error_lines


def test_inactive_pane_emptied_clears_ticks(app):
    c1, c2 = _two_panes(app)
    c2.editor.setText(BAD_PY)
    _pump(app)
    c2.editor.setText("")
    _pump(app)
    assert not c2.minimap._error_lines


def test_non_current_tab_in_active_pane_is_refreshed(app):
    app.new_tab()
    group = app.tab_groups[0]
    first, second = group.widget(0), group.widget(1)
    first.editor.setText(BAD_PY)
    group.setCurrentIndex(1)
    assert app.current_container() is second
    first.editor.setText(BAD_PY + "\n")
    _pump(app)
    assert first.minimap._error_lines


def test_pending_set_cleared_on_close(app):
    app.new_tab()
    group = app.tab_groups[0]
    c = group.widget(1)
    c.editor.setText(BAD_PY)
    assert id(c) in app._lint_pending
    c.editor.setModified(False)  # no modal 'save changes?' dialog in headless runs
    app.close_tab_in_group(group, 1)
    assert id(c) not in app._lint_pending


def test_large_file_guard_still_applies_in_inactive_pane(app):
    c1, c2 = _two_panes(app)
    c2.editor.setText("x = 1\n" * 10_050)
    _pump(app)
    assert not c2.minimap._error_lines


@pytest.mark.parametrize(
    "payload",
    ["[]", "null", "42", '"text"', "{not json", "",
     {"sidebar_width": "wide", "folders": "C:/x", "open_files": 7, "active_index": "1"},
     {"folders": [None, 3, ""], "open_files": [None, 5, "Z:/missing.py"], "active_index": 99}],
)
def test_corrupt_session_does_not_crash_startup(qapp, payload):
    _write_session(payload)
    w = litepad.LitePadApp()
    try:
        assert w.tab_groups and w.tab_groups[0].count() >= 1
    finally:
        w.lint_timer.stop()
        w.close()
        _write_session({})


def test_session_roundtrip_restores_open_files(qapp, tmp_path):
    f1 = tmp_path / "a.py"
    f2 = tmp_path / "b.py"
    f1.write_text(GOOD_PY)
    f2.write_text(GOOD_PY)
    _write_session({"open_files": [str(f1), str(f2)], "active_index": 1})
    w = litepad.LitePadApp()
    try:
        paths = [c.editor.file_path for _g, _i, c in w.iter_all_containers()]
        assert paths == [str(f1), str(f2)]
        assert w.tab_groups[0].currentIndex() == 1
        w.save_session()
        saved = json.load(open(litepad.SESSION_FILE, encoding="utf-8"))
        assert saved["open_files"] == [str(f1), str(f2)]
        assert not os.path.exists(litepad.SESSION_FILE + ".tmp")
    finally:
        w.lint_timer.stop()
        w.close()
        _write_session({})


def test_split_layout_is_not_persisted_yet(app, tmp_path):
    """Documents current behaviour: files from all panes come back in pane 1, single layout."""
    f = tmp_path / "c.py"
    f.write_text(GOOD_PY)
    app.set_editor_layout("cols_2")
    app.new_tab(str(f), group=app.tab_groups[1])
    app.save_session()
    saved = json.load(open(litepad.SESSION_FILE, encoding="utf-8"))
    assert "layout" not in saved


def test_closing_last_tab_of_a_split_pane_keeps_new_tab_in_that_pane(app):
    """Regression: an empty QTabWidget is falsy; new_tab(group=empty_pane) used to use another pane."""
    c1, c2 = _two_panes(app)
    pane2 = app.tab_groups[1]
    assert pane2.count() == 1
    c2.editor.setModified(False)
    app.close_tab_in_group(pane2, 0)
    assert pane2.count() == 1
    assert app.tab_groups[0].count() == 1


def test_new_split_pane_gets_its_own_tab(app):
    app.set_editor_layout("cols_3")
    assert [g.count() for g in app.tab_groups] == [1, 1, 1]


def test_hover_popup_shows_definition_elsewhere(app, tmp_path):
    lib = tmp_path / "lib.php"
    lib.write_text("<?php\nfunction have_posts() { return true; }\n")
    use = tmp_path / "page.php"
    use.write_text("<?php\nif ( have_posts() ) :\n")
    app.indexer.definitions = {}
    app.indexer._index_file_symbols(str(lib))
    ed = app.new_tab(str(use))
    pos = ed.positionFromLineIndex(1, 7)
    app._on_hover_dwell(ed, pos, 10, 10)
    assert app._def_popup.isVisible()
    assert "lib.php:2" in app._def_popup.label.text()
    opened = []
    app._def_popup._on_open = lambda fp, ln: opened.append((fp, ln))
    app._def_popup._link_clicked("0")
    assert opened == [(str(lib), 2)]
    assert not app._def_popup.isVisible()


def test_hover_popup_hidden_on_own_definition_and_unknown_words(app, tmp_path):
    lib = tmp_path / "lib2.php"
    lib.write_text("<?php\nfunction only_here() {}\n")
    app.indexer.definitions = {}
    app.indexer._index_file_symbols(str(lib))
    ed = app.new_tab(str(lib))
    app._on_hover_dwell(ed, ed.positionFromLineIndex(1, 12), 10, 10)  # on its own definition
    assert not app._def_popup.isVisible()
    app._on_hover_dwell(ed, ed.positionFromLineIndex(0, 2), 10, 10)  # "php": not defined anywhere
    assert not app._def_popup.isVisible()


def _wait_index(app, timeout_ms=5000):
    import time
    from PyQt6.QtCore import QCoreApplication
    end = time.time() + timeout_ms / 1000
    while app._index_workers and time.time() < end:
        QCoreApplication.processEvents()
        time.sleep(0.01)
    QCoreApplication.processEvents()


def test_folder_change_indexes_in_background(app, tmp_path):
    (tmp_path / "a.php").write_text("<?php\nfunction bg_func() {}\n")
    app._on_sidebar_folders_changed([str(tmp_path)])
    _wait_index(app)
    assert "bg_func" in app.indexer.definitions
    assert any(full.endswith("a.php") for _, full in app.indexer.files)
    app._train_timer.stop()


def test_removing_all_folders_clears_index_instantly(app, tmp_path):
    (tmp_path / "a.php").write_text("<?php\nfunction gone_func() {}\n")
    app._on_sidebar_folders_changed([str(tmp_path)])
    _wait_index(app)
    app._on_sidebar_folders_changed([])
    assert app.indexer.definitions == {}  # no waiting, no scan


def test_stale_index_result_is_dropped(app, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    (other / "o.php").write_text("<?php\nfunction old_func() {}\n")
    keep = tmp_path / "keep"
    keep.mkdir()
    (keep / "k.php").write_text("<?php\nfunction new_func() {}\n")
    app._on_sidebar_folders_changed([str(other)])
    app._on_sidebar_folders_changed([str(keep)])  # removes 'other' straight away
    _wait_index(app)
    assert "new_func" in app.indexer.definitions
    assert "old_func" not in app.indexer.definitions
    app._train_timer.stop()


def test_hover_shows_wordpress_core_when_no_local_definition(app, tmp_path):
    use = tmp_path / "index.php"
    use.write_text("<?php\nif ( have_posts() ) :\n")
    app.indexer.definitions = {}
    ed = app.new_tab(str(use))
    app._on_hover_dwell(ed, ed.positionFromLineIndex(1, 7), 10, 10)
    assert app._def_popup.isVisible()
    assert "wp-includes/query.php" in app._def_popup.label.text()
    assert "WordPress core" in app._def_popup.label.text()


def test_hover_core_not_used_for_non_php_or_unknown(app, tmp_path):
    js = tmp_path / "a.js"
    js.write_text("have_posts();\n")
    app.indexer.definitions = {}
    ed = app.new_tab(str(js))
    app._on_hover_dwell(ed, ed.positionFromLineIndex(0, 3), 10, 10)
    assert not app._def_popup.isVisible()
    php = tmp_path / "b.php"
    php.write_text("<?php\nmy_unknown_fn();\n")
    ed2 = app.new_tab(str(php))
    app._on_hover_dwell(ed2, ed2.positionFromLineIndex(1, 3), 10, 10)
    assert not app._def_popup.isVisible()


def test_save_as_works_for_image_tabs(app, tmp_path):
    from PyQt6.QtGui import QImage, QColor
    from image_editor import ImageEditorContainer
    src = tmp_path / "a.png"
    img = QImage(8, 8, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FF0000"))
    assert img.save(str(src))
    app.new_tab(str(src))
    c = app.current_container()
    assert isinstance(c, ImageEditorContainer)
    dest = tmp_path / "copy"  # no extension -> .png is added
    assert app._save_image_as(c, str(dest))
    assert (tmp_path / "copy.png").exists()
    assert c.file_path == str(tmp_path / "copy.png")
    assert app.active_group.tabText(app.active_group.indexOf(c)) == "copy.png"
    c.canvas._mark_modified(False)
