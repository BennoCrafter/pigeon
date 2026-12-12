"""
pigeon's own state in data/state.json: the category, each channel's role and webhook, and the
users the UI manages. Discord stays the source of truth for who has which role.
"""

import json

from config import DATA_DIR
from src.core.models import State

STORE = DATA_DIR / "state.json"


def load() -> State:
    try:
        return json.loads(STORE.read_text())
    except FileNotFoundError:
        return {"category_id": None, "channels": {}, "users": {}}


def save(state: State) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(STORE)
