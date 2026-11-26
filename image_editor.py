import math
import os
from collections import deque
from PyQt6.QtCore import Qt, QPoint, QPointF, QRect, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QKeySequence,
    QPainter,
    QPen,
    QPolygonF,
    QShortcut,
    QTransform,
)
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".ico"}


def is_image_file(path):
    if not path:
        return False
    return os.path.splitext(path)[1].lower() in IMAGE_EXTENSIONS


class ResizeDialog(QDialog):
    def __init__(self, width, height, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Resize Image")
        self.ratio = width / max(1, height)
        self._updating = False

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.spin_w = QSpinBox()
        self.spin_w.setRange(1, 16000)
        self.spin_w.setValue(width)

        self.spin_h = QSpinBox()
        self.spin_h.setRange(1, 16000)
        self.spin_h.setValue(height)

        self.chk_lock = QCheckBox("Maintain aspect ratio")
        self.chk_lock.setChecked(True)

        self.spin_w.valueChanged.connect(self._on_w_changed)
        self.spin_h.valueChanged.connect(self._on_h_changed)

        form.addRow("Width (px):", self.spin_w)
        form.addRow("Height (px):", self.spin_h)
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


class PaintCanvas(QWidget):
    modified_changed = pyqtSignal(bool)
    status_changed = pyqtSignal(str)
    color_picked = pyqtSignal(QColor)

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
        self.pen_size = 4
        self.fill_shapes = False
        self.zoom = 1.0
        self.modified = False

        self._drawing = False
        self._start_pt = QPoint()
        self._last_pt = QPoint()
        self._preview_rect = QRect()
        self._selection_rect = QRect()
        self._undo_stack = []
        self._redo_stack = []

        self._sync_size()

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

    def _push_undo(self):
        self._undo_stack.append(self.image.copy())
        if len(self._undo_stack) > 40:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _mark_modified(self, state=True):
        if self.modified != state:
            self.modified = state
            self.modified_changed.emit(state)

    def _to_img_pt(self, pos):
        x = int(pos.x() / self.zoom)
        y = int(pos.y() / self.zoom)
        return QPoint(
            max(0, min(self.image.width() - 1, x)),
            max(0, min(self.image.height() - 1, y)),
        )

    def undo(self):
        if not self._undo_stack:
            return
        self._redo_stack.append(self.image.copy())
        self.image = self._undo_stack.pop()
        self._sync_size()
        self._mark_modified(True)

    def redo(self):
        if not self._redo_stack:
            return
        self._undo_stack.append(self.image.copy())
        self.image = self._redo_stack.pop()
        self._sync_size()
        self._mark_modified(True)

    def set_zoom(self, factor):
        self.zoom = max(0.2, min(8.0, factor))
        self._sync_size()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            step = 0.15 if delta > 0 else -0.15
            self.set_zoom(self.zoom + step)
            event.accept()
            return
        super().wheelEvent(event)

    def rotate(self, degrees):
        self._push_undo()
        self.image = self.image.transformed(QTransform().rotate(degrees))
        self._selection_rect = QRect()
        self._sync_size()
        self._mark_modified(True)

    def flip(self, horizontal=True):
        self._push_undo()
        self.image = self.image.mirrored(horizontal, not horizontal)
        self._selection_rect = QRect()
        self._sync_size()
        self._mark_modified(True)

    def resize_image(self):
        dlg = ResizeDialog(self.image.width(), self.image.height(), self)
        if dlg.exec():
            nw, nh = dlg.spin_w.value(), dlg.spin_h.value()
            if nw != self.image.width() or nh != self.image.height():
                self._push_undo()
                self.image = self.image.scaled(
                    nw,
                    nh,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self._selection_rect = QRect()
                self._sync_size()
                self._mark_modified(True)

    def apply_grayscale(self):
        self._push_undo()
        self.image = self.image.convertToFormat(QImage.Format.Format_Grayscale8).convertToFormat(QImage.Format.Format_ARGB32)
        self.update()
        self._mark_modified(True)

    def apply_invert(self):
        self._push_undo()
        self.image.invertPixels(QImage.InvertMode.InvertRgb)
        self.update()
        self._mark_modified(True)

    def crop_to_selection(self):
        r = self._selection_rect.normalized().intersected(self.image.rect())
        if r.width() < 2 or r.height() < 2:
            QMessageBox.information(self, "Crop", "Drag a rectangle with the Select tool first.")
            return
        self._push_undo()
        self.image = self.image.copy(r)
        self._selection_rect = QRect()
        self._sync_size()
        self._mark_modified(True)

    def clear_selection(self):
        if self._selection_rect.isNull():
            return
        r = self._selection_rect.normalized().intersected(self.image.rect())
        if r.width() < 1 or r.height() < 1:
            return
        self._push_undo()
        p = QPainter(self.image)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.fillRect(r, Qt.GlobalColor.transparent)
        p.end()
        self.update()
        self._mark_modified(True)

    def copy_to_clipboard(self):
        cb = QApplication.clipboard()
        if not self._selection_rect.isNull():
            r = self._selection_rect.normalized().intersected(self.image.rect())
            if r.width() > 0 and r.height() > 0:
                cb.setImage(self.image.copy(r))
                return
        cb.setImage(self.image)

    def paste_from_clipboard(self):
        cb = QApplication.clipboard()
        clip_img = cb.image()
        if clip_img.isNull():
            return
        self._push_undo()
        clip_img = clip_img.convertToFormat(QImage.Format.Format_ARGB32)
        if clip_img.width() > self.image.width() or clip_img.height() > self.image.height():
            new_w = max(self.image.width(), clip_img.width())
            new_h = max(self.image.height(), clip_img.height())
            canvas_img = QImage(new_w, new_h, QImage.Format.Format_ARGB32)
            canvas_img.fill(Qt.GlobalColor.transparent)
            p = QPainter(canvas_img)
            p.drawImage(0, 0, self.image)
            p.drawImage(0, 0, clip_img)
            p.end()
            self.image = canvas_img
        else:
            p = QPainter(self.image)
            p.drawImage(0, 0, clip_img)
            p.end()
        self._selection_rect = QRect(0, 0, clip_img.width(), clip_img.height())
        self._sync_size()
        self._mark_modified(True)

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
        target_rgba = self.image.pixel(start_pt)
        replacement_rgba = fill_color.rgba()
        if target_rgba == replacement_rgba:
            return
        w, h = self.image.width(), self.image.height()
        q = deque([(start_pt.x(), start_pt.y())])
        visited = set()
        while q:
            x, y = q.popleft()
            if (x, y) in visited or x < 0 or y < 0 or x >= w or y >= h:
                continue
            if self.image.pixel(x, y) != target_rgba:
                continue
            visited.add((x, y))
            self.image.setPixel(x, y, replacement_rgba)
            q.extend([(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)])

    def keyPressEvent(self, event):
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
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pt = self._to_img_pt(event.position())

        if self.tool == "picker":
            self.pen_color = QColor(self.image.pixel(pt))
            self.color_picked.emit(self.pen_color)
            self.status_changed.emit(f"Picked: {self.pen_color.name().upper()}")
            return

        if self.tool == "fill":
            self._push_undo()
            self._flood_fill(pt, self.pen_color)
            self.update()
            self._mark_modified(True)
            return

        if self.tool == "text":
            txt, ok = QInputDialog.getText(self, "Add Text", "Text to draw:")
            if ok and txt:
                self._push_undo()
                p = QPainter(self.image)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setPen(self.pen_color)
                p.setFont(QFont("Segoe UI", max(11, self.pen_size * 4), QFont.Weight.Bold))
                p.drawText(pt, txt)
                p.end()
                self.update()
                self._mark_modified(True)
            return

        self._drawing = True
        self._start_pt = pt
        self._last_pt = pt
        self._preview_rect = QRect(pt, pt)

        if self.tool in ("brush", "pencil", "eraser"):
            self._push_undo()
            p = QPainter(self.image)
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
            self.update()
            self._mark_modified(True)

    def mouseMoveEvent(self, event):
        pt = self._to_img_pt(event.position())
        self._emit_status(pt)
        if not self._drawing:
            return
        if self.tool in ("brush", "pencil", "eraser"):
            p = QPainter(self.image)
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
            self.update()
        else:
            self._last_pt = pt
            self._preview_rect = QRect(self._start_pt, pt)
            self.update()

    def mouseReleaseEvent(self, event):
        if not self._drawing or event.button() != Qt.MouseButton.LeftButton:
            return
        self._drawing = False
        pt = self._to_img_pt(event.position())

        if self.tool == "select":
            self._selection_rect = QRect(self._start_pt, pt).normalized()
            self._emit_status(pt)
            self.update()
            return

        if self.tool in ("line", "arrow", "rect", "roundrect", "ellipse"):
            self._push_undo()
            p = QPainter(self.image)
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
            self.update()
            self._mark_modified(True)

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
        p.end()

    def save_file(self, path=None):
        target = path or self.file_path
        if not target:
            return False
        if not self.image.save(target):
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

        # Direct widget-scoped shortcuts so Ctrl+Z, Ctrl+Shift+Z, Ctrl+Y, Ctrl+C/V, Delete always fire on image tabs
        self._bind_shortcut("Ctrl+Y", self.canvas.redo)
        self._bind_shortcut("Ctrl+C", self.canvas.copy_to_clipboard)
        self._bind_shortcut("Ctrl+V", self.canvas.paste_from_clipboard)
        self._bind_shortcut("Delete", self.canvas.clear_selection)
        self._bind_shortcut("Escape", self._clear_selection)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Row 1: Drawing & Shape Tools
        row1 = QWidget()
        row1.setStyleSheet("background-color: #1E1F1C; border-bottom: 1px solid #2D2E2A;")
        tb1 = QHBoxLayout(row1)
        tb1.setContentsMargins(8, 4, 8, 4)
        tb1.setSpacing(4)

        self.tool_buttons = {}
        tools = [
            ("select", "Select"),
            ("brush", "Brush"),
            ("pencil", "Pencil"),
            ("line", "Line"),
            ("arrow", "Arrow"),
            ("rect", "Rect"),
            ("roundrect", "RoundRect"),
            ("ellipse", "Circle"),
            ("text", "Text"),
            ("fill", "Fill"),
            ("eraser", "Eraser"),
            ("picker", "Picker"),
        ]
        for tid, label in tools:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(tid == "brush")
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setStyleSheet(
                "QPushButton { background: #2D2E2A; color: #F8F8F2; padding: 4px 7px; font-size: 11px; border-radius: 3px; }"
                "QPushButton:checked { background: #A6E22E; color: #1E1F1C; font-weight: bold; }"
                "QPushButton:hover { background: #3E3D32; }"
            )
            btn.clicked.connect(lambda checked=False, t=tid: self._select_tool(t))
            self.tool_buttons[tid] = btn
            tb1.addWidget(btn)

        chk_fill = QCheckBox("Fill")
        chk_fill.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        chk_fill.setStyleSheet("color: #CFCFC2; font-size: 11px; padding-left: 4px;")
        chk_fill.toggled.connect(lambda v: setattr(self.canvas, "fill_shapes", v))
        tb1.addWidget(chk_fill)

        size_spin = QSpinBox()
        size_spin.setRange(1, 80)
        size_spin.setValue(4)
        size_spin.setSuffix("px")
        size_spin.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        size_spin.setStyleSheet("background: #2D2E2A; color: #F8F8F2; border: 1px solid #49483E; padding: 2px 4px;")
        size_spin.valueChanged.connect(lambda v: setattr(self.canvas, "pen_size", v))
        tb1.addWidget(size_spin)

        tb1.addStretch(1)
        layout.addWidget(row1)

        # Row 2: Colors, Undo/Redo, Transforms, Adjustments & Zoom
        row2 = QWidget()
        row2.setStyleSheet("background-color: #1E1F1C; border-bottom: 1px solid #3E3D32;")
        tb2 = QHBoxLayout(row2)
        tb2.setContentsMargins(8, 4, 8, 4)
        tb2.setSpacing(4)

        for hex_col in ("#F92672", "#FD971F", "#E6DB74", "#A6E22E", "#66D9EF", "#AE81FF", "#FFFFFF", "#000000"):
            sw = QPushButton("")
            sw.setFixedSize(18, 18)
            sw.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            sw.setStyleSheet(f"background-color: {hex_col}; border: 1px solid #666; border-radius: 2px;")
            sw.clicked.connect(lambda checked=False, c=hex_col: self._set_color(QColor(c)))
            tb2.addWidget(sw)

        self.color_btn = QPushButton("Color")
        self.color_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.color_btn.setStyleSheet("background: #F92672; color: #FFFFFF; font-size: 11px; padding: 3px 8px; border-radius: 3px;")
        self.color_btn.clicked.connect(self._pick_custom_color)
        tb2.addWidget(self.color_btn)

        actions = [
            ("Undo", self.canvas.undo),
            ("Redo", self.canvas.redo),
            ("Crop", self.canvas.crop_to_selection),
            ("Resize", self.canvas.resize_image),
            ("Rotate L", lambda: self.canvas.rotate(-90)),
            ("Rotate R", lambda: self.canvas.rotate(90)),
            ("Flip H", lambda: self.canvas.flip(True)),
            ("Flip V", lambda: self.canvas.flip(False)),
            ("Gray", self.canvas.apply_grayscale),
            ("Invert", self.canvas.apply_invert),
            ("Zoom -", lambda: self.canvas.set_zoom(self.canvas.zoom - 0.2)),
            ("100%", lambda: self.canvas.set_zoom(1.0)),
            ("Zoom +", lambda: self.canvas.set_zoom(self.canvas.zoom + 0.2)),
        ]
        for label, fn in actions:
            b = QPushButton(label)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setStyleSheet("background: #2D2E2A; color: #CFCFC2; font-size: 11px; padding: 3px 7px; border-radius: 3px;")
            b.clicked.connect(fn)
            tb2.addWidget(b)

        tb2.addStretch(1)
        self.info_lbl = QLabel(f"{self.canvas.image.width()}x{self.canvas.image.height()}px  |  Zoom 100%")
        self.info_lbl.setFixedWidth(215)
        self.info_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.info_lbl.setStyleSheet("color: #8F908A; font-size: 11px;")
        self.canvas.status_changed.connect(self.info_lbl.setText)
        tb2.addWidget(self.info_lbl)

        layout.addWidget(row2)

        scroll = QScrollArea()
        scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        scroll.setStyleSheet("QScrollArea { background-color: #191A16; border: none; }")
        scroll.setWidget(self.canvas)
        layout.addWidget(scroll, 1)

    def _bind_shortcut(self, key_seq, callback):
        sc = QShortcut(QKeySequence(key_seq), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(callback)

    def _clear_selection(self):
        self.canvas._selection_rect = QRect()
        self.canvas.update()
        self.canvas._emit_status()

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
        self.canvas.tool = tool_id
        for tid, btn in self.tool_buttons.items():
            btn.setChecked(tid == tool_id)
        self.canvas.setFocus()

    def _set_color(self, color):
        self.canvas.pen_color = color
        self.color_btn.setStyleSheet(
            f"background: {color.name()}; color: {'#000' if color.lightness() > 140 else '#FFF'}; font-size: 11px; padding: 3px 8px; border-radius: 3px;"
        )

    def _pick_custom_color(self):
        col = QColorDialog.getColor(self.canvas.pen_color, self, "Select Brush Color")
        if col.isValid():
            self._set_color(col)