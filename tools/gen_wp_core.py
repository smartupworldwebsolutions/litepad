"""Build data/wp_core.json: where WordPress core defines its public functions and classes.

Usage:  python tools/gen_wp_core.py <path-to-a-WordPress-folder>
Only top-level `function name()` and `class Name` lines are kept (methods are skipped).
LitePad shows these in the hover popup when the sidebar has only a theme folder open.
"""
import json
import os
import re
import sys

FUNC = re.compile(r"^function\s+&?\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(")
CLASS = re.compile(r"^(?:abstract\s+|final\s+)?(?:class|interface|trait)\s+([A-Za-z_][A-Za-z0-9_]*)")
SCAN = ("wp-includes", os.path.join("wp-admin", "includes"))


def main(root):
    out = {}
    version = "unknown"
    vf = os.path.join(root, "wp-includes", "version.php")
    if os.path.isfile(vf):
        m = re.search(r"\$wp_version\s*=\s*'([^']+)'", open(vf, encoding="utf-8", errors="ignore").read())
        if m:
            version = m.group(1)
    for sub in SCAN:
        base = os.path.join(root, sub)
        for r, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in ("js", "css", "fonts", "images", "certificates"))
            for fn in sorted(files):
                if not fn.endswith(".php"):
                    continue
                full = os.path.join(r, fn)
                rel = os.path.relpath(full, root).replace("\\", "/")
                try:
                    lines = open(full, encoding="utf-8", errors="ignore").read().splitlines()
                except OSError:
                    continue
                for i, line in enumerate(lines, 1):
                    m = FUNC.match(line) or CLASS.match(line)
                    if m and m.group(1) not in out:
                        out[m.group(1)] = f"{rel}:{i}"
    dest = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "wp_core.json")
    with open(dest, "w", encoding="utf-8") as f:
        json.dump({"version": version, "symbols": out}, f, separators=(",", ":"), sort_keys=True)
    print(f"{len(out)} symbols from WordPress {version} -> {dest}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
