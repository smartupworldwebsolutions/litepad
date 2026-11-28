"""User-data helpers: where LitePad keeps its files and how it writes them safely.

No imports from other LitePad modules (keeps the import graph free of cycles).
"""
import json
import os
import tempfile


def user_data_dir():
    """%LOCALAPPDATA%\\LitePad (home folder if LOCALAPPDATA is unset). Falls back to the temp
    folder if the preferred location cannot be created, so the app still starts."""
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    path = os.path.join(base, "LitePad")
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        fallback = os.path.join(tempfile.gettempdir(), "LitePad")
        try:
            os.makedirs(fallback, exist_ok=True)
        except OSError:
            pass
        return fallback


def atomic_write_text(path, text, encoding="utf-8"):
    """Write to `path.tmp`, then replace `path`. A crash or power loss mid-write leaves the old
    file intact instead of a truncated one. Raises OSError on failure (tmp file is removed)."""
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding=encoding, newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def atomic_write_json(path, data, **dump_kwargs):
    """Serialise first (a TypeError never touches the file), then write atomically."""
    atomic_write_text(path, json.dumps(data, **dump_kwargs))
