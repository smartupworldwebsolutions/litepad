import os
import shutil
from PyQt6.QtCore import Qt, QPoint, QSize, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QStandardItem, QStandardItemModel
from PyQt6.QtWidgets import (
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


class SidebarWidget(QWidget):
    """Sublime-standard single unified lazy-loaded folder tree."""

    file_opened = pyqtSignal(str)
    folders_changed = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.icons = IconFactory()
        self.root_paths = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar matching Sublime Text's FOLDERS header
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

        self.model = QStandardItemModel(self)
        self.tree = QTreeView(self)
        self.tree.setModel(self.model)
        self.tree.setHeaderHidden(True)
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
        self.tree.setStyleSheet("""
            QTreeView {
                outline: 0;
                background-color: #1E1F1C;
                border: none;
                color: #CCCCCC;
                font-size: 12px;
                padding: 2px 4px 8px 8px;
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

        self.tree.expanded.connect(self._on_expanded)
        self.tree.clicked.connect(self._on_clicked)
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

    def _make_item(self, path, is_dir, is_root=False):
        name = os.path.basename(path) or path
        item = QStandardItem(self.icons.for_path(path, is_dir), name)
        item.setData(path, ROLE_PATH)
        item.setData(is_dir, ROLE_IS_DIR)
        item.setData(is_root, ROLE_IS_ROOT)
        item.setData(False, ROLE_LOADED)
        if is_root:
            f = item.font()
            f.setBold(True)
            item.setFont(f)
            item.setForeground(QColor("#F8F8F2"))
        if is_dir:
            # Dummy placeholder so Qt draws the expand arrow immediately without scanning disk
            item.appendRow(QStandardItem(""))
        return item

    def _populate_children(self, dir_item):
        if dir_item.data(ROLE_LOADED):
            return
        dir_item.removeRows(0, dir_item.rowCount())
        dir_item.setData(True, ROLE_LOADED)
        dir_path = dir_item.data(ROLE_PATH)
        try:
            entries = list(os.scandir(dir_path))
        except OSError:
            return

        # Directories first (alphabetical), then files (alphabetical) — exact Sublime order
        dirs = sorted([e for e in entries if e.is_dir(follow_symlinks=False)], key=lambda e: e.name.lower())
        files = sorted([e for e in entries if not e.is_dir(follow_symlinks=False)], key=lambda e: e.name.lower())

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
        self.tree.expand(root_item.index())
        if emit_signal:
            self.folders_changed.emit(self.folder_paths)

    def remove_root_folder(self, root_item):
        path = root_item.data(ROLE_PATH)
        self.root_paths = [p for p in self.root_paths if os.path.abspath(p) != os.path.abspath(path)]
        self.model.removeRow(root_item.row())
        self.folders_changed.emit(self.folder_paths)

    def _on_expanded(self, index):
        item = self.model.itemFromIndex(index)
        if item and item.data(ROLE_IS_DIR):
            self._populate_children(item)

    def _on_clicked(self, index):
        item = self.model.itemFromIndex(index)
        if item and item.data(ROLE_IS_DIR):
            if self.tree.isExpanded(index):
                self.tree.collapse(index)
            else:
                self.tree.expand(index)

    def _on_double_clicked(self, index):
        item = self.model.itemFromIndex(index)
        if item and not item.data(ROLE_IS_DIR):
            path = item.data(ROLE_PATH)
            if path and os.path.isfile(path):
                self.file_opened.emit(path)

    def _show_context_menu(self, pos):
        index = self.tree.indexAt(pos)
        item = self.model.itemFromIndex(index) if index.isValid() else None

        menu = QMenu(self)
        if not item:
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
                reply = QMessageBox.question(
                    self, "Delete", f"Delete '{os.path.basename(target)}'?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if reply == QMessageBox.StandardButton.Yes:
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