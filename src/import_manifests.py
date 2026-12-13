# SPDX-License-Identifier: Apache-2.0

"""Import only the three pinned task manifests from a local collection ZIP."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1] / "manifests"


def load_inputs(archive: Path) -> dict[Path, bytes]:
    checks = json.loads((BASE / "checksums.json").read_bytes())
    checked = {}
    with ZipFile(archive) as z:
        for domain in ("tau", "coding", "web"):
            name = f"autorubric-collection/manifests/{domain}.json"
            expected = checks[domain]
            if (
                z.namelist().count(name) != 1
                or z.getinfo(name).file_size != expected["bytes"]
            ):
                raise ValueError(f"Missing or unexpected member {name}")
            content = z.read(name)
            if hashlib.sha256(content).hexdigest() != expected["sha256"]:
                raise ValueError(f"Unexpected checksum for {name}")
            target = BASE / f"{domain}.json"
            if target.is_symlink() or (
                target.exists() and target.read_bytes() != content
            ):
                raise FileExistsError(f"Refusing to replace {target}")
            checked[target] = content
    return checked


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    for target, data in load_inputs(args.archive).items():
        if not target.exists():
            with target.open("xb") as f:
                f.write(data)
        print("Verified", target.name)


if __name__ == "__main__":
    main()
