# 02 — Editor core (`litepad.py` classes `CodeEditor`, `EditorTabContainer`; `theme_monokai.py`)
Last checked against code: 2026-12-01 (full audit session)

## CodeEditor (`QsciScintilla`, lines ~220-640)
Constructor: `CodeEditor(neural_brain, file_path=None)`. Holds `file_path`, current language, error-marker state.
- `setup_editor`: fonts (`get_editor_font`), Monokai colours, margins (line numbers, git gutter, error markers), multi-selection via raw `SCI_*` calls, indent guides, brace matching, autocomplete popup (user list).
- Language: `auto_detect_and_style` (calls `detect_language_from_content(text, file_path)`), `set_language_manual(lang)` (Syntax menu), lexer built by `build_monokai_lexer`.
- Line operations: `duplicate_line`, `delete_line`, `move_line(direction)`, `select_current_line`, `join_lines`, `toggle_comment`, `toggle_block_comment`, `select_next_occurrence` (multi-cursor).
- Completion: `keyPressEvent` hooks; `try_expand_snippet` (Shift+Tab/Tab trigger words via `neural.expand_snippet`); `trigger_neural_complete` (Ctrl+Space) shows a user list from `neural.predict_next`; selection is handled by `LitePadApp.on_user_list_selected`.
- Errors: `highlight_errors(list of (line, message))`, `clear_error_highlights`.
- Git gutter: `refresh_git_gutter` calls `compute_git_diff_markers(file_path)` (see 04).
- File IO: `load_file(path)`, `save_file(path=None)`. **Check encoding and line-ending handling before release** (open question, see STATUS).

## EditorTabContainer
Small wrapper `QWidget` = editor + optional `CodeMinimap` side by side. Exposes `.editor`, `.file_path`, `isModified()`-style passthroughs used by the tab code. Created by `LitePadApp.new_tab`.

## theme_monokai.py
- Colours: BG `#272822`, FG `#F8F8F2`, PINK, GREEN, YELLOW, CYAN, PURPLE, ORANGE, COMMENT.
- `SUPPORTED_LANGUAGES`: plain, php, html, css, javascript, python, json, sql, xml, markdown, yaml, cpp.
- `LANG_TO_LEXER`: maps each to a QScintilla lexer (php and html share `QsciLexerHTML`).
- `STYLE_COLORS`: per-lexer style-id -> colour table (large); `ITALIC_STYLES`.
- `detect_language_from_content(text, file_path)`: by extension first, then content sniffing.
- `build_monokai_lexer(lang, parent)`: builds and colours a lexer. `fix_monokai_php_styles(editor)` is duplicated in `litepad.py` (line ~204) and in the theme file — keep them identical or remove one.

## Rules / traps
- Raw `SCI_*` message numbers are hard-coded; do not change them without checking the Scintilla docs.
- Any new language needs: entry in `SUPPORTED_LANGUAGES`, `LANG_TO_LEXER`, `STYLE_COLORS`, extension in `NeuralCodeBrain.ext_to_lang`, `FILE_FILTERS`, and optionally linter/formatter branches.

## Added 2026-12-01 (audit)
- **HTML colours:** QScintilla's HTML lexer only knew HTML 4 tags; any other tag (`footer`, `section`, `nav`, `svg` ...) was painted entirely red including its attributes. `theme_monokai.MonokaiHTMLLexer.keywords()` now supplies HTML5 + SVG tags (`HTML5_TAGS`). Tag = pink, attribute name = green italic, value = yellow, `=` = pink. Custom elements (`<my-widget>`) are still all pink (limit of the lexer). CSS inside `<style>` is not highlighted by this lexer (limit; would need a custom lexer). `MonokaiJavaScriptLexer` adds ES6 keywords and a built-ins set (`console`, `document` ...).
- **Font size:** `theme_monokai.set_editor_font_size()` is set from Preferences before any lexer is built; `CodeEditor.restyle()` rebuilds the lexer. Never call `lexer.setFont(plain_font, style)` for all styles (it removes italics).
- **Files:** `load_file` detects UTF-8, UTF-8 BOM, UTF-16 (BOM) and falls back to CP1252; refuses files with NUL bytes (binary). `save_file` writes through a temp file + `os.replace`; if the text cannot be encoded (emoji in a CP1252 file) the file is saved as UTF-8. `reload_from_disk`, `replace_whole_text` (undo-safe replacement, used by Format and Replace All).
- **Comments:** CSS now uses `/* */` (was `//`, invalid CSS); Markdown uses `<!-- -->`.

- 2026-12-01 (checked against code): tag_match.py finds matching HTML tags (byte offsets, PHP/script/style masked); auto-close/indent in CodeEditor.keyPressEvent; folds: toggle_fold_line (msg 2700 sets "…" badge), fold-arrow click in mousePressEvent, cut/copy include hidden lines via expand_selection_over_folds. Trap: QScintilla own fold click has no badge text, so never re-enable SCI_SETAUTOMATICFOLD click flag (2).
