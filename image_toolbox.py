"""Photoshop-style tool column for the image editor: grouped tool buttons with fly-outs,
foreground/background colour swatch, and crisp vector icons drawn with QPainter.

Self-contained Qt widgets; they talk to ImageEditorContainer through signals only.
"""
from PyQt6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QFrame, QMenu, QToolButton, QVBoxLayout, QWidget

ICON = "#D6D6CE"       # glyph colour
ICON_DIM = "#8F908A"   # secondary parts
ACCENT = "#A6E22E"     # Monokai green, same accent as the rest of LitePad

# tool id -> (menu name, key). Order inside a group = fly-out order.
TOOL_INFO = {
    "move": ("Move Tool", "V"),
    "select": ("Rectangular Marquee Tool", "M"),
    "crop": ("Crop Tool", "C"),
    "picker": ("Eyedropper Tool", "I"),
    "brush": ("Brush Tool", "B"),
    "pencil": ("Pencil Tool", "B"),
    "eraser": ("Eraser Tool", "E"),
    "fill": ("Paint Bucket Tool", "G"),
    "text": ("Horizontal Type Tool", "T"),
    "rect": ("Rectangle Tool", "U"),
    "roundrect": ("Rounded Rectangle Tool", "U"),
    "ellipse": ("Ellipse Tool", "U"),
    "line": ("Line Tool", "U"),
    "arrow": ("Arrow Tool", "U"),
    "hand": ("Hand Tool", "H"),
    "zoom": ("Zoom Tool", "Z"),
}

# Slots from top to bottom; a list of lists = visual groups separated by a thin line.
SLOT_GROUPS = [
    [["move"], ["select"]],
    [["crop"], ["picker"]],
    [["brush", "pencil"], ["eraser"], ["fill"]],
    [["text"], ["rect", "roundrect", "ellipse", "line", "arrow"]],
    [["hand"], ["zoom"]],
]


# --------------------------------------------------------------------------- icons
def _col(c, factor=100):
    q = QColor(c)
    return q.darker(factor) if factor != 100 else q


def _fill(p, color):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))


def _stroke(p, color, w, cap=Qt.PenCapStyle.RoundCap, join=Qt.PenJoinStyle.RoundJoin):
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(color), w, Qt.PenStyle.SolidLine, cap, join))


def _poly(p, pts):
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))


def _d_move(p, c, a):
    _fill(p, c)
    p.drawRect(QRectF(11, 5, 2, 14))
    p.drawRect(QRectF(5, 11, 14, 2))
    _poly(p, [(12, 1.2), (8.2, 6.2), (15.8, 6.2)])
    _poly(p, [(12, 22.8), (8.2, 17.8), (15.8, 17.8)])
    _poly(p, [(1.2, 12), (6.2, 8.2), (6.2, 15.8)])
    _poly(p, [(22.8, 12), (17.8, 8.2), (17.8, 15.8)])


def _d_select(p, c, a):
    pen = QPen(QColor(c), 1.9)
    pen.setDashPattern([2.2, 1.6])
    pen.setCapStyle(Qt.PenCapStyle.FlatCap)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(pen)
    p.drawRect(QRectF(4, 5, 16, 14))


def _d_crop(p, c, a):
    _stroke(p, c, 2.4, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin)
    path = QPainterPath()
    path.moveTo(7, 2.5); path.lineTo(7, 17); path.lineTo(21.5, 17)
    p.drawPath(path)
    path = QPainterPath()
    path.moveTo(2.5, 7); path.lineTo(17, 7); path.lineTo(17, 21.5)
    p.drawPath(path)


def _d_picker(p, c, a):
    p.translate(12, 12)
    p.rotate(45)
    _fill(p, c)
    p.drawRoundedRect(QRectF(-3, -11.5, 6, 5.5), 2.2, 2.2)       # bulb
    _fill(p, ICON_DIM)
    p.drawRect(QRectF(-4.6, -6.6, 9.2, 2.2))                      # collar
    _fill(p, c)
    p.drawRect(QRectF(-2.2, -4.6, 4.4, 10))                       # tube
    _poly(p, [(-2.2, 5.4), (2.2, 5.4), (0, 10.5)])               # tip
    _fill(p, a)
    p.drawRect(QRectF(-2.2, 1.5, 4.4, 3.9))                       # liquid


def _d_brush(p, c, a):
    p.translate(12, 12)
    p.rotate(45)
    _fill(p, c)
    p.drawRoundedRect(QRectF(-1.7, -11.5, 3.4, 10), 1.6, 1.6)     # handle
    _fill(p, ICON_DIM)
    p.drawRect(QRectF(-2.6, -1.8, 5.2, 3.6))                      # ferrule
    _fill(p, a)
    path = QPainterPath()
    path.moveTo(-2.6, 1.8)
    path.cubicTo(-3.2, 6.5, -1.5, 9.5, 0, 11)
    path.cubicTo(1.5, 9.5, 3.2, 6.5, 2.6, 1.8)
    path.closeSubpath()
    p.drawPath(path)                                              # bristles


def _d_pencil(p, c, a):
    p.translate(12, 12)
    p.rotate(45)
    _fill(p, ICON_DIM)
    p.drawRoundedRect(QRectF(-2.6, -11, 5.2, 3.6), 1.2, 1.2)      # eraser end
    _fill(p, c)
    p.drawRect(QRectF(-2.6, -7.8, 5.2, 11))                       # body
    _poly(p, [(-2.6, 3.4), (2.6, 3.4), (0, 10)])                  # wood cone
    _fill(p, a)
    _poly(p, [(-0.95, 7.6), (0.95, 7.6), (0, 10)])                # lead
    _stroke(p, "#1E1F1C", 0.7)
    p.drawLine(QPointF(0, -7.6), QPointF(0, 3.2))                 # edge line


def _d_eraser(p, c, a):
    p.translate(12, 12.5)
    p.rotate(-35)
    _fill(p, c)
    p.drawRoundedRect(QRectF(-9.5, -4.8, 19, 9.6), 1.8, 1.8)
    _fill(p, ICON_DIM)
    p.drawRoundedRect(QRectF(-9.5, -4.8, 7.5, 9.6), 1.8, 1.8)
    p.drawRect(QRectF(-4, -4.8, 2, 9.6))


def _d_fill(p, c, a):
    p.save()
    p.translate(10.5, 11.5)
    p.rotate(-22)
    _stroke(p, ICON_DIM, 1.7)
    h = QPainterPath()
    h.moveTo(-6.2, -4.5)
    h.cubicTo(-6.2, -11.8, 6.2, -11.8, 6.2, -4.5)
    p.drawPath(h)                                                 # handle
    _fill(p, c)
    _poly(p, [(-7.2, -3), (7.2, -3), (5.6, 7.4), (-5.6, 7.4)])    # bucket
    _fill(p, ICON_DIM)
    p.drawRoundedRect(QRectF(-8, -5.2, 16, 3.2), 1.4, 1.4)        # rim
    p.restore()
    _fill(p, a)
    p.drawEllipse(QRectF(17.2, 15.8, 4.6, 4.6))                   # drop
    _poly(p, [(19.5, 11.6), (17.5, 16.4), (21.5, 16.4)])


def _d_text(p, c, a):
    _fill(p, c)
    p.drawRect(QRectF(4.5, 4.5, 15, 3.4))
    p.drawRect(QRectF(10.3, 4.5, 3.4, 15))
    p.drawRect(QRectF(8, 18.2, 8, 2.2))
    p.drawRect(QRectF(4.5, 4.5, 2.2, 5.5))
    p.drawRect(QRectF(17.3, 4.5, 2.2, 5.5))


def _d_rect(p, c, a):
    _fill(p, c)
    p.drawRoundedRect(QRectF(3.5, 6, 17, 12), 1, 1)


def _d_roundrect(p, c, a):
    _fill(p, c)
    p.drawRoundedRect(QRectF(3.5, 6, 17, 12), 4.5, 4.5)


def _d_ellipse(p, c, a):
    _fill(p, c)
    p.drawEllipse(QRectF(3, 5, 18, 14))


def _d_line(p, c, a):
    _stroke(p, c, 2.8)
    p.drawLine(QPointF(4.5, 19.5), QPointF(19.5, 4.5))


def _d_arrow(p, c, a):
    _stroke(p, c, 2.6)
    p.drawLine(QPointF(4.5, 19.5), QPointF(16.5, 7.5))
    _fill(p, c)
    _poly(p, [(21, 3), (21, 12.2), (11.8, 3)])


def _d_hand(p, c, a):
    _fill(p, c)
    p.drawRoundedRect(QRectF(6.6, 10.5, 11.4, 11), 4.2, 4.2)      # palm
    for x, top in ((7.0, 4.2), (10.1, 2.4), (13.2, 3.0), (16.0, 5.4)):
        p.drawRoundedRect(QRectF(x, top, 2.5, 12), 1.25, 1.25)   # fingers
    p.save()
    p.translate(7.2, 16.5)
    p.rotate(-38)
    p.drawRoundedRect(QRectF(-1.3, -1.2, 2.6, 8), 1.3, 1.3)       # thumb
    p.restore()


def _d_zoom(p, c, a):
    _stroke(p, c, 2.3)
    p.drawEllipse(QRectF(3.5, 3.5, 12.5, 12.5))
    _stroke(p, c, 3.4)
    p.drawLine(QPointF(14.8, 14.8), QPointF(21, 21))
    _stroke(p, a, 1.8, Qt.PenCapStyle.FlatCap)
    p.drawLine(QPointF(7, 9.75), QPointF(12.5, 9.75))
    p.drawLine(QPointF(9.75, 7), QPointF(9.75, 12.5))


_DRAW = {
    "move": _d_move, "select": _d_select, "crop": _d_crop, "picker": _d_picker,
    "brush": _d_brush, "pencil": _d_pencil, "eraser": _d_eraser, "fill": _d_fill,
    "text": _d_text, "rect": _d_rect, "roundrect": _d_roundrect, "ellipse": _d_ellipse,
    "line": _d_line, "arrow": _d_arrow, "hand": _d_hand, "zoom": _d_zoom,
}


_ICON_CACHE = {}


def tool_icon(kind, size=24, color=ICON, accent=ACCENT):
    """Crisp vector icon (drawn at 2x for sharp display on high-DPI screens). Cached."""
    key = (kind, size, color, accent)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 24.0, size / 24.0)
    fn = _DRAW.get(kind)
    if fn:
        fn(p, QColor(color), QColor(accent))
    p.end()
    _ICON_CACHE[key] = QIcon(pm)
    return _ICON_CACHE[key]


# --------------------------------------------------------------------------- widgets
class ToolSlot(QToolButton):
    """One button of the tool column. If it holds several tools, the last chosen one shows,
    a small triangle marks the corner, and right-click / long-press / corner click opens the fly-out."""

    tool_chosen = pyqtSignal(str)

    def __init__(self, tools, parent=None):
        super().__init__(parent)
        self.tools = list(tools)
        self.current = self.tools[0]
        self.setCheckable(True)
        self.setFixedSize(40, 34)
        self.setIconSize(QSize(24, 24))
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._long = QTimer(self)
        self._long.setSingleShot(True)
        self._long.setInterval(420)
        self._long.timeout.connect(self._open_flyout)
        self._suppress_click = False
        self._refresh()

    def set_current(self, tool_id):
        if tool_id in self.tools and tool_id != self.current:
            self.current = tool_id
            self._refresh()

    def _refresh(self):
        name, key = TOOL_INFO[self.current]
        self.setIcon(tool_icon(self.current))
        self.setToolTip(f"{name} ({key})")

    def _open_flyout(self):
        if len(self.tools) < 2:
            return
        self._suppress_click = True
        self.setDown(False)
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #272822; color: #F8F8F2; border: 1px solid #49483E; padding: 3px; }"
            "QMenu::item { padding: 5px 22px 5px 8px; }"
            "QMenu::item:selected { background: #3E3D32; }"
        )
        for t in self.tools:
            name, key = TOOL_INFO[t]
            act = QAction(tool_icon(t, 20), f"{name}\t{key}", menu)
            act.setCheckable(True)
            act.setChecked(t == self.current)
            act.triggered.connect(lambda _=False, tid=t: self._choose(tid))
            menu.addAction(act)
        menu.exec(self.mapToGlobal(self.rect().bottomLeft() + QPointF(self.width(), -self.height()).toPoint()))

    def _choose(self, tool_id):
        self.set_current(tool_id)
        self.tool_chosen.emit(tool_id)

    def mousePressEvent(self, e):
        self._suppress_click = False
        if e.button() == Qt.MouseButton.RightButton:
            self._open_flyout()
            return
        if e.button() == Qt.MouseButton.LeftButton and len(self.tools) > 1:
            corner = QRect(self.width() - 12, self.height() - 12, 12, 12)
            if corner.contains(e.position().toPoint()):
                self._open_flyout()
                return
            self._long.start()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._long.stop()
        if self._suppress_click:
            self._suppress_click = False
            return
        was_in = self.rect().contains(e.position().toPoint())
        super().mouseReleaseEvent(e)
        if e.button() == Qt.MouseButton.LeftButton and was_in:
            self.tool_chosen.emit(self.current)

    def paintEvent(self, e):
        super().paintEvent(e)
        if len(self.tools) > 1:
            p = QPainter(self)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(ICON_DIM))
            w, h = self.width(), self.height()
            p.drawPolygon(QPolygonF([QPointF(w - 3, h - 8), QPointF(w - 3, h - 3), QPointF(w - 8, h - 3)]))
            p.end()


class FgBgSwatch(QWidget):
    """Foreground / background colour squares with swap and reset-to-black/white corners."""

    fg_clicked = pyqtSignal()
    bg_clicked = pyqtSignal()
    swap_clicked = pyqtSignal()
    reset_clicked = pyqtSignal()

    FG = QRect(4, 4, 20, 20)
    BG = QRect(16, 16, 20, 20)
    SWAP = QRect(26, 1, 13, 13)
    RESET = QRect(2, 30, 12, 12)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.fg = QColor("#F92672")
        self.bg = QColor("#FFFFFF")
        self.setFixedSize(42, 46)
        self.setToolTip("Foreground / background color  (click to change, X swaps, D resets)")

    def set_colors(self, fg=None, bg=None):
        if fg is not None:
            self.fg = QColor(fg)
        if bg is not None:
            self.bg = QColor(bg)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for rect, col in ((self.BG, self.bg), (self.FG, self.fg)):
            p.fillRect(rect, QColor("#000000"))
            p.fillRect(rect.adjusted(1, 1, -1, -1), QColor("#D6D6CE"))
            p.fillRect(rect.adjusted(2, 2, -2, -2), col)
        # reset icon: small black square over white square
        r = self.RESET
        p.fillRect(QRect(r.left() + 4, r.top() + 4, 7, 7), QColor("#FFFFFF"))
        p.fillRect(QRect(r.left() + 1, r.top() + 1, 7, 7), QColor("#000000"))
        p.fillRect(QRect(r.left() + 2, r.top() + 2, 5, 5), QColor("#000000"))
        # swap icon: two-way curved arrow
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(QPen(QColor(ICON), 1.4))
        s = self.SWAP
        path = QPainterPath()
        path.moveTo(s.left() + 2, s.bottom() - 2)
        path.quadTo(s.left() + 2, s.top() + 2, s.right() - 3, s.top() + 2)
        p.drawPath(path)
        p.setBrush(QColor(ICON))
        p.drawPolygon(QPolygonF([QPointF(s.right() - 1, s.top() + 2), QPointF(s.right() - 5, s.top() - 0.5),
                                 QPointF(s.right() - 5, s.top() + 4.5)]))
        p.drawPolygon(QPolygonF([QPointF(s.left() + 2, s.bottom()), QPointF(s.left() - 0.5, s.bottom() - 4),
                                 QPointF(s.left() + 4.5, s.bottom() - 4)]))
        p.end()

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        if self.SWAP.contains(pos):
            self.swap_clicked.emit()
        elif self.RESET.contains(pos):
            self.reset_clicked.emit()
        elif self.FG.contains(pos):
            self.fg_clicked.emit()
        elif self.BG.contains(pos):
            self.bg_clicked.emit()


class ToolBox(QFrame):
    """The vertical tool column (left of the canvas)."""

    tool_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(46)
        self.setStyleSheet(
            "ToolBox { background: #1E1F1C; border-right: 1px solid #3E3D32; }"
            "QToolButton { background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0; }"
            "QToolButton:hover { background: #2D2E2A; }"
            "QToolButton:checked { background: #3E3D32; border-left: 3px solid #A6E22E; }"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 6)
        lay.setSpacing(2)
        self.slots = []
        for gi, group in enumerate(SLOT_GROUPS):
            if gi:
                sep = QFrame()
                sep.setFixedHeight(1)
                sep.setStyleSheet("background: #3E3D32;")
                lay.addSpacing(3)
                lay.addWidget(sep)
                lay.addSpacing(3)
            for tools in group:
                slot = ToolSlot(tools)
                slot.tool_chosen.connect(self.tool_selected.emit)
                lay.addWidget(slot, 0, Qt.AlignmentFlag.AlignHCenter)
                self.slots.append(slot)
        lay.addStretch(1)
        self.swatch = FgBgSwatch()
        lay.addWidget(self.swatch, 0, Qt.AlignmentFlag.AlignHCenter)
        self._active = None

    def slot_for(self, tool_id):
        for s in self.slots:
            if tool_id in s.tools:
                return s
        return None

    def current_tool_in_group_of(self, tool_id):
        s = self.slot_for(tool_id)
        return s.current if s else tool_id

    def cycle(self, tool_id):
        """Shift+key: next tool inside the same fly-out group; returns the new tool id."""
        s = self.slot_for(tool_id)
        if not s or len(s.tools) < 2:
            return tool_id
        nxt = s.tools[(s.tools.index(s.current) + 1) % len(s.tools)]
        s.set_current(nxt)
        return nxt

    def set_active(self, tool_id):
        """Highlight the slot that holds `tool_id` (and show that tool on a grouped slot)."""
        self._active = tool_id
        for s in self.slots:
            if tool_id in s.tools:
                s.set_current(tool_id)
                s.setChecked(True)
            else:
                s.setChecked(False)
