import re
from PyQt6.QtCore import Qt, QRect, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QPixmap
from PyQt6.QtWidgets import QWidget


_TOKEN_RE = re.compile(
    r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|'
    r'\b(?:def|class|return|import|from|if|elif|else|for|while|try|except|with|as|pass|break|continue|lambda|yield|async|await|function|const|let|var|public|private|protected|new|echo|true|false|null|None|True|False)\b|'
    r'\b\d+(?:\.\d+)?\b|'
    r'#.*$|//.*$)'
)


class CodeMinimap(QWidget):
    RESIZE_MARGIN = 6
    MIN_WIDTH = 60
    MAX_WIDTH = 320
    # Same limits as linter.py / neural_engine.py: above these the minimap skips
    # the per-line indicator scan and rebuilds its picture less often.
    LARGE_FILE_LINES = 10_000
    LARGE_FILE_CHARS = 500_000
    CACHE_DELAY_MS = 80
    CACHE_DELAY_LARGE_MS = 400
    MAX_DRAWN_LINES = 400
    LARGE_SAMPLE_CHARS = 160

    def __init__(self, editor, parent=None):
        super().__init__(parent)
        self.editor = editor
        self._width = 110
        self.setFixedWidth(self._width)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

        self._dragging = False
        self._drag_offset = 0.0
        self._resizing = False
        self._resize_start_x = 0.0
        self._resize_start_w = self._width
        self._hovered = False
        self._hover_in_box = False
        self._hover_on_edge = False
        self._cache_pixmap = None
        self._manual_error_lines = None
        self._error_lines = set()

        self._cache_timer = QTimer(self)
        self._cache_timer.setSingleShot(True)
        self._cache_timer.setInterval(self.CACHE_DELAY_MS)
        self._cache_timer.timeout.connect(self._rebuild_cache)

        self._error_timer = QTimer(self)
        self._error_timer.setSingleShot(True)
        self._error_timer.setInterval(250)
        self._error_timer.timeout.connect(self._scan_error_lines)

        self.editor.textChanged.connect(self._on_editor_changed)
        self.editor.SCN_UPDATEUI.connect(self._on_ui_updated)
        if self.editor.verticalScrollBar():
            self.editor.verticalScrollBar().valueChanged.connect(self.update)

        self._schedule_cache_rebuild()
        self._error_timer.start()

    def set_error_lines(self, lines):
        """Optional direct setter if the host editor pushes 1-based error line numbers."""
        if lines is None:
            self._manual_error_lines = None
            self._scan_error_lines()
            return
        parsed = set()
        for ln in lines:
            try:
                parsed.add(max(0, int(ln) - 1))
            except (TypeError, ValueError):
                continue
        self._manual_error_lines = parsed
        if parsed != self._error_lines:
            self._error_lines = set(parsed)
            self.update()

    def clear_errors(self):
        """Drop every error tick right now (tab closed, empty text, pane change)."""
        self._error_timer.stop()
        if self._manual_error_lines is not None:
            self._manual_error_lines = set()
        self._error_lines = set()
        self.update()

    def _is_large_document(self):
        try:
            return (
                self.editor.lines() >= self.LARGE_FILE_LINES
                or self.editor.length() > self.LARGE_FILE_CHARS
            )
        except Exception:
            return False

    def _on_editor_changed(self):
        if self.editor.length() == 0:
            self.clear_errors()
        elif self._manual_error_lines is None:
            self._error_timer.start()
        self._schedule_cache_rebuild()

    def _on_ui_updated(self):
        # Cursor / scroll updates only need a repaint. The error scan is needed
        # only when the host is NOT pushing lines through set_error_lines().
        if self._manual_error_lines is None:
            self._error_timer.start()
        self.update()

    def _schedule_cache_rebuild(self):
        self._cache_timer.setInterval(
            self.CACHE_DELAY_LARGE_MS if self._is_large_document() else self.CACHE_DELAY_MS
        )
        self._cache_timer.start()

    def _scan_error_lines(self):
        if self._manual_error_lines is not None:
            self._error_lines = set(self._manual_error_lines)
            self.update()
            return

        if not self.isVisible():
            return  # hidden tab: showEvent() rescans when it becomes visible
        if self.editor.length() == 0 or self._is_large_document():
            if self._error_lines:
                self._error_lines = set()
                self.update()
            return

        found = set()
        try:
            sci_ind_all = getattr(self.editor, "SCI_INDICATORALLONFOR", 2506)
            sci_line_pos = getattr(self.editor, "SCI_POSITIONFROMLINE", 2167)
            sci_line_end = getattr(self.editor, "SCI_GETLINEENDPOSITION", 2136)
            sci_ind_end = getattr(self.editor, "SCI_INDICATOREND", 2509)
            err_ind = getattr(self.editor, "ERROR_INDICATOR", None)
            err_mask = (1 << int(err_ind)) if isinstance(err_ind, int) else None

            total_lines = self.editor.lines()
            for ln in range(total_lines):
                start = self.editor.SendScintilla(sci_line_pos, ln)
                end = self.editor.SendScintilla(sci_line_end, ln)
                if end <= start:
                    continue
                pos = start
                while pos < end:
                    mask = self.editor.SendScintilla(sci_ind_all, pos)
                    if mask:
                        if err_mask is None or (mask & err_mask):
                            found.add(ln)
                            break
                    if err_ind is not None and isinstance(err_ind, int):
                        nxt = self.editor.SendScintilla(sci_ind_end, int(err_ind), pos)
                        pos = nxt if nxt > pos else pos + 1
                    else:
                        pos += max(1, (end - start) // 4)
        except Exception:
            pass

        if found != self._error_lines:
            self._error_lines = found
            self.update()

    def _metrics(self):
        total_lines = max(1, self.editor.lines())
        h = max(1, self.height())
        line_step = 4 if self.width() >= 160 else 3
        content_h = min(h, total_lines * line_step) if total_lines * line_step < h else h
        return total_lines, h, max(1, content_h), line_step

    def _viewport_bounds(self):
        total_lines, h, content_h, _ = self._metrics()
        first_vis = self.editor.firstVisibleLine()
        vis_count = max(1, self.editor.SendScintilla(self.editor.SCI_LINESONSCREEN))

        vh = max(20, int((min(total_lines, vis_count) / total_lines) * content_h))
        vh = min(content_h, vh)

        max_first = max(0, total_lines - vis_count)
        if max_first == 0:
            vy = 0
        else:
            scrollable_h = max(1, content_h - vh)
            vy = int((first_vis / max_first) * scrollable_h)
            vy = max(0, min(content_h - vh, vy))
        return vy, vh, total_lines, vis_count, content_h

    def _scroll_to_box_top(self, box_top_y):
        _, vh, total_lines, vis_count, content_h = self._viewport_bounds()
        max_first = max(0, total_lines - vis_count)
        if max_first == 0:
            return
        scrollable_h = max(1, content_h - vh)
        clamped_y = max(0.0, min(float(scrollable_h), box_top_y))
        first_line = int(round((clamped_y / scrollable_h) * max_first))
        self.editor.setFirstVisibleLine(first_line)
        self.update()

    def _draw_code_line(self, p, text, x_start, y_baseline, char_w, max_x):
        stripped = text.lstrip()
        if stripped.startswith(("//", "#", "/*", "*", "<!--")):
            p.setPen(QColor("#75715E"))
            p.drawText(int(x_start), int(y_baseline), text[:120])
            return

        pos = 0
        x = x_start
        clipped = text[:120]
        for m in _TOKEN_RE.finditer(clipped):
            if m.start() > pos:
                chunk = clipped[pos:m.start()]
                p.setPen(QColor("#B8B8B0"))
                p.drawText(int(x), int(y_baseline), chunk)
                x += len(chunk) * char_w
                if x >= max_x:
                    return

            tok = m.group(0)
            if tok.startswith(("#", "//")):
                p.setPen(QColor("#75715E"))
            elif tok.startswith(('"', "'")):
                p.setPen(QColor("#E6DB74"))
            elif tok[0].isdigit():
                p.setPen(QColor("#AE81FF"))
            else:
                p.setPen(QColor("#F92672"))

            p.drawText(int(x), int(y_baseline), tok)
            x += len(tok) * char_w
            pos = m.end()
            if x >= max_x:
                return

        if pos < len(clipped) and x < max_x:
            p.setPen(QColor("#B8B8B0"))
            p.drawText(int(x), int(y_baseline), clipped[pos:])

    def _sample_line(self, ln, large):
        if large:
            # Minified files can be one multi-MB line: read only its first few chars.
            try:
                start = self.editor.SendScintilla(getattr(self.editor, "SCI_POSITIONFROMLINE", 2167), ln)
                end = self.editor.SendScintilla(getattr(self.editor, "SCI_GETLINEENDPOSITION", 2136), ln)
                return self.editor.text(start, min(end, start + self.LARGE_SAMPLE_CHARS))
            except Exception:
                pass
        return self.editor.text(ln)

    def _rebuild_cache(self, repaint=True):
        w = self.width()
        h = self.height()
        if not self.isVisible() or w <= 1 or h <= 1:
            self._cache_pixmap = None  # rebuilt by showEvent()/paintEvent() when shown
            return
        large = self._is_large_document()
        pm = QPixmap(w, h)
        pm.fill(QColor("#21221D"))

        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setPen(QColor("#32332D"))
        p.drawLine(0, 0, 0, h)

        total_lines, _, content_h, line_step = self._metrics()
        font_px = 4 if w >= 160 else 3
        font = QFont("Consolas")
        font.setPixelSize(font_px)
        p.setFont(font)
        char_w = max(1.5, p.fontMetrics().horizontalAdvance("M"))

        stride = max(1, total_lines // max(1, content_h // max(2, line_step - 1)))
        stride = max(stride, total_lines // self.MAX_DRAWN_LINES)

        for ln in range(0, total_lines, stride):
            raw = self._sample_line(ln, large).rstrip("\r\n").replace("\t", "    ")
            if not raw.strip():
                continue
            y = int((ln / total_lines) * content_h) + font_px
            self._draw_code_line(p, raw, 6.0, y, char_w, w - 8)

        p.end()
        self._cache_pixmap = pm
        if repaint:
            self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._schedule_cache_rebuild()

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_cache_rebuild()
        if self._manual_error_lines is None:
            self._error_timer.start()

    def enterEvent(self, event):
        self._hovered = True
        self.update()

    def leaveEvent(self, event):
        self._hovered = False
        self._hover_in_box = False
        self._hover_on_edge = False
        if not self._dragging and not self._resizing:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update()

    def wheelEvent(self, event):
        sb = self.editor.verticalScrollBar()
        if sb:
            delta = event.angleDelta().y()
            step = -3 if delta > 0 else 3
            sb.setValue(sb.value() + step)
            event.accept()
            return
        super().wheelEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            x = event.position().x()
            y = event.position().y()

            if x <= self.RESIZE_MARGIN:
                self._resizing = True
                self._resize_start_x = event.globalPosition().x()
                self._resize_start_w = self.width()
                self.setCursor(Qt.CursorShape.SizeHorCursor)
                event.accept()
                return

            vy, vh, _, _, _ = self._viewport_bounds()
            self._dragging = True
            if vy <= y <= vy + vh:
                self._drag_offset = y - vy
            else:
                self._drag_offset = vh / 2.0
                self._scroll_to_box_top(y - self._drag_offset)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.update()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._resizing:
            delta = self._resize_start_x - event.globalPosition().x()
            new_w = max(self.MIN_WIDTH, min(self.MAX_WIDTH, int(round(self._resize_start_w + delta))))
            if new_w != self._width:
                self._width = new_w
                self.setFixedWidth(new_w)
            event.accept()
            return

        x = event.position().x()
        y = event.position().y()

        if self._dragging:
            self._scroll_to_box_top(y - self._drag_offset)
            event.accept()
            return

        on_edge = x <= self.RESIZE_MARGIN
        vy, vh, _, _, _ = self._viewport_bounds()
        in_box = (not on_edge) and (vy <= y <= vy + vh)

        if on_edge != self._hover_on_edge or in_box != self._hover_in_box:
            self._hover_on_edge = on_edge
            self._hover_in_box = in_box
            if on_edge:
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif in_box:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._resizing:
                self._resizing = False
                self._schedule_cache_rebuild()
            self._dragging = False
            x = event.position().x()
            y = event.position().y()
            on_edge = x <= self.RESIZE_MARGIN
            vy, vh, _, _, _ = self._viewport_bounds()
            in_box = (not on_edge) and (vy <= y <= vy + vh)
            self._hover_on_edge = on_edge
            self._hover_in_box = in_box
            if on_edge:
                self.setCursor(Qt.CursorShape.SizeHorCursor)
            elif in_box:
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.update()
            event.accept()

    def paintEvent(self, event):
        if self.width() <= 0 or self.height() <= 0:
            return
        if self._cache_pixmap is None or self._cache_pixmap.size() != self.size():
            self._rebuild_cache(repaint=False)
        if self._cache_pixmap is None:
            return

        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache_pixmap)

        if self._hover_on_edge or self._resizing:
            p.fillRect(QRect(0, 0, 2, self.height()), QColor("#66D9EF"))

        vy, vh, total_lines, _, content_h = self._viewport_bounds()

        cur_line, _ = self.editor.getCursorPosition()
        if 0 <= cur_line < total_lines:
            cy = int((cur_line / total_lines) * content_h)
            p.fillRect(QRect(2, cy, self.width() - 2, 2), QColor(230, 219, 116, 110))

        # Red error ticks for lines with linter errors
        if self._error_lines:
            tick_w = 6
            for ln in self._error_lines:
                if 0 <= ln < total_lines:
                    ey = int((ln / total_lines) * content_h)
                    p.fillRect(QRect(2, ey, self.width() - 2, 2), QColor(249, 38, 114, 55))
                    p.fillRect(QRect(self.width() - tick_w, ey, tick_w, 3), QColor("#F92672"))

        if self._dragging:
            fill_alpha, border_alpha = 68, 115
        elif self._hover_in_box:
            fill_alpha, border_alpha = 52, 90
        elif self._hovered:
            fill_alpha, border_alpha = 38, 65
        else:
            fill_alpha, border_alpha = 28, 45

        box_h = min(self.height() - vy, vh)
        p.fillRect(QRect(2, vy, self.width() - 2, box_h), QColor(255, 255, 255, fill_alpha))
        p.setPen(QColor(255, 255, 255, border_alpha))
        p.drawRect(2, vy, self.width() - 3, max(1, box_h - 1))
        p.end()