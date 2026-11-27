# 06 — UI extras (`settings_dialog.py`, `minimap.py`)
Last checked against code: 2026-11-27 (commit b5460df)

## settings_dialog.py
- `PreferencesDialog(settings, default_settings, hotkeys, default_hotkeys, actions_map, parent)`: two tabs — Editor (`_build_editor_tab`: font size, tab width, spaces, wrap, line numbers, indent guides, minimap) and Keybindings (`_build_keybindings_tab`: searchable table, click to record a shortcut).
- `SingleStrokeKeyEdit(QKeySequenceEdit)`: records exactly one key combination; signal `recording_state(bool)`.
- While recording, global shortcuts are suspended (`_set_global_shortcuts_suspended`) so the keystroke is not triggered.
- `_check_conflicts`, `validate_and_accept` block duplicate shortcuts; `restore_all_defaults`; `get_results()` returns (settings, hotkeys) for `LitePadApp` to save.

## minimap.py — `CodeMinimap(editor)`
Fixed-width (92 px) painter widget on the right of an editor. Redraws on `textChanged`, `SCN_UPDATEUI`, scrollbar changes. Click/drag scrolls the editor (`_scroll_to_y`); hover highlight. Created per editor in `EditorTabContainer` when `show_minimap` is true; toggled with Ctrl+M (`LitePadApp.toggle_minimap`).

## Rules / traps
- Adding a new action: add id to `DEFAULT_HOTKEYS`, register with `_add_action`, it then appears in the Keybindings tab automatically.
- Minimap repaints on every text change; performance on very large files is untested.
