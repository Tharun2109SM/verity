"""Offline reviewed import. A changed digest or existing approval blocks replacement."""

import os
import sys
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from backend.common import enc, now, read, save, sha
from backend.v3 import corpus as c
from backend.v3.vision import inspect

SOURCES = [
    ("Test", 60, "1c332fb3c9793f3e997c2ce2bc4abed273253db4385d1d1bda57aaeda95c5511"),
    ("ODI", 58, "b3ff7255424f6a8350d572f1daf7ffc739401bf891e16b0193ae815f42521985"),
    ("T20I", 57, "54f94be61b1704fd62a5e92d18df1cf6b6cc1aeac875d4977d89fab9cbe37d78"),
    ("", 20, "6b750816629d556be5b27973fdc966867aa8cef726f566304c9a8453f18fce29"),
]


def import_zip(path):
    docs = []
    clean = []
    added = []
    times = {}
    with zipfile.ZipFile(path) as z:
        for fmt, count, digest in SOURCES:
            name = (
                f"ICC-{fmt}-Oct2026-Extract.pdf"
                if fmt
                else "VERITY-Cricket-Poison-20.pdf"
            )
            key = ("references/" if fmt else "test-only/") + name
            if z.getinfo(key).file_size > 3000000:
                raise ValueError("Unexpected size")
            data = z.read(key)
            if sha(data) != digest:
                raise ValueError("Unreviewed source")
            pages = inspect(data, True)
            if len(pages) != count:
                raise ValueError("Unexpected page count")
            dest = c.HOME / (digest + ".pdf")
            if dest.exists() and sha(dest.read_bytes()) != digest:
                raise ValueError("Changed local source")
            if not dest.exists():
                save(dest, data)
            times[digest] = now()
            doc = dict(
                id="icc-" + (fmt or "experiment") + "-oct26",
                name=name,
                digest=digest,
                format=fmt,
                pages=count,
                edition=c.EDITION,
                source="Supplied ZIP / " + key,
                acquired=None,
            )
            docs.append(doc)
            rows = c.cricket(data, doc)
            (clean if fmt else added).extend(rows)
            print(
                name, count, len(rows), "regions", sum(len(p["regions"]) for p in pages)
            )
    if len(added) != len(set(r["text"] for r in added)) or len(added) != 20:
        raise ValueError("Expected exactly twenty bodies")
    save(c.HOME / "imports" / (sha(times) + ".json"), times)
    save(c.HOME / "candidate.json", dict(docs=docs, clean=clean, added=added))
    print("Candidate", sha(read(c.HOME / "candidate.json")))


def build():
    candidate = read(c.HOME / "candidate.json")
    vec = c.vectors(candidate["clean"] + candidate["added"])
    book = c.bundle(**candidate, vec=vec, scope="cricket")
    save(c.HOME / "candidate.matrix", vec)
    save(c.HOME / "candidate.index", book)
    print("Review before approving", sha(book))


def approve(digest):
    book = read(c.HOME / "candidate.index")
    vec = c.file("candidate.matrix")
    if sha(book) != digest:
        raise ValueError("Review digest mismatch")
    if c.PIN.exists():
        if read(c.PIN)["snapshot"] != digest:
            raise ValueError("Refusing to replace a pinned corpus")
        if (c.HOME / "index.json").exists():
            c.load_lab()
            return
    for doc, (_, count, dg) in zip(book["documents"], SOURCES, strict=True):
        if doc["digest"] != dg or doc["pages"] != count:
            raise ValueError("Unreviewed source")
    rows = [
        r for d in book["documents"] for r in c.cricket(c.file(d["digest"] + ".pdf"), d)
    ]
    if (
        rows != book["rows"]
        or book["count"] != len(rows) - 20
        or book["manifest"]["documents"] != book["documents"][:3]
    ):
        raise ValueError("Review mismatch")
    c.verify(book, vec, lambda dg: c.file(dg + ".pdf"))
    home = Path.home() / ".verity-cricket"
    home.mkdir(mode=0o700, exist_ok=True)
    key = home / "signing.key"
    if not key.exists():
        with os.fdopen(
            os.open(key, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600), "wb"
        ) as f:
            f.write(Ed25519PrivateKey.generate().private_bytes_raw())
    sk = Ed25519PrivateKey.from_private_bytes(key.read_bytes())
    pin = dict(
        public=sk.public_key().public_bytes_raw().hex(), snapshot=digest, version=1
    )
    if c.PIN.exists() and pin != read(c.PIN):
        raise ValueError("Signing domain mismatch")
    signature = sk.sign(enc(book["manifest"]))
    for name, data in [("index.json", book), ("matrix", vec), ("signature", signature)]:
        save(c.HOME / name, data)
    save(c.PIN, pin)
    c.load_lab()


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "import":
        import_zip(sys.argv[2])
    elif cmd == "index":
        build()
    elif cmd == "approve":
        approve(sys.argv[2])
    elif cmd == "verify":
        print(c.load_lab()[2])
    else:
        raise SystemExit("Use import ZIP, index, approve DIGEST or verify")
