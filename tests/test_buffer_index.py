import os

from buffer_index import ProjectIndexer


def _make_tree(root):
    for i in range(5):
        d = root / "wp-content" / f"plugin{i}"
        d.mkdir(parents=True)
        (d / "a.txt").write_text("x")
        (d / "b.txt").write_text("x")
    (root / "wp-content" / "uploads").mkdir()
    (root / "wp-content" / "uploads" / "hidden.php").write_text("<?php\nfunction in_uploads() {}\n")
    inc = root / "wp-includes"
    inc.mkdir()
    (inc / "query.php").write_text("<?php\nfunction have_posts() { return true; }\n")


def test_definitions_found_even_when_file_list_is_full(tmp_path):
    _make_tree(tmp_path)
    idx = ProjectIndexer()
    idx.index_folders([str(tmp_path)], max_files=3)
    assert len(idx.files) == 3  # Ctrl+P list stays capped
    hits = idx.lookup_definition("have_posts")
    assert [(os.path.basename(f), ln) for f, ln in hits] == [("query.php", 2)]


def test_uploads_folder_is_skipped(tmp_path):
    _make_tree(tmp_path)
    idx = ProjectIndexer()
    idx.index_folders([str(tmp_path)])
    assert idx.lookup_definition("in_uploads") == []


def test_symbol_scan_limit_is_respected(tmp_path):
    for i in range(5):
        (tmp_path / f"f{i}.php").write_text(f"<?php\nfunction fn{i}() {{}}\n")
    idx = ProjectIndexer()
    idx.index_folders([str(tmp_path)], max_symbol_files=2)
    assert len(idx.definitions) == 2
