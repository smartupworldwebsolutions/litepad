import os
import re
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

SKIP_DIRS = {".git", "node_modules", "__pycache__", "venv", ".venv", "dist", "build", ".idea", ".vscode"}


class ProjectSearchPanel(QWidget):
    """Sublime-style Find in Files (Ctrl+Shift+F) bottom drawer."""

    result_selected = pyqtSignal(str, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder_paths = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Find in open folders...")
        self.query_input.returnPressed.connect(self.run_search)

        self.chk_regex = QCheckBox("Regex")
        self.chk_case = QCheckBox("Case")
        self.chk_word = QCheckBox("Word")

        btn_find = QPushButton("Find All")
        btn_find.clicked.connect(self.run_search)

        btn_close = QPushButton("×")
        btn_close.setFixedWidth(26)
        btn_close.clicked.connect(self.hide)

        self.summary_lbl = QLabel("")
        self.summary_lbl.setStyleSheet("color: #8F908A; font-size: 11px;")

        for w in (self.query_input, self.chk_regex, self.chk_case, self.chk_word, btn_find, self.summary_lbl, btn_close):
            bar.addWidget(w)
        layout.addLayout(bar)

        self.results_list = QListWidget()
        self.results_list.setStyleSheet(
            "QListWidget { background-color: #1E1F1C; color: #F8F8F2; font-family: Consolas; font-size: 11px; }"
            "QListWidget::item { padding: 3px 6px; }"
            "QListWidget::item:selected { background-color: #3E3D32; }"
        )
        self.results_list.itemActivated.connect(self._open_item)
        self.results_list.itemClicked.connect(self._open_item)
        layout.addWidget(self.results_list)

    def set_folders(self, folders):
        self.folder_paths = list(folders)

    def activate(self, initial_query=""):
        self.show()
        if initial_query:
            self.query_input.setText(initial_query)
        self.query_input.setFocus()
        self.query_input.selectAll()

    def run_search(self):
        raw = self.query_input.text()
        self.results_list.clear()
        if not raw or not self.folder_paths:
            self.summary_lbl.setText("No folders open" if not self.folder_paths else "")
            return

        flags = 0 if self.chk_case.isChecked() else re.IGNORECASE
        pattern_str = raw if self.chk_regex.isChecked() else re.escape(raw)
        if self.chk_word.isChecked():
            pattern_str = rf"\b{pattern_str}\b"
        try:
            rx = re.compile(pattern_str, flags)
        except re.error as e:
            self.summary_lbl.setText(f"Regex error: {e}")
            return

        matches = 0
        files_hit = 0
        max_results = 600

        for folder in self.folder_paths:
            if not os.path.isdir(folder):
                continue
            root_name = os.path.basename(os.path.normpath(folder))
            for root, dirs, filenames in os.walk(folder):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in filenames:
                    full = os.path.join(root, fn)
                    try:
                        if os.path.getsize(full) > 512_000:
                            continue
                        with open(full, "r", encoding="utf-8", errors="ignore") as f:
                            file_matched = False
                            for ln, line in enumerate(f, 1):
                                if rx.search(line):
                                    if not file_matched:
                                        files_hit += 1
                                        file_matched = True
                                    rel = os.path.join(root_name, os.path.relpath(full, folder))
                                    preview = line.strip()[:120]
                                    item = QListWidgetItem(f"{rel}:{ln}    {preview}")
                                    item.setData(Qt.ItemDataRole.UserRole, (full, ln))
                                    self.results_list.addItem(item)
                                    matches += 1
                                    if matches >= max_results:
                                        self.summary_lbl.setText(f"{matches}+ matches in {files_hit} files")
                                        return
                    except OSError:
                        pass

        self.summary_lbl.setText(f"{matches} matches across {files_hit} files")

    def _open_item(self, item):
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.result_selected.emit(data[0], data[1])
