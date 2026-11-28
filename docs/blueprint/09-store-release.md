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
- App icon: DONE 2026-11-28. Master `assets/icon-master-2048.png` (opaque 2048 px; never load it in the app). `python tools/make_store_assets.py` (Pillow) regenerates everything:
  - `icon.ico` (16-256 px) and `icon.png` (256 px) in the repo root, used by the app window.
  - `store/Assets/` (53 files) for `AppxManifest.xml`: `Square44x44Logo`, `Square150x150Logo`, `SmallTile` (71), `LargeTile` (310), `Wide310x150Logo`, `StoreLogo` (50), `SplashScreen` (620x300), each at `.scale-100/125/150/200/400`; `Square44x44Logo.targetsize-16/24/32/48/256` plus `_altform-unplated` and `_altform-lightunplated` variants (needed so Windows draws no coloured plate behind the taskbar icon); plain-name fallbacks. Microsoft's minimum: medium tile at 100%; the full set is recommended.
  - `store/listing/` for the Partner Center listing: `app-tile-1to1-300x300` (Store prefers it over the package icon), `box-art-1to1` 1080 and 2160 (required, PNG, no transparency), `poster-art-2to3` 720x1080 and 1440x2160 (recommended), `super-hero-16to9-1920x1080` (optional).
  - STILL NEEDED from the owner's PC: 1-10 real screenshots (at least 1; 1366x768 or larger; 4+ recommended) of LitePad (editor with code, split panes, sidebar, minimap, error panel). Cannot be generated in the cloud.
  - The manifest must point at `Assets\<Name>.png` (without scale/targetsize suffix); Windows picks the right file. After adding or changing assets, regenerate the PRI file (MakePri / packaging tool).
- Version constant, About dialog, LICENSE, user README.
- Privacy policy URL (app is offline; say no data collected). Store listing text, screenshots (at least 1; 1366x768 or larger).
- Decide the plugin question (see 08).
- Make sure startup is fast and the app does not need git, Python, or admin rights.

## Build path (cheapest first)
Status 2026-11-28: steps 1 and 3 are automated by `python tools/build_msix.py` (run on the owner's PC; needs the Windows SDK for `makeappx`/`makepri`). It reads `__version__` from `litepad.py` (1.0.0 -> package 1.0.0.0), runs PyInstaller `--onedir --noconsole` with `Packages/`, `icon.ico`, `icon.png`, `settings.json` bundled, stages `msix_build/` (git-ignored) with `store/Assets/` and a generated `AppxManifest.xml` (identity above, `runFullTrust`, x64, min Windows 10 1809), builds `resources.pri`, and packs `installer_output/LitePad-<version>.msix` (git-ignored, unsigned: the Store signs it). Options: `--skip-pyinstaller`, `--stage-only` (no Windows tools needed). Checked in the cloud: manifest is valid XML, identity matches, every referenced image exists (`tests/test_msix_manifest.py`). Owner ran it on pain (Python 3.15, PyInstaller 6.22.3): build OK, `LitePad-1.0.0.0.msix` created, 2 harmless `PRI249 Invalid qualifier CP315-WIN_AMD64 / CPYTHON-315` warnings (PyInstaller file names read as qualifiers). Cloud build: `.github/workflows/build-windows.yml` (windows-latest, Python 3.13) = tests + `tools/build_msix.py` + 10-second smoke test of `dist/LitePad/LitePad.exe` + WACK on a copy signed with a throw-away certificate (Store gets the UNSIGNED file) + fixed Release `latest` (manual run) or Release per `v*` tag. WACK result (cloud, run 1fb2c49): OVERALL PASS. Run 1 had a DPI warning (`DPIAwarenessValidation`, exe not DPI aware), fixed by `tools/litepad.manifest` (PerMonitorV2, passed to PyInstaller with `--manifest`). The only failure left is the OPTIONAL 'Blocked executables' test (CreateProcess/ShellExecute references inside python/Qt DLLs, strings cmd/reg); optional tests cannot block certification. Claude sessions cannot use `gh run`/`gh release`/GraphQL; use REST: start a build `gh api -X POST repos/<org>/litepad/actions/workflows/build-windows.yml/dispatches -f ref=main`; fetch the report `gh api -H 'Accept: application/octet-stream' repos/<org>/litepad/releases/assets/<id>` (release `latest`). NOT done yet: install and run on a clean PC. In an MSIX install `%LOCALAPPDATA%` writes are redirected into the package's private data folder (settings persist, removed on uninstall); verify on a clean PC.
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
