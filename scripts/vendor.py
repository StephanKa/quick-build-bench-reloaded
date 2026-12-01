from __future__ import annotations

import hashlib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "src" / "quickbench" / "static" / "vendor" / "codemirror"
ASSETS = {
    "codemirror.min.js": (
        "https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.18/codemirror.min.js",
        "5df4d971e24aea483bf8ed5b48e026f3806792436ef29b1248aef7c754d161f9",
    ),
    "codemirror.min.css": (
        "https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.18/codemirror.min.css",
        "11077112ab6955d29fe41085c62365c7d4a2f00a570c7475e2aec2a8cbc85fc4",
    ),
    "clike.min.js": (
        "https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.18/mode/clike/clike.min.js",
        "a1a4c6ff910646e064437c086734e70aaaee10f082174913c799c87dbd452ac8",
    ),
    "material-darker.min.css": (
        "https://cdnjs.cloudflare.com/ajax/libs/codemirror/5.65.18/theme/material-darker.min.css",
        "36f7867d65852095da9627424ca794ab24b58187ccbdfdf637fda7b57ab417f8",
    ),
    "LICENSE": (
        "https://raw.githubusercontent.com/codemirror/codemirror5/5.65.18/LICENSE",
        "168a4becc968f5001e2ee2e0291b6e4daabafc1894a11ade1e11d56e96096e07",
    ),
}


def main() -> None:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    for filename, (url, expected_hash) in ASSETS.items():
        with urllib.request.urlopen(url, timeout=30) as response:
            content = response.read()
        actual_hash = hashlib.sha256(content).hexdigest()
        if actual_hash != expected_hash:
            raise RuntimeError(f"Checksum mismatch for {filename}: expected {expected_hash}, got {actual_hash}")
        (DESTINATION / filename).write_bytes(content)
        print(f"Verified {filename}")


if __name__ == "__main__":
    main()
