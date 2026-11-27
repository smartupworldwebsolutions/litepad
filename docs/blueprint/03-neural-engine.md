# 03 — Neural engine (`neural_engine.py`, 664 lines)
Last checked against code: 2026-11-27 (commit b5460df)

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
- `save()`: writes `{weights, models}` JSON to `BRAIN_FILE` (**beside the code** -> must move for Store, see 09).
- `train_text(lang, text, save=True)`, `train_folder(folder)`: learn from the user's own code.
- `scan_workspace_frameworks(folders)`, `detect_active_frameworks(text, file_path)`.
- `register_language(name, extensions, tokens, pairs=None)`, `register_snippet(lang, trigger, body)`: the plugin API (see 08).
- `lang_for_file(file_path, fallback)`.
- `expand_snippet(trigger, lang, text, file_path)`.
- `predict_next(lang, context_tokens, prefix, doc_tokens, doc_text, file_path, limit=16)`: returns ranked completions; merges language model, stdlib, awakened framework vocab, and words from the current document.
- `detect_anomalies(lang, text)`: cheap heuristics (e.g. `;;`, PHP `<?php ... ?>` missing `;`); feeds the linter (04).

## Rules / traps
- `litepad_brain.json` can grow; it is git-ignored on purpose.
- Training is called from `ProjectIndexer.index_folders` (first 250 files only) and from the menu "Train Brain on Folder".
- Keep prediction fast (runs while typing). Do not add blocking IO to `predict_next`.
- Marketing wording: call it "smart local autocomplete"; avoid claiming AI/ML features Store reviewers could question.
