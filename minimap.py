from PyQt6.QtCore import Qt, QRect
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QWidget


class CodeMinimap(QWidget):
    def __init__(self, editor, parent=None):
        super().__init__(parent)
        self.editor = editor
        self.setFixedWidth(92)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._dragging = False
        self._hovered = False

        self.editor.textChanged.connect(self.update)
        self.editor.SCN_UPDATEUI.connect(self.update)
        if self.editor.verticalScrollBar():
            self.editor.verticalScrollBar().valueChanged.connect(self.update)

    def _metrics(self):
        total_lines = max(1, self.editor.lines())
        h = max(1, self.height())
        # Each line takes at most 3px vertically in short files so clicks map 1:1 to visible lines
        content_h = min(h, total_lines * 3) if total_lines * 3 < h else h
        return total_lines, h, max(1, content_h)

    def _scroll_to_y(self, y_pos):
        total_lines, h, content_h = self._metrics()
        ratio = max(0.0, min(1.0, y_pos / content_h))
        target_line = int(ratio * (total_lines - 1))

        vis_lines = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))
        first_line = max(0, min(max(0, total_lines - vis_lines), target_line - (vis_lines // 2)))

        self.editor.setFirstVisibleLine(first_line)
        self.editor.setCursorPosition(target_line, 0)
        self.editor.ensureLineVisible(target_line)
        self.update()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._scroll_to_y(event.position().y())
            event.accept()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._scroll_to_y(event.position().y())
            event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            event.accept()

    def paintEvent(self, event):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#21221D"))
        p.setPen(QColor("#32332D"))
        p.drawLine(0, 0, 0, self.height())

        total_lines, h, content_h = self._metrics()
        stride = max(1, total_lines // max(1, content_h // 2))

        for ln in range(0, total_lines, stride):
            raw = self.editor.text(ln).rstrip("\r\n")
            if not raw.strip():
                continue
            y = int((ln / total_lines) * content_h)
            stripped = raw.lstrip()
            indent = min(24, (len(raw) - len(stripped)) * 2)
            width = min(self.width() - indent - 6, max(4, len(stripped)))

            if stripped.startswith(("//", "#", "/*", "*", "<!--")):
                col = QColor("#5C594B")
            elif stripped.startswith(("<", "<?", "def ", "class ", "function ", "if ", "return ")):
                col = QColor("#A8325C")
            elif any(ch in stripped for ch in ('"', "'")):
                col = QColor("#9C9452")
            else:
                col = QColor("#7C7D76")

            p.fillRect(QRect(5 + indent, y, width, 2), col)

        first_vis = self.editor.firstVisibleLine()
        vis_count = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))
        vy = int((first_vis / total_lines) * content_h)
        vh = max(16, int((min(total_lines, vis_count) / total_lines) * content_h))

        alpha = 42 if (self._hovered or self._dragging) else 24
        p.fillRect(QRect(0, vy, self.width(), min(h - vy, vh)), QColor(255, 255, 255, alpha))
        p.setPen(QColor(255, 255, 255, 55 if self._hovered else 30))
        p.drawRect(0, vy, self.width() - 1, min(h - vy - 1, vh))
        p.end()
