from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence
from PyQt6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


class SingleStrokeKeyEdit(QKeySequenceEdit):
    recording_state = pyqtSignal(bool)

    def __init__(self, seq_str="", parent=None):
        super().__init__(QKeySequence(seq_str), parent)
        self.setMaximumSequenceLength(1)
        self.setClearButtonEnabled(True)
        self.setPlaceholderText("Click & press shortcut...")

    def focusInEvent(self, event):
        self.recording_state.emit(True)
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self.recording_state.emit(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.clearFocus()
            event.accept()
            return
        if key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete) and event.modifiers() == Qt.KeyboardModifier.NoModifier:
            self.clear()
            event.accept()
            return
        super().keyPressEvent(event)
        if key not in (
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
            Qt.Key.Key_unknown,
        ):
            self.clearFocus()


class PreferencesDialog(QDialog):
    def __init__(self, settings, default_settings, hotkeys, default_hotkeys, actions_map, parent=None):
        super().__init__(parent)
        self.setWindowTitle("LitePad Preferences")
        self.resize(680, 520)
        self.settings = dict(settings)
        self.default_settings = dict(default_settings)
        self.hotkeys = dict(hotkeys)
        self.default_hotkeys = dict(default_hotkeys)
        self.actions_map = actions_map
        self.key_edits = {}
        self._suspended_shortcuts = {}

        self.setStyleSheet("""
            QDialog { background-color: #272822; color: #F8F8F2; }
            QTabWidget::pane { border: 1px solid #3E3D32; background-color: #272822; }
            QTabBar::tab {
                background-color: #1E1F1C; color: #CFCFC2;
                padding: 8px 20px; border: 1px solid #3E3D32; border-bottom: none;
            }
            QTabBar::tab:selected { background-color: #272822; color: #A6E22E; font-weight: bold; }
            QTableWidget {
                background-color: #1E1F1C; color: #F8F8F2;
                gridline-color: #32332D; border: 1px solid #3E3D32;
                selection-background-color: #3E3D32;
            }
            QHeaderView::section {
                background-color: #252622; color: #CFCFC2;
                padding: 6px 8px; border: none; border-bottom: 1px solid #3E3D32;
                font-weight: bold;
            }
            QLineEdit, QKeySequenceEdit, QSpinBox {
                background-color: #2D2E2A; color: #F8F8F2;
                border: 1px solid #49483E; border-radius: 3px; padding: 4px 8px;
            }
            QKeySequenceEdit:focus { border: 1px solid #A6E22E; background-color: #363731; }
            QCheckBox { spacing: 8px; padding: 4px 0; }
            QPushButton {
                background-color: #3E3D32; color: #F8F8F2;
                border: 1px solid #49483E; border-radius: 3px; padding: 6px 14px;
            }
            QPushButton:hover { background-color: #49483E; }
            QPushButton#PrimaryBtn { background-color: #4E6E1E; border-color: #A6E22E; font-weight: bold; }
            QPushButton#PrimaryBtn:hover { background-color: #5E8424; }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_editor_tab(), "Editor Settings")
        self.tabs.addTab(self._build_keybindings_tab(), "Key Bindings")
        root.addWidget(self.tabs, 1)

        footer = QHBoxLayout()
        btn_reset_all = QPushButton("Restore All Defaults")
        btn_reset_all.clicked.connect(self.restore_all_defaults)

        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)

        btn_save = QPushButton("Save & Apply")
        btn_save.setObjectName("PrimaryBtn")
        btn_save.clicked.connect(self.validate_and_accept)

        footer.addWidget(btn_reset_all)
        footer.addStretch(1)
        footer.addWidget(btn_cancel)
        footer.addWidget(btn_save)
        root.addLayout(footer)

    def _build_editor_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(18, 18, 18, 18)
        form = QFormLayout()
        form.setSpacing(12)

        self.spin_font = QSpinBox()
        self.spin_font.setRange(8, 28)
        self.spin_font.setValue(int(self.settings.get("font_size", 10)))

        self.spin_tab = QSpinBox()
        self.spin_tab.setRange(2, 8)
        self.spin_tab.setValue(int(self.settings.get("tab_width", 4)))

        self.chk_spaces = QCheckBox("Insert spaces instead of tabs")
        self.chk_spaces.setChecked(bool(self.settings.get("use_spaces", True)))

        self.chk_wrap = QCheckBox("Enable word wrap by default")
        self.chk_wrap.setChecked(bool(self.settings.get("word_wrap", False)))

        self.chk_line_nums = QCheckBox("Show line numbers in gutter")
        self.chk_line_nums.setChecked(bool(self.settings.get("show_line_numbers", True)))

        self.chk_guides = QCheckBox("Show indentation guides")
        self.chk_guides.setChecked(bool(self.settings.get("indent_guides", True)))

        form.addRow("Editor Font Size (pt):", self.spin_font)
        form.addRow("Tab Width (spaces):", self.spin_tab)
        form.addRow("", self.chk_spaces)
        form.addRow("", self.chk_wrap)
        form.addRow("", self.chk_line_nums)
        form.addRow("", self.chk_guides)
        layout.addLayout(form)
        layout.addStretch(1)
        return tab

    def _build_keybindings_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        top_row = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Filter commands or shortcuts (e.g., Format, Sidebar, Ctrl+S)...")
        self.search_box.textChanged.connect(self._filter_table)
        self.conflict_lbl = QLabel("")
        self.conflict_lbl.setStyleSheet("color: #F92672; font-weight: bold;")
        top_row.addWidget(self.search_box, 1)
        top_row.addWidget(self.conflict_lbl)
        layout.addLayout(top_row)

        self.table = QTableWidget(len(self.hotkeys), 3)
        self.table.setHorizontalHeaderLabels(["Command", "Shortcut", "Default"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 210)
        self.table.setColumnWidth(2, 110)

        for row, (key, seq) in enumerate(self.hotkeys.items()):
            self.table.setRowHeight(row, 34)
            cmd_name = key.replace("_", " ").title()
            item_cmd = QTableWidgetItem(f"  {cmd_name}")
            item_cmd.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item_cmd.setData(Qt.ItemDataRole.UserRole, key)
            self.table.setItem(row, 0, item_cmd)

            edit = SingleStrokeKeyEdit(seq)
            edit.recording_state.connect(self._set_global_shortcuts_suspended)
            edit.keySequenceChanged.connect(self._check_conflicts)
            self.key_edits[key] = edit
            self.table.setCellWidget(row, 1, edit)

            default_seq = self.default_hotkeys.get(key, "")
            reset_btn = QPushButton(default_seq or "Reset")
            reset_btn.setToolTip(f"Reset to {default_seq or 'empty'}")
            reset_btn.setStyleSheet("padding: 3px 6px; font-size: 11px;")
            reset_btn.clicked.connect(lambda checked=False, k=key, d=default_seq: self.key_edits[k].setKeySequence(QKeySequence(d)))
            self.table.setCellWidget(row, 2, reset_btn)

        layout.addWidget(self.table, 1)
        hint = QLabel("Tip: Click any Shortcut cell and press your key combination. Press Backspace to clear, Esc to cancel.")
        hint.setStyleSheet("color: #8F908A; font-size: 11px;")
        layout.addWidget(hint)
        self._check_conflicts()
        return tab

    def _set_global_shortcuts_suspended(self, suspend):
        if suspend and not self._suspended_shortcuts:
            for k, act in self.actions_map.items():
                self._suspended_shortcuts[k] = act.shortcut()
                act.setShortcut(QKeySequence())
        elif not suspend and self._suspended_shortcuts:
            for k, seq in self._suspended_shortcuts.items():
                if k in self.actions_map:
                    self.actions_map[k].setShortcut(seq)
            self._suspended_shortcuts.clear()

    def _filter_table(self, query):
        q = query.strip().lower()
        for row in range(self.table.rowCount()):
            cmd_txt = self.table.item(row, 0).text().lower()
            key_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            seq_txt = self.key_edits[key_id].keySequence().toString().lower()
            visible = (not q) or (q in cmd_txt) or (q in seq_txt)
            self.table.setRowHidden(row, not visible)

    def _check_conflicts(self):
        seen = {}
        duplicates = set()
        for key, edit in self.key_edits.items():
            seq = edit.keySequence().toString()
            if not seq:
                continue
            if seq in seen:
                duplicates.add(seq)
            seen[seq] = key

        for key, edit in self.key_edits.items():
            seq = edit.keySequence().toString()
            if seq in duplicates:
                edit.setStyleSheet("border: 1px solid #F92672; color: #F92672;")
            else:
                edit.setStyleSheet("")

        if duplicates:
            self.conflict_lbl.setText(f"Duplicate shortcut: {', '.join(sorted(duplicates))}")
        else:
            self.conflict_lbl.setText("")
        return duplicates

    def restore_all_defaults(self):
        self.spin_font.setValue(int(self.default_settings.get("font_size", 10)))
        self.spin_tab.setValue(int(self.default_settings.get("tab_width", 4)))
        self.chk_spaces.setChecked(bool(self.default_settings.get("use_spaces", True)))
        self.chk_wrap.setChecked(bool(self.default_settings.get("word_wrap", False)))
        self.chk_line_nums.setChecked(bool(self.default_settings.get("show_line_numbers", True)))
        self.chk_guides.setChecked(bool(self.default_settings.get("indent_guides", True)))
        for k, edit in self.key_edits.items():
            edit.setKeySequence(QKeySequence(self.default_hotkeys.get(k, "")))

    def validate_and_accept(self):
        dups = self._check_conflicts()
        if dups:
            QMessageBox.warning(
                self,
                "Shortcut Conflict",
                f"Please resolve duplicate shortcuts before saving:\n{', '.join(sorted(dups))}",
            )
            return
        self.accept()

    def get_results(self):
        new_settings = {
            "font_size": self.spin_font.value(),
            "tab_width": self.spin_tab.value(),
            "use_spaces": self.chk_spaces.isChecked(),
            "word_wrap": self.chk_wrap.isChecked(),
            "show_line_numbers": self.chk_line_nums.isChecked(),
            "indent_guides": self.chk_guides.isChecked(),
        }
        new_hotkeys = {k: e.keySequence().toString() for k, e in self.key_edits.items()}
        return new_settings, new_hotkeys

    def closeEvent(self, event):
        self._set_global_shortcuts_suspended(False)
        super().closeEvent(event)

    def reject(self):
        self._set_global_shortcuts_suspended(False)
        super().reject()