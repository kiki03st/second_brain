"""Download every source file named in brain/data/sources.toml into .cache/sources/ and check sha256.

A file already present with the right hash is left alone, so the tool is safe to rerun.
"""

import argparse
import hashlib
import os
import sys
import tomllib
import urllib.request
from pathlib import Path

from emit import CACHE, DATA


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=CACHE, help="directory to download into")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    sources = tomllib.loads((DATA / "sources.toml").read_text(encoding="utf-8"))["source"]
    failed = 0
    for source in sources:
        for f in source.get("file", []):
            path = args.cache / f["name"]
            if path.exists() and sha256(path) == f["sha256"]:
                print(f"ok        {f['name']}")
                continue
            tmp = path.with_name(path.name + ".part")
            with urllib.request.urlopen(f["url"], timeout=120) as response:
                tmp.write_bytes(response.read())
            got = sha256(tmp)
            if got != f["sha256"]:
                print(f"MISMATCH  {f['name']}: expected {f['sha256']}, got {got} (kept as {tmp.name})", file=sys.stderr)
                failed += 1
                continue
            os.replace(tmp, path)
            print(f"fetched   {f['name']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
