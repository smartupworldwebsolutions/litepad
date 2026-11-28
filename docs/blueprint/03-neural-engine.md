# 03 — Neural engine (`neural_engine.py`, ~900 lines)
Last checked against code: 2026-11-28 (base b09ea1a plus the minimap-sync / storage / hover-popup commit)

## What it is
Not a deep-learning model. A small, fast, local statistical engine: per-language unigram/bigram/trigram counts + a tiny logistic scorer (`weights = [3.4, 2.2, 1.0, 2.8]`, `bias = -1.6`, `_sigmoid`). It ranks completion candidates. No internet, no GPU.

## Data (big constants at top)
- `SNIPPETS`: language -> {trigger: body} (expanded by `expand_snippet`).
- `FRAMEWORK_SNIPPETS`, `SLEEPING_FRAMEWORKS`: framework packs (corpus, completions, detection hints) that "wake up" when the workspace or file uses that framework.
- `STDLIB_COMPLETIONS`: built-in vocabulary per language.
- `SEED_CORPUS`: starter training text per language, used the first time (no brain file).
- `TOKEN_PATTERN` / `tokenize_code(text)`.

## Class `NeuralCodeBrain(brain_path=BRAIN_FILE)`
- State: `models` (per-language), `framework_models`, `workspace_frameworks`, `ext_to_lang` (extension -> language; ts/jsx/tsx -> javascript, java/cs/h -> cpp).
- `load_or_init`: builds framework models in memory every start; loads `litepad_brain.json` if present, else trains on `SEED_CORPUS` and saves.
- `save()`: writes (atomically, via `storage.atomic_write_json`) `{weights, models}` JSON to `BRAIN_FILE` = `%LOCALAPPDATA%\LitePad\litepad_brain.json`. An old brain file beside the code is copied once if the new one is missing.
- `train_text(lang, text, save=True)`, `train_folder(folder)`: learn from the user's own code.
- `scan_workspace_frameworks(folders)`, `detect_active_frameworks(text, file_path)`.
- `register_language(name, extensions, tokens, pairs=None)`, `register_snippet(lang, trigger, body)`: the plugin API (see 08).
- `lang_for_file(file_path, fallback)`.
- `expand_snippet(trigger, lang, text, file_path)`.
- `predict_next(lang, context_tokens, prefix, doc_tokens, doc_text, file_path, limit=16)`: returns ranked completions; merges language model, stdlib, awakened framework vocab, and words from the current document.
- `detect_anomalies(lang, text)`: cheap heuristics (e.g. `;;`, PHP `<?php ... ?>` missing `;`); feeds the linter (04).

## Per-editor error state (added in 276bfb7)
- `editor_states`: dict `editor_key -> state`. Key is `id(CodeEditor)` for text tabs and `id(ImageEditorContainer)` for image tabs. State fields: `lang, file_path, active_packages, cached_errors, text_hash, large_file, last_eval_ts`.
- API: `get_editor_state(key)` (copy, default if missing), `reset_editor_state(key)` (alias `clear_editor_state`; `None` key clears the legacy global `active_error_packages`), `get_active_error_packages(key=None)`, `cache_editor_errors(key, errors, lang, file_path, text)`.
- `detect_active_error_packages(...)` and `detect_anomalies(..., editor_key=...)` reuse the cached result when `text_hash` is unchanged (and, if `debounce_ms` is set, inside the debounce window). Empty text and large text store an empty result.
- Large-file guard: `is_large_text(text)` is true above `MAX_SCAN_CHARS = 500_000` chars or `MAX_SCAN_LINES = 10_000` lines; large texts are not scanned (state marked `large_file`).
- HTML checking for `.php`/mixed files is switched on in `detect_active_error_packages` when the text contains one of a fixed list of block/table/form tags (`html, head, body, div, section, article, aside, header, footer, main, nav, form, table, thead, tbody, tr, td, th, ul, ol, li, label, button, select, textarea, figure, blockquote, p, a, span, h1-h6, !DOCTYPE`). A PHP file with only other tags gets no tag diagnostics: extend the list in that regex if needed.
- Trap: `id()` values are reused by Python after an object dies. The app resets the key on tab close, on pane merge, and when creating a new tab; keep all three.

## Rules / traps
- `litepad_brain.json` can grow; it is git-ignored on purpose.
- Training is called from `ProjectIndexer.index_folders` (first 250 files only) and from the menu "Train Brain on Folder".
- Keep prediction fast (runs while typing). Do not add blocking IO to `predict_next`.
- Marketing wording: call it "smart local autocomplete"; avoid claiming AI/ML features Store reviewers could question.
