import os
import shutil
from PyQt6.QtCore import Qt, QMimeData, QPoint, QSize, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyledItemDelegate,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

ROLE_PATH = Qt.ItemDataRole.UserRole + 1
ROLE_IS_DIR = Qt.ItemDataRole.UserRole + 2
ROLE_IS_ROOT = Qt.ItemDataRole.UserRole + 3
ROLE_LOADED = Qt.ItemDataRole.UserRole + 4
ROLE_IS_EMPTY_PLACEHOLDER = Qt.ItemDataRole.UserRole + 5


class ConfirmDeleteDialog(QDialog):
    def __init__(self, target_path, is_dir, parent=None):
        super().__init__(parent)
        kind_label = "Folder" if is_dir else "File"
        name = os.path.basename(target_path) or target_path
        self.setWindowTitle(f"Delete {kind_label}")
        self.setMinimumWidth(400)
        self.setStyleSheet("""
            QDialog {
                background-color: #272822;
                color: #F8F8F2;
            }
            QLabel {
                color: #F8F8F2;
                font-size: 12px;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        title_lbl = QLabel(f"Delete {kind_label.lower()} '{name}'?")
        title_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #FFFFFF;")
        layout.addWidget(title_lbl)

        path_lbl = QLabel(target_path)
        path_lbl.setWordWrap(True)
        path_lbl.setStyleSheet(
            "background-color: #1E1F1C; color: #A6A89E; font-family: Consolas, monospace; "
            "font-size: 11px; padding: 6px 8px; border-radius: 3px;"
        )
        layout.addWidget(path_lbl)

        warn_text = (
            "This folder and everything inside it will be permanently deleted."
            if is_dir
            else "This file will be permanently deleted from disk."
        )
        warn_lbl = QLabel(warn_text)
        warn_lbl.setWordWrap(True)
        warn_lbl.setStyleSheet("color: #CFCFC2; font-size: 12px;")
        layout.addWidget(warn_lbl)

        btn_row = QHBoxLayout()
        btn_row.setContentsMargins(0, 6, 0, 0)
        btn_row.setSpacing(8)
        btn_row.addStretch(1)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.setStyleSheet(
            "QPushButton { background-color: #3E3D32; color: #F8F8F2; padding: 6px 14px; "
            "border-radius: 3px; border: 1px solid #555550; }"
            "QPushButton:hover { background-color: #4E4D42; }"
        )
        btn_cancel.clicked.connect(self.reject)

        btn_delete = QPushButton("Delete")
        btn_delete.setDefault(True)
        btn_delete.setStyleSheet(
            "QPushButton { background-color: #A6264B; color: #FFFFFF; font-weight: bold; "
            "padding: 6px 16px; border-radius: 3px; border: none; }"
            "QPushButton:hover { background-color: #C42D58; }"
        )
        btn_delete.clicked.connect(self.accept)

        btn_row.addWidget(btn_cancel)
        btn_row.addWidget(btn_delete)
        layout.addLayout(btn_row)


class IconFactory:
    def __init__(self):
        self._cache = {}

    def get(self, kind):
        if kind in self._cache:
            return self._cache[kind]
        pm = QPixmap(16, 16)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        if kind == "folder":
            p.setBrush(QColor("#8F908A"))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(1, 3, 6, 3, 1, 1)
            p.drawRoundedRect(1, 5, 14, 9, 1.5, 1.5)
        elif kind == "css":
            p.setPen(QColor("#8F908A"))
            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "/*")
        elif kind == "html":
            p.setPen(QColor("#8F908A"))
            p.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "<>")
        elif kind == "image":
            p.setPen(QPen(QColor("#8F908A"), 1.2))
            p.drawRect(2, 3, 12, 10)
            p.drawLine(3, 11, 7, 7)
            p.drawLine(7, 7, 10, 10)
            p.drawLine(10, 10, 13, 8)
        elif kind == "text":
            p.setPen(QPen(QColor("#8F908A"), 1.1))
            p.drawRect(3, 2, 10, 12)
            p.drawLine(5, 5, 11, 5)
            p.drawLine(5, 8, 11, 8)
            p.drawLine(5, 11, 9, 11)
        else:
            p.setPen(QPen(QColor("#8F908A"), 1.1))
            p.drawPolygon([
                QPoint(3, 2),
                QPoint(10, 2),
                QPoint(13, 5),
                QPoint(13, 14),
                QPoint(3, 14),
            ])
            p.drawLine(10, 2, 10, 5)
            p.drawLine(10, 5, 13, 5)

        p.end()
        icon = QIcon(pm)
        self._cache[kind] = icon
        return icon

    def for_path(self, path, is_dir):
        if is_dir:
            return self.get("folder")
        ext = os.path.splitext(path)[1].lower()
        if ext in (".css", ".scss", ".less"):
            return self.get("css")
        if ext in (".html", ".htm", ".xml", ".svg"):
            return self.get("html")
        if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico"):
            return self.get("image")
        if ext in (".txt", ".md", ".log", ".csv"):
            return self.get("text")
        return self.get("code")


class CompactRowDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        sz = super().sizeHint(option, index)
        sz.setHeight(22)
        return sz


class SidebarModel(QStandardItemModel):
    """Tree model whose drags carry real file URLs (drop a file on the editor to open it)."""

    def mimeTypes(self):
        return ["text/uri-list"]

    def mimeData(self, indexes):
        urls = []
        for idx in indexes:
            item = self.itemFromIndex(idx)
            if item is None or item.data(ROLE_IS_EMPTY_PLACEHOLDER):
                continue
            path = item.data(ROLE_PATH)
            if path:
                urls.append(QUrl.fromLocalFile(path))
        if not urls:
            return None
        md = QMimeData()
        md.setUrls(urls)
        return md

    def flags(self, index):
        fl = super().flags(index)
        return (fl | Qt.ItemFlag.ItemIsDragEnabled) & ~Qt.ItemFlag.ItemIsDropEnabled


class SidebarTreeView(QTreeView):
    dir_toggled = pyqtSignal(object)
    file_activated = pyqtSignal(object)
    file_clicked = pyqtSignal(object)   # single click on a file -> preview tab

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self.indexAt(event.pos())
            if idx.isValid():
                self.setCurrentIndex(idx)
                item = self.model().itemFromIndex(idx) if self.model() else None
                if item and item.data(ROLE_IS_DIR) and not item.data(ROLE_IS_EMPTY_PLACEHOLDER):
                    self.dir_toggled.emit(idx)
                    event.accept()
                    return
                if item and not item.data(ROLE_IS_DIR) and not item.data(ROLE_IS_EMPTY_PLACEHOLDER):
                    self.file_clicked.emit(idx)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            idx = self.indexAt(event.pos())
            if idx.isValid():
                item = self.model().itemFromIndex(idx) if self.model() else None
                if item and item.data(ROLE_IS_DIR) and not item.data(ROLE_IS_EMPTY_PLACEHOLDER):
                    self.dir_toggled.emit(idx)
                    event.accept()
                    return
                if item and not item.data(ROLE_IS_DIR) and not item.data(ROLE_IS_EMPTY_PLACEHOLDER):
                    self.file_activated.emit(idx)
                    event.accept()
                    return
        super().mouseDoubleClickEvent(event)


class SidebarWidget(QWidget):
    """Sublime-standard single unified lazy-loaded folder tree."""

    file_opened = pyqtSignal(str)
    file_previewed = pyqtSignal(str)
    folders_changed = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.icons = IconFactory()
        self.root_paths = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        top_bar = QWidget()
        top_bar.setStyleSheet("background-color: #1E1F1C;")
        tb_layout = QHBoxLayout(top_bar)
        tb_layout.setContentsMargins(12, 8, 8, 6)

        header_label = QLabel("FOLDERS")
        header_label.setStyleSheet("color: #75715E; font-weight: bold; font-size: 11px;")

        add_btn = QPushButton("+ Folder")
        add_btn.setToolTip("Add folder to project sidebar")
        add_btn.setStyleSheet(
            "QPushButton { background-color: #2D2E2A; color: #CFCFC2; font-size: 11px; padding: 2px 8px; border-radius: 3px; }"
            "QPushButton:hover { background-color: #3E3D32; color: #FFFFFF; }"
        )
        add_btn.clicked.connect(self._prompt_add_folder)

        tb_layout.addWidget(header_label, 1)
        tb_layout.addWidget(add_btn)
        layout.addWidget(top_bar)

        self.model = SidebarModel(self)
        self.tree = SidebarTreeView(self)
        self.tree.setModel(self.model)
        self.tree.setHeaderHidden(True)
        self.tree.setDragEnabled(True)
        self.tree.setDragDropMode(QTreeView.DragDropMode.DragOnly)
        self.tree.setDefaultDropAction(Qt.DropAction.CopyAction)
        self.tree.setIndentation(12)
        self.tree.setIconSize(QSize(15, 15))
        self.tree.setUniformRowHeights(True)
        self.tree.setItemDelegate(CompactRowDelegate(self.tree))
        self.tree.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.tree.setAnimated(True)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setEditTriggers(QTreeView.EditTrigger.NoEditTriggers)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.setViewportMargins(8, 2, 4, 8)
        self.tree.setStyleSheet("""
            QTreeView {
                outline: 0;
                background-color: #1E1F1C;
                border: none;
                color: #CCCCCC;
                font-size: 12px;
            }
            QTreeView::item {
                height: 22px;
                padding-left: 2px;
                border-radius: 2px;
            }
            QTreeView::item:hover {
                background-color: #2A2B26;
            }
            QTreeView::item:selected {
                background-color: #3E3D32;
                color: #FFFFFF;
            }
        """)

        self.tree.dir_toggled.connect(self._toggle_dir_index)
        self.tree.file_activated.connect(self._open_file_index)
        self.tree.file_clicked.connect(self._preview_file_index)
        self.tree.doubleClicked.connect(self._on_double_clicked)
        self.tree.customContextMenuRequested.connect(self._show_context_menu)
        layout.addWidget(self.tree, 1)

    @property
    def folder_paths(self):
        return list(self.root_paths)

    def _prompt_add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Add Folder to Project")
        if folder:
            self.add_folder(folder, emit_signal=True)

    def _make_empty_placeholder(self):
        placeholder = QStandardItem("")
        placeholder.setEnabled(False)
        placeholder.setSelectable(False)
        placeholder.setData(True, ROLE_IS_EMPTY_PLACEHOLDER)
        return placeholder

    def _make_item(self, path, is_dir, is_root=False):
        name = os.path.basename(path) or path
        item = QStandardItem(self.icons.for_path(path, is_dir), name)
        item.setData(path, ROLE_PATH)
        item.setData(is_dir, ROLE_IS_DIR)
        item.setData(is_root, ROLE_IS_ROOT)
        item.setData(False, ROLE_LOADED)
        item.setData(False, ROLE_IS_EMPTY_PLACEHOLDER)
        if is_root:
            f = item.font()
            f.setBold(True)
            item.setFont(f)
            item.setForeground(QColor("#F8F8F2"))
        if is_dir:
            item.appendRow(self._make_empty_placeholder())
        return item

    def _populate_children(self, dir_item):
        if dir_item.data(ROLE_LOADED):
            return
        dir_item.setData(True, ROLE_LOADED)
        dir_path = dir_item.data(ROLE_PATH)
        try:
            with os.scandir(dir_path) as it:
                entries = list(it)
        except OSError:
            dir_item.removeRows(0, dir_item.rowCount())
            dir_item.appendRow(self._make_empty_placeholder())
            return

        dirs = sorted([e for e in entries if e.is_dir(follow_symlinks=False)], key=lambda e: e.name.lower())
        files = sorted([e for e in entries if not e.is_dir(follow_symlinks=False)], key=lambda e: e.name.lower())

        dir_item.removeRows(0, dir_item.rowCount())
        if not dirs and not files:
            dir_item.appendRow(self._make_empty_placeholder())
            return

        for d in dirs:
            dir_item.appendRow(self._make_item(d.path, is_dir=True, is_root=False))
        for f in files:
            dir_item.appendRow(self._make_item(f.path, is_dir=False, is_root=False))

    def _refresh_dir_item(self, dir_item):
        dir_item.setData(False, ROLE_LOADED)
        self._populate_children(dir_item)

    def add_folder(self, folder_path, emit_signal=True):
        if not folder_path or not os.path.isdir(folder_path):
            return
        norm = os.path.normpath(folder_path)
        for existing in self.root_paths:
            if os.path.abspath(existing) == os.path.abspath(norm):
                return
        self.root_paths.append(norm)
        root_item = self._make_item(norm, is_dir=True, is_root=True)
        self.model.appendRow(root_item)
        self._populate_children(root_item)
        self.tree.expand(root_item.index())
        if emit_signal:
            self.folders_changed.emit(self.folder_paths)

    def remove_root_folder(self, root_item):
        path = root_item.data(ROLE_PATH)
        self.root_paths = [p for p in self.root_paths if os.path.abspath(p) != os.path.abspath(path)]
        self.model.removeRow(root_item.row())
        self.folders_changed.emit(self.folder_paths)

    def _toggle_dir_index(self, index):
        if not index.isValid():
            return
        item = self.model.itemFromIndex(index)
        if not item or not item.data(ROLE_IS_DIR) or item.data(ROLE_IS_EMPTY_PLACEHOLDER):
            return
        first_load = not item.data(ROLE_LOADED)
        self._populate_children(item)
        if self.tree.isExpanded(index):
            self.tree.collapse(index)
        else:
            if first_load:
                # Filling the folder queued a delayed relayout. While one is
                # pending, QTreeView.expand() skips its slide animation.
                # Flush the layout now so the first open animates too.
                self.tree.doItemsLayout()
            self.tree.expand(index)

    def _open_file_index(self, index):
        if not index.isValid():
            return
        item = self.model.itemFromIndex(index)
        if not item or item.data(ROLE_IS_EMPTY_PLACEHOLDER) or item.data(ROLE_IS_DIR):
            return
        path = item.data(ROLE_PATH)
        if path and os.path.isfile(path):
            self.file_opened.emit(path)

    def _preview_file_index(self, index):
        item = self.model.itemFromIndex(index) if index.isValid() else None
        if not item or item.data(ROLE_IS_DIR) or item.data(ROLE_IS_EMPTY_PLACEHOLDER):
            return
        path = item.data(ROLE_PATH)
        if path and os.path.isfile(path):
            self.file_previewed.emit(path)

    def _on_double_clicked(self, index):
        if not index.isValid():
            return
        item = self.model.itemFromIndex(index)
        if not item or item.data(ROLE_IS_EMPTY_PLACEHOLDER):
            return
        if not item.data(ROLE_IS_DIR):
            self._open_file_index(index)

    def _show_context_menu(self, pos):
        index = self.tree.indexAt(pos)
        item = self.model.itemFromIndex(index) if index.isValid() else None

        menu = QMenu(self)
        if not item or item.data(ROLE_IS_EMPTY_PLACEHOLDER):
            act_add = menu.addAction("Add Folder to Project...")
            chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
            if chosen == act_add:
                self._prompt_add_folder()
            return

        target = item.data(ROLE_PATH)
        is_dir = bool(item.data(ROLE_IS_DIR))
        is_root = bool(item.data(ROLE_IS_ROOT))
        base_dir = target if is_dir else os.path.dirname(target)
        parent_dir_item = item if is_dir else item.parent()

        act_new_file = menu.addAction("New File...")
        act_new_dir = menu.addAction("New Folder...")
        act_refresh = menu.addAction("Refresh Folder") if is_dir else None
        act_rename = menu.addAction("Rename...") if not is_root else None
        act_delete = menu.addAction("Delete") if not is_root else None
        act_remove_root = menu.addAction("Remove Folder from Project") if is_root else None
        menu.addSeparator()
        act_reveal = menu.addAction("Reveal in Explorer")

        chosen = menu.exec(self.tree.viewport().mapToGlobal(pos))
        if not chosen:
            return
        try:
            if chosen == act_new_file:
                name, ok = QInputDialog.getText(self, "New File", "File name:")
                if ok and name.strip():
                    new_path = os.path.join(base_dir, name.strip())
                    with open(new_path, "a", encoding="utf-8"):
                        pass
                    if parent_dir_item:
                        self._refresh_dir_item(parent_dir_item)
                        self.tree.expand(parent_dir_item.index())
                    self.file_opened.emit(new_path)
            elif chosen == act_new_dir:
                name, ok = QInputDialog.getText(self, "New Folder", "Folder name:")
                if ok and name.strip():
                    os.makedirs(os.path.join(base_dir, name.strip()), exist_ok=True)
                    if parent_dir_item:
                        self._refresh_dir_item(parent_dir_item)
                        self.tree.expand(parent_dir_item.index())
            elif chosen == act_refresh and is_dir:
                self._refresh_dir_item(item)
            elif chosen == act_rename and not is_root:
                old_name = os.path.basename(target)
                new_name, ok = QInputDialog.getText(self, "Rename", "New name:", text=old_name)
                if ok and new_name.strip() and new_name.strip() != old_name:
                    os.rename(target, os.path.join(os.path.dirname(target), new_name.strip()))
                    if item.parent():
                        self._refresh_dir_item(item.parent())
            elif chosen == act_delete and not is_root:
                dlg = ConfirmDeleteDialog(target, is_dir, self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    if is_dir:
                        shutil.rmtree(target)
                    else:
                        os.remove(target)
                    if item.parent():
                        self._refresh_dir_item(item.parent())
            elif chosen == act_remove_root and is_root:
                self.remove_root_folder(item)
            elif chosen == act_reveal:
                os.startfile(base_dir)
        except OSError as e:
            QMessageBox.warning(self, "File Action Failed", str(e))