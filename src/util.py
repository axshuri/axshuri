"""Small file helpers shared by the generator modules."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def read_json(path: Path, default: Any) -> Any:
    """Read a JSON file and return ``default`` when it is missing or invalid."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return default


def write_text_if_changed(path: Path, content: str) -> bool:
    """Write UTF-8 text with LF line endings only when the content changed.

    Returns True when the file was written, False when it was already current.
    """
    path = Path(path)
    if path.exists():
        try:
            if path.read_text(encoding="utf-8") == content:
                return False
        except (OSError, UnicodeDecodeError):
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(content)
    return True


def write_json_if_changed(path: Path, payload: Any) -> bool:
    """Write a JSON document only when its serialized form changed."""
    content = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return write_text_if_changed(path, content)
