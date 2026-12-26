"""Deterministic local analysis, with Python networking blocked."""

import hashlib
import json
from pathlib import Path
import runpy
import socket
import sys

ROOT = Path(__file__).resolve().parents[1]


def blocked(*args, **kwargs):
    raise RuntimeError("Network disabled during local analysis")


def main():
    if not __debug__:
        raise SystemExit("Run without -O; the frozen analysis requires assertions")

    # The original analyzer creates a new freeze if absent. Reproduction must
    # instead require the existing record and check the analyzer before running it.
    scripts = ("scripts/analyze.py", "scripts/build_report.py")
    freeze = "docs/pre_run_freeze.json"
    settings = "config/execution.json"
    for name in (*scripts, freeze, settings, "data/raw/hillstrom.csv"):
        if not (ROOT / name).is_file():
            raise SystemExit(f"Missing required input: {name}")
    hashes = json.loads((ROOT / freeze).read_text(encoding="utf-8"))["sha256"]
    for name in (scripts[0], settings):
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != hashes[name]:
            raise SystemExit(f"Frozen input changed: {name}")

    socket.socket.connect = blocked
    socket.socket.connect_ex = blocked
    socket.create_connection = blocked
    socket.getaddrinfo = blocked
    for name in scripts:
        sys.argv = [str(ROOT / name)]
        try:
            runpy.run_path(sys.argv[0], run_name="__main__")
        except Exception as exc:
            raise SystemExit(f"{name} failed ({type(exc).__name__}); check frozen inputs and dependencies.") from None


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"Cannot validate frozen inputs ({type(exc).__name__}).") from None
