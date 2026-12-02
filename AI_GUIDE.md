# LitePad — Guide for AI assistants (READ THIS FIRST)

LitePad is a fast Windows code/text editor (Python 3 + PyQt6 + QScintilla), built by **SmartUp World** (Dhaka, Bangladesh). Goal: ship it on the **Microsoft Store** as "developed by Smartupworld".
Repo: `github.com/smartupworldwebsolutions/litepad`, branch `main` (GitHub is the source of truth).

## 1. The owner (how to talk and work)
- Owner (Mahmud) is NOT technical. He states the goal; the AI chooses the method and says in plain words when his idea can be done better, cheaper, safer or in a better order.
- Plain words, one step at a time. Ask only decisions that are truly his, one question at a time.
- Keep answers short. Deliver by committing files, not by pasting code into chat. End every reply with one line: `Next step: <the single best action>`.
- Do the work yourself (edit, test, commit, push). Only give him commands for things that must run on his PC (running the GUI).
- Never put passwords, tokens, keys, signing files or client data in this repo. Access details live in his separate private notebook, not here.

## 2. How to start any chat (token-saving order)
1. Read this file.
2. Read `STATUS.md` (done / next / open bugs / decisions).
3. Read `docs/blueprint/INDEX.md`, then ONLY the full section for the area you will touch, then the real code involved. Never work from a summary or guess. Do not re-read the whole project or old chats.
4. If the code is newer than the blueprint, trust the code and fix the blueprint first.

## 3. How to finish any job (mandatory)
1. Run the checks (blueprint 10): `python -m py_compile` on touched files, `python -m pytest -q tests`, plus a headless Qt check when a widget changed.
2. Update every blueprint section you touched (what changed, where, traps; set its "Last checked" date and commit).
3. Update `STATUS.md`: what exists, open bugs, decisions, next steps, and one changelog line (newest first).
4. Commit with a clear message and push to `main`. Tell the owner in one line what was saved and give him the commands to pull/test.
5. If a job is big (many files, new system), save a plan first, then work in small steps.

## 4. Where things live
- Source: this repo. Owner's PC ("pain"): `C:\Users\mahmu\projects\windows-apps\litepad`. A scheduled task there pulls every 10 minutes; edits happen in the cloud, never directly on the PC.
- Pull now on PC: `cd C:\Users\mahmu\projects\windows-apps\litepad` then `git pull --rebase --autostash`.
- Run on PC: `pip install -r requirements.txt` then `python litepad.py`. Tests: `pip install pytest` then `python -m pytest -q tests`.
- User data at runtime: `%LOCALAPPDATA%\LitePad` (settings, keybindings, session, brain file). Program folder is read-only in a Store install.
- Files NOT in git: `build/ dist/ msix_build/ installer_output/ *.exe *.msix *.spec`, user-state files, secrets and signing files (see `.gitignore`).

## 5. Map of the code (details in `docs/blueprint/`)
| File | Role |
|------|------|
| `litepad.py` | Entry point, `LitePadApp` window, `CodeEditor`, `EditorTabContainer`, `QuickPalette` |
| `neural_engine.py` | Local autocomplete + per-editor error state (`editor_states`) |
| `linter.py` | Error checks per language, tag diagnostics for PHP/HTML |
| `minimap.py` | Right-side minimap with error ticks |
| `tools/build_msix.py` | Builds the Store `.msix` on the owner's PC (PyInstaller + manifest + makepri + makeappx; blueprint 09) |
| `tools/make_store_assets.py` | Regenerates icon + all Microsoft Store images from `assets/icon-master-2048.png` (blueprint 09) |
| `storage.py` | `user_data_dir()` and atomic JSON writes (use for every file in `DATA_DIR`) |
| `sidebar_widget.py` | Lazy folder tree |
| `image_editor.py` | Image tab (`ImageEditorContainer`, `PaintCanvas`, dialogs) |
| `image_toolbox.py` | Left tool column, fg/bg swatch, vector tool icons |
| `image_menus.py` | Image / Layer / Select / Filter menus shown only on image tabs |
| `buffer_index.py`, `project_search.py` | Project index, Goto, find in files |
| `formatter.py`, `git_gutter.py`, `settings_dialog.py`, `theme_monokai.py`, `plugin_loader.py` | Format, git markers, preferences, theme, plugins |
| `tests/` | pytest suite (linter + per-editor state) and `tests/samples/` for manual checks |

## 6. Hard rules / traps (each was a real bug or a near miss)
- **Sidebar clicks:** keep the `mousePressEvent` / `mouseDoubleClickEvent` overrides in `SidebarTreeView`, the `ROLE_IS_EMPTY_PLACEHOLDER` checks, and `doItemsLayout()` before the first `expand()` in `_toggle_dir_index`. Do not switch to `clicked`/`doubleClicked` handling (old 2nd/3rd click-miss bug). Keep `ConfirmDeleteDialog`. (Blueprint 05)
- **Error state is per editor:** key = `id(editor)` (text tab) or `id(container)` (image tab). Any code that closes, moves or replaces a tab must call `LitePadApp._reset_container_error_state`; `analyze_current_tab` passes `editor_key` to `check_errors`. Python reuses `id()` values, so never skip a reset. (INDEX "error-state flow", blueprint 03)
- **Large files:** limit is 500,000 chars / 10,000 lines in `linter.py`, `neural_engine.py` and `minimap.py`. Change all three together. Never run per-line loops on a large document while typing.
- **Minimap:** use `clear_errors()` to reset, `set_error_lines()` to push; never create a `QPainter` on a zero-size or hidden widget. (Blueprint 06)
- **Linter line numbers:** anything that preprocesses text (masking PHP, extracting blocks) must keep newlines so reported lines stay correct. Every new linter rule needs a test in `tests/`.
- `litepad.py` imports everything else; no module may import `litepad.py` (no circular imports).
- Do not commit `session.json`, `litepad_brain.json`, `keybindings.json`. `settings.json` is the tracked default config. Do not write new files beside the code: use `DATA_DIR`.
- **Tab groups are falsy when empty** (`QTabWidget`): never write `group or other`; use `is not None`. Edits in inactive panes are linted via `_schedule_lint` / `_run_pending_lint`.
- Write user files only with `storage.atomic_write_json` (no bare `open(..., "w")` + `json.dump`).
- Plugins in `Packages/*.py` run on startup; never add untrusted code there.
- Windows is the primary target (e.g. `creationflags=0x08000000` in `git_gutter.py`, `os.startfile` in the sidebar).
- Files the owner uploads from his PC may have CRLF line endings; the repo uses LF. Work from the repo copy, diff against it, and never rewrite whole files just to change line endings.
- The GUI can only be run on the owner's PC. Say plainly how each change was checked (compile, pytest, headless Qt with `QT_QPA_PLATFORM=offscreen`, or "not run on a display").

## 7. How to write and maintain the blueprint
- One file per area in `docs/blueprint/NN-name.md`, plus `INDEX.md` that only points to sections (table: number, file, code files, "read when you touch"). The index never replaces a section.
- Sections are COMPLETE, not short notes: what every part does, how parts connect, rules, traps, past mistakes and fixes. Start each with `Last checked against code: YYYY-MM-DD (commit <hash>)`.
- Facts only from the real code; if unsure, read the code. If a section is wrong, fix it in the same commit as the code change.
- Sections: 01 app shell, 02 editor core, 03 neural engine, 04 code tools (linter), 05 navigation/sidebar, 06 UI extras/minimap, 07 image editor, 08 plugins, 09 Store release, 10 testing and workflow.
- A new area gets a new numbered file and a row in `INDEX.md`.

## 8. Current priorities
See `STATUS.md` ("Next steps"). Microsoft Store is the main goal: version/About/LICENSE/README, clean-PC test of the `--onedir` build, MSIX packaging, Partner Center submission (blueprint 09).
