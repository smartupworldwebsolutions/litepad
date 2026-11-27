# LitePad — Guide for AI assistants (READ THIS FIRST)

LitePad is a fast Windows code/text editor (Python + PyQt6 + QScintilla), built by **SmartUp World** (Dhaka, Bangladesh). Goal: ship it on the **Microsoft Store** as "developed by Smartupworld".
Owner is NOT technical: he states the goal, the AI chooses the method, explains in plain words, one step at a time.

## How to start any chat (token-saving order)
1. Read this file.
2. Read `STATUS.md` (what is done / next / open bugs / decisions).
3. Read `docs/blueprint/INDEX.md`, then ONLY the full section for the area you will touch, then the real code involved. Never work from a summary or guess.
4. Do NOT re-read the whole project or old chats.

## How to finish any job (mandatory)
- Update `STATUS.md` (what changed, where, how tested, next step) and every blueprint section you touched (change its "Last checked" date + commit).
- Add one line to the changelog at the bottom of `STATUS.md`.
- Commit + push to `main`. Tell the owner in one line what was saved.
- If code and blueprint disagree, the CODE wins: fix the blueprint first.

## Where things live
- Source: this repo (GitHub is the source of truth). Owner's PC folder: `C:\Users\mahmu\projects\windows-apps\litepad` — it only pulls (auto every 10 min). Edits happen in the cloud, never directly on the PC.
- Manual pull on PC: `cd C:\Users\mahmu\projects\windows-apps\litepad` then `git pull --rebase --autostash`.
- Run on PC: `pip install -r requirements.txt` then `python litepad.py`.

## Hard rules / traps
- Entry point is `litepad.py` (single `LitePadApp` window). Other `.py` files are modules imported by it; keep them free of circular imports.
- Do NOT commit user-state files: `session.json`, `litepad_brain.json`, `keybindings.json` (all in `.gitignore`). `settings.json` is the tracked default config.
- Plugins in `Packages/*.py` are executed on startup — never add untrusted code there.
- Windows-only behaviours exist (`creationflags=0x08000000` in `git_gutter.py`). Keep Windows as the primary target.
- Tests: none yet. Until they exist, say plainly how a change was checked (syntax check at minimum: `python -m py_compile <file>`; GUI can only be run on the owner's PC).
- Microsoft Store blocker to remember: the app currently writes its state files next to the code (see `docs/blueprint/09-store-release.md`). Do not add more files written beside the code.
- Keep answers short; deliver by committing files, not by pasting them.
