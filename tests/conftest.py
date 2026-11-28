import os
import sys
import tempfile

# Keep the neural engine's user data out of the real %LOCALAPPDATA% during tests.
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="litepad_test_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
