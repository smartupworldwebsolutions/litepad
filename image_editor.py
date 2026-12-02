import math
import os
import struct
from collections import Counter
from PyQt6.QtCore import Qt, QEvent, QPoint, QPointF, QRect, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QIcon,
    QKeySequence,
    QPixmap,
    QPainter,
    QPen,
    QPolygonF,
    QShortcut,
    QTransform,
)
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QToolTip,
    QSlider,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from image_toolbox import TOOL_INFO, ToolBox, tool_icon  # noqa: E402

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".ico"}


def is_image_file(path):
    if not path:
        return False
    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


class ResizeDialog(QDialog):
    def __init__(self, width, height, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Image Size")
        self.ratio = width / max(1, height)
        self._updating = False
        self._last_pct = 100

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.spin_w = QSpinBox()
        self.spin_w.setRange(1, 16000)
        self.spin_w.setValue(width)

        self.spin_h = QSpinBox()
        self.spin_h.setRange(1, 16000)
        self.spin_h.setValue(height)

        self.spin_pct = QSpinBox()
        self.spin_pct.setRange(5, 800)
        self.spin_pct.setSuffix("%")
        self.spin_pct.setValue(100)

        self.chk_lock = QCheckBox("Maintain aspect ratio")
        self.chk_lock.setChecked(True)

        self.spin_w.valueChanged.connect(self._on_w_changed)
        self.spin_h.valueChanged.connect(self._on_h_changed)
        self.spin_pct.valueChanged.connect(self._on_pct_changed)

        form.addRow("Width (px):", self.spin_w)
        form.addRow("Height (px):", self.spin_h)
        form.addRow("Scale (%):", self.spin_pct)
        form.addRow("", self.chk_lock)
        layout.addLayout(form)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _on_w_changed(self, val):
        if self._updating or not self.chk_lock.isChecked():
            return
        self._updating = True
        self.spin_h.setValue(max(1, int(round(val / self.ratio))))
        self._updating = False

    def _on_h_changed(self, val):
        if self._updating or not self.chk_lock.isChecked():
            return
        self._updating = True
        self.spin_w.setValue(max(1, int(round(val * self.ratio))))
        self._updating = False

    def _on_pct_changed(self, pct):
        if self._updating:
            return
        self._updating = True
        base_w = max(1, int(round(self.spin_w.value() * (pct / max(1, self._last_pct)))))
        self.spin_w.setValue(max(1, min(16000, base_w)))
        if self.chk_lock.isChecked():
            self.spin_h.setValue(max(1, min(16000, int(round(self.spin_w.value() / self.ratio)))))
        else:
            base_h = max(1, int(round(self.spin_h.value() * (pct / max(1, self._last_pct)))))
            self.spin_h.setValue(max(1, min(16000, base_h)))
        self._last_pct = pct
        self._updating = False


class AdjustDialog(QDialog):
    """Brightness / contrast sliders (-100..100)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Brightness / Contrast")
        self.setMinimumWidth(320)
        form = QFormLayout(self)
        self.bright = QSlider(Qt.Orientation.Horizontal)
        self.contrast = QSlider(Qt.Orientation.Horizontal)
        for sl in (self.bright, self.contrast):
            sl.setRange(-100, 100)
            sl.setValue(0)
        self.b_lbl = QLabel("0")
        self.c_lbl = QLabel("0")
        self.bright.valueChanged.connect(lambda v: self.b_lbl.setText(str(v)))
        self.contrast.valueChanged.connect(lambda v: self.c_lbl.setText(str(v)))
        r1 = QHBoxLayout(); r1.addWidget(self.bright, 1); r1.addWidget(self.b_lbl)
        r2 = QHBoxLayout(); r2.addWidget(self.contrast, 1); r2.addWidget(self.c_lbl)
        form.addRow("Brightness", r1)
        form.addRow("Contrast", r2)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def values(self):
        return self.bright.value(), self.contrast.value()


class CanvasSizeDialog(QDialog):
    """Photoshop-style Canvas Size: new width/height, 3x3 anchor, colour of the new area."""

    ANCHORS = [(0, 0), (0.5, 0), (1, 0), (0, 0.5), (0.5, 0.5), (1, 0.5), (0, 1), (0.5, 1), (1, 1)]
    ARROWS = ["\u2196", "\u2191", "\u2197", "\u2190", "\u25cf", "\u2192", "\u2199", "\u2193", "\u2198"]

    def __init__(self, width, height, bg_color, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Canvas Size")
        self._bg = QColor(bg_color)
        layout = QVBoxLayout(self)
        cur = QLabel(f"Current size: {width} x {height} px")
        layout.addWidget(cur)
        form = QFormLayout()
        self.spin_w = QSpinBox()
        self.spin_w.setRange(1, 16000)
        self.spin_w.setValue(width)
        self.spin_h = QSpinBox()
        self.spin_h.setRange(1, 16000)
        self.spin_h.setValue(height)
        form.addRow("Width (px):", self.spin_w)
        form.addRow("Height (px):", self.spin_h)
        layout.addLayout(form)

        layout.addWidget(QLabel("Anchor (where the old image sits):"))
        grid = QGridLayout()
        grid.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        for i, arrow in enumerate(self.ARROWS):
            b = QToolButton()
            b.setText(arrow)
            b.setCheckable(True)
            b.setFixedSize(34, 34)
            b.setChecked(i == 4)
            self._group.addButton(b, i)
            grid.addWidget(b, i // 3, i % 3)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addLayout(grid)
        row.addStretch(1)
        layout.addLayout(row)

        form2 = QFormLayout()
        self.combo_fill = QComboBox()
        self.combo_fill.addItems(["Background color", "Transparent", "White", "Black"])
        form2.addRow("Extension color:", self.combo_fill)
        layout.addLayout(form2)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def anchor(self):
        return self.ANCHORS[max(0, self._group.checkedId())]

    def fill_color(self):
        """QColor for the new area on the Background layer, or None for transparent."""
        t = self.combo_fill.currentText()
        if t == "Transparent":
            return None
        if t == "White":
            return QColor("#FFFFFF")
        if t == "Black":
            return QColor("#000000")
        return QColor(self._bg)


class TrimDialog(QDialog):
    """Photoshop-style Trim: cut away borders of one colour (or transparent)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Trim")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Trim away borders based on:"))
        self.r_transparent = QRadioButton("Transparent Pixels")
        self.r_topleft = QRadioButton("Top Left Pixel Color")
        self.r_bottomright = QRadioButton("Bottom Right Pixel Color")
        self.r_transparent.setChecked(True)
        for r in (self.r_transparent, self.r_topleft, self.r_bottomright):
            layout.addWidget(r)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def mode(self):
        if self.r_topleft.isChecked():
            return "topleft"
        if self.r_bottomright.isChecked():
            return "bottomright"
        return "transparent"


class PaintCanvas(QWidget):
    layers_changed = pyqtSignal()
    modified_changed = pyqtSignal(bool)
    status_changed = pyqtSignal(str)
    color_picked = pyqtSignal(QColor)
    pan_requested = pyqtSignal(int, int)

    def __init__(self, image_path, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

        self.file_path = image_path
        self.image = QImage(image_path)
        if self.image.isNull():
            self.image = QImage(800, 600, QImage.Format.Format_ARGB32)
            self.image.fill(QColor("#FFFFFF"))
        else:
            self.image = self.image.convertToFormat(QImage.Format.Format_ARGB32)

        self.tool = "brush"
        self.pen_color = QColor("#F92672")
        self.bg_color = QColor("#FFFFFF")
        self.pen_size = 4
        self.fill_shapes = False
        self.zoom = 1.0
        self.modified = False

        self._drawing = False
        self._panning = False
        self._pan_last = QPoint()
        self._start_pt = QPoint()
        self._last_pt = QPoint()
        self._preview_rect = QRect()
        self._selection_rect = QRect()
        self._crop_mode = False
        self._crop_rect = QRect()
        self._crop_drag_mode = None
        self._crop_drag_origin = QPoint()
        self._crop_orig_rect = QRect()
        self._init_transform_state()

        # Move tool state (supports moving active selection OR whole active layer)
        self._move_drag = False
        self._move_origin = QPoint()
        self._move_orig_img = QImage()
        self._move_sel_mode = False
        self._move_sel_float = QImage()
        self._move_sel_base = QImage()
        self._move_sel_orig_rect = QRect()

        self.layers = [
            {
                "name": "Background",
                "image": self.image.copy(),
                "visible": True,
                "opacity": 100,
                "blend": "Normal",
            }
        ]
        self.active_layer_idx = 0
        self._undo_stack = []
        self._redo_stack = []

        self._sync_size()
        self.update_cursor()

    def update_cursor(self):
        if self._crop_mode or self._xform_active:
            self.setCursor(Qt.CursorShape.CrossCursor)
        elif self.tool == "hand":
            self.setCursor(Qt.CursorShape.ClosedHandCursor if self._panning else Qt.CursorShape.OpenHandCursor)
        elif self.tool == "move":
            self.setCursor(Qt.CursorShape.ClosedHandCursor if self._move_drag else Qt.CursorShape.OpenHandCursor)
        elif self.tool == "text":
            self.setCursor(Qt.CursorShape.IBeamCursor)
        elif self.tool in ("select", "line", "arrow", "rect", "roundrect", "ellipse", "picker", "fill"):
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            self.setCursor(Qt.CursorShape.CrossCursor)

    def _sync_size(self):
        w = max(1, int(self.image.width() * self.zoom))
        h = max(1, int(self.image.height() * self.zoom))
        self.setFixedSize(w, h)
        self.update()
        self._emit_status()

    def _emit_status(self, cursor_pt=None):
        parts = [f"{self.image.width()}x{self.image.height()}px", f"Zoom {int(self.zoom * 100)}%"]
        if cursor_pt is not None:
            parts.insert(0, f"X:{cursor_pt.x()}, Y:{cursor_pt.y()}")
        if not self._selection_rect.isNull():
            r = self._selection_rect.normalized()
            parts.append(f"Sel {r.width()}x{r.height()}")
        self.status_changed.emit("  |  ".join(parts))

    def _snapshot_layers(self):
        return [
            {
                "name": lyr["name"],
                "image": lyr["image"].copy(),
                "visible": lyr.get("visible", True),
                "opacity": lyr.get("opacity", 100),
                "blend": lyr.get("blend", "Normal"),
            }
            for lyr in self.layers
        ]

    def _restore_snapshot(self, snap):
        self.layers = [
            {
                "name": lyr["name"],
                "image": lyr["image"].copy(),
                "visible": lyr.get("visible", True),
                "opacity": lyr.get("opacity", 100),
                "blend": lyr.get("blend", "Normal"),
            }
            for lyr in snap["layers"]
        ]
        self.active_layer_idx = max(0, min(snap["active_layer_idx"], len(self.layers) - 1))
        if "selection" in snap:
            self._selection_rect = QRect(snap["selection"])
        self.composite_layers()
        self.layers_changed.emit()
        self._emit_status()

    def _push_undo(self):
        self._undo_stack.append({
            "image": self.image.copy(),
            "layers": self._snapshot_layers(),
            "active_layer_idx": self.active_layer_idx,
            "selection": QRect(self._selection_rect),
        })
        if len(self._undo_stack) > 40:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _mark_modified(self, state=True):
        if self.modified != state:
            self.modified = state
            self.modified_changed.emit(state)

    def _to_img_pt(self, pos, clamp=True):
        x = int(pos.x() / self.zoom)
        y = int(pos.y() / self.zoom)
        if clamp:
            return QPoint(
                max(0, min(self.image.width() - 1, x)),
                max(0, min(self.image.height() - 1, y)),
            )
        return QPoint(x, y)

    def undo(self):
        if self._xform_active:
            self.cancel_transform()
            return
        if not self._undo_stack:
            return
        self._redo_stack.append({
            "image": self.image.copy(),
            "layers": self._snapshot_layers(),
            "active_layer_idx": self.active_layer_idx,
            "selection": QRect(self._selection_rect),
        })
        snap = self._undo_stack.pop()
        if isinstance(snap, dict):
            self._restore_snapshot(snap)
        else:
            self.image = snap.copy()
            self._sync_size()
            self._emit_status()
        self._mark_modified(True)

    def redo(self):
        if self._xform_active:
            self.apply_transform()
        if not self._redo_stack:
            return
        self._undo_stack.append({
            "image": self.image.copy(),
            "layers": self._snapshot_layers(),
            "active_layer_idx": self.active_layer_idx,
            "selection": QRect(self._selection_rect),
        })
        snap = self._redo_stack.pop()
        if isinstance(snap, dict):
            self._restore_snapshot(snap)
        else:
            self.image = snap.copy()
            self._sync_size()
            self._emit_status()
        self._mark_modified(True)

    def set_zoom(self, factor):
        self.zoom = max(0.05, min(16.0, factor))
        self._sync_size()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            step = 0.15 if delta > 0 else -0.15
            self.set_zoom(self.zoom + step)
            event.accept()
            return
        super().wheelEvent(event)

    def _active_target_image(self):
        if 0 <= self.active_layer_idx < len(self.layers):
            return self.layers[self.active_layer_idx]["image"]
        return self.image

    def _apply_selection_clip(self, painter):
        if not self._selection_rect.isNull():
            r = self._selection_rect.normalized().intersected(self.image.rect())
            if r.width() > 0 and r.height() > 0:
                painter.setClipRect(r)

    def _finish_layer_edit(self):
        self.composite_layers()
        self._mark_modified(True)

    def rotate(self, degrees):
        self.cancel_transform()
        self._push_undo()
        tr = QTransform().rotate(degrees)
        for lyr in self.layers:
            lyr["image"] = lyr["image"].transformed(tr)
        self._selection_rect = QRect()
        self.composite_layers()
        self._mark_modified(True)

    def flip(self, horizontal=True):
        self.cancel_transform()
        self._push_undo()
        for lyr in self.layers:
            lyr["image"] = lyr["image"].mirrored(horizontal, not horizontal)
        self._selection_rect = QRect()
        self.composite_layers()
        self._mark_modified(True)

    def resize_image(self):
        self.cancel_transform()
        dlg = ResizeDialog(self.image.width(), self.image.height(), self)
        if dlg.exec():
            nw, nh = dlg.spin_w.value(), dlg.spin_h.value()
            if nw != self.image.width() or nh != self.image.height():
                self._push_undo()
                for lyr in self.layers:
                    lyr["image"] = lyr["image"].scaled(
                        nw,
                        nh,
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                self._selection_rect = QRect()
                self.composite_layers()
                self._mark_modified(True)

    def canvas_size(self, new_w, new_h, anchor=(0.5, 0.5), fill=None):
        """Change the canvas without scaling. Smaller = crop, larger = new area.
        `fill` colours the new area of the bottom layer (None = transparent)."""
        new_w, new_h = int(new_w), int(new_h)
        old_w, old_h = self.image.width(), self.image.height()
        if new_w < 1 or new_h < 1 or (new_w == old_w and new_h == old_h):
            return False
        self.cancel_transform()
        self._push_undo()
        ox = int(round((new_w - old_w) * anchor[0]))
        oy = int(round((new_h - old_h) * anchor[1]))
        for i, lyr in enumerate(self.layers):
            out = QImage(new_w, new_h, QImage.Format.Format_ARGB32)
            out.fill(QColor(fill) if (i == 0 and fill is not None) else Qt.GlobalColor.transparent)
            p = QPainter(out)
            p.drawImage(ox, oy, lyr["image"])
            p.end()
            lyr["image"] = out
        self._selection_rect = QRect()
        self.composite_layers()
        self._mark_modified(True)
        return True

    def open_canvas_size_dialog(self):
        dlg = CanvasSizeDialog(self.image.width(), self.image.height(), self.bg_color, self)
        if dlg.exec():
            self.canvas_size(dlg.spin_w.value(), dlg.spin_h.value(), dlg.anchor(), dlg.fill_color())

    @staticmethod
    def _diff_span(img, ref_bytes):
        """First and last row of `img` that differ from a row made only of `ref_bytes` (-1,-1 if none)."""
        img = img.convertToFormat(QImage.Format.Format_ARGB32)
        w, h, bpl = img.width(), img.height(), img.bytesPerLine()
        ptr = img.constBits()
        ptr.setsize(h * bpl)
        buf = bytes(ptr)
        ref = ref_bytes * w
        n = w * 4
        first = last = -1
        for y in range(h):
            if buf[y * bpl:y * bpl + n] != ref:
                first = y
                break
        if first < 0:
            return -1, -1
        for y in range(h - 1, first - 1, -1):
            if buf[y * bpl:y * bpl + n] != ref:
                last = y
                break
        return first, last

    def _trim_rect(self, mode):
        img = self.image.convertToFormat(QImage.Format.Format_ARGB32)
        if mode == "transparent":
            return self._non_transparent_rect(img)
        pt = (0, 0) if mode == "topleft" else (img.width() - 1, img.height() - 1)
        ref = struct.pack("<I", img.pixel(*pt) & 0xFFFFFFFF)
        y0, y1 = self._diff_span(img, ref)
        if y0 < 0:
            return QRect()
        x0, x1 = self._diff_span(img.transformed(QTransform().rotate(90)), ref)
        if x0 < 0:
            return QRect()
        return QRect(x0, y0, x1 - x0 + 1, y1 - y0 + 1)

    def trim(self, mode="transparent"):
        """Cut away the border (transparent pixels, or the colour of the top-left / bottom-right pixel)."""
        self.cancel_transform()
        r = self._trim_rect(mode)
        if r.isNull() or r == self.image.rect():
            self.status_changed.emit("Trim: nothing to trim")
            return False
        self._push_undo()
        for lyr in self.layers:
            lyr["image"] = lyr["image"].copy(r)
        self._selection_rect = QRect()
        self.composite_layers()
        self._mark_modified(True)
        return True

    def open_trim_dialog(self):
        dlg = TrimDialog(self)
        if dlg.exec():
            self.trim(dlg.mode())

    def _channel_range(self, samples, clip=0.005):
        """Low/high level of a byte sample after ignoring `clip` of the darkest/brightest pixels."""
        hist = Counter(samples)
        total = len(samples)
        if not total:
            return 0, 255
        cut = total * clip
        acc, lo = 0, 0
        for v in range(256):
            acc += hist.get(v, 0)
            if acc > cut:
                lo = v
                break
        acc, hi = 0, 255
        for v in range(255, -1, -1):
            acc += hist.get(v, 0)
            if acc > cut:
                hi = v
                break
        return lo, hi

    @staticmethod
    def _stretch_lut(lo, hi):
        if hi - lo < 2:
            return list(range(256))
        return [max(0, min(255, int(round((v - lo) * 255.0 / (hi - lo))))) for v in range(256)]

    def _rgb_samples(self):
        tgt = self._active_target_image().convertToFormat(QImage.Format.Format_ARGB32)
        n = tgt.sizeInBytes()
        buf = tgt.constBits().asstring(n)
        step = max(1, (n // 4) // 400000)
        return [buf[ch::4][::step] for ch in (2, 1, 0)]  # R, G, B

    def auto_tone(self):
        """Stretch each colour channel separately to the full range (also fixes colour casts)."""
        r, g, b = self._rgb_samples()
        luts = [self._stretch_lut(*self._channel_range(c)) for c in (r, g, b)]
        self._apply_luts(*luts)

    def auto_contrast(self):
        """Stretch all channels by the same amount (no colour shift)."""
        r, g, b = self._rgb_samples()
        lo, hi = self._channel_range(bytes(r) + bytes(g) + bytes(b))
        lut = self._stretch_lut(lo, hi)
        self._apply_luts(lut, lut, lut)

    def apply_grayscale(self):
        self.cancel_transform()
        self._push_undo()
        tgt = self._active_target_image()
        gray = tgt.convertToFormat(QImage.Format.Format_Grayscale8).convertToFormat(QImage.Format.Format_ARGB32)
        self.layers[self.active_layer_idx]["image"] = gray
        self.composite_layers()
        self._mark_modified(True)

    def apply_invert(self):
        self.cancel_transform()
        self._push_undo()
        tgt = self._active_target_image()
        inv = tgt.copy()
        inv.invertPixels(QImage.InvertMode.InvertRgb)
        self.layers[self.active_layer_idx]["image"] = inv
        self.composite_layers()
        self._mark_modified(True)

    def _apply_lut(self, lut_rgb):
        """Apply one 256-entry lookup table to R,G,B of the active layer."""
        self._apply_luts(lut_rgb, lut_rgb, lut_rgb)

    def _apply_luts(self, lut_r, lut_g, lut_b):
        """Apply a lookup table per channel to the active layer (alpha untouched, fast)."""
        self.cancel_transform()
        self._push_undo()
        tgt = self._active_target_image().convertToFormat(QImage.Format.Format_ARGB32)
        n = tgt.sizeInBytes()
        buf = bytearray(tgt.constBits().asstring(n))
        for ch, lut in ((0, lut_b), (1, lut_g), (2, lut_r)):  # BGRA byte order
            buf[ch::4] = bytes(buf[ch::4]).translate(bytes(lut))
        out = QImage(bytes(buf), tgt.width(), tgt.height(), tgt.bytesPerLine(), QImage.Format.Format_ARGB32).copy()
        self.layers[self.active_layer_idx]["image"] = out
        self.composite_layers()
        self._mark_modified(True)

    def adjust_brightness_contrast(self, brightness=0, contrast=0):
        """brightness / contrast in -100..100."""
        c = max(-100, min(100, contrast))
        b = max(-100, min(100, brightness)) * 2.55
        factor = (259 * (c * 2.55 + 255)) / (255 * (259 - c * 2.55)) if c != 100 else 259.0
        lut = [max(0, min(255, int(round(factor * (v - 128) + 128 + b)))) for v in range(256)]
        self._apply_lut(lut)

    def open_adjust_dialog(self):
        dlg = AdjustDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            b, c = dlg.values()
            if b or c:
                self.adjust_brightness_contrast(b, c)

    def apply_blur(self, strength=4):
        """Soft blur of the active layer (scale down and back up: fast, no extra libraries)."""
        self.cancel_transform()
        self._push_undo()
        tgt = self._active_target_image()
        w, h = tgt.width(), tgt.height()
        k = max(2, int(strength))
        small = tgt.scaled(max(1, w // k), max(1, h // k), Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
        out = small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio,
                           Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_ARGB32)
        self.layers[self.active_layer_idx]["image"] = out
        self.composite_layers()
        self._mark_modified(True)

    def zoom_to_fit(self, viewport_size):
        iw, ih = max(1, self.image.width()), max(1, self.image.height())
        self.set_zoom(min((viewport_size.width() - 8) / iw, (viewport_size.height() - 8) / ih))

    BLEND_MODES = {
        "Normal": QPainter.CompositionMode.CompositionMode_SourceOver,
        "Multiply": QPainter.CompositionMode.CompositionMode_Multiply,
        "Screen": QPainter.CompositionMode.CompositionMode_Screen,
        "Overlay": QPainter.CompositionMode.CompositionMode_Overlay,
        "Darken": QPainter.CompositionMode.CompositionMode_Darken,
        "Lighten": QPainter.CompositionMode.CompositionMode_Lighten,
    }

    def composite_layers(self):
        if not self.layers:
            return
        w = max(1, max(lyr["image"].width() for lyr in self.layers))
        h = max(1, max(lyr["image"].height() for lyr in self.layers))
        out = QImage(w, h, QImage.Format.Format_ARGB32)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        for lyr in self.layers:
            if not lyr.get("visible", True):
                continue
            p.setOpacity(max(0.0, min(1.0, lyr.get("opacity", 100) / 100.0)))
            p.setCompositionMode(self.BLEND_MODES.get(lyr.get("blend", "Normal"), QPainter.CompositionMode.CompositionMode_SourceOver))
            p.drawImage(0, 0, lyr["image"])
        p.end()
        self.image = out
        self._sync_size()

    def add_layer(self, name=None):
        self.apply_transform()
        self._push_undo()
        idx = len(self.layers) + 1
        lyr_img = QImage(self.image.width(), self.image.height(), QImage.Format.Format_ARGB32)
        lyr_img.fill(Qt.GlobalColor.transparent)
        self.layers.insert(self.active_layer_idx + 1, {
            "name": name or f"Layer {idx}",
            "image": lyr_img,
            "visible": True,
            "opacity": 100,
            "blend": "Normal",
        })
        self.active_layer_idx += 1
        self.composite_layers()
        self.layers_changed.emit()
        self._mark_modified(True)

    def duplicate_layer(self):
        if not self.layers:
            return
        self.apply_transform()
        self._push_undo()
        cur = self.layers[self.active_layer_idx]
        copy_lyr = {
            "name": f"{cur['name']} Copy",
            "image": cur["image"].copy(),
            "visible": cur["visible"],
            "opacity": cur["opacity"],
            "blend": cur["blend"],
        }
        self.layers.insert(self.active_layer_idx + 1, copy_lyr)
        self.active_layer_idx += 1
        self.composite_layers()
        self.layers_changed.emit()
        self._mark_modified(True)

    def delete_layer(self):
        if len(self.layers) <= 1:
            return
        self.cancel_transform()
        self._push_undo()
        self.layers.pop(self.active_layer_idx)
        self.active_layer_idx = max(0, min(self.active_layer_idx, len(self.layers) - 1))
        self.composite_layers()
        self.layers_changed.emit()
        self._mark_modified(True)

    def move_layer(self, delta):
        new_idx = self.active_layer_idx + delta
        if not (0 <= new_idx < len(self.layers)):
            return
        self.apply_transform()
        self._push_undo()
        self.layers[self.active_layer_idx], self.layers[new_idx] = self.layers[new_idx], self.layers[self.active_layer_idx]
        self.active_layer_idx = new_idx
        self.composite_layers()
        self.layers_changed.emit()
        self._mark_modified(True)

    def rename_layer(self, idx, new_name):
        if 0 <= idx < len(self.layers) and new_name.strip():
            self._push_undo()
            self.layers[idx]["name"] = new_name.strip()
            self.layers_changed.emit()
            self._mark_modified(True)

    def merge_down_layer(self):
        if self.active_layer_idx <= 0 or self.active_layer_idx >= len(self.layers):
            return
        self.apply_transform()
        self._push_undo()
        top = self.layers[self.active_layer_idx]
        bot = self.layers[self.active_layer_idx - 1]
        out = bot["image"].convertToFormat(QImage.Format.Format_ARGB32)
        p = QPainter(out)
        if top.get("visible", True):
            p.setOpacity(max(0.0, min(1.0, top.get("opacity", 100) / 100.0)))
            p.setCompositionMode(self.BLEND_MODES.get(top.get("blend", "Normal"), QPainter.CompositionMode.CompositionMode_SourceOver))
            p.drawImage(0, 0, top["image"])
        p.end()
        bot["image"] = out
        self.layers.pop(self.active_layer_idx)
        self.active_layer_idx -= 1
        self.composite_layers()
        self.layers_changed.emit()
        self._mark_modified(True)

    def flatten_layers(self):
        if len(self.layers) <= 1:
            return
        self.apply_transform()
        self._push_undo()
        self.composite_layers()
        self.layers = [{
            "name": "Background",
            "image": self.image.copy(),
            "visible": True,
            "opacity": 100,
            "blend": "Normal",
        }]
        self.active_layer_idx = 0
        self.layers_changed.emit()
        self._mark_modified(True)

    def select_all(self):
        if self._crop_mode or self._xform_active:
            return
        self._selection_rect = self.image.rect()
        self.status_changed.emit(f"Selected all: {self.image.width()}x{self.image.height()}px (Press V to move or Ctrl+T to transform)")
        self.update()

    def deselect(self):
        if not self._selection_rect.isNull():
            self._selection_rect = QRect()
            self._emit_status()
            self.update()

    def _init_transform_state(self):
        self._xform_active = False
        self._xform_source = QImage()
        self._xform_rect = QRect()
        self._xform_initial_rect = QRect()
        self._xform_angle = 0.0
        self._xform_flip_h = False
        self._xform_flip_v = False
        self._xform_drag = None
        self._xform_origin = QPointF()
        self._xform_orig_rect = QRect()
        self._xform_orig_angle = 0.0

    def _emit_xform_status(self):
        r = self._xform_rect.normalized()
        self.status_changed.emit(
            f"Transform | X:{r.x()} Y:{r.y()} W:{r.width()} H:{r.height()} Angle:{self._xform_angle:.1f}° | Enter: Apply, Esc: Cancel"
        )

    def _non_transparent_rect(self, img):
        img = img.convertToFormat(QImage.Format.Format_ARGB32)
        w, h = img.width(), img.height()
        if w <= 0 or h <= 0:
            return QRect()
        bpl = img.bytesPerLine()
        ptr = img.constBits()
        ptr.setsize(h * bpl)
        buf = bytes(ptr)
        min_x, min_y, max_x, max_y = w, h, -1, -1
        for y in range(h):
            row_alpha = buf[y * bpl + 3 : y * bpl + w * 4 : 4]
            if any(row_alpha):
                if min_y == h:
                    min_y = y
                max_y = y
                for x, a in enumerate(row_alpha):
                    if a:
                        if x < min_x:
                            min_x = x
                        break
                for x in range(w - 1, -1, -1):
                    if row_alpha[x]:
                        if x > max_x:
                            max_x = x
                        break
        if max_x < min_x or max_y < min_y:
            return QRect()
        return QRect(min_x, min_y, max_x - min_x + 1, max_y - min_y + 1)

    def start_transform(self):
        if self._xform_active:
            return
        if self._crop_mode:
            self.cancel_crop()
        layer_img = self._active_target_image().convertToFormat(QImage.Format.Format_ARGB32)
        has_sel = not self._selection_rect.isNull()
        if has_sel:
            sel = self._selection_rect.normalized().intersected(layer_img.rect())
            if sel.width() >= 2 and sel.height() >= 2:
                self._push_undo()
                raw = layer_img.copy(sel)
                bounds = self._non_transparent_rect(raw)
                if not bounds.isNull():
                    self._xform_source = raw.copy(bounds)
                    self._xform_rect = QRect(sel.x() + bounds.x(), sel.y() + bounds.y(), bounds.width(), bounds.height())
                else:
                    self._xform_source = raw
                    self._xform_rect = QRect(sel)
                cleared = layer_img.copy()
                cp = QPainter(cleared)
                cp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                cp.fillRect(sel, Qt.GlobalColor.transparent)
                cp.end()
                self.layers[self.active_layer_idx]["image"] = cleared
            else:
                has_sel = False
        if not has_sel:
            self._push_undo()
            bounds = self._non_transparent_rect(layer_img)
            if not bounds.isNull():
                self._xform_source = layer_img.copy(bounds)
                self._xform_rect = QRect(bounds)
            else:
                self._xform_source = layer_img.copy()
                self._xform_rect = QRect(0, 0, layer_img.width(), layer_img.height())
            empty = QImage(layer_img.width(), layer_img.height(), QImage.Format.Format_ARGB32)
            empty.fill(Qt.GlobalColor.transparent)
            self.layers[self.active_layer_idx]["image"] = empty

        self.composite_layers()
        self._xform_initial_rect = QRect(self._xform_rect)
        self._xform_active = True
        self._xform_angle = 0.0
        self._xform_flip_h = False
        self._xform_flip_v = False
        self._xform_drag = None
        self.setFocus()
        self.update_cursor()
        self.update()
        self._emit_xform_status()

    def _build_xform_matrix(self):
        r = self._xform_rect.normalized()
        cx, cy = r.center().x(), r.center().y()
        sx = max(0.05, r.width() / max(1, self._xform_source.width()))
        sy = max(0.05, r.height() / max(1, self._xform_source.height()))
        if self._xform_flip_h:
            sx = -sx
        if self._xform_flip_v:
            sy = -sy
        tr = QTransform()
        tr.translate(cx, cy)
        if abs(self._xform_angle) > 0.01:
            tr.rotate(self._xform_angle)
        tr.scale(sx, sy)
        tr.translate(-self._xform_source.width() / 2.0, -self._xform_source.height() / 2.0)
        return tr

    def apply_transform(self):
        if not self._xform_active:
            return
        tr = self._build_xform_matrix()
        target = self._active_target_image().convertToFormat(QImage.Format.Format_ARGB32)
        p = QPainter(target)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setTransform(tr)
        p.drawImage(0, 0, self._xform_source)
        p.end()

        self.layers[self.active_layer_idx]["image"] = target
        self._xform_active = False
        self._xform_source = QImage()
        self._xform_rect = QRect()
        self._xform_angle = 0.0
        self._xform_flip_h = False
        self._xform_flip_v = False
        self._xform_drag = None
        self._selection_rect = QRect()
        self.composite_layers()
        self._mark_modified(True)
        self.update_cursor()
        self._emit_status()

    def cancel_transform(self):
        if not self._xform_active:
            return
        self._xform_active = False
        self._xform_source = QImage()
        self._xform_rect = QRect()
        self._xform_angle = 0.0
        self._xform_flip_h = False
        self._xform_flip_v = False
        self._xform_drag = None
        if self._undo_stack:
            snap = self._undo_stack.pop()
            if isinstance(snap, dict):
                self._restore_snapshot(snap)
            else:
                self.image = snap
                self._sync_size()
        self.update_cursor()
        self.update()
        self._emit_status()

    def _xform_handles(self, r):
        cx, cy = r.center().x(), r.center().y()
        rot_y = r.top() - max(14, int(18 / max(0.2, self.zoom)))
        return {
            "tl": QPoint(r.left(), r.top()),
            "tm": QPoint(cx, r.top()),
            "tr": QPoint(r.right(), r.top()),
            "ml": QPoint(r.left(), cy),
            "mr": QPoint(r.right(), cy),
            "bl": QPoint(r.left(), r.bottom()),
            "bm": QPoint(cx, r.bottom()),
            "br": QPoint(r.right(), r.bottom()),
            "rot": QPoint(cx, rot_y),
        }

    def _show_xform_menu(self, global_pos):
        menu = QMenu(self)
        act_fh = menu.addAction("Flip Horizontal")
        act_fv = menu.addAction("Flip Vertical")
        menu.addSeparator()
        act_cw = menu.addAction("Rotate 90° CW")
        act_ccw = menu.addAction("Rotate 90° CCW")
        act_180 = menu.addAction("Rotate 180°")
        menu.addSeparator()
        act_reset = menu.addAction("Reset Transform")
        act_apply = menu.addAction("Apply (Enter)")
        act_cancel = menu.addAction("Cancel (Esc)")
        chosen = menu.exec(global_pos)
        if chosen == act_fh:
            self._xform_flip_h = not self._xform_flip_h
        elif chosen == act_fv:
            self._xform_flip_v = not self._xform_flip_v
        elif chosen == act_cw:
            self._xform_angle = (self._xform_angle + 90.0) % 360.0
        elif chosen == act_ccw:
            self._xform_angle = (self._xform_angle - 90.0) % 360.0
        elif chosen == act_180:
            self._xform_angle = (self._xform_angle + 180.0) % 360.0
        elif chosen == act_reset:
            self._xform_rect = QRect(self._xform_initial_rect)
            self._xform_angle = 0.0
            self._xform_flip_h = False
            self._xform_flip_v = False
        elif chosen == act_apply:
            self.apply_transform()
            return
        elif chosen == act_cancel:
            self.cancel_transform()
            return
        self.update()
        self._emit_xform_status()

    def start_crop_mode(self):
        if self._xform_active:
            self.apply_transform()
        if not self._selection_rect.isNull():
            r = self._selection_rect.normalized().intersected(self.image.rect())
            if r.width() >= 4 and r.height() >= 4:
                self._crop_rect = r
        if self._crop_rect.isNull() or self._crop_rect.width() < 4 or self._crop_rect.height() < 4:
            cw = max(16, int(self.image.width() * 0.7))
            ch = max(16, int(self.image.height() * 0.7))
            cx = (self.image.width() - cw) // 2
            cy = (self.image.height() - ch) // 2
            self._crop_rect = QRect(cx, cy, cw, ch)
        self._crop_mode = True
        self._crop_drag_mode = None
        self.update_cursor()
        self.update()
        self._emit_status()

    def apply_crop(self):
        if not self._crop_mode:
            self.start_crop_mode()
            return
        r = self._crop_rect.normalized().intersected(self.image.rect())
        self._crop_mode = False
        self._crop_drag_mode = None
        if r.width() < 2 or r.height() < 2:
            self._crop_rect = QRect()
            self.update_cursor()
            self.update()
            return
        self._push_undo()
        self.image = self.image.copy(r)
        for lyr in self.layers:
            lyr["image"] = lyr["image"].copy(r)
        self._selection_rect = QRect()
        self._crop_rect = QRect()
        self._sync_size()
        self.update_cursor()
        self._mark_modified(True)

    def cancel_crop(self):
        self._crop_mode = False
        self._crop_drag_mode = None
        self._crop_rect = QRect()
        self.update_cursor()
        self.update()
        self._emit_status()

    def _hit_crop_handle(self, pt):
        r = self._crop_rect.normalized()
        pad = max(6, int(8 / max(0.2, self.zoom)))
        if abs(pt.x() - r.left()) <= pad and abs(pt.y() - r.top()) <= pad:
            return "tl"
        if abs(pt.x() - r.right()) <= pad and abs(pt.y() - r.top()) <= pad:
            return "tr"
        if abs(pt.x() - r.left()) <= pad and abs(pt.y() - r.bottom()) <= pad:
            return "bl"
        if abs(pt.x() - r.right()) <= pad and abs(pt.y() - r.bottom()) <= pad:
            return "br"
        if r.contains(pt):
            return "move"
        return "new"

    def crop_to_selection(self):
        if self._crop_mode:
            self.apply_crop()
        else:
            self.start_crop_mode()

    def clear_selection(self):
        if self._selection_rect.isNull():
            return
        r = self._selection_rect.normalized().intersected(self.image.rect())
        if r.width() < 1 or r.height() < 1:
            return
        self._push_undo()
        tgt = self._active_target_image()
        p = QPainter(tgt)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.fillRect(r, Qt.GlobalColor.transparent)
        p.end()
        self._finish_layer_edit()

    def copy_to_clipboard(self):
        cb = QApplication.clipboard()
        if self._xform_active and not self._xform_source.isNull():
            cb.setImage(self._xform_source)
            self.status_changed.emit("Copied active element to clipboard")
            return
        tgt = self._active_target_image()
        if not self._selection_rect.isNull():
            r = self._selection_rect.normalized().intersected(tgt.rect())
            if r.width() > 0 and r.height() > 0:
                cb.setImage(tgt.copy(r))
                self.status_changed.emit(f"Copied selection ({r.width()}x{r.height()}px)")
                return
        cb.setImage(tgt)
        self.status_changed.emit(f"Copied layer ({tgt.width()}x{tgt.height()}px)")

    def cut_to_clipboard(self):
        if self._xform_active and not self._xform_source.isNull():
            QApplication.clipboard().setImage(self._xform_source)
            self._xform_active = False
            self._xform_source = QImage()
            self._xform_rect = QRect()
            self._xform_angle = 0.0
            self._xform_flip_h = False
            self._xform_flip_v = False
            self._xform_drag = None
            self.composite_layers()
            self._mark_modified(True)
            self.update_cursor()
            self.status_changed.emit("Cut active element to clipboard")
            return
        self.copy_to_clipboard()
        if not self._selection_rect.isNull():
            self.clear_selection()
            self._selection_rect = QRect()
        else:
            self._push_undo()
            self._active_target_image().fill(Qt.GlobalColor.transparent)
            self.composite_layers()
            self._mark_modified(True)
        self.status_changed.emit("Cut to clipboard")

    def paste_from_clipboard(self):
        if self._xform_active:
            self.apply_transform()
        if self._crop_mode:
            self.cancel_crop()
        cb = QApplication.clipboard()
        clip_img = cb.image()
        if clip_img.isNull():
            return
        self._push_undo()
        clip_img = clip_img.convertToFormat(QImage.Format.Format_ARGB32)
        bounds = self._non_transparent_rect(clip_img)
        if not bounds.isNull():
            clip_img = clip_img.copy(bounds)
        lyr_img = QImage(self.image.width(), self.image.height(), QImage.Format.Format_ARGB32)
        lyr_img.fill(Qt.GlobalColor.transparent)
        idx = len(self.layers) + 1
        self.layers.insert(self.active_layer_idx + 1, {
            "name": f"Pasted {idx}",
            "image": lyr_img,
            "visible": True,
            "opacity": 100,
            "blend": "Normal",
        })
        self.active_layer_idx += 1
        self.composite_layers()
        self.layers_changed.emit()

        cx = (self.image.width() - clip_img.width()) // 2
        cy = (self.image.height() - clip_img.height()) // 2
        self._xform_source = clip_img
        self._xform_rect = QRect(cx, cy, clip_img.width(), clip_img.height())
        self._xform_initial_rect = QRect(self._xform_rect)
        self._xform_active = True
        self._xform_angle = 0.0
        self._xform_flip_h = False
        self._xform_flip_v = False
        self._xform_drag = None
        self._selection_rect = QRect()
        self.setFocus()
        self.update_cursor()
        self.update()
        self._emit_xform_status()

    def _draw_arrow(self, painter, p1, p2, width):
        painter.drawLine(p1, p2)
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        length = math.hypot(dx, dy)
        if length < 2:
            return
        angle = math.atan2(dy, dx)
        head_len = max(10.0, width * 3.2)
        spread = math.radians(28)
        pt_a = QPointF(
            p2.x() - head_len * math.cos(angle - spread),
            p2.y() - head_len * math.sin(angle - spread),
        )
        pt_b = QPointF(
            p2.x() - head_len * math.cos(angle + spread),
            p2.y() - head_len * math.sin(angle + spread),
        )
        painter.setBrush(QBrush(painter.pen().color()))
        painter.drawPolygon(QPolygonF([QPointF(p2), pt_a, pt_b]))

    def _flood_fill(self, start_pt, fill_color):
        tgt = self._active_target_image()
        bounds = tgt.rect()
        if not self._selection_rect.isNull():
            sel = self._selection_rect.normalized().intersected(bounds)
            if sel.width() > 0 and sel.height() > 0:
                bounds = sel
        if not bounds.contains(start_pt):
            return
        target_rgba = tgt.pixel(start_pt)
        replacement_rgba = fill_color.rgba()
        if target_rgba == replacement_rgba:
            return
        left_b, top_b, right_b, bottom_b = bounds.left(), bounds.top(), bounds.right(), bounds.bottom()
        stack = [(start_pt.x(), start_pt.y())]
        while stack:
            x, y = stack.pop()
            if y < top_b or y > bottom_b or x < left_b or x > right_b:
                continue
            if tgt.pixel(x, y) != target_rgba:
                continue
            lx = x
            while lx > left_b and tgt.pixel(lx - 1, y) == target_rgba:
                lx -= 1
            rx = x
            while rx < right_b and tgt.pixel(rx + 1, y) == target_rgba:
                rx += 1
            span_above = False
            span_below = False
            for cx in range(lx, rx + 1):
                tgt.setPixel(cx, y, replacement_rgba)
                if y > top_b:
                    match = tgt.pixel(cx, y - 1) == target_rgba
                    if not span_above and match:
                        stack.append((cx, y - 1))
                        span_above = True
                    elif span_above and not match:
                        span_above = False
                if y < bottom_b:
                    match = tgt.pixel(cx, y + 1) == target_rgba
                    if not span_below and match:
                        stack.append((cx, y + 1))
                        span_below = True
                    elif span_below and not match:
                        span_below = False

    def keyPressEvent(self, event):
        if self._crop_mode:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.apply_crop()
                event.accept()
                return
            if event.key() == Qt.Key.Key_Escape:
                self.cancel_crop()
                event.accept()
                return
        if self._xform_active:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.apply_transform()
                event.accept()
                return
            if event.key() == Qt.Key.Key_Escape:
                self.cancel_transform()
                event.accept()
                return
            step = 10 if (event.modifiers() & Qt.KeyboardModifier.ShiftModifier) else 1
            if event.key() == Qt.Key.Key_Left:
                self._xform_rect.translate(-step, 0)
            elif event.key() == Qt.Key.Key_Right:
                self._xform_rect.translate(step, 0)
            elif event.key() == Qt.Key.Key_Up:
                self._xform_rect.translate(0, -step)
            elif event.key() == Qt.Key.Key_Down:
                self._xform_rect.translate(0, step)
            else:
                step = 0
            if step:
                self.update()
                self._emit_xform_status()
                event.accept()
                return
        mods = event.modifiers()
        if (mods & Qt.KeyboardModifier.ControlModifier) and event.key() == Qt.Key.Key_Z:
            if mods & Qt.KeyboardModifier.ShiftModifier:
                self.redo()
            else:
                self.undo()
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event):
        self.setFocus()
        if event.button() == Qt.MouseButton.RightButton and self._xform_active:
            self._show_xform_menu(event.globalPosition().toPoint())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pt = self._to_img_pt(event.position())
        pt_free = self._to_img_pt(event.position(), clamp=False)

        if self._crop_mode:
            self._crop_drag_mode = self._hit_crop_handle(pt)
            self._crop_drag_origin = pt
            self._crop_orig_rect = QRect(self._crop_rect)
            return

        if self._xform_active:
            r = self._xform_rect.normalized()
            pad = max(7, int(9 / max(0.2, self.zoom)))
            handles = self._xform_handles(r)
            hit = None
            for name, hpt in handles.items():
                if abs(pt_free.x() - hpt.x()) <= pad and abs(pt_free.y() - hpt.y()) <= pad:
                    hit = name
                    break
            if hit:
                self._xform_drag = hit
            elif r.contains(pt_free):
                self._xform_drag = "move"
            else:
                self._xform_drag = "rot"
            self._xform_origin = QPointF(pt_free)
            self._xform_orig_rect = QRect(self._xform_rect)
            self._xform_orig_angle = self._xform_angle
            return

        if self.tool == "hand":
            self._panning = True
            self._pan_last = event.globalPosition().toPoint()
            self.update_cursor()
            return

        if self.tool == "zoom":
            alt = bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            self.set_zoom(self.zoom * (0.8 if alt else 1.25))
            return

        if self.tool == "picker":
            self.pen_color = QColor(self.image.pixel(pt))
            self.color_picked.emit(self.pen_color)
            self.status_changed.emit(f"Picked: {self.pen_color.name().upper()}")
            return

        if self.tool == "fill":
            self._push_undo()
            self._flood_fill(pt, self.pen_color)
            self._finish_layer_edit()
            return

        if self.tool == "move":
            self._push_undo()
            self._move_drag = True
            self._move_origin = pt_free
            tgt = self._active_target_image()
            sel = self._selection_rect.normalized().intersected(tgt.rect()) if not self._selection_rect.isNull() else QRect()
            if sel.width() >= 1 and sel.height() >= 1:
                self._move_sel_mode = True
                self._move_sel_orig_rect = QRect(sel)
                self._move_sel_float = tgt.copy(sel)
                base = tgt.copy()
                cp = QPainter(base)
                cp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                cp.fillRect(sel, Qt.GlobalColor.transparent)
                cp.end()
                self._move_sel_base = base
            else:
                self._move_sel_mode = False
                self._move_orig_img = tgt.copy()
            self.update_cursor()
            return

        if self.tool == "text":
            txt, ok = QInputDialog.getText(self, "Add Text", "Text to draw:")
            if ok and txt:
                self._push_undo()
                tgt = self._active_target_image()
                p = QPainter(tgt)
                self._apply_selection_clip(p)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setPen(self.pen_color)
                p.setFont(QFont("Segoe UI", max(11, self.pen_size * 4), QFont.Weight.Bold))
                p.drawText(pt, txt)
                p.end()
                self._finish_layer_edit()
            return

        self._drawing = True
        self._start_pt = pt
        self._last_pt = pt
        self._preview_rect = QRect(pt, pt)

        if self.tool in ("brush", "pencil", "eraser"):
            self._push_undo()
            tgt = self._active_target_image()
            p = QPainter(tgt)
            self._apply_selection_clip(p)
            if self.tool != "pencil":
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.tool == "eraser":
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                col = Qt.GlobalColor.transparent
            else:
                col = self.pen_color
            sz = 1 if self.tool == "pencil" else self.pen_size
            p.setPen(QPen(col, sz, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoint(pt)
            p.end()
            self._finish_layer_edit()

    def mouseMoveEvent(self, event):
        pt = self._to_img_pt(event.position())
        pt_free = self._to_img_pt(event.position(), clamp=False)
        self._emit_status(pt)

        if self._panning:
            gp = event.globalPosition().toPoint()
            self.pan_requested.emit(gp.x() - self._pan_last.x(), gp.y() - self._pan_last.y())
            self._pan_last = gp
            return

        if self.tool == "move" and self._move_drag:
            dx = pt_free.x() - self._move_origin.x()
            dy = pt_free.y() - self._move_origin.y()
            if self._move_sel_mode:
                moved = self._move_sel_base.copy()
                dest = self._move_sel_orig_rect.translated(dx, dy)
                p = QPainter(moved)
                p.drawImage(dest.topLeft(), self._move_sel_float)
                p.end()
                self.layers[self.active_layer_idx]["image"] = moved
                self._selection_rect = dest
                self.composite_layers()
                self.status_changed.emit(f"Moving selection ({dx:+d}, {dy:+d}px)")
            else:
                moved = QImage(self._move_orig_img.width(), self._move_orig_img.height(), QImage.Format.Format_ARGB32)
                moved.fill(Qt.GlobalColor.transparent)
                p = QPainter(moved)
                p.drawImage(dx, dy, self._move_orig_img)
                p.end()
                self.layers[self.active_layer_idx]["image"] = moved
                self.composite_layers()
                self.status_changed.emit(f"Moving '{self.layers[self.active_layer_idx]['name']}' ({dx:+d}, {dy:+d}px)")
            return

        if self._xform_active and self._xform_drag:
            mods = event.modifiers()
            keep_ratio = bool(mods & Qt.KeyboardModifier.ShiftModifier)
            from_center = bool(mods & Qt.KeyboardModifier.AltModifier)
            dx = int(round(pt_free.x() - self._xform_origin.x()))
            dy = int(round(pt_free.y() - self._xform_origin.y()))
            r = QRect(self._xform_orig_rect)
            ow, oh = max(1, r.width()), max(1, r.height())
            aspect = ow / oh

            if self._xform_drag == "move":
                r.translate(dx, dy)
                self._xform_rect = r
            elif self._xform_drag == "rot":
                c = QPointF(r.center())
                a1 = math.degrees(math.atan2(self._xform_origin.y() - c.y(), self._xform_origin.x() - c.x()))
                a2 = math.degrees(math.atan2(pt_free.y() - c.y(), pt_free.x() - c.x()))
                ang = self._xform_orig_angle + (a2 - a1)
                if keep_ratio:
                    ang = round(ang / 15.0) * 15.0
                self._xform_angle = ang
            else:
                l, t, ri, b = r.left(), r.top(), r.right(), r.bottom()
                if "l" in self._xform_drag:
                    l = min(pt_free.x(), ri - 8)
                if "r" in self._xform_drag:
                    ri = max(pt_free.x(), l + 8)
                if "t" in self._xform_drag:
                    t = min(pt_free.y(), b - 8)
                if "b" in self._xform_drag:
                    b = max(pt_free.y(), t + 8)

                if keep_ratio and self._xform_drag in ("tl", "tr", "bl", "br"):
                    nw = max(8, ri - l)
                    nh = max(8, b - t)
                    if nw / aspect >= nh:
                        nh = max(8, int(round(nw / aspect)))
                    else:
                        nw = max(8, int(round(nh * aspect)))
                    if "l" in self._xform_drag:
                        l = ri - nw
                    else:
                        ri = l + nw
                    if "t" in self._xform_drag:
                        t = b - nh
                    else:
                        b = t + nh

                if from_center:
                    cx, cy = r.center().x(), r.center().y()
                    hw = max(4, max(abs(cx - l), abs(ri - cx)))
                    hh = max(4, max(abs(cy - t), abs(b - cy)))
                    if keep_ratio and self._xform_drag in ("tl", "tr", "bl", "br"):
                        hh = max(4, int(round(hw / aspect)))
                    l, ri, t, b = cx - hw, cx + hw, cy - hh, cy + hh

                self._xform_rect = QRect(QPoint(int(l), int(t)), QPoint(int(ri), int(b)))
            self.update()
            self._emit_xform_status()
            return

        if self._crop_mode and self._crop_drag_mode:
            dx = pt.x() - self._crop_drag_origin.x()
            dy = pt.y() - self._crop_drag_origin.y()
            r = QRect(self._crop_orig_rect)
            img_r = self.image.rect()
            if self._crop_drag_mode == "move":
                r.translate(dx, dy)
                if r.left() < 0:
                    r.moveLeft(0)
                if r.top() < 0:
                    r.moveTop(0)
                if r.right() > img_r.right():
                    r.moveRight(img_r.right())
                if r.bottom() > img_r.bottom():
                    r.moveBottom(img_r.bottom())
                self._crop_rect = r
            elif self._crop_drag_mode == "tl":
                self._crop_rect = QRect(QPoint(min(pt.x(), r.right() - 4), min(pt.y(), r.bottom() - 4)), r.bottomRight()).intersected(img_r)
            elif self._crop_drag_mode == "tr":
                self._crop_rect = QRect(QPoint(r.left(), min(pt.y(), r.bottom() - 4)), QPoint(max(pt.x(), r.left() + 4), r.bottom())).intersected(img_r)
            elif self._crop_drag_mode == "bl":
                self._crop_rect = QRect(QPoint(min(pt.x(), r.right() - 4), r.top()), QPoint(r.right(), max(pt.y(), r.top() + 4))).intersected(img_r)
            elif self._crop_drag_mode == "br":
                self._crop_rect = QRect(r.topLeft(), QPoint(max(pt.x(), r.left() + 4), max(pt.y(), r.top() + 4))).intersected(img_r)
            else:
                self._crop_rect = QRect(self._crop_drag_origin, pt).normalized().intersected(img_r)
            self.update()
            return

        if not self._drawing:
            return
        if self.tool in ("brush", "pencil", "eraser"):
            tgt = self._active_target_image()
            p = QPainter(tgt)
            self._apply_selection_clip(p)
            if self.tool != "pencil":
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self.tool == "eraser":
                p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
                col = Qt.GlobalColor.transparent
            else:
                col = self.pen_color
            sz = 1 if self.tool == "pencil" else self.pen_size
            p.setPen(QPen(col, sz, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawLine(self._last_pt, pt)
            p.end()
            self._last_pt = pt
            self._finish_layer_edit()
        else:
            self._last_pt = pt
            self._preview_rect = QRect(self._start_pt, pt)
            self.update()

    def mouseReleaseEvent(self, event):
        if self._panning and event.button() == Qt.MouseButton.LeftButton:
            self._panning = False
            self.update_cursor()
            return
        if self._move_drag and event.button() == Qt.MouseButton.LeftButton:
            self._move_drag = False
            self._move_sel_mode = False
            self._move_sel_float = QImage()
            self._move_sel_base = QImage()
            self._move_orig_img = QImage()
            self._mark_modified(True)
            self.update_cursor()
            self._emit_status()
            return
        if self._xform_active and self._xform_drag and event.button() == Qt.MouseButton.LeftButton:
            self._xform_drag = None
            self.update()
            return
        if self._crop_mode and self._crop_drag_mode and event.button() == Qt.MouseButton.LeftButton:
            self._crop_drag_mode = None
            self._crop_rect = self._crop_rect.normalized().intersected(self.image.rect())
            self.update()
            return
        if not self._drawing or event.button() != Qt.MouseButton.LeftButton:
            return
        self._drawing = False
        pt = self._to_img_pt(event.position())

        if self.tool == "select":
            r = QRect(self._start_pt, pt).normalized()
            self._selection_rect = r if (r.width() >= 2 and r.height() >= 2) else QRect()
            self._emit_status(pt)
            self.update()
            return

        if self.tool in ("line", "arrow", "rect", "roundrect", "ellipse"):
            self._push_undo()
            tgt = self._active_target_image()
            p = QPainter(tgt)
            self._apply_selection_clip(p)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(self.pen_color, self.pen_size, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            if self.fill_shapes and self.tool in ("rect", "roundrect", "ellipse"):
                p.setBrush(QBrush(self.pen_color))
            r = QRect(self._start_pt, pt).normalized()
            if self.tool == "line":
                p.drawLine(self._start_pt, pt)
            elif self.tool == "arrow":
                self._draw_arrow(p, self._start_pt, pt, self.pen_size)
            elif self.tool == "rect":
                p.drawRect(r)
            elif self.tool == "roundrect":
                p.drawRoundedRect(r, 12, 12)
            elif self.tool == "ellipse":
                p.drawEllipse(r)
            p.end()
            self._finish_layer_edit()

    def paintEvent(self, event):
        p = QPainter(self)
        p.scale(self.zoom, self.zoom)
        tile = 12
        for y in range(0, self.image.height(), tile):
            for x in range(0, self.image.width(), tile):
                light = ((x // tile) + (y // tile)) % 2 == 0
                p.fillRect(x, y, tile, tile, QColor("#3A3B35") if light else QColor("#2D2E29"))

        p.drawImage(0, 0, self.image)

        if self._drawing and self.tool in ("line", "arrow", "rect", "roundrect", "ellipse", "select"):
            pen = QPen(
                QColor("#A6E22E") if self.tool == "select" else self.pen_color,
                1 if self.tool == "select" else self.pen_size,
            )
            if self.tool == "select":
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            if self.fill_shapes and self.tool in ("rect", "roundrect", "ellipse"):
                p.setBrush(QBrush(self.pen_color))
            r = self._preview_rect.normalized()
            if self.tool == "line":
                p.drawLine(self._start_pt, self._last_pt)
            elif self.tool == "arrow":
                self._draw_arrow(p, self._start_pt, self._last_pt, self.pen_size)
            elif self.tool in ("rect", "select"):
                p.drawRect(r)
            elif self.tool == "roundrect":
                p.drawRoundedRect(r, 12, 12)
            elif self.tool == "ellipse":
                p.drawEllipse(r)

        if not self._selection_rect.isNull():
            pen = QPen(QColor("#66D9EF"), 1, Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.drawRect(self._selection_rect)

        if self._crop_mode and not self._crop_rect.isNull():
            cr = self._crop_rect.normalized().intersected(self.image.rect())
            mask_col = QColor(0, 0, 0, 140)
            p.fillRect(0, 0, self.image.width(), cr.top(), mask_col)
            p.fillRect(0, cr.bottom() + 1, self.image.width(), self.image.height() - cr.bottom() - 1, mask_col)
            p.fillRect(0, cr.top(), cr.left(), cr.height(), mask_col)
            p.fillRect(cr.right() + 1, cr.top(), self.image.width() - cr.right() - 1, cr.height(), mask_col)

            p.setPen(QPen(QColor("#A6E22E"), 2, Qt.PenStyle.SolidLine))
            p.drawRect(cr)
            hs = max(4, int(6 / max(0.2, self.zoom)))
            p.fillRect(cr.left() - hs, cr.top() - hs, hs * 2, hs * 2, QColor("#A6E22E"))
            p.fillRect(cr.right() - hs, cr.top() - hs, hs * 2, hs * 2, QColor("#A6E22E"))
            p.fillRect(cr.left() - hs, cr.bottom() - hs, hs * 2, hs * 2, QColor("#A6E22E"))
            p.fillRect(cr.right() - hs, cr.bottom() - hs, hs * 2, hs * 2, QColor("#A6E22E"))

            p.setPen(QColor("#F8F8F2"))
            p.setFont(QFont("Consolas", max(8, min(72, int(9 / max(0.5, self.zoom)))), QFont.Weight.Bold))
            p.drawText(cr.left() + 4, max(12, cr.top() - 4), f"Crop: {cr.width()}x{cr.height()}px")

        if self._xform_active and not self._xform_rect.isNull():
            r = self._xform_rect.normalized()
            p.save()
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.setTransform(self._build_xform_matrix(), True)
            p.drawImage(0, 0, self._xform_source)
            p.restore()

            p.setPen(QPen(QColor("#66D9EF"), 2, Qt.PenStyle.SolidLine))
            p.drawRect(r)
            hs = max(4, int(5 / max(0.2, self.zoom)))
            handles = self._xform_handles(r)
            for name, hpt in handles.items():
                if name == "rot":
                    p.drawLine(r.center().x(), r.top(), hpt.x(), hpt.y())
                    p.setBrush(QColor("#FD971F"))
                    p.drawEllipse(hpt, hs, hs)
                else:
                    p.fillRect(hpt.x() - hs, hpt.y() - hs, hs * 2, hs * 2, QColor("#66D9EF"))
        p.end()

    def save_file(self, path=None):
        if self._xform_active:
            self.apply_transform()
        if self._crop_mode:
            self.cancel_crop()
        target = path or self.file_path
        if not target:
            return False
        ext = os.path.splitext(target)[1].lower()
        img = self.image
        fmt = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".bmp": "BMP", ".gif": "GIF",
               ".webp": "WEBP", ".ico": "ICO"}.get(ext)
        if ext in (".jpg", ".jpeg", ".bmp"):
            # these formats have no transparency: flatten on white instead of black
            flat = QImage(img.size(), QImage.Format.Format_RGB32)
            flat.fill(QColor("#FFFFFF"))
            pp = QPainter(flat)
            pp.drawImage(0, 0, img)
            pp.end()
            img = flat
        elif ext == ".ico" and (img.width() > 256 or img.height() > 256):
            img = img.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        tmp = target + ".litepad-tmp"
        quality = 92 if fmt in ("JPEG", "WEBP") else -1
        ok = img.save(tmp, fmt, quality) if fmt else img.save(tmp)
        if ok:
            try:
                os.replace(tmp, target)
            except OSError:
                ok = False
        if not ok:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            QMessageBox.warning(self, "Save Failed", f"Could not save image:\n{target}")
            return False
        self.file_path = target
        self._mark_modified(False)
        return True


class ImageEditorContainer(QWidget):
    modificationChanged = pyqtSignal(bool)

    def __init__(self, file_path, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.canvas = PaintCanvas(file_path, self)
        self.canvas.modified_changed.connect(self.modificationChanged.emit)
        self.canvas.color_picked.connect(self._set_color)

        # Widget-scoped shortcuts
        self._bind_shortcut("Ctrl+Y", self.canvas.redo)
        self._bind_shortcut("Ctrl+Alt+Z", self.canvas.undo)
        self._bind_shortcut("Ctrl+X", self.canvas.cut_to_clipboard)
        self._bind_shortcut("Ctrl+C", self.canvas.copy_to_clipboard)
        self._bind_shortcut("Ctrl+V", self.canvas.paste_from_clipboard)
        self._bind_shortcut("Delete", self.canvas.clear_selection)
        self._bind_shortcut("Escape", self._on_escape)
        self._bind_shortcut("Ctrl+A", self.canvas.select_all)
        self._bind_shortcut("Ctrl+D", self.canvas.deselect)
        self._bind_shortcut("Ctrl+T", self.canvas.start_transform)
        self._bind_shortcut("Ctrl+=", lambda: self.canvas.set_zoom(self.canvas.zoom + 0.2))
        self._bind_shortcut("Ctrl+-", lambda: self.canvas.set_zoom(self.canvas.zoom - 0.2))
        self._bind_shortcut("Ctrl+0", lambda: self.canvas.set_zoom(1.0))
        self._bind_shortcut("Ctrl+9", self._zoom_fit)

        # Single-key tool shortcuts
        self._bind_shortcut("V", lambda: self._select_tool("move"))
        self._bind_shortcut("M", lambda: self._select_tool("select"))
        self._bind_shortcut("B", lambda: self._select_tool(self.toolbox.current_tool_in_group_of("brush")))
        self._bind_shortcut("Shift+B", lambda: self._select_tool(self.toolbox.cycle("brush")))
        self._bind_shortcut("P", lambda: self._select_tool("pencil"))
        self._bind_shortcut("E", lambda: self._select_tool("eraser"))
        self._bind_shortcut("G", lambda: self._select_tool("fill"))
        self._bind_shortcut("I", lambda: self._select_tool("picker"))
        self._bind_shortcut("T", lambda: self._select_tool("text"))
        self._bind_shortcut("C", lambda: self._select_tool("crop"))
        self._bind_shortcut("U", lambda: self._select_tool(self.toolbox.current_tool_in_group_of("rect")))
        self._bind_shortcut("Shift+U", lambda: self._select_tool(self.toolbox.cycle("rect")))
        self._bind_shortcut("H", lambda: self._select_tool("hand"))
        self._bind_shortcut("Z", lambda: self._select_tool("zoom"))
        self._bind_shortcut("X", self._swap_colors)
        self._bind_shortcut("D", self._reset_colors)
        self._bind_shortcut("[", lambda: self._adjust_size(-2))
        self._bind_shortcut("]", lambda: self._adjust_size(2))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Options bar (one row; shows only what the active tool needs, like Photoshop)
        bar = QWidget()
        bar.setObjectName("optbar")
        bar.setFixedHeight(36)
        bar.setStyleSheet("QWidget#optbar { background-color: #1E1F1C; border-bottom: 1px solid #3E3D32; }")
        ob = QHBoxLayout(bar)
        ob.setContentsMargins(8, 3, 8, 3)
        ob.setSpacing(8)

        self.tool_icon_lbl = QLabel()
        self.tool_icon_lbl.setFixedSize(22, 22)
        self.tool_icon_lbl.setStyleSheet("background: transparent;")
        self.tool_name_lbl = QLabel("")
        self.tool_name_lbl.setStyleSheet("background: transparent; color: #F8F8F2; font-size: 12px; font-weight: bold;")
        ob.addWidget(self.tool_icon_lbl)
        ob.addWidget(self.tool_name_lbl)

        small_btn_css = (
            "QPushButton { background: #2D2E2A; color: #F8F8F2; border: 1px solid #49483E; border-radius: 3px;"
            " padding: 2px 9px; font-size: 11px; }"
            "QPushButton:hover { background: #3E3D32; }"
        )

        self.size_lbl = QLabel("Size:")
        self.size_lbl.setStyleSheet("background: transparent; color: #CFCFC2; font-size: 11px;")
        ob.addWidget(self.size_lbl)
        self.size_spin = QSpinBox()
        self.size_spin.setRange(1, 80)
        self.size_spin.setValue(4)
        self.size_spin.setSuffix(" px")
        self.size_spin.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.size_spin.setStyleSheet("background: #2D2E2A; color: #F8F8F2; border: 1px solid #49483E; padding: 2px 4px;")
        self.size_spin.valueChanged.connect(lambda v: setattr(self.canvas, "pen_size", v))
        ob.addWidget(self.size_spin)

        self.chk_fill = QCheckBox("Fill shape")
        self.chk_fill.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_fill.setStyleSheet("background: transparent; color: #CFCFC2; font-size: 11px;")
        self.chk_fill.toggled.connect(lambda v: setattr(self.canvas, "fill_shapes", v))
        ob.addWidget(self.chk_fill)

        self.btn_apply = QPushButton("\u2713 Apply  (Enter)")
        self.btn_apply.setStyleSheet(small_btn_css.replace("#2D2E2A", "#4A6B1F"))
        self.btn_apply.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_apply.clicked.connect(self._apply_pending)
        self.btn_cancel = QPushButton("\u2715 Cancel  (Esc)")
        self.btn_cancel.setStyleSheet(small_btn_css)
        self.btn_cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_cancel.clicked.connect(self._on_escape)
        ob.addWidget(self.btn_apply)
        ob.addWidget(self.btn_cancel)

        ob.addStretch(1)

        zoom_defs = [
            ("\u2212", "Zoom Out (Ctrl+-)", lambda: self.canvas.set_zoom(self.canvas.zoom - 0.2)),
            ("+", "Zoom In (Ctrl+=)", lambda: self.canvas.set_zoom(self.canvas.zoom + 0.2)),
            ("Fit", "Fit on Screen (Ctrl+9)", self._zoom_fit),
            ("100%", "Actual Pixels (Ctrl+0)", lambda: self.canvas.set_zoom(1.0)),
        ]
        for txt, tip, fn in zoom_defs:
            zb = QPushButton(txt)
            zb.setToolTip(tip)
            zb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            zb.setStyleSheet(small_btn_css)
            zb.clicked.connect(fn)
            ob.addWidget(zb)

        self.info_lbl = QLabel(f"{self.canvas.image.width()}x{self.canvas.image.height()}px  |  Zoom 100%")
        self.info_lbl.setMinimumWidth(215)
        self.info_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.info_lbl.setStyleSheet("background: transparent; color: #8F908A; font-size: 11px;")
        self.canvas.status_changed.connect(self.info_lbl.setText)
        self.canvas.status_changed.connect(lambda *_: self._update_toolbar_context())
        self.canvas.modified_changed.connect(lambda *_: self._update_toolbar_context())
        ob.addWidget(self.info_lbl)

        layout.addWidget(bar)

        # Tool column (left) with the foreground / background swatch at the bottom
        self.toolbox = ToolBox()
        self.toolbox.tool_selected.connect(self._select_tool)
        sw = self.toolbox.swatch
        sw.fg_clicked.connect(self._pick_custom_color)
        sw.bg_clicked.connect(self._pick_bg_color)
        sw.swap_clicked.connect(self._swap_colors)
        sw.reset_clicked.connect(self._reset_colors)
        sw.set_colors(self.canvas.pen_color, self.canvas.bg_color)
        self.canvas.pan_requested.connect(self._pan)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        body.addWidget(self.toolbox)

        scroll = QScrollArea()
        self._scroll = scroll
        scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setStyleSheet("QScrollArea { background-color: #191A16; border: none; }")
        scroll.setWidget(self.canvas)
        body.addWidget(scroll, 1)

        # Layers panel
        self.layers_panel = QWidget()
        self.layers_panel.setFixedWidth(210)
        self.layers_panel.setStyleSheet("background-color: #1E1F1C; border-left: 1px solid #3E3D32;")
        l_lay = QVBoxLayout(self.layers_panel)
        l_lay.setContentsMargins(8, 8, 8, 8)
        l_lay.setSpacing(6)

        sw_hdr = QLabel("SWATCHES")
        sw_hdr.setStyleSheet("color: #75715E; font-weight: bold; font-size: 11px;")
        l_lay.addWidget(sw_hdr)
        sw_grid = QGridLayout()
        sw_grid.setSpacing(3)
        palette = ["#F92672", "#FD971F", "#E6DB74", "#A6E22E", "#66D9EF", "#AE81FF", "#FFFFFF", "#000000",
                   "#C0392B", "#E67E22", "#F1C40F", "#27AE60", "#2980B9", "#8E44AD", "#808080", "#D6D6CE"]
        for i, hex_col in enumerate(palette):
            sb = QPushButton("")
            sb.setFixedSize(18, 18)
            sb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            sb.setToolTip(hex_col)
            sb.setStyleSheet(f"background-color: {hex_col}; border: 1px solid #666; border-radius: 2px;")
            sb.clicked.connect(lambda checked=False, c=hex_col: self._set_color(QColor(c)))
            sw_grid.addWidget(sb, i // 8, i % 8)
        l_lay.addLayout(sw_grid)

        l_hdr = QLabel("LAYERS")
        l_hdr.setStyleSheet("color: #75715E; font-weight: bold; font-size: 11px;")
        l_lay.addWidget(l_hdr)

        blend_row = QHBoxLayout()
        b_lbl = QLabel("Blend:")
        b_lbl.setStyleSheet("color: #CFCFC2; font-size: 11px;")
        self.blend_combo = QComboBox()
        self.blend_combo.addItems(["Normal", "Multiply", "Screen", "Overlay", "Darken", "Lighten"])
        self.blend_combo.setStyleSheet("background: #2D2E2A; color: #F8F8F2; font-size: 11px; padding: 2px;")
        self.blend_combo.currentTextChanged.connect(self._on_layer_blend_changed)
        blend_row.addWidget(b_lbl)
        blend_row.addWidget(self.blend_combo, 1)
        l_lay.addLayout(blend_row)

        self.opacity_lbl = QLabel("Opacity: 100%")
        self.opacity_lbl.setStyleSheet("color: #CFCFC2; font-size: 11px;")
        l_lay.addWidget(self.opacity_lbl)

        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(0, 100)
        self.opacity_slider.setValue(100)
        self.opacity_slider.valueChanged.connect(self._on_layer_opacity_changed)
        l_lay.addWidget(self.opacity_slider)

        self.layer_list = QListWidget()
        self.layer_list.setStyleSheet(
            "QListWidget { background: #272822; color: #F8F8F2; border: 1px solid #3E3D32; font-size: 11px; }"
            "QListWidget::item { padding: 4px; }"
            "QListWidget::item:selected { background: #3E3D32; color: #A6E22E; }"
        )
        self.layer_list.currentRowChanged.connect(self._on_layer_selected)
        self.layer_list.itemChanged.connect(self._on_layer_item_changed)
        self.layer_list.itemDoubleClicked.connect(lambda *_: self._rename_layer_ui())
        l_lay.addWidget(self.layer_list, 1)

        btn_r1 = QHBoxLayout()
        for txt, cb in [("+ Layer", self._add_layer_ui), ("Dup", self._dup_layer_ui), ("Del", self._del_layer_ui)]:
            b = QPushButton(txt)
            b.setStyleSheet("background: #2D2E2A; color: #CFCFC2; font-size: 10px; padding: 3px;")
            b.clicked.connect(cb)
            btn_r1.addWidget(b)
        l_lay.addLayout(btn_r1)

        btn_r2 = QHBoxLayout()
        for txt, cb in [("Up", lambda: self._move_layer_ui(1)), ("Down", lambda: self._move_layer_ui(-1)), ("Rename", self._rename_layer_ui)]:
            b = QPushButton(txt)
            b.setStyleSheet("background: #2D2E2A; color: #CFCFC2; font-size: 10px; padding: 3px;")
            b.clicked.connect(cb)
            btn_r2.addWidget(b)
        l_lay.addLayout(btn_r2)

        btn_r3 = QHBoxLayout()
        for txt, cb in [("Merge", self._merge_down_ui), ("Flatten", self._flatten_ui)]:
            b = QPushButton(txt)
            b.setStyleSheet("background: #2D2E2A; color: #CFCFC2; font-size: 10px; padding: 3px;")
            b.clicked.connect(cb)
            btn_r3.addWidget(b)
        l_lay.addLayout(btn_r3)

        body.addWidget(self.layers_panel)

        layout.addLayout(body, 1)
        self.canvas.layers_changed.connect(self._refresh_layers_ui)
        self._refresh_layers_ui()
        self._update_toolbar_context()

    def _zoom_fit(self):
        self.canvas.zoom_to_fit(self._scroll.viewport().size())

    def _bind_shortcut(self, key_seq, callback):
        sc = QShortcut(QKeySequence(key_seq), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(callback)

    def _adjust_size(self, delta):
        self.size_spin.setValue(max(1, min(80, self.size_spin.value() + delta)))

    def _on_escape(self):
        if self.canvas._crop_mode:
            self.canvas.cancel_crop()
            return
        if self.canvas._xform_active:
            self.canvas.cancel_transform()
            return
        self.canvas.deselect()

    @property
    def file_path(self):
        return self.canvas.file_path

    def isModified(self):
        return self.canvas.modified

    def save_file(self, path=None):
        return self.canvas.save_file(path)

    def undo(self):
        self.canvas.undo()

    def redo(self):
        self.canvas.redo()

    def _select_tool(self, tool_id):
        if tool_id == "crop":
            self.canvas.start_crop_mode()      # shows the crop frame; Enter applies, Esc cancels
        else:
            if self.canvas._crop_mode:
                self.canvas.cancel_crop()
            self.canvas.tool = tool_id
        self.canvas.update_cursor()
        self._update_toolbar_context()

    def _update_toolbar_context(self):
        tool = self.canvas.tool
        crop_on = bool(getattr(self.canvas, "_crop_mode", False))
        xform_on = bool(getattr(self.canvas, "_xform_active", False))
        shown = "crop" if crop_on else tool
        if shown != getattr(self, "_shown_tool", None):
            self._shown_tool = shown
            self.toolbox.set_active(shown)
            name = TOOL_INFO.get(shown, (shown.title(), ""))[0]
            self.tool_name_lbl.setText(name)
            self.tool_icon_lbl.setPixmap(tool_icon(shown, 20).pixmap(20, 20))
        busy = crop_on or xform_on
        draws = tool in ("brush", "line", "arrow", "rect", "roundrect", "ellipse", "text", "eraser") and not busy
        self.size_lbl.setVisible(draws)
        self.size_spin.setVisible(draws)
        self.chk_fill.setVisible(tool in ("rect", "roundrect", "ellipse") and not busy)
        self.btn_apply.setVisible(busy)
        self.btn_cancel.setVisible(busy)
        self.canvas.setFocus()

    def _apply_pending(self):
        if self.canvas._crop_mode:
            self.canvas.apply_crop()
        elif self.canvas._xform_active:
            self.canvas.apply_transform()
        self._update_toolbar_context()

    def _pan(self, dx, dy):
        h, v = self._scroll.horizontalScrollBar(), self._scroll.verticalScrollBar()
        h.setValue(h.value() - dx)
        v.setValue(v.value() - dy)

    def _set_color(self, color):
        self.canvas.pen_color = QColor(color)
        self.toolbox.swatch.set_colors(fg=color)

    def _pick_custom_color(self):
        col = QColorDialog.getColor(self.canvas.pen_color, self, "Foreground Color")
        if col.isValid():
            self._set_color(col)

    def _pick_bg_color(self):
        col = QColorDialog.getColor(self.canvas.bg_color, self, "Background Color")
        if col.isValid():
            self.canvas.bg_color = QColor(col)
            self.toolbox.swatch.set_colors(bg=col)

    def _swap_colors(self):
        fg, bg = QColor(self.canvas.pen_color), QColor(self.canvas.bg_color)
        self.canvas.pen_color, self.canvas.bg_color = bg, fg
        self.toolbox.swatch.set_colors(fg=bg, bg=fg)

    def _reset_colors(self):
        self.canvas.pen_color, self.canvas.bg_color = QColor("#000000"), QColor("#FFFFFF")
        self.toolbox.swatch.set_colors(fg="#000000", bg="#FFFFFF")

    def layers(self):
        return self.canvas.layers

    def _refresh_layers_ui(self):
        if not hasattr(self, "layer_list"):
            return
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        total = len(self.canvas.layers)
        for idx in range(total - 1, -1, -1):
            lyr = self.canvas.layers[idx]
            it = QListWidgetItem(f"{lyr['name']} ({lyr.get('opacity', 100)}%)")
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if lyr.get("visible", True) else Qt.CheckState.Unchecked)
            it.setData(Qt.ItemDataRole.UserRole, idx)
            self.layer_list.addItem(it)
        active_row = (total - 1) - self.canvas.active_layer_idx
        if 0 <= active_row < total:
            self.layer_list.setCurrentRow(active_row)
            cur = self.canvas.layers[self.canvas.active_layer_idx]
            self.opacity_slider.blockSignals(True)
            self.opacity_slider.setValue(cur.get("opacity", 100))
            self.opacity_lbl.setText(f"Opacity: {cur.get('opacity', 100)}%")
            self.opacity_slider.blockSignals(False)
            self.blend_combo.blockSignals(True)
            self.blend_combo.setCurrentText(cur.get("blend", "Normal"))
            self.blend_combo.blockSignals(False)
        self.layer_list.blockSignals(False)

    def _on_layer_selected(self, row):
        if row < 0 or row >= len(self.canvas.layers):
            return
        idx = (len(self.canvas.layers) - 1) - row
        if idx != self.canvas.active_layer_idx:
            if self.canvas._xform_active:
                self.canvas.apply_transform()
            self.canvas.active_layer_idx = idx
            cur = self.canvas.layers[idx]
            self.opacity_slider.blockSignals(True)
            self.opacity_slider.setValue(cur.get("opacity", 100))
            self.opacity_lbl.setText(f"Opacity: {cur.get('opacity', 100)}%")
            self.opacity_slider.blockSignals(False)
            self.blend_combo.blockSignals(True)
            self.blend_combo.setCurrentText(cur.get("blend", "Normal"))
            self.blend_combo.blockSignals(False)

    def _on_layer_item_changed(self, item):
        idx = item.data(Qt.ItemDataRole.UserRole)
        if idx is not None and 0 <= idx < len(self.canvas.layers):
            self.canvas.layers[idx]["visible"] = (item.checkState() == Qt.CheckState.Checked)
            self.canvas.composite_layers()
            self.canvas._mark_modified(True)

    def _on_layer_opacity_changed(self, val):
        idx = self.canvas.active_layer_idx
        if 0 <= idx < len(self.canvas.layers):
            self.canvas.layers[idx]["opacity"] = val
            self.opacity_lbl.setText(f"Opacity: {val}%")
            self.canvas.composite_layers()
            self.canvas._mark_modified(True)
            row = (len(self.canvas.layers) - 1) - idx
            it = self.layer_list.item(row)
            if it is not None:
                self.layer_list.blockSignals(True)
                it.setText(f"{self.canvas.layers[idx]['name']} ({val}%)")
                self.layer_list.blockSignals(False)

    def _on_layer_blend_changed(self, mode):
        idx = self.canvas.active_layer_idx
        if 0 <= idx < len(self.canvas.layers):
            self.canvas.layers[idx]["blend"] = mode
            self.canvas.composite_layers()
            self.canvas._mark_modified(True)

    def _add_layer_ui(self):
        self.canvas.add_layer()

    def _dup_layer_ui(self):
        self.canvas.duplicate_layer()

    def _del_layer_ui(self):
        self.canvas.delete_layer()

    def _move_layer_ui(self, delta):
        self.canvas.move_layer(delta)

    def _rename_layer_ui(self):
        idx = self.canvas.active_layer_idx
        if 0 <= idx < len(self.canvas.layers):
            cur_name = self.canvas.layers[idx]["name"]
            new_name, ok = QInputDialog.getText(self, "Rename Layer", "Layer name:", text=cur_name)
            if ok and new_name.strip():
                self.canvas.rename_layer(idx, new_name.strip())

    def _merge_down_ui(self):
        self.canvas.merge_down_layer()

    def _flatten_ui(self):
        self.canvas.flatten_layers()
