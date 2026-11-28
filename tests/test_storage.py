import json
import os

import pytest

from storage import atomic_write_json, atomic_write_text, user_data_dir


def test_user_data_dir_uses_localappdata_and_creates_folder():
    d = user_data_dir()
    assert os.path.isdir(d)
    assert os.path.basename(d) == "LitePad"
    assert os.path.dirname(d) == os.environ["LOCALAPPDATA"]


def test_user_data_dir_falls_back_when_location_unusable(monkeypatch, tmp_path):
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("x")  # a file where a folder is needed -> makedirs fails
    monkeypatch.setenv("LOCALAPPDATA", str(blocker))
    d = user_data_dir()
    assert os.path.isdir(d)
    assert not d.startswith(str(blocker))


def test_atomic_write_replaces_and_leaves_no_tmp(tmp_path):
    p = tmp_path / "settings.json"
    atomic_write_json(str(p), {"a": 1})
    atomic_write_json(str(p), {"a": 2, "b": "é"})
    assert json.loads(p.read_text(encoding="utf-8")) == {"a": 2, "b": "é"}
    assert not (tmp_path / "settings.json.tmp").exists()


def test_failed_serialise_keeps_old_file(tmp_path):
    p = tmp_path / "session.json"
    atomic_write_json(str(p), {"ok": True})
    with pytest.raises(TypeError):
        atomic_write_json(str(p), {"bad": object()})
    assert json.loads(p.read_text(encoding="utf-8")) == {"ok": True}
    assert not (tmp_path / "session.json.tmp").exists()


def test_failed_write_keeps_old_file_and_cleans_tmp(tmp_path, monkeypatch):
    p = tmp_path / "brain.json"
    atomic_write_text(str(p), "old")

    def boom(src, dst):
        raise PermissionError("locked")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        atomic_write_text(str(p), "new")
    monkeypatch.undo()
    assert p.read_text() == "old"
    assert not (tmp_path / "brain.json.tmp").exists()


def test_brain_save_is_atomic(tmp_path):
    from neural_engine import NeuralCodeBrain

    path = str(tmp_path / "brain.json")
    brain = NeuralCodeBrain(brain_path=path)
    brain.save()
    data = json.load(open(path, encoding="utf-8"))
    assert "models" in data and "weights" in data
    assert not os.path.exists(path + ".tmp")
