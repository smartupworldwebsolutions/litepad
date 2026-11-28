# LitePad — Project Status

Last updated: 2026-11-28 (code at commit 56c3cc5 plus the tag-diagnostics commit)

## What exists (working per code; GUI runs only on owner's PC. Minimap and sidebar logic were also tested headless on 2026-11-28)
- ~7,200 lines of Python in 16 files. PyQt6 + QScintilla editor.
- Multi-tab editor with split layouts (1 / 2 columns / 3 columns / 2x2 grid), sidebar file tree (multi-root folders), minimap, git gutter, project-wide search.
- Monokai theme and syntax highlighting for 12 languages.
- "Neural" autocomplete engine (small statistical n-gram model + snippets + framework packs), trainable on folders.
- Linter (Python, JSON, HTML/XML, PHP, CSS, bracket checks for JS/C-like) and formatter.
- Sublime-style tools: command palette, Goto Anything (Ctrl+P), Goto Symbol (Ctrl+R), Goto Definition (F12), multi-cursor select-next, line ops, comment toggle.
- Built-in image editor tab, customizable hotkeys + preferences dialog, session restore, plugin loader (`Packages/`).
- User data (settings, keybindings, session, brain file) lives in `%LOCALAPPDATA%\LitePad`; old files beside the code are copied once.
- Per-editor error state (key = `id(editor)`): cached errors, text-hash caching, large-file guards (500,000 chars / 10,000 lines), reset on tab close, pane merge, new/empty/image tab.
- Sidebar: click-miss fix kept (mouse overrides in `SidebarTreeView`), first-open slide animation fixed with `doItemsLayout()`.
- Linter: missing-`>` and unclosed-tag diagnostics point at the opening line (blueprint 04).
- Minimap: large-file guard, `clear_errors()`, empty-text clearing, no scan restarts on cursor/scroll in manual mode, zero-size/hidden painter guard (details: blueprint 06).

## Not done yet
- No version number, no `LICENSE`, no user README (app icon files exist: `icon.ico/png/jpg`; check they are wired into the build).
- MSIX packaging and Microsoft Store submission not done. PyInstaller `--onedir` builds are made on the owner's PC (outputs git-ignored); not verified by the AI.
- Automated tests exist only for the linter/neural error state (`tests/`, run `python -m pytest -q tests`); nothing for the GUI.

## Open bugs / risks (found by reading code or headless tests, NOT all reproduced on a real PC)
1. Encoding (UTF-8 BOM, UTF-16, ANSI) and line-ending preservation in `CodeEditor.load_file/save_file` not verified (data-loss risk). Check before release.
2. `set_editor_layout` / tab-group code is the most complex area of `litepad.py`; closing tabs with unsaved changes in split layouts needs a manual test.
3. Neural brain training on huge folders (caps: 250 files training, 12,000 index) untested.
4. `git_gutter` needs `git` installed (silently empty otherwise).
5. Minimap ticks of an editor edited while NOT the active tab stay stale until that tab is analysed again (switching to it does so).
6. `close_tab_in_group` removes the tab but does not call `deleteLater()` on the container (possible slow memory growth over many open/close cycles; low priority).
7. Plugins load only from the bundled `Packages/`; Store build is read-only so users cannot add plugins yet.

## Store account status
- 2026-11-27: Partner Center product "litepad" created (In draft). Identity values in `docs/blueprint/09-store-release.md`. Submission not started.

## Decisions
- 2026-11-27: Repo at github.com/smartupworldwebsolutions/litepad, branch `main`. `session.json` untracked and ignored. `settings.json` stays tracked as default config.
- 2026-11-27: Target = Microsoft Store, publisher name "Smartupworld".
- 2026-11-28: Large-file limit is 500,000 chars / 10,000 lines everywhere (linter, neural engine, minimap). Change all three together.
- 2026-11-28: Keep `.gitignore` excluding `build/ dist/ msix_build/ installer_output/ *.exe *.msix *.spec`, user data files, and secret/signing patterns (`.env *.pfx *.p12 *.pem *.key secrets*`).
- Stack stays Python/PyQt6 for now.

## Next steps (in order)
1. Owner: pull, run the app, test (commands in the hand-over message): sidebar folder clicks, split panes, big file, empty tab.
2. Version constant, About dialog, LICENSE, user README; confirm icon is used in the build.
3. Clean-PC test of the `--onedir` build (check `%LOCALAPPDATA%\LitePad` is created and written).
4. MSIX package + WACK test + Partner Center submission.

## Changelog (newest first, one line each)
- 2026-11-28: Rewrote `AI_GUIDE.md` (owner rules, start/finish routine, code map, traps) and added blueprint 10 (testing and workflow); added `tests/samples/page_missing_gt.php`.
- 2026-11-28: Linter tag diagnostics: missing `>` reported on the opening line, mismatched closing tags also mark the unclosed opening tag(s), PHP-aware masking; wider HTML detection for PHP files; added `tests/` (pytest, 19 tests).
- 2026-11-28: Minimap guards (large file, empty text, zero-size painter, `clear_errors()`), litepad.py uses `clear_errors()` on resets, `.gitignore` secret patterns, STATUS + blueprint 01/03/04/05/06/09/INDEX updated.
- 2026-11-28 (commit 276bfb7): per-editor error state, text-hash caching, large-file guards, state resets on tab/pane changes, first-open sidebar layout flush.
- 2026-11-27: Added AI guide, status file and blueprint (docs only).
