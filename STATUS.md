# LitePad — Project Status

Last updated: 2026-12-03 (image editor: Photoshop-style menus + tool column)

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
- Hover definitions: resting the mouse on a function/class name shows a Sublime-style "Definitions:" popup with clickable `file:line` links (blueprint 05).
- Edits in inactive panes/tabs refresh their error marks and minimap ticks (blueprint 01/06). Storage files are written atomically; corrupt `session.json` no longer blocks start-up.
- Minimap: large-file guard, `clear_errors()`, empty-text clearing, no scan restarts on cursor/scroll in manual mode, zero-size/hidden painter guard (details: blueprint 06).

## Not done yet
- Image editor step 3 (not started): Layers panel with icon buttons (replace text buttons Dup/Del/Up/Down), Mode menu, Hue/Saturation, Levels/Curves, Duplicate image, arbitrary rotation.
- Packaged app not yet launched by the owner on a clean PC (the cloud smoke test passed: the exe stays running 10 s).
- `LICENSE` not added yet (waiting for the owner's licence decision: PyQt6/QScintilla are GPL v3 unless a Riverbank commercial licence is bought). Version constant (`__version__` = 1.0.0, shown in title bar, status bar and Help > About) and `README.md` exist. App icons: `icon.ico` multi-size 16-256 px, `icon.png` 256 px; check they are wired into the build.
- MSIX packaging and Microsoft Store submission not done. PyInstaller `--onedir` builds are made on the owner's PC (outputs git-ignored); not verified by the AI.
- Automated tests: 45 (linter, storage, headless Qt state/session/popup). Not covered: real-display behaviour, MSIX/Store paths.

## Open bugs / risks (found by reading code or headless tests, NOT all reproduced on a real PC)
1. Encoding (UTF-8 BOM, UTF-16, ANSI) and line-ending preservation in `CodeEditor.load_file/save_file` not verified (data-loss risk). Check before release.
2. `set_editor_layout` / tab-group code is the most complex area of `litepad.py`; closing tabs with unsaved changes in split layouts needs a manual test.
3. Neural brain training on huge folders (caps: 250 files training, 12,000 index) untested.
4. `git_gutter` needs `git` installed (silently empty otherwise).
5. FIXED 2026-11-28: minimap ticks of non-active panes/tabs now refresh (was: stale until tab switch).
5b. Split layout and the pane of each file are NOT saved in the session (restart = one pane, all files in pane 1). Decide whether to persist.
5c. FIX 2026-11-28 (owner reported no popup on `have_posts`): index no longer stops at 12,000 files (symbol scan limit 40,000 code files; `uploads`/`cache` skipped). Needs owner re-test on the WordPress tree. FIXED 2026-11-28 (owner saw a few seconds freeze when removing a sidebar project): indexing now runs on a background thread (`IndexWorker`), stale results are dropped, brain training runs 4 files per 30 ms tick. Needs owner re-test.
6. FIXED 2026-12-01: `close_tab_in_group` now calls `deleteLater()`.
8. Not fixed (limits): CSS inside `<style>` and custom elements are not coloured by the HTML lexer; animated GIFs flatten to the first frame; split layout is not saved in the session; GUI was only tested headless (offscreen), drag from Explorer needs a real-PC check.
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
0. Owner: pull, remove and re-add the WordPress folder (or restart), hover `have_posts()`; status bar shows the symbol count.
1. Owner: pull, run the app, test (commands in the hand-over message): sidebar folder clicks, split panes, big file, empty tab.
2. Owner: licence decision, then add `LICENSE`; confirm icon is used in the build. (Version, About and README done.) Owner: take 4-5 screenshots (1366x768 or larger) for the Store listing.
3. Clean-PC test of the packaged app (owner): check `%LOCALAPPDATA%\LitePad` is created and written.
4. MSIX package + WACK test + Partner Center submission.

## Changelog (newest first, one line each)
- 2026-12-03: Image editor redesign step 1+2. New top menus on image tabs (Image: Adjustments, Image Size, Canvas Size, Rotation, Crop, Trim; Layer; Select; Filter), new `image_menus.py`. Old two icon rows replaced by a Photoshop-style left tool column (`image_toolbox.py`: vector icons, fly-out groups, fg/bg swatch, Hand + Zoom tools) and one options bar. New: Canvas Size, Trim, Auto Tone, Auto Contrast. 106 tests pass. Checked in headless render only; owner must look at it on a real screen.
- 2026-12-01: Version bumped 1.0.1 -> 1.1.0 (package 1.1.0.0) for the next Store build; cloud build triggered via workflow_dispatch.
- 2026-12-01: Removed QScintilla brace-matching box (it boxed the < and > of tags). Own matcher: ()[]{} get a thin underline (BRACKET_INDICATOR 11 in update_highlights); < > never matched; Ctrl+M only jumps for ()[]{}. Headless render only.
- 2026-12-01: Indent guides dimmed (setLexer reset STYLE_INDENTGUIDE 37 to white; now set in style_gutter). Standalone .js: function/var/let/const/class now italic cyan like Sublime. KNOWN GAP: JS inside .php/.html still uses one JS keyword set (QScintilla HTML lexer), so those words stay pink; function names are not green and params not orange (needs semantic tokenizer). Headless render only.
- 2026-12-01: Fold badge is now a filled yellow block with three dots (style 1 standard, STYLE_FOLDDISPLAYTEXT yellow back/dark fore) and clicking the badge unfolds (CodeEditor._click_on_fold_badge). Checked in headless render only.
- 2026-12-01: Matching-tag highlight is now a dotted underline under the tag name (Scintilla indicator style 10; style 1 is a wavy squiggle, 4 is strike-through). Checked in headless render only.
- 2026-12-01: Problems now show as a red dot in the gutter beside the line number + faint line tint (no wavy underline). Removed false alarm "inline PHP statement likely missing ';' before '?>'" (valid PHP: '?>' ends a statement) from neural_engine.detect_anomalies. Gutter render checked headless only.
- 2026-12-01: Preview tabs like Sublime: sidebar single click opens a temporary tab (grey title) that the next single click on an unopened file replaces in place; double click, editing, or Open locks it; clicking top tabs leaves it as is; already-open files just switch. Off switch: "preview_tabs": false in settings. Test: test_preview_tabs. Not run on a real display.
- 2026-12-01: Basic-editing round. Ctrl+D duplicates line; Sublime default keymap (chords like Ctrl+K,Ctrl+B; all rebindable in Settings, old saved keys migrated); auto-close brackets/quotes/tags, auto-indent on Enter, matching HTML tag highlight (tag_match.py), same-word highlight, bookmarks, tab right-click menu; folding shows yellow "…" badge (toggle_fold_line uses Scintilla msg 2700; fold-arrow click handled in CodeEditor.mousePressEvent) and cut/copy of a folded line takes the hidden lines too. 91 tests pass. Badge checked in headless render only, not on a real display.
- 2026-12-01: PHASE 1 of the Sublime plan (visual): thin overlay-style scrollbars, tab bar (dark well, rounded tabs, grey x close icons drawn into the data folder), status bar colours/height, bracket/indent-guide colours, 1px caret, fold arrows (expanded #75715E, collapsed #A6E22E), optional `rulers` setting (e.g. [80,120]), Ctrl+= / Ctrl+- font size, dark Windows title bar (DwmSetWindowAttribute, Windows only, untested on a real PC). NOT done yet from Phase 1: active-line-number highlight, fold arrows fade-in on hover, dirty-dot tab, sidebar icons/chevrons, DPI/theme sync, minimap polish. Phases 2 and 3 not started (spec file from Gemini: pyqt6_qscintilla_editor_implementation_plan.md).
- 2026-12-01: FIX white line-number gutter (setLexer reset margin colours; new `CodeEditor.style_gutter()` runs after every setLexer), Sublime-style fold arrows, folding for HTML/PHP/script blocks, no unmatched-closing-tag errors in PHP partials.
- 2026-12-01: AUDIT. Drag and drop (files/folders from Explorer, files from sidebar); HTML5 tags coloured like Sublime (footer/section/nav no longer all red); prompt before closing with unsaved tabs (was silent data loss); reload on external file change; UTF-16 + binary-file guard + atomic save; Find/Replace with case/word/regex/prev; Replace All and Format keep undo; Preferences font size now survives lexer rebuild; CSS comment fix; image editor: brightness/contrast, blur, fit to window, safe JPEG/WebP save. 72 tests (was 57).
- 2026-11-28 (1fb2c49): Cloud build green; WACK on a test-signed copy: OVERALL PASS (only the OPTIONAL 'Blocked executables' test fails: process-launch API references inside Python/Qt DLLs, normal for Python apps, cannot block certification). Fixed the DPI warning with `tools/litepad.manifest` (PerMonitorV2). Store file: Release `latest` > `LitePad-Store.msix` (unsigned, 44 MB) at github.com/smartupworldwebsolutions/litepad/releases/tag/latest.
- 2026-11-28: Owner ran `python tools\build_msix.py` on pain: SUCCESS (`installer_output\LitePad-1.0.0.0.msix`, 264 files; 2 harmless PRI249 warnings). Added GitHub workflow `.github/workflows/build-windows.yml` (tests, build, smoke test, WACK on a test-signed copy, fixed `latest` release); first run pending.
- 2026-11-28: `tools/build_msix.py` (PyInstaller + manifest + makepri + makeappx), plain-name tile images added to `store/Assets` (57 files), `tests/test_msix_manifest.py` (51 tests). Not yet run on Windows.
- 2026-11-28: Added `README.md`; STATUS corrected (version constant and About window already existed).
- 2026-11-28: Store images generated: `tools/make_store_assets.py` -> `store/Assets/` (53 package images: all tiles, scales, target sizes, unplated variants, splash) and `store/listing/` (300 tile, box art 1080/2160, poster 720x1080/1440x2160, super hero 1920x1080). Still needed: real screenshots from the owner's PC.
- 2026-11-28: Icons slimmed: `icon.png` 3 MB -> 256 px (66 KB), `icon.ico` now 16-256 px multi-size, `icon.jpg` removed, 2048 px master kept at `assets/icon-master-2048.png` (Store logo source; never load it in the app). Old big files remain in git history.
- 2026-11-30: Version 1.0.1 (Partner Center rejected a second package named 1.0.0.0 with different contents; each upload needs a higher version, bump `__version__` in litepad.py before every rebuild).
- 2026-11-30: FIX Save As on image tabs (it silently did nothing because `save_current_as` only handled text editors). New `_save_image_as` (image filters, adds .png if no extension, renames tab); 57 tests.
- 2026-11-28: Hover popup falls back to a bundled WordPress core list (`data/wp_core.json`, 4,791 functions/classes from WP 7.1.5, made by `tools/gen_wp_core.py`) when only a theme folder is open; shows file name only (PHP files only, only when no local definition); 56 tests.
- 2026-11-28: Background indexing (`IndexWorker`, `_start_indexing`, `_on_index_done`, `_train_step` in litepad.py; `training_paths` in buffer_index.py); 3 new tests (54 total).
- 2026-11-28: Indexer keeps scanning definitions past the 12,000-file list cap, skips uploads/cache folders; status bar shows symbol count; 3 new tests (48 total).
- 2026-11-28: Minimap/error sync for inactive panes (`_schedule_lint`/`_run_pending_lint`/`_lint_background`); fixed empty-pane-is-falsy bug in `new_tab`/`current_container`/`close_active_tab`; new `storage.py` (atomic writes, safe data folder); `restore_session` hardened; Sublime-style hover definitions popup; 26 new tests (45 total).
- 2026-11-28: Rewrote `AI_GUIDE.md` (owner rules, start/finish routine, code map, traps) and added blueprint 10 (testing and workflow); added `tests/samples/page_missing_gt.php`.
- 2026-11-28: Linter tag diagnostics: missing `>` reported on the opening line, mismatched closing tags also mark the unclosed opening tag(s), PHP-aware masking; wider HTML detection for PHP files; added `tests/` (pytest, 19 tests).
- 2026-11-28: Minimap guards (large file, empty text, zero-size painter, `clear_errors()`), litepad.py uses `clear_errors()` on resets, `.gitignore` secret patterns, STATUS + blueprint 01/03/04/05/06/09/INDEX updated.
- 2026-11-28 (commit 276bfb7): per-editor error state, text-hash caching, large-file guards, state resets on tab/pane changes, first-open sidebar layout flush.
- 2026-11-27: Added AI guide, status file and blueprint (docs only).
