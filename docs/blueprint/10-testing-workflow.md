# 10 — Testing and workflow
Last checked against code: 2026-11-28 (base b09ea1a plus the minimap-sync / storage / hover-popup commit)

## What exists
- `tests/conftest.py`: points `LOCALAPPDATA` at a temp folder before the modules are imported (so tests never touch real user data) and puts the repo root on `sys.path`.
- `tests/test_linter_tags.py` (19 tests): PHP/HTML tag diagnostics (missing `>`, mismatches, valid templates), large-file guard, empty text, per-editor cached state, other languages unaffected.
- `tests/samples/page_missing_gt.php`: manual check. Open it in LitePad: line 11 must show `Opening tag <main> is missing its closing '>'` and no "Mismatched closing tag </article>".
- `tests/test_storage.py` (6): data folder, atomic writes, brain save. No Qt.
- `tests/test_gui_state.py` (20): headless Qt (`QT_QPA_PLATFORM=offscreen`, skipped if PyQt6/QScintilla are missing): minimap sync of inactive panes/tabs, split-pane tab creation regression, corrupt `session.json` start-up, session round-trip, hover definition popup. `tests/test_buffer_index.py` (3): index caps and skipped folders. `tests/test_msix_manifest.py` (3): Store manifest. 51 tests in total.
- Traps for GUI tests: closing a MODIFIED tab opens a modal dialog and hangs the run (call `editor.setModified(False)` first); drive the lint timer with `app._run_pending_lint()` instead of waiting 250 ms; write a clean `session.json` before creating `LitePadApp` (temp `LOCALAPPDATA` from `conftest.py`).

## Commands
- Compile check: `python -m py_compile litepad.py minimap.py sidebar_widget.py neural_engine.py linter.py storage.py` (no output = OK).
- Unit tests: `pip install pytest` then `python -m pytest -q tests` (on Windows always use `python -m pytest`; plain `pytest` is not on PATH).
- Headless Qt check (cloud/CI, no screen): `QT_QPA_PLATFORM=offscreen python -I your_script.py`; useful state checks: `tree.state() == QAbstractItemView.State.AnimatingState` (sidebar animation), `minimap._error_lines`, `minimap._cache_pixmap`. Needs `PyQt6` and `PyQt6-QScintilla`.
- Run the app (owner's PC only): `python litepad.py`.

## Manual checklist on the owner's PC (before calling a change done)
1. Sidebar: click a never-opened folder, then click folders repeatedly (2nd/3rd clicks must work; first open slides).
2. Tabs: open several files, close tabs, switch tabs; error panel and red ticks must follow the current tab only.
3. Split layouts: switch single / 2 / 3 / 4 panes and back; no stale errors.
4. Big file (10,000+ lines) and an empty tab: no freeze, no ticks.
5. Image tab: open a PNG, switch to a text tab, errors still correct.
6. `tests/samples/page_missing_gt.php`: see the missing `>` message on line 11.

## Release workflow (git)
```
git pull --rebase --autostash
python -m py_compile litepad.py minimap.py sidebar_widget.py neural_engine.py linter.py storage.py
python -m pytest -q tests
git add -A
git commit -m "clear message"
git push origin main
```
AI sessions commit and push themselves; the owner's PC only pulls. Never commit `build/ dist/ msix_build/ *.exe *.msix` or secrets.

## Rules / traps
- A new linter rule or error-state change without a test is not finished.
- Pure-logic tests stay free of Qt; Qt tests live only in `tests/test_gui_state.py` (they skip themselves without PyQt6).
- `NeuralCodeBrain(brain_path=...)` in tests must get a temp path, never the real brain file.
