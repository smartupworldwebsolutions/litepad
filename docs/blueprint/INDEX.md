# LitePad Blueprint — Index

Start with `../../AI_GUIDE.md` (rules, traps, how to maintain this blueprint), then `../../STATUS.md`.

This index only points to the sections. Each section is complete on its own: read the FULL section for the area you will touch, then the real code.
Section 07 last checked 2026-12-03. Sections 01, 03, 05, 06, 09 and 10 last checked against code on 2026-11-28 (b09ea1a plus the minimap-sync / storage / hover-popup commit). Section 04 at 276bfb7 and sections 02, 07, 08 at b5460df still match.

| # | Section | Files | Read when you touch |
|---|---------|-------|---------------------|
| 01 | [App shell](01-app-shell.md) | `litepad.py` (`LitePadApp`) | menus, tabs, layouts, settings, hotkeys, session, theme |
| 02 | [Editor core](02-editor-core.md) | `litepad.py` (`CodeEditor`, `EditorTabContainer`), `theme_monokai.py` | typing behaviour, line ops, highlighting, languages |
| 03 | [Neural engine](03-neural-engine.md) | `neural_engine.py` | autocomplete, snippets, anomaly hints, brain file |
| 04 | [Code tools](04-code-tools.md) | `linter.py`, `formatter.py`, `git_gutter.py` | error panel, Format Code, git markers |
| 05 | [Navigation and search](05-navigation-search.md) | `sidebar_widget.py`, `buffer_index.py`, `project_search.py`, `QuickPalette` | file tree, Ctrl+P/R/F12, find in files |
| 06 | [UI extras](06-ui-extras.md) | `settings_dialog.py`, `minimap.py` | preferences, hotkey editor, minimap |
| 07 | [Image editor](07-image-editor.md) | `image_editor.py`, `image_toolbox.py`, `image_menus.py` | image tabs, image menus, tool column |
| 08 | [Plugins](08-plugins.md) | `plugin_loader.py`, `Packages/` | extending the app |
| 09 | [Store release](09-store-release.md) | (plan; no code yet) | packaging, Store submission, file locations |
| 10 | [Testing and workflow](10-testing-workflow.md) | `tests/` | running tests, manual checklist, commit/push routine |

## Error-state flow (cross-module; read before touching tabs, panes, linter or minimap)
Per-editor error state is keyed by `id(editor)` (text tabs) or `id(container)` (image tabs) inside `NeuralCodeBrain.editor_states` (see 03).
1. Typing -> `lint_timer` (250 ms) -> `LitePadApp.analyze_current_tab` -> `check_errors(..., editor_key=id(ed))` (04) -> `ed.highlight_errors` + `minimap.set_error_lines`.
2. Edits in a NON-active tab or pane are linted too: `_schedule_lint` -> `_run_pending_lint` -> `_lint_background` (marks + minimap only).
2b. Reset points (all call `neural.reset_editor_state(key)`; text tabs also call `ed.clear_error_highlights()` and `minimap.clear_errors()`): `_reset_container_error_state` (tab close, pane merge in `set_editor_layout`, replacing an empty untitled tab), `new_tab` (fresh key), `analyze_current_tab` on empty text or non-text tab.
3. `CodeMinimap` also clears itself when its editor text becomes empty, and skips its own scanning when the host pushes lines (manual mode). See 06.
Rule: any new code that closes, moves or replaces a tab must go through `_reset_container_error_state`, or ticks / cached errors leak to the next tab that reuses the same `id()`.

## Module map (who imports whom)
`litepad.py` imports everything else. No other module imports `litepad.py`. `storage.py` (data folder, atomic writes) imports nothing from LitePad; `litepad.py` and `neural_engine.py` import it.
`neural_engine` is passed into `CodeEditor`, `linter.check_errors` and `ProjectIndexer` as an object (no import cycle).
`theme_monokai` is used by `litepad.py` only. `sidebar_widget`, `project_search`, `minimap`, `image_editor`, `settings_dialog` are self-contained Qt widgets that talk to the app through Qt signals.
