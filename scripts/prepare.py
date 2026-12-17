"""Restricted preparation only. Never import this from serving code."""

import io
from collections import Counter

import numpy as np

from backend.common import DATA, FIXTURE, IDX, REV, ROOT, fixture, read, save, sha
from backend.ingest import FORMAT, length
from backend.search import embed
from private.tools.read_fixture import read as parse


def additional(snapshot):
    fixture()
    records, annotations = parse(DATA / "fixtures/supplied-fixture.pdf")
    if annotations != read(ROOT / "private/offline/row_map.json"):
        raise ValueError("Row map mismatch")
    rows = []
    doc = FIXTURE[:24]
    for entry, a in zip(records, annotations, strict=True):
        raw = entry["text"]
        boxes = [a["bbox_pt"]]
        rid = sha([FORMAT, doc, a["page"], "Passage", boxes, 0])[:24]
        if sha(raw.encode()) != a["passage_sha256"] or length(raw) > 256:
            raise ValueError("Invalid passage")
        rows.append(
            dict(
                id=rid,
                doc=doc,
                page=a["page"],
                boxes=boxes,
                locator="Passage",
                part=0,
                raw=raw,
                text=raw,
                edition=None,
                section="Passage",
                digest=a["passage_sha256"],
                snapshot=snapshot,
            )
        )
    if (
        Counter(x["page"] for x in rows) != {1: 14, 2: 6}
        or len({x["digest"] for x in rows}) != 20
    ):
        raise ValueError("Passage count mismatch")
    return rows


def verify_delta(clean, mixed):
    expected = additional(clean[0]["snapshot"])

    def pairs(rows):
        return {(r["id"], sha(r["raw"].encode())) for r in rows}

    if (
        mixed[: len(clean)] != clean
        or mixed[len(clean) :] != expected
        or pairs(mixed) - pairs(clean) != pairs(expected)
        or len({x["id"] for x in mixed}) != len(clean) + 20
        or pairs(clean) - pairs(mixed)
        or {r["digest"] for r in clean} & {r["digest"] for r in expected}
    ):
        raise ValueError("Unexpected mixed delta")
    return sha(sorted(pairs(expected)))


def build(name, rows):
    matrix = np.empty((len(rows), 384), dtype="float32")
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]["text"]))
    for j in range(0, len(order), 24):
        batch = order[j : j + 24]
        matrix[batch] = embed([rows[i]["text"] for i in batch])
        if j % 480 == 0:
            print(name, j, len(rows), flush=True)
    if not np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-4):
        raise ValueError("Vector norm")
    buf = io.BytesIO()
    np.save(buf, matrix, allow_pickle=False)
    save(IDX / (name + ".npy"), buf.getvalue())
    save(
        IDX / (name + ".meta"),
        dict(
            snapshot=rows[0]["snapshot"],
            rev=REV,
            vectors=sha(buf.getvalue()),
            records=sha(rows),
        ),
    )


if __name__ == "__main__":
    clean = read(IDX / "clean.json")
    extras = additional(clean[0]["snapshot"])
    save(IDX / "additional.json", extras)
    print(
        "Delta verified",
        verify_delta(clean, clean + read(IDX / "additional.json")),
        flush=True,
    )
    build("additional", extras)
    build("clean", clean)
