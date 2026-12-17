"""Pytest configuration and isolated environment fixtures for ApplyGenie."""

import atexit
import os
import shutil
import sys
import tempfile
from pathlib import Path

# Ensure src directory is in sys.path
src_dir = Path(__file__).parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

# Isolate tests from the developer's real ~/.applygenie data directory
if "APPLYGENIE_DATA_DIR" not in os.environ:
    _pytest_tmp_dir = Path(tempfile.mkdtemp(prefix="applygenie_pytest_"))
    os.environ["APPLYGENIE_DATA_DIR"] = str(_pytest_tmp_dir)
    atexit.register(lambda: shutil.rmtree(_pytest_tmp_dir, ignore_errors=True))

# Allow localhost HTTP fixtures during test execution
os.environ.setdefault("APPLYGENIE_ALLOW_PRIVATE_URLS", "1")
