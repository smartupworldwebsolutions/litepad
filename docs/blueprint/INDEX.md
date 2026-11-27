# LitePad Blueprint — Index

This index only points to the sections. Each section is complete on its own: read the FULL section for the area you will touch, then the real code.
All sections last checked against code at commit b5460df on 2026-11-27.

| # | Section | Files | Read when you touch |
|---|---------|-------|---------------------|
| 01 | [App shell](01-app-shell.md) | `litepad.py` (`LitePadApp`) | menus, tabs, layouts, settings, hotkeys, session, theme |
| 02 | [Editor core](02-editor-core.md) | `litepad.py` (`CodeEditor`, `EditorTabContainer`), `theme_monokai.py` | typing behaviour, line ops, highlighting, languages |
| 03 | [Neural engine](03-neural-engine.md) | `neural_engine.py` | autocomplete, snippets, anomaly hints, brain file |
| 04 | [Code tools](04-code-tools.md) | `linter.py`, `formatter.py`, `git_gutter.py` | error panel, Format Code, git markers |
| 05 | [Navigation and search](05-navigation-search.md) | `sidebar_widget.py`, `buffer_index.py`, `project_search.py`, `QuickPalette` | file tree, Ctrl+P/R/F12, find in files |
| 06 | [UI extras](06-ui-extras.md) | `settings_dialog.py`, `minimap.py` | preferences, hotkey editor, minimap |
| 07 | [Image editor](07-image-editor.md) | `image_editor.py` | image tabs |
| 08 | [Plugins](08-plugins.md) | `plugin_loader.py`, `Packages/` | extending the app |
| 09 | [Store release](09-store-release.md) | (plan; no code yet) | packaging, Store submission, file locations |

## Module map (who imports whom)
`litepad.py` imports everything else. No other module imports `litepad.py`.
`neural_engine` is passed into `CodeEditor`, `linter.check_errors` and `ProjectIndexer` as an object (no import cycle).
`theme_monokai` is used by `litepad.py` only. `sidebar_widget`, `project_search`, `minimap`, `image_editor`, `settings_dialog` are self-contained Qt widgets that talk to the app through Qt signals.
