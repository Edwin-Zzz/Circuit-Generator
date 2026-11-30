"""storage.py -- save / load the current circuit as JSON (single slot, overwritten)."""
import json
from pathlib import Path
from typing import Optional

from model import Problem

SAVE_PATH = Path(__file__).with_name("saved_circuit.json")


def save_problem(p: Problem) -> Path:
    SAVE_PATH.write_text(json.dumps(p.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
    return SAVE_PATH


def load_problem() -> Optional[Problem]:
    """Returns None if there is no file or it is unreadable (caller generates a new one)."""
    try:
        return Problem.from_dict(json.loads(SAVE_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError):
        return None
