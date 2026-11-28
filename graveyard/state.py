"""墓园的持久状态：哪些坟已经被安葬。"""

from __future__ import annotations

import json
import os
from typing import Any, Dict

STATE_DIR = ".graveyard"
STATE_FILE = "graveyard.json"


def state_path(root: str = ".") -> str:
    return os.path.join(root, STATE_DIR, STATE_FILE)


def default_state() -> Dict[str, Any]:
    return {"version": 1, "ignore": [], "buried": {}}


def load(root: str = ".") -> Dict[str, Any]:
    data = default_state()
    path = state_path(root)
    if not os.path.exists(path):
        return data
    try:
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError):
        return data
    if isinstance(raw, dict):
        data.update(raw)
    if not isinstance(data.get("buried"), dict):
        data["buried"] = {}
    if not isinstance(data.get("ignore"), list):
        data["ignore"] = []
    return data


def save(root: str, data: Dict[str, Any]) -> str:
    directory = os.path.join(root, STATE_DIR)
    os.makedirs(directory, exist_ok=True)
    path = state_path(root)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)
    return path
