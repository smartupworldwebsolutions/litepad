# 05 — Navigation and search (`sidebar_widget.py`, `buffer_index.py`, `project_search.py`, `QuickPalette` in `litepad.py`)
Last checked against code: 2026-12-01 (full audit session)

## sidebar_widget.py — `SidebarWidget`
Lazy-loading multi-root folder tree. Signals: `file_opened(str)`, `folders_changed(list)`. Items store data under `ROLE_PATH/ROLE_IS_DIR/ROLE_IS_ROOT/ROLE_LOADED`. `IconFactory` draws icons in code (no image files). `CompactRowDelegate` makes rows compact. Methods: `add_folder`, `remove_root_folder`, `folder_paths` property, `_populate_children` (loads on expand), `_show_context_menu`. Rows use one `QStandardItemModel`; each folder starts with an invisible placeholder row (`ROLE_IS_EMPTY_PLACEHOLDER`) so the expand arrow shows before the folder is read.

**Click handling lives in `SidebarTreeView`** (subclass of `QTreeView`): a left press on a folder row emits `dir_toggled` (and accepts the event); a double-click on a file emits `file_activated`; placeholder rows are ignored. `SidebarWidget._toggle_dir_index` populates (first time only) and expands/collapses. `setExpandsOnDoubleClick(False)` so the view's own double-click toggle does not run on top of ours.

**First-open animation (fixed in 276bfb7):** `setAnimated(True)` only animates `expand()` when the tree has no delayed relayout pending. Filling a folder for the first time changes the model and queues one, so the first open used to jump. `_toggle_dir_index` now calls `self.tree.doItemsLayout()` right before `expand()` when the folder was just loaded (`first_load`). Reopen/collapse need nothing extra.

## buffer_index.py — `ProjectIndexer`, `fuzzy_score`
- `index_folders(folder_paths, neural_brain=None, max_files=12000)`: walks folders (skips `SKIP_DIRS` such as .git, node_modules, venv), builds `files` [(display_path, full_path)] and `definitions` {symbol: [(file, line)]}; trains the neural brain on the first 250 files, then saves it.
- Symbol extraction only for php/py/js/ts/jsx/tsx/html/css/cpp/c/h/java, files under 350 KB, via regex `SYMBOL_PATTERNS` (function, def, class, arrow-function consts, markdown headings).
- `lookup_definition(symbol)`, `extract_symbols(text)` (also used for Goto Symbol in the current file).
- `fuzzy_score(query, candidate)`: subsequence score with bonuses for consecutive matches and word starts; -1 = no match.
Runs on the UI thread today -> large folders can freeze the window (future: move to a thread).

## project_search.py — `ProjectSearchPanel`
Find-in-files panel. `set_folders`, `activate(initial_query)`, `run_search`, signal `result_selected(path, line)` -> `LitePadApp.open_path_at_line`. Skips the same directories as the indexer.

## QuickPalette (litepad.py ~line 121)
Reusable popup list: `QuickPalette(title, placeholder, items, on_select, symbols_provider=None)`. Used for Goto Anything (Ctrl+P), Goto Symbol (Ctrl+R), Command Palette (Ctrl+Shift+P). `filter_items` uses `fuzzy_score`; `run_item` calls the callback.

## Rules / traps
- Keep the `mousePressEvent` / `mouseDoubleClickEvent` overrides in `SidebarTreeView`, the `ROLE_IS_EMPTY_PLACEHOLDER` checks, and the `doItemsLayout()` call in `_toggle_dir_index`. The overrides are what fixed the old 2nd/3rd-click-miss bug; do not replace them with `clicked`/`doubleClicked` signal handling.
- `ConfirmDeleteDialog` guards Delete (file or folder, permanent). Root folders only offer "Remove Folder from Project", never Delete/Rename.
- Sidebar talks to the app only through `file_opened` and `folders_changed`; it knows nothing about tabs or error state.
- Duplicate `SKIP_DIRS` in `buffer_index.py` and `project_search.py`: change both or unify.
- Hover definitions (Sublime-style): `new_tab` sets `SCI_SETMOUSEDWELLTIME` (450 ms) and connects `SCN_DWELLSTART` -> `LitePadApp._on_hover_dwell(editor, pos, x, y)`: word under the mouse -> `indexer.lookup_definition` (hits on the hovered line of the same file are dropped) -> `DefinitionPopup.show_definitions` ("Definitions:" with clickable `file:line` links, max 8, click = `open_path_at_line`). Popup hides on text change, after `SCN_DWELLEND` (350 ms, cancelled while the mouse is over the popup) and when no definition is known. It only knows folders added in the sidebar. Indexing (`ProjectIndexer.index_folders`): the Ctrl+P file list is capped at `MAX_FILE_LIST` (12,000) but definition scanning continues until `MAX_SYMBOL_FILES` (40,000 code files, each <= 350 KB); `SKIP_DIRS` also skips `uploads`, `cache`, `upgrade`, `backups`. (Before 2026-11-28 the walk stopped at 12,000 files, so WordPress `wp-includes` functions like `have_posts` were never indexed.) Indexing runs on the UI thread; a very large tree may freeze the window briefly when a folder is added.
- F12 Goto Definition uses the word under the cursor and the regex index; no language server.


## Background indexing (checked against code 2026-11-28)
- `_on_sidebar_folders_changed` -> `_start_indexing(folders)` bumps `_index_generation` and starts an `IndexWorker` (QThread) that builds a fresh `ProjectIndexer` with `neural_brain=None` and a `training_paths` list. No Qt widgets or the brain are touched in the thread.
- `_on_index_done` swaps `self.indexer` only if the generation is still the newest (stale results dropped). Empty folder list clears the index at once, no scan.
- `_train_step` (QTimer 30 ms) trains the brain on up to 4 queued files per tick, then saves once. Trap: never call `neural.train_text` from the worker thread.
- `restore_session` also uses `_start_indexing`, so startup no longer waits for the scan. `closeEvent` waits up to 3 s per running worker.

## WordPress core fallback (checked against code 2026-11-28)
- `data/wp_core.json` = {version, symbols{name: 'wp-includes/file.php:line'}}, generated by `python tools/gen_wp_core.py <WordPress folder>` (top-level functions/classes from wp-includes and wp-admin/includes). Refresh it when a new WordPress release matters.
- `_wp_core_symbols()` loads it once (BASE_DIR/data). `_on_hover_dwell`: local hits win; with none, and the file is .php, `DefinitionPopup.show_core` shows 'WordPress core: <file>' (not clickable; line number is not shown because versions differ).
- `tools/build_msix.py` must keep the `--add-data data` line, or the packaged app loses the list.

## Added 2026-12-01 (audit)
- Sidebar uses `SidebarModel` (mime type `text/uri-list`, drag enabled, drop disabled): dragging a file from the tree onto an editor or tab bar opens it. Folder rows still toggle on mouse press, so only files start a drag.
