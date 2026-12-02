"""Image menus (Photoshop-style) and new image functions (headless Qt)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt6.Qsci")

from PyQt6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

import litepad  # noqa: E402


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


def _png(path, size=(40, 30), color="#336699"):
    im = QImage(size[0], size[1], QImage.Format.Format_ARGB32)
    im.fill(QColor(color))
    assert im.save(str(path))
    return str(path)


def _menu_titles(app):
    return [a.text().replace("&", "") for a in app.menuBar().actions() if a.isVisible()]


def _top_menu(app, title):
    for a in app.menuBar().actions():
        if a.text().replace("&", "") == title:
            return a.menu()
    return None


def test_image_menus_only_on_image_tabs(app, tmp_path):
    titles = _menu_titles(app)
    assert "Image" not in titles and "Layer" not in titles and "Find" in titles
    app.open_path(_png(tmp_path / "a.png"))
    titles = _menu_titles(app)
    for t in ("Image", "Layer", "Select", "Filter"):
        assert t in titles
    # order: File, Edit, Image, Layer, Select, Filter, Find ...
    assert titles.index("Edit") < titles.index("Image") < titles.index("Layer") < titles.index("Find")
    # text-only edit item hidden on the image tab
    assert not app.actions_map["sort_lines"].isVisible()
    assert app.actions_map["undo"].isVisible()
    # back to a text tab
    app.new_tab()
    titles = _menu_titles(app)
    assert "Image" not in titles
    assert app.actions_map["sort_lines"].isVisible()


def test_image_menu_has_size_items(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png"))
    m = _top_menu(app, "Image")
    labels = [a.text().replace("&", "") for a in m.actions()]
    for want in ("Adjustments", "Image Size...", "Canvas Size...", "Image Rotation", "Crop", "Trim..."):
        assert any(l.startswith(want) for l in labels), want
    assert not any(a.menu() is None and a.isVisible() and not a.isSeparator() and not a.isEnabled()
                   for a in m.actions())


def test_canvas_size_anchor_and_fill(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png", (40, 30), "#FF0000"))
    cv = app.current_container().canvas
    assert cv.canvas_size(60, 50, anchor=(0, 0), fill=QColor("#00FF00"))
    assert (cv.image.width(), cv.image.height()) == (60, 50)
    assert QColor(cv.image.pixel(5, 5)).name() == "#ff0000"       # old image at top-left
    assert QColor(cv.image.pixel(55, 45)).name() == "#00ff00"     # new area filled
    cv.undo()
    assert (cv.image.width(), cv.image.height()) == (40, 30)
    # transparent extension, centered, and shrinking crops
    assert cv.canvas_size(50, 30, anchor=(0.5, 0.5), fill=None)
    assert QColor.fromRgba(cv.image.pixel(2, 10)).alpha() == 0
    assert cv.canvas_size(10, 10, anchor=(0.5, 0.5))
    assert (cv.image.width(), cv.image.height()) == (10, 10)
    assert not cv.canvas_size(10, 10)  # no change -> False


def test_trim_by_colour_and_transparent(app, tmp_path):
    im = QImage(30, 20, QImage.Format.Format_ARGB32)
    im.fill(QColor("#FFFFFF"))
    p = QPainter(im)
    p.fillRect(8, 5, 10, 6, QColor("#000000"))
    p.end()
    path = tmp_path / "t.png"
    assert im.save(str(path))
    app.open_path(str(path))
    cv = app.current_container().canvas
    assert cv.trim("topleft")
    assert (cv.image.width(), cv.image.height()) == (10, 6)
    assert not cv.trim("topleft")  # nothing left to trim

    # transparent border
    im2 = QImage(20, 20, QImage.Format.Format_ARGB32)
    im2.fill(QColor(0, 0, 0, 0))
    p = QPainter(im2)
    p.fillRect(4, 6, 5, 7, QColor("#FF0000"))
    p.end()
    path2 = tmp_path / "t2.png"
    assert im2.save(str(path2))
    app.open_path(str(path2))
    cv2 = app.current_container().canvas
    assert cv2.trim("transparent")
    assert (cv2.image.width(), cv2.image.height()) == (5, 7)


def test_auto_tone_and_contrast_stretch(app, tmp_path):
    im = QImage(20, 20, QImage.Format.Format_ARGB32)
    p = QPainter(im)
    p.fillRect(0, 0, 10, 20, QColor(100, 100, 100))
    p.fillRect(10, 0, 10, 20, QColor(150, 150, 150))
    p.end()
    path = tmp_path / "flat.png"
    assert im.save(str(path))
    app.open_path(str(path))
    cv = app.current_container().canvas
    cv.auto_contrast()
    assert QColor(cv.image.pixel(2, 2)).red() < 20
    assert QColor(cv.image.pixel(15, 2)).red() > 235
    assert QColor(cv.image.pixel(2, 2)).alpha() == 255
    cv.undo()
    cv.auto_tone()
    assert QColor(cv.image.pixel(15, 2)).red() > 235


def test_rotate_180_and_menu_actions_run(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png", (40, 30)))
    c = app.current_container()
    m = _top_menu(app, "Image")
    rot = [a for a in m.actions() if a.text().startswith("Image Rotation")][0].menu()
    a90 = [a for a in rot.actions() if a.text().startswith("90° Clockwise")][0]
    a90.trigger()
    assert (c.canvas.image.width(), c.canvas.image.height()) == (30, 40)
    # Layer > New Layer through the menu
    lm = _top_menu(app, "Layer")
    new = [a for a in lm.actions() if a.text() == "New Layer"][0]
    n = len(c.canvas.layers)
    new.trigger()
    assert len(c.canvas.layers) == n + 1


# ---- tool column (Photoshop-style) ----
def test_toolbox_selects_tools_and_groups(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png"))
    c = app.current_container()
    tb = c.toolbox
    assert c.canvas.tool == "brush" and tb.slot_for("brush").isChecked()
    c._select_tool("pencil")                       # same fly-out group as brush
    assert c.canvas.tool == "pencil"
    assert tb.slot_for("brush").current == "pencil" and tb.slot_for("brush").isChecked()
    assert tb.cycle("brush") == "brush"
    c._select_tool("ellipse")
    assert tb.slot_for("rect").current == "ellipse" and c.chk_fill.isHidden() is False
    c._select_tool("hand")
    assert c.canvas.tool == "hand"


def test_crop_tool_shows_apply_cancel_and_applies(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png", (100, 80)))
    c = app.current_container()
    c._select_tool("crop")
    assert c.canvas._crop_mode and not c.btn_apply.isHidden() and tb_checked(c, "crop")
    c._apply_pending()
    assert not c.canvas._crop_mode
    assert c.canvas.image.width() < 100
    assert c.btn_apply.isHidden() and tb_checked(c, "brush")


def tb_checked(c, tool):
    return c.toolbox.slot_for(tool).isChecked()


def test_color_swatch_swap_and_reset(app, tmp_path):
    app.open_path(_png(tmp_path / "a.png"))
    c = app.current_container()
    c._set_color(QColor("#FF0000"))
    c.canvas.bg_color = QColor("#00FF00")
    c._swap_colors()
    assert c.canvas.pen_color.name() == "#00ff00" and c.canvas.bg_color.name() == "#ff0000"
    c._reset_colors()
    assert c.canvas.pen_color.name() == "#000000" and c.canvas.bg_color.name() == "#ffffff"
    assert c.toolbox.swatch.fg.name() == "#000000"


def test_hand_tool_pans_and_zoom_tool_zooms(app, tmp_path):
    from PyQt6.QtCore import QPointF, Qt
    from PyQt6.QtGui import QMouseEvent
    from PyQt6.QtCore import QEvent
    app.open_path(_png(tmp_path / "a.png"))
    c = app.current_container()
    got = []
    c.canvas.pan_requested.connect(lambda dx, dy: got.append((dx, dy)))
    c._select_tool("hand")
    pos = QPointF(5, 5)
    press = QMouseEvent(QEvent.Type.MouseButtonPress, pos, pos, Qt.MouseButton.LeftButton,
                        Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    c.canvas.mousePressEvent(press)
    assert c.canvas._panning
    mv = QMouseEvent(QEvent.Type.MouseMove, pos, pos, Qt.MouseButton.NoButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    c.canvas.mouseMoveEvent(mv)
    rel = QMouseEvent(QEvent.Type.MouseButtonRelease, pos, pos, Qt.MouseButton.LeftButton,
                      Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
    c.canvas.mouseReleaseEvent(rel)
    assert not c.canvas._panning and got
    c._select_tool("zoom")
    z0 = c.canvas.zoom
    c.canvas.mousePressEvent(press)
    assert c.canvas.zoom > z0
