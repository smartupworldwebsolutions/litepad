# LitePad — Project Status

Last updated: 2026-11-27 (initial status, written from a full read of the code at commit b5460df)

## What exists (working per code; not yet run by the AI — GUI runs only on owner's PC)
- ~4,640 lines of Python, 17 files. PyQt6 + QScintilla editor.
- Multi-tab editor with split layouts (1 / 2 columns / 3 columns / 2x2 grid), sidebar file tree (multi-root folders), minimap, git gutter, project-wide search.
- Monokai theme and syntax highlighting for 12 languages (plain, php, html, css, javascript, python, json, sql, xml, markdown, yaml, cpp).
- "Neural" autocomplete engine (small statistical n-gram model + snippets + framework packs), trainable on folders.
- Linter (Python, JSON, HTML/XML, PHP, bracket checks for JS/CSS/C-like) and formatter (JSON, HTML, PHP, CSS, braces languages, Python, SQL).
- Sublime-style tools: command palette, Goto Anything (Ctrl+P), Goto Symbol (Ctrl+R), Goto Definition (F12), multi-cursor select-next, line ops, comment toggle.
- Built-in image editor tab (draw/shape/text/fill/crop/resize/rotate/flip, undo/redo, clipboard).
- Customizable hotkeys + preferences dialog, session restore, plugin loader (`Packages/`).

## Not done yet
- No app icon, no version number, no `LICENSE`, no README for users.
- No Windows packaging (PyInstaller / MSIX) configured. `.gitignore` already expects `build/ dist/ msix_build/ installer_output/ *.spec *.msix`.
- No tests of any kind.
- Microsoft Store account / identity / listing not started.

## Open bugs / risks (found by reading code, NOT yet reproduced)
1. **Store blocker:** settings, session, hotkeys, and brain files are written beside the code (`BASE_DIR`). Inside an installed Store app that folder is read-only, so settings/session/brain would silently fail to save. Fix: move to `%LOCALAPPDATA%\LitePad\`. (Details: blueprint 09.)
2. Editor saves/opens files with fixed handling in `CodeEditor.load_file/save_file`; encoding (UTF-8 BOM, UTF-16, ANSI) and line-ending preservation not verified. Check before release (data-loss risk).
3. `set_editor_layout` / tab-group code is the most complex area of `litepad.py`; closing tabs with unsaved changes in split layouts needs a manual test.
4. Neural brain file is written during folder training; large folders capped (250 files for training, 12,000 for index) — behaviour on huge folders untested.
5. `git_gutter` shells out to `git` with a 1.5 s timeout; if git is not installed the gutter is silently empty (fine, but document it).

## Store account status
- 2026-11-27: Partner Center product "litepad" created (In draft). Identity values saved in `docs/blueprint/09-store-release.md`. Submission not started.

## Decisions
- 2026-11-27: Repo created at github.com/smartupworldwebsolutions/litepad, branch `main`. `session.json` untracked and ignored. `settings.json` stays tracked as default config.
- 2026-11-27: Target = Microsoft Store, publisher name "Smartupworld".
- Stack stays Python/PyQt6 for now (fastest path). Revisit only if Store certification or size becomes a problem.

## Next steps (in order)
1. Move all user-state files to `%LOCALAPPDATA%\LitePad\` (Store blocker #1) + migrate old files if present.
2. Run the editor on the owner's PC; list real bugs found (owner reports, AI fixes).
3. Add icon, version constant, About dialog, LICENSE, user README.
4. Build a Windows exe with PyInstaller; test on a clean PC.
5. Package as MSIX, register Microsoft Partner Center account, reserve the name, submit.

## Changelog (newest first, one line each)
- 2026-11-27: Added AI guide, status file and blueprint (docs only, no code changes).
