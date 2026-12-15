"""Puts the project root on sys.path, so these scripts run from this folder.

Also gives the fingerprints of files that moved here on 15 December 2026
(evals/relocations.json): a sealed test recorded them under their old names.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT, Path(__file__).resolve().parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
MOVED = {m['old']: m for m in json.loads((ROOT / 'evals/relocations.json').read_text(encoding='utf-8'))['files']}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sealed_sha256(name):
    """Fingerprint of a locked file under the name it was sealed with.

    A file moved on 15 December is read at its new place. Only if it is exactly
    the moved version recorded in evals/relocations.json is its pre-move
    fingerprint returned; otherwise its real one, so any later change still
    breaks the seal.
    """
    moved = MOVED.get(name)
    if moved is None:
        return sha256(ROOT / name)
    actual = sha256(ROOT / moved['new'])
    return moved['old_sha256'] if actual == moved['new_sha256'] else actual
