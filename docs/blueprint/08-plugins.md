# 08 — Plugins (`plugin_loader.py`, `Packages/`)
Last checked against code: 2026-11-27 (commit b5460df)

## How it works
`load_plugins(packages_dir, app_api)` loads every `Packages/*.py` (skipping names starting with `_`) in sorted order with `importlib`, and calls `register(api)` if the module defines it. Errors are printed (`[Plugin Error] file: message`) and never crash the app. Returns the list of loaded file names (`LitePadApp.loaded_plugins`).

## API given to plugins
`api` is the whole `LitePadApp` object, so a plugin can reach `api.neural` (NeuralCodeBrain), menus, editors, etc. Documented, stable parts today: `api.neural.register_language(name, extensions, tokens, pairs)` and `api.neural.register_snippet(lang, trigger, body)`.

## Example
`Packages/rust_lang_example.py` registers Rust (`.rs`) tokens and a `fn` pair completion.

## Rules / traps
- Plugins run with full app permissions (arbitrary Python). Fine for a personal tool; for the Microsoft Store, either remove the loader, or limit it and say so in the privacy/permissions text. Decide before submission.
- In an installed Store app `Packages/` is read-only; user plugins would need a folder under `%LOCALAPPDATA%\LitePad\Packages`.
