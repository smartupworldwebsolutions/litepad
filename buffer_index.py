import os
import re

SKIP_DIRS = {".git", "node_modules", "__pycache__", "venv", ".venv", "dist", "build", ".idea", ".vscode"}

SYMBOL_PATTERNS = [
    re.compile(r"^\s*(?:public|private|protected|static|async|\s)*function\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
    re.compile(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
    re.compile(r"^\s*class\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
    re.compile(r"^\s*(?:const|let|var)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\(", re.M),
    re.compile(r"^\s*(#{1,4}\s+.+)$", re.M),
]


def fuzzy_score(query, candidate):
    if not query:
        return 1
    q = query.lower()
    c = candidate.lower()
    qi = 0
    score = 0
    prev_match = -1
    for ci, ch in enumerate(c):
        if qi < len(q) and ch == q[qi]:
            score += 10
            if prev_match == ci - 1:
                score += 8
            if ci == 0 or c[ci - 1] in ("/", "\\", "_", "-", ".", " "):
                score += 12
            prev_match = ci
            qi += 1
    if qi == len(q):
        return score - (len(c) * 0.05)
    return -1


class ProjectIndexer:
    """Indexes workspace files & global symbol definitions for Ctrl+P and F12 Goto Definition."""

    def __init__(self):
        self.files = []
        self.definitions = {}  # symbol_name -> [(file_path, line_no), ...]

    def index_folders(self, folder_paths, neural_brain=None, max_files=12000):
        self.files = []
        self.definitions = {}
        trained_files = 0
        for folder_path in folder_paths:
            if not folder_path or not os.path.isdir(folder_path):
                continue
            root_norm = os.path.normpath(folder_path)
            root_name = os.path.basename(root_norm)
            for root, dirs, filenames in os.walk(root_norm):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in filenames:
                    full = os.path.join(root, fn)
                    rel = os.path.join(root_name, os.path.relpath(full, root_norm))
                    self.files.append((rel, full))
                    self._index_file_symbols(full, neural_brain if trained_files < 250 else None)
                    trained_files += 1
                    if len(self.files) >= max_files:
                        return len(self.files)
        if neural_brain is not None and trained_files > 0:
            neural_brain.save()
        return len(self.files)

    def _index_file_symbols(self, file_path, neural_brain=None):
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in (".php", ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css", ".cpp", ".c", ".h", ".java"):
            return
        try:
            if os.path.getsize(file_path) > 350_000:
                return
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read()
        except OSError:
            return

        for sym, ln in self.extract_symbols(content):
            self.definitions.setdefault(sym, []).append((file_path, ln))

        if neural_brain is not None:
            lang = neural_brain.lang_for_file(file_path, "plain")
            if lang != "plain":
                neural_brain.train_text(lang, content, save=False)

    def lookup_definition(self, symbol):
        return self.definitions.get(symbol, [])

    @staticmethod
    def extract_symbols(text):
        results = []
        for line_no, line in enumerate(text.splitlines(), 1):
            for pat in SYMBOL_PATTERNS:
                m = pat.search(line)
                if m:
                    results.append((m.group(1).strip(), line_no))
                    break
        return results
