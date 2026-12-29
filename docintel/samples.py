"""Fictional documents with extractions prepared by hand, so the app runs without an API key."""

import json
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "samples"


def load() -> dict[str, dict]:
    return json.loads((FOLDER / "extractions.json").read_text(encoding="utf-8"))


def read(name: str) -> bytes:
    return (FOLDER / name).read_bytes()
