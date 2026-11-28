# 09 — Microsoft Store release plan
Last checked against code: 2026-11-28 (commit 276bfb7). Blocker 1 is done in code; packaging steps below are still a plan (PyInstaller `--onedir` builds are made on the owner's PC; `build/ dist/ msix_build/ *.msix *.exe *.spec` are git-ignored, plus secret/signing patterns).

## Goal
Publish LitePad on the Microsoft Store, publisher shown as "Smartupworld".

## Store identity (from Partner Center, product "litepad", status: In draft, type: MSIX or PWA app, read 2026-11-27)
Public identifiers, not secrets. Use them in `AppxManifest.xml`. Re-check against Partner Center > Product Identity before building (read from a screenshot).
- Package/Identity/Name: `Smartupworld.litepad`
- Package/Identity/Publisher: `CN=A10ED12C-0499-4FBE-8193-87C74DAFC0BB`
- Package/Properties/PublisherDisplayName: `Smartupworld`
- Store ID: `9PNHCVLL0KKX` (Store link works only after the product is live)
- App name "litepad" is already reserved in Partner Center (this closes the name-reservation item below).

## Blocker 1 — where files are written (DONE in code, needs clean-PC test)
Status 2026-11-28: `storage.user_data_dir()` (used by `litepad.py` and `neural_engine.py`) returns `%LOCALAPPDATA%\LitePad` (fallback: home folder, then the temp folder if the folder cannot be created); settings, keybindings, session and brain are written atomically (`storage.atomic_write_json`: `.tmp` file then `os.replace`, so a crash cannot leave a truncated file), create it at import, and copy old settings/keybindings/session/brain files from beside the code once. Plugins are still read from the bundled `Packages/` only (no user plugin folder yet).
Original problem (kept for reference): these are written beside the program files: `settings.json`, `keybindings.json`, `session.json`, `litepad_brain.json`, and plugins are read from `Packages/`. In a Store (MSIX) install the program folder is read-only, so saves fail silently.
Fix: create one helper `user_data_dir()` returning `%LOCALAPPDATA%\LitePad\` (create if missing); use it in `litepad.py` (3 constants) and `neural_engine.py` (`BRAIN_FILE`); on first run copy defaults from the program folder; keep `Packages/` (bundled) plus a user `Packages/` in the data dir.

## Needed before packaging
- App icon (.ico plus Store tile PNG sizes), version constant, About dialog, LICENSE, user README.
- Privacy policy URL (app is offline; say no data collected). Store listing text, screenshots (at least 1; 1366x768 or larger).
- Decide the plugin question (see 08).
- Make sure startup is fast and the app does not need git, Python, or admin rights.

## Build path (cheapest first)
1. PyInstaller one-folder build: `pyinstaller --noconsole --name LitePad --icon <ico> litepad.py` (outputs `dist/`, `build/`, `*.spec` — all ignored by git).
2. Test the exe on a clean Windows PC/VM.
3. Wrap as MSIX (MSIX Packaging Tool, or `makeappx`) with a manifest; identity values come from Partner Center (Package/Identity/Name, Publisher CN, Publisher display name).
4. Test with Windows App Certification Kit (WACK).
5. Submit in Partner Center.

## Owner actions (only the owner can do)
- Create / verify a Microsoft Partner Center developer account (one-time registration fee; check current price on the Partner Center page).
- Reserve the app name "LitePad" (check it is free; have a backup name).
- Provide the identity values Partner Center gives (Package name, Publisher ID) so the AI can put them in the manifest.

## Open questions
- Name conflicts: confirm "LitePad" is not already taken on the Store.
- Size: PyQt6 + QScintilla exe is large (tens of MB); acceptable for Store.
