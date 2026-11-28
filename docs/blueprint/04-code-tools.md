# 04 — Code tools (`linter.py`, `formatter.py`, `git_gutter.py`)
Last checked against code: 2026-11-28 (commit 56c3cc5 + tag-diagnostics commit)

## linter.py
`check_errors(text, lang, neural_brain=None, file_path=None, editor_key=None)` -> list of `(line_no, message)`, de-duplicated. Pass `editor_key=id(editor)` so the neural engine keeps errors per editor (see 03).
- python: `ast.parse` SyntaxError. json: `json.loads` error.
- html/xml (`lint_markup`), in three steps:
  1. `_mask_php_blocks` blanks every PHP block but keeps a `\x01` marker at its start and keeps all newlines (line numbers never shift).
  2. `_find_unterminated_tags` scans opening tags (skipping comments, `<!DOCTYPE>`, and `<script>`/`<style>` bodies; quotes respected). If a tag reaches a new `<tag`, `</tag`, a PHP block followed by `<tag`, or the end of the file before its `>`, it reports `Opening tag <x> is missing its closing '>'` **on the opening line**. A `>` is then inserted at that point in a repaired copy, so the parser does not swallow the next tag and no cascade of false mismatches follows. A PHP block inside a tag that continues afterwards (`<option <?php selected(); ?> value="1">`) is valid and not reported.
  3. `_HTMLChecker` (HTMLParser subclass, void tags skipped) keeps a stack of `(tag, line)`. On a closing tag that is not the top of the stack it reports `Mismatched closing tag </t>, expected </top> (<top> opened on line N)` at the closing line, AND reports the open tag(s) at their own lines: tags skipped over get `Unclosed tag <x>: </t> on line M closes an outer tag first` (stack is popped to the matching opener); if no opener exists at all, the innermost open tag gets `Unclosed or mismatched <top>: ...`. Tags still open at the end get `Unclosed tag <x>` on their line.
- php: bracket check on PHP-only text (`_check_brackets`), `_check_php_blocks`, plus HTML check after `_strip_php_blocks_preserve_lines` (keeps line numbers).
- javascript / css / cpp: bracket balance only.
- Then appends `neural_brain.detect_anomalies`.
- Guards: empty text returns `[]` and caches an empty state; text above `MAX_LINT_CHARS = 500_000` or `MAX_LINT_LINES = 10_000` (or `neural_brain.is_large_text`) returns `[]` without linting. The minimap uses the same limits.
Called by `LitePadApp.analyze_current_tab` (debounced by `lint_timer`) -> error panel + editor markers + minimap ticks.

## formatter.py
`format_code(text, lang)` -> formatted text. json (4 spaces, via `json.dumps`; raises on invalid JSON), html/xml (indent 2), php (4), css (4), javascript/cpp (brace-based, 4), python (`_format_python`, light cleanup, not black), sql (`_format_sql`), anything else: trailing whitespace trim.
Called from `LitePadApp.format_current` (Ctrl+Alt+F). Home-made formatters: verify they never corrupt strings/comments before promoting them as features.

## git_gutter.py
`compute_git_diff_markers(file_path)` -> `{line_no: 'added'|'modified'|'deleted'}` using `git diff -U0 HEAD -- <file>` in the file's folder, 1.5 s timeout, hidden console window on Windows (`creationflags=0x08000000`). Returns `{}` on any failure (no git, not a repo, timeout). Called by `CodeEditor.refresh_git_gutter`.

## Rules / traps
- Tests: `python -m pytest -q tests` (needs `pip install pytest`). `tests/test_linter_tags.py` covers missing `>`, mismatches, valid PHP/HTML templates, large-file guard, per-editor state. Add a test for every new linter rule.
- Known false positives (existing behaviour): HTML opened in both branches of a PHP `if/else` and closed once, and optional end tags (`<li>`, `<p>`, `<td>`) are reported as unclosed.
- Linter is intentionally lightweight (no external tools). Do not add heavy dependencies for it.
- New language support here is optional; unsupported languages return no errors / only whitespace trim.
