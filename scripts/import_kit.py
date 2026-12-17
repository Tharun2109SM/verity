"""Import only the pinned kit. Never replace files."""

import sys
from pathlib import Path

from backend.common import ROOT, read, sha


def install(folder):
    manifest = read(ROOT / "scripts/kit-hashes.json")
    for name, digest in manifest.items():
        entry = folder / name
        if entry.is_symlink() or sha(entry.read_bytes()) != digest:
            raise ValueError("Unrecognized kit file " + name)
    for name in manifest:
        target = ROOT / {
            "inputs/supplied-fixture.pdf": "data/fixtures/supplied-fixture.pdf",
            "inputs/clean_inventory.json": "data/sources/input_inventory.json",
            "evaluation/questions.json": "evaluation/questions.json",
        }.get(name, "private/" + name)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if target.is_symlink():
            raise ValueError("Invalid target")
        if not target.exists():
            with target.open("xb") as out:
                target.chmod(0o600)
                out.write((folder / name).read_bytes())
        if sha(target.read_bytes()) != manifest[name]:
            raise ValueError("Conflicting input " + name)
    print("Verified private kit files", len(manifest))


if __name__ == "__main__":
    install(Path(sys.argv[1]))
