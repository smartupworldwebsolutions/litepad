import os
import re
import subprocess


def compute_git_diff_markers(file_path):
    """Returns {1-based line_no: 'added' | 'modified' | 'deleted'} using git diff -U0 HEAD."""
    if not file_path or not os.path.isfile(file_path):
        return {}
    folder = os.path.dirname(os.path.abspath(file_path))
    try:
        proc = subprocess.run(
            ["git", "diff", "-U0", "HEAD", "--", os.path.basename(file_path)],
            cwd=folder,
            capture_output=True,
            text=True,
            timeout=1.5,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
    except Exception:
        return {}

    if proc.returncode not in (0, 1) or not proc.stdout:
        return {}

    markers = {}
    hunk_re = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
    for line in proc.stdout.splitlines():
        m = hunk_re.match(line)
        if not m:
            continue
        old_count = int(m.group(2) or "1")
        new_start = int(m.group(3))
        new_count = int(m.group(4) or "1")

        if old_count == 0 and new_count > 0:
            for ln in range(new_start, new_start + new_count):
                markers[ln] = "added"
        elif new_count == 0 and old_count > 0:
            markers[max(1, new_start)] = "deleted"
        else:
            for ln in range(new_start, new_start + new_count):
                markers[ln] = "modified"
    return markers
