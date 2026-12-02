# 01 — App shell (`litepad.py`, class `LitePadApp`, lines ~660-1603)
Last checked against code: 2026-12-01 (full audit session)

## What it does
Main window (`QMainWindow`, 1320x820, title "LitePad"). Owns everything: neural brain, project indexer, settings, hotkeys, sidebar, tab groups, error panel, find bar, status bar, menus, session.

## Module-level constants (top of file)
- `BASE_DIR` = folder of `litepad.py` (read-only program files, bundled `Packages/` = PACKAGES_DIR). `DATA_DIR = storage.user_data_dir()` = `%LOCALAPPDATA%\LitePad` (created at import; falls back to the temp folder if that cannot be created) holds `settings.json` (SETTINGS_FILE), `keybindings.json` (KEYBINDINGS_FILE), `session.json` (SESSION_FILE). Old copies beside the code are copied once to DATA_DIR if missing (legacy migration at import).
- `DEFAULT_SETTINGS`: font_size 10, tab_width 4, use_spaces True, word_wrap False, show_line_numbers True, indent_guides True, show_minimap True.
- `DEFAULT_HOTKEYS`: ~35 actions (new_file Ctrl+N ... layout_grid_4 Alt+Shift+5). Hotkey keys are action ids used by `_add_action` and the preferences dialog.
- `FILE_FILTERS`: open-dialog filter string.
- `SCI_*` numbers: raw Scintilla message ids used with `SendScintilla` (multi-selection, margins).

## Start-up order (`__init__`)
neural brain -> indexer -> load settings -> load hotkeys -> `apply_theme` -> `setup_ui` -> `setup_menus` -> `load_plugins(PACKAGES_DIR, self)` (plugins receive the app object as `api`) -> lint timer (single shot, calls `_run_pending_lint`) -> `restore_session`. `self._lint_pending` and `self._def_popup` are created earlier, next to `tab_groups`.
Entry: `if __name__ == "__main__"` creates `QApplication`, shows window.

## Key parts
- **Settings:** `load_settings` / `save_settings` (JSON, merged over defaults); `apply_editor_settings(ed)` pushes settings into an editor.
- **Hotkeys:** `load_hotkeys` / `save_hotkeys`; `customize_hotkeys` opens `PreferencesDialog`; `_add_action(menu, key, label, handler, checkable)` registers an action in `self.actions_map` with its shortcut.
- **Tab groups / layouts:** `tab_groups` is a list of `QTabWidget`s; `_create_tab_group`, `_set_active_group`, `set_editor_layout(mode)` with modes `single`, `cols_2`, `cols_3`, `grid_4`. Shrinking the layout merges extra groups into group 0. `iter_all_containers()` yields (group, index, container) for every tab; `current_container()` / `current_editor()` use the active group.
- **Tabs:** `new_tab(file_path, group)` creates either an `ImageEditorContainer` (if `is_image_file`) or an `EditorTabContainer`. `closed_files_history` feeds Reopen Closed Tab. `close_tab_in_group` handles unsaved-changes prompt.
- **Files:** `open_path`, `open_path_at_line`, `open_file_dialog`, `open_folder_dialog`, `save_current`, `save_current_as` (works for both text and image containers).
- **Sidebar:** `toggle_sidebar` animates width (`QVariantAnimation`); `_on_sidebar_folders_changed` re-indexes folders (indexer + neural framework scan).
- **Palettes / navigation:** `open_goto_anything`, `open_goto_symbol`, `goto_definition`, `open_command_palette` use `QuickPalette` (see 05).
- **Lint scheduling (inactive panes):** every editor's `textChanged` calls `_schedule_lint(container)`, which records `id(container)` in `_lint_pending` and restarts the 250 ms timer. `_run_pending_lint` runs `analyze_current_tab` (full UI: badges, panel, minimap) for the active tab, then `_lint_background(container)` for every other edited text tab (error highlights + `minimap.set_error_lines`/`clear_errors` only, same `editor_key`, same large-file guards). `_reset_container_error_state` also removes the container from `_lint_pending`.
- **Never use `or` on tab groups:** an EMPTY `QTabWidget` is falsy in Python (`__len__`). `new_tab`, `current_container`, `close_active_tab` use `is not None`. The old `group or self.active_group` put the tab of a just-emptied / just-created split pane into another pane.
- **Session file robustness:** `restore_session` tolerates wrong types (non-dict JSON, bad `sidebar_width`, non-list `folders`/`open_files`, non-int `active_index`). All state files are written with `storage.atomic_write_json` (temp file + `os.replace`). NOT saved yet: split layout and which pane holds which file (restart = single pane, all files in pane 1); untitled/unsaved tabs.
- **Hover definitions:** `DefinitionPopup` (class above `LitePadApp`) + `_on_hover_dwell`; see blueprint 05.
- **Error panel:** `toggle_error_panel`, `analyze_current_tab` (runs `check_errors`, highlights lines), `jump_to_problem`.
- **Find / replace:** `toggle_find_bar`, `find_next`, `replace_one`, `replace_all`; find-in-files via `ProjectSearchPanel`.
- **Session:** `save_session` writes folders, sidebar state, open files, active index; `restore_session` reopens. Called from `closeEvent`.
- **Theme:** `apply_theme` sets the dark Monokai-style Qt stylesheet for the whole window.

## Rules / traps
- Session only stores files that still exist on disk; unsaved new tabs are not restored.
- Image tabs and text tabs have different containers: any code that touches "the current tab" must check `isinstance(container, ImageEditorContainer)`.
- `closeEvent` saves session but does not currently warn about unsaved tabs (verify before release).
- State files now live in `%LOCALAPPDATA%\LitePad` (Store blocker 1 fixed in code; needs a test on a clean PC, see 09).
- Error state per tab: always go through `_reset_container_error_state` when closing/moving/replacing a tab (see INDEX, error-state flow).

## Added 2026-12-01 (audit)
- **Drag and drop:** `LitePadApp.eventFilter` is installed on the whole `QApplication`; it catches DragEnter/DragMove/Drop events that carry local file URLs for any widget inside this window (QScintilla would otherwise swallow them) and calls `_open_dropped` (files open in the pane under the cursor; folders are added to the sidebar). Drops are deferred with `QTimer.singleShot(0, ...)` so Explorer is not blocked by dialogs. Drags that start in the sidebar and end in the sidebar are ignored. Do NOT remove `setAcceptDrops(True)` / the filter.
- **Close with unsaved edits:** `closeEvent` calls `_confirm_close_all()` (Save / Discard / Cancel per modified tab). Test fixtures auto-answer Discard (`tests/conftest.py`), otherwise a headless test would hang on the dialog.
- **File changed on disk:** `applicationStateChanged` -> `_check_external_changes()` compares `ed._disk_mtime`; unmodified tabs reload silently, modified tabs ask first.
- **Find bar:** Match case / Whole word / Regex checkboxes, Find Prev (Shift+Enter), Esc closes. `replace_all` uses Python `re` and `CodeEditor.replace_whole_text` (keeps undo).
- `close_tab_in_group` now calls `container.deleteLater()` (old open bug 6).

- 2026-12-01: DEFAULT_HOTKEYS now follow Sublime defaults (chords supported); CHANGED_DEFAULTS migrates old saved keys; SingleStrokeKeyEdit records 2-step chords.

- 2026-12-01 (checked against code): preview tabs. Sidebar emits file_previewed (single click) vs file_opened (double click). LitePadApp.preview_path/lock_preview/_preview hold the one temporary container; on_mod_changed locks it; open_path locks it; close_tab clears it.

## Image menus hook (2026-12-03)
`setup_menus` ends by creating `self.image_menus = ImageMenus(self, edit_menu, view_menu)` and calling `install()`. `analyze_current_tab` calls `self.image_menus.update()` first, so Image/Layer/Select/Filter menus show only on image tabs and the text-only Edit/View items hide there. Details: blueprint 07.
