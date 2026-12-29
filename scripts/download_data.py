"""Restore the exact audited data cache; explicitly separate from offline analysis."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


class CacheError(ValueError):
    """A validation failure safe to display without local paths."""


def sha(content):
    return hashlib.sha256(content).hexdigest()


def check_location(path):
    """Reject redirected parents as well as links at the final file."""
    relative = path.relative_to(ROOT)
    current = ROOT
    for part in relative.parts:
        current = current / part
        if (current.is_symlink() or getattr(current, "is_junction", lambda: False)()
                or current.resolve() != current):
            raise CacheError(f"Linked cache location: {relative.as_posix()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true",
                        help="Require the local compressed source. Never request a download.")
    args = parser.parse_args()
    folder = ROOT / "data/raw"
    raw = folder / "hillstrom.csv"
    packed = folder / "hillstrom.source.csv.gz"
    audit = ROOT / "history/audit"
    record = audit / "reports/identical_rows.csv"
    manifest = folder / "source_manifest.json"
    inventory = ROOT / "docs/audit_preservation.json"
    archived_raw = audit / "data/raw" / raw.name
    archived_packed = audit / "data/raw" / packed.name
    for path in (manifest, inventory, raw, packed, archived_raw, archived_packed, record):
        check_location(path)
    source = json.loads(manifest.read_text(encoding="utf-8"))
    preservation = json.loads(inventory.read_text(encoding="utf-8"))

    if packed.exists() and not packed.is_file():
        raise CacheError("Expected a regular file at data/raw/hillstrom.source.csv.gz")
    if packed.is_file():
        payload = packed.read_bytes()
    elif args.offline:
        raise CacheError("Offline restore requires data/raw/hillstrom.source.csv.gz. No download attempted.")
    else:
        request = urllib.request.Request(
            source["source_url"], headers={"User-Agent": "HillstromReproduction/1.0"}
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = response.read()
    if sha(payload) != source["download_sha256"]:
        raise CacheError("Compressed source differs from audited hash")
    data = gzip.decompress(payload)
    if sha(data) != source["csv_sha256"]:
        raise CacheError("CSV differs from audited hash")

    # Regenerate the local-only extract in memory before touching any cache files.
    import pandas as pd

    df = pd.read_csv(io.BytesIO(data))
    mask = df.duplicated(keep=False)
    duplicates = df.loc[mask].copy()
    duplicates.insert(0, "csv_line", df.index[mask] + 2)
    extract = duplicates.to_csv(index=False, lineterminator="\n", float_format="%.12g").encode("utf-8")
    if sha(extract) != preservation["reports/identical_rows.csv"]:
        raise CacheError("Generated duplicate extract differs from audited hash")

    # Validate all existing files first. Exclusive creation also prevents overwrites
    # if a file appears between validation and writing.
    missing = []
    for path, content in (
        (raw, data), (packed, payload),
        (archived_raw, data), (archived_packed, payload),
        (record, extract),
    ):
        check_location(path)
        if not path.exists():
            missing.append((path, content))
        elif path.is_symlink() or not path.is_file() or path.read_bytes() != content:
            raise CacheError(f"Changed cache: {path.relative_to(ROOT).as_posix()}")

    for path, content in missing:
        check_location(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        check_location(path)
        with path.open("xb") as stream:
            stream.write(content)
    print("Exact data cache and row-level audit extract ready; source metadata unchanged.")


if __name__ == "__main__":
    try:
        main()
    except CacheError as exc:
        raise SystemExit(str(exc)) from None
    except (OSError, ValueError, KeyError, TypeError, EOFError, ImportError, RuntimeError) as exc:
        raise SystemExit(f"Cache restoration failed ({type(exc).__name__}); check source and manifests.") from None
