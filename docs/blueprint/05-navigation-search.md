# 05 — Navigation and search (`sidebar_widget.py`, `buffer_index.py`, `project_search.py`, `QuickPalette` in `litepad.py`)
Last checked against code: 2026-11-27 (commit b5460df)

## sidebar_widget.py — `SidebarWidget`
Lazy-loading multi-root folder tree. Signals: `file_opened(str)`, `folders_changed(list)`. Items store data under `ROLE_PATH/ROLE_IS_DIR/ROLE_IS_ROOT/ROLE_LOADED`. `IconFactory` draws icons in code (no image files). `CompactRowDelegate` makes rows compact. Methods: `add_folder`, `remove_root_folder`, `folder_paths` property, `_populate_children` (loads on expand), `_show_context_menu`. Single click opens/expands, double click per `_on_clicked/_on_double_clicked`.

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
- Duplicate `SKIP_DIRS` in `buffer_index.py` and `project_search.py`: change both or unify.
- F12 Goto Definition uses the word under the cursor and the regex index; no language server.
