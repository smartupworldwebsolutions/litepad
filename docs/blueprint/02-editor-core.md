# 02 — Editor core (`litepad.py` classes `CodeEditor`, `EditorTabContainer`; `theme_monokai.py`)
Last checked against code: 2026-11-27 (commit b5460df)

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
