# 01 — App shell (`litepad.py`, class `LitePadApp`, lines ~660-1603)
Last checked against code: 2026-11-27 (commit b5460df)

## What it does
Main window (`QMainWindow`, 1320x820, title "LitePad"). Owns everything: neural brain, project indexer, settings, hotkeys, sidebar, tab groups, error panel, find bar, status bar, menus, session.

## Module-level constants (top of file)
- `BASE_DIR` = folder of `litepad.py` (read-only program files, bundled `Packages/` = PACKAGES_DIR). `DATA_DIR` = `%LOCALAPPDATA%\LitePad` (created at import) holds `settings.json` (SETTINGS_FILE), `keybindings.json` (KEYBINDINGS_FILE), `session.json` (SESSION_FILE). Old copies beside the code are copied once to DATA_DIR if missing (legacy migration at import).
- `DEFAULT_SETTINGS`: font_size 10, tab_width 4, use_spaces True, word_wrap False, show_line_numbers True, indent_guides True, show_minimap True.
- `DEFAULT_HOTKEYS`: ~35 actions (new_file Ctrl+N ... layout_grid_4 Alt+Shift+5). Hotkey keys are action ids used by `_add_action` and the preferences dialog.
- `FILE_FILTERS`: open-dialog filter string.
- `SCI_*` numbers: raw Scintilla message ids used with `SendScintilla` (multi-selection, margins).

## Start-up order (`__init__`)
neural brain -> indexer -> load settings -> load hotkeys -> `apply_theme` -> `setup_ui` -> `setup_menus` -> `load_plugins(PACKAGES_DIR, self)` (plugins receive the app object as `api`) -> lint timer (single shot, calls `analyze_current_tab`) -> `restore_session`.
Entry: `if __name__ == "__main__"` creates `QApplication`, shows window.

## Key parts
- **Settings:** `load_settings` / `save_settings` (JSON, merged over defaults); `apply_editor_settings(ed)` pushes settings into an editor.
- **Hotkeys:** `load_hotkeys` / `save_hotkeys`; `customize_hotkeys` opens `PreferencesDialog`; `_add_action(menu, key, label, handler, checkable)` registers an action in `self.actions_map` with its shortcut.
- **Tab groups / layouts:** `tab_groups` is a list of `QTabWidget`s; `_create_tab_group`, `_set_active_group`, `set_editor_layout(mode)` with modes `single`, `cols_2`, `cols_3`, `grid_4`. Shrinking the layout merges extra groups into group 0. `iter_all_containers()` yields (group, index, container) for every tab; `current_container()` / `current_editor()` use the active group.
- **Tabs:** `new_tab(file_path, group)` creates either an `ImageEditorContainer` (if `is_image_file`) or an `EditorTabContainer`. `closed_files_history` feeds Reopen Closed Tab. `close_tab_in_group` handles unsaved-changes prompt.
- **Files:** `open_path`, `open_path_at_line`, `open_file_dialog`, `open_folder_dialog`, `save_current`, `save_current_as` (works for both text and image containers).
- **Sidebar:** `toggle_sidebar` animates width (`QVariantAnimation`); `_on_sidebar_folders_changed` re-indexes folders (indexer + neural framework scan).
- **Palettes / navigation:** `open_goto_anything`, `open_goto_symbol`, `goto_definition`, `open_command_palette` use `QuickPalette` (see 05).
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
