# 06 — UI extras (`settings_dialog.py`, `minimap.py`)
Last checked against code: 2026-11-28 (commit 276bfb7; minimap section: minimap guard commit)

## settings_dialog.py
- `PreferencesDialog(settings, default_settings, hotkeys, default_hotkeys, actions_map, parent)`: two tabs — Editor (`_build_editor_tab`: font size, tab width, spaces, wrap, line numbers, indent guides, minimap) and Keybindings (`_build_keybindings_tab`: searchable table, click to record a shortcut).
- `SingleStrokeKeyEdit(QKeySequenceEdit)`: records exactly one key combination; signal `recording_state(bool)`.
- While recording, global shortcuts are suspended (`_set_global_shortcuts_suspended`) so the keystroke is not triggered.
- `_check_conflicts`, `validate_and_accept` block duplicate shortcuts; `restore_all_defaults`; `get_results()` returns (settings, hotkeys) for `LitePadApp` to save.

## minimap.py — `CodeMinimap(editor)`
Last checked against code: 2026-11-28 (base b09ea1a plus the minimap-sync / storage / hover-popup commit)

Right-side painter widget (default 110 px, user-resizable 60-320 px by dragging its left edge). Created per editor in `EditorTabContainer` when `show_minimap` is true; toggled with Ctrl+M (`LitePadApp.toggle_minimap`).

- **Drawing:** `_rebuild_cache` paints a cached `QPixmap` of sampled, coloured code lines (debounced by `_cache_timer`: 80 ms, 400 ms for large documents). `paintEvent` blits the pixmap, then draws the current-line mark, red error ticks and the viewport box. Click/drag scrolls the editor (`_scroll_to_box_top`), wheel scrolls 3 lines.
- **Error ticks:** the host calls `set_error_lines(list_of_1_based_lines)` after each lint (manual mode). `set_error_lines(None)` switches back to scanning editor indicators (`_scan_error_lines`, not used by the app today). `clear_errors()` clears ticks immediately (stops the scan timer, empties manual + scanned lines, repaints).
- **Guards:**
  - Large document = `editor.lines() >= LARGE_FILE_LINES (10_000)` or `editor.length() > LARGE_FILE_CHARS (500_000)`. Then: indicator scan is skipped (ticks cleared), cache rebuild is slower (400 ms), at most `MAX_DRAWN_LINES` (400) lines are sampled, and `_sample_line` reads only the first `LARGE_SAMPLE_CHARS` (160) chars of each sampled line (minified one-line files).
  - Empty text: `_on_editor_changed` calls `clear_errors()` at once.
  - Manual mode: cursor/scroll updates (`SCN_UPDATEUI`) only repaint; they no longer restart the scan timer.
  - Hidden / zero-size widget: `_rebuild_cache` does nothing (pixmap dropped), `paintEvent` returns before creating a `QPainter`; `showEvent` rebuilds the cache and rescans when the tab becomes visible again.
- **Host hooks (litepad.py):** `_reset_container_error_state` and the empty-text branch of `analyze_current_tab` call `minimap.clear_errors()`; the normal path calls `minimap.set_error_lines(...)`.
- Inactive panes / tabs: fixed. An edit in any text tab schedules `_run_pending_lint`, which refreshes the minimap ticks of edited non-active tabs through `_lint_background` (see 01). Covered by `tests/test_gui_state.py`.

## Rules / traps
- Adding a new action: add id to `DEFAULT_HOTKEYS`, register with `_add_action`, it then appears in the Keybindings tab automatically.
- Keep the large-file limits of minimap, linter (`MAX_LINT_*`) and neural engine (`MAX_SCAN_*`) equal; change all three together.
- `_rebuild_cache(repaint=False)` is used from `paintEvent` so painting never schedules another paint.

## Added 2026-12-01 (Phase 1 visual pass)
- Look is driven by the QSS string in `LitePadApp.apply_theme` (scrollbars, tabs, status bar) plus `CodeEditor.style_gutter()` (gutter colours and fold arrows: marker 30 = collapsed right arrow, 31 = expanded down arrow, Scintilla symbol ids 2 and 6). Tab close icons are PNGs drawn by `_tab_close_icons()` into `DATA_DIR`. Rulers: setting `rulers` (list of columns) -> `apply_editor_settings`. Title bar: `_apply_dark_titlebar()` (Windows only).
