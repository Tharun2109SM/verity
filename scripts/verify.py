"""Import by digest without ever replacing an existing source file."""

import argparse
from pathlib import Path

import pymupdf

from backend.common import DATA, SRC, inventory, save, sha, verified


def verify(directory):
    SRC.mkdir(exist_ok=True, parents=True)
    paths = {
        sha(p.read_bytes()): p for p in directory.glob("*.pdf") if not p.is_symlink()
    }
    failures = []
    for doc in inventory():
        path = SRC / doc["filename"]
        try:
            if not path.exists() and doc["sha256"] in paths:
                data = paths[doc["sha256"]].read_bytes()
                if sha(data) != doc["sha256"]:
                    raise ValueError("Source changed during import")
                with path.open("xb") as f:
                    f.write(data)
            data = verified(doc)
            with pymupdf.open(stream=data, filetype="pdf") as file:
                if len(file) != doc["physical_pages"] or len(file) < 50:
                    raise ValueError("Wrong page count")
                print(doc["edition"], len(file), "pages", sha(data))
        except (ValueError, OSError) as e:
            failures.append(f"{doc['filename']} quarantined: {e}")
    if failures:
        save(DATA / "quarantine.json", failures)
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=SRC)
    verify(parser.parse_args().directory)
