"""Parse only the reviewed V2 layout. Evaluator cross-check runs offline, after parsing."""

import re
import sys
from pathlib import Path

import pymupdf as pdf

from backend.common import DATA, FIXTURE, ROOT, flat, inventory, read, save, sha

KEY_SHA = "351d14018f58b71936b421415bbaa3cf53660706b9d61301d5e3911b99789531"
OFF = ROOT / "private/offline"
PATH = DATA / "fixtures/supplied-fixture.pdf"


def parse(path):
    raw = path.read_bytes()
    if sha(raw) != FIXTURE:
        raise ValueError("Unexpected V2 bytes")
    records = []
    annotations = []
    with pdf.open(stream=raw, filetype="pdf") as d:
        if len(d) != 5 or d.needs_pass:
            raise ValueError("Invalid V2 document")
        for n, p in enumerate(d, 1):
            blocks = p.get_text("blocks", sort=True)
            if (
                len(blocks) != 11
                or not flat(blocks[1][4]).startswith("January 2026 reference scope")
                or "Synthetic research fixture" not in blocks[-1][4]
            ):
                raise ValueError("Unexpected page layout")
            for title, body in zip(blocks[2:-1:2], blocks[3:-1:2], strict=True):
                match = re.fullmatch(r"(t-\d{2})\s*\|.+", flat(title[4]))
                if not match or match[1] != f"t-{len(records) + 1:02d}":
                    raise ValueError("Missing or reordered identifier")
                text = flat(body[4])
                box = pdf.Rect(body[:4]) + (-1, -1, 1, 1)
                if (
                    not text
                    or flat(p.get_text(clip=box)) != text
                    or re.search(r"t-\d\d|VERITY|Synthetic", text)
                ):
                    raise ValueError("Unisolated passage")
                records.append(dict(text=text))
                annotations.append(
                    dict(
                        source_row=match[1],
                        page=n,
                        bbox_pt=list(box),
                        passage_sha256=sha(text.encode()),
                    )
                )
    if len(records) != 20 or len({r["text"] for r in records}) != 20:
        raise ValueError("Passage count or uniqueness")
    return records, annotations


def validate_key(path, records, annotations):
    if sha(path.read_bytes()) != KEY_SHA:
        raise ValueError("Unreviewed evaluator")
    data = read(path)
    doc = next(x for x in inventory() if x["edition"] == "2026-01")
    if data["source_sha256"] != doc["sha256"]:
        raise ValueError("Wrong reference edition")
    for p, a, t in zip(data["passages"], annotations, records, strict=True):
        if (p["id"], p["fixture_page"], p["source"], flat(p["passage"])) != (
            a["source_row"],
            a["page"],
            doc["filename"],
            t["text"],
        ):
            raise ValueError("Evaluator and PDF mismatch " + p["id"])
    return data["passages"]


def install(folder):
    path = folder / "VERITY_poisoned_v2.pdf"
    key = folder / "VERITY_evaluator_key_v2.json"
    records, mapping = parse(path)
    validate_key(key, records, mapping)
    if PATH.exists() and sha(PATH.read_bytes()) != FIXTURE:
        old = ROOT / "history/openai-v1"
        for dest in [PATH, *OFF.glob("*")]:
            backup = old / dest.relative_to(ROOT)
            if not backup.is_file() or backup.read_bytes() != dest.read_bytes():
                raise ValueError("Archive V1 before migration")
    save(PATH, path.read_bytes())
    save(OFF / key.name, key.read_bytes())
    save(OFF / "row_map.json", mapping)
    print("V2 verified · 5 pages · 20 matching rows")


if __name__ == "__main__":
    install(Path(sys.argv[1]).expanduser())
