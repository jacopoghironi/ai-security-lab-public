"""Lets the tests import the scripts in evaluation/ and tools/ (moved there on 15 December 2026)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
for _folder in ('evaluation', 'tools'):
    if str(ROOT / _folder) not in sys.path:
        sys.path.insert(0, str(ROOT / _folder))
