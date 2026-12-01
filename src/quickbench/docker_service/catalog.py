from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any


def load_catalog(path: Path) -> dict[str, dict[str, Any]]:
    with path.open("rb") as source:
        return tomllib.load(source)
