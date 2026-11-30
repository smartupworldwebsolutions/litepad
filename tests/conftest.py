import os
import sys
import tempfile

# Keep the neural engine's user data out of the real %LOCALAPPDATA% during tests.
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="litepad_test_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_blocking_dialogs(monkeypatch):
    """Closing a window with unsaved text asks a question; never block a headless test run."""
    try:
        from PyQt6.QtWidgets import QMessageBox
    except Exception:
        return
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: QMessageBox.StandardButton.Discard)
