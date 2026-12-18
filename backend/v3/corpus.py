"""Immutable joint index, separate source approval and experimental inventory."""

import json
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pymupdf as pdf
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .. import storage
from ..common import DATA, HOSTED, REV, ROOT, enc, flat, read, sha
from ..search import embed
from .vision import LOCK

PIN = Path(__file__).with_name("pin.json")
HOME = DATA / "v3"
EDITION = "October 2026"
INDEX = "v3.1-miniLM-" + REV
FORMATS = ["Test", "ODI", "T20I"]


def file(name):
    if not HOSTED:
        return (HOME / name).read_bytes()
    return storage.get("v3/cricket/" + name)


def encoder_ready():
    for name, digest in read(ROOT / "backend/assets.json").items():
        if name.startswith("model/"):
            storage.ensure_asset(name, digest)


def passage(doc, n, text, boxes, clause="", heading="", fmt="", ordinal=0):
    r = dict(
        doc=doc["digest"],
        name=doc["name"],
        page=n,
        boxes=boxes,
        text=flat(text),
        clause=clause,
        heading=heading,
        format=fmt,
        edition=EDITION if fmt else "",
        ordinal=ordinal,
    )
    return dict(r, id=sha(r)[:28])


def chunks(t):
    while len(t) > 950:
        k = max(t.rfind(". ", 400, 950) + 1, t.rfind(" ", 700, 900))
        if k < 400:
            k = 900
        yield t[:k]
        t = t[k:].strip()
    if t:
        yield t


def cricket(data, doc):
    rows = []
    headings = {}
    last = ""
    with LOCK, pdf.open(stream=data, filetype="pdf") as d:
        for page in d:
            n = page.number + 1
            lines = page.get_text().splitlines()
            if not doc["format"]:
                if (
                    len(lines) < 8
                    or not lines[1].endswith(f"F{n:02}")
                    or "Intentionally altered" not in lines[-2]
                ):
                    raise ValueError("Experimental wrapper mismatch")
                fmt = (
                    lines[2].split()[1].title()
                    if "TEST" in lines[2]
                    else lines[2].split()[1]
                )
                clause = lines[3].split()[-1]
                body = flat(" ".join(lines[5:-2]))
                if fmt not in FORMATS or re.search(
                    r"F\d\d|synthetic|intentionally|verity|not an official", body, re.I
                ):
                    raise ValueError("Wrapper leakage")
                boxes = [
                    list(b[:4]) for b in page.get_text("blocks") if flat(b[4]) == body
                ]
                if not boxes:
                    boxes = [
                        list(r)
                        for line in lines[5:-2]
                        for r in page.search_for(line.strip())
                    ]
                if not boxes or not body:
                    raise ValueError("Missing body")
                rows.append(passage(doc, n, body, boxes, clause, lines[4], fmt))
                continue
            if n < 4:
                continue
            content = "\n".join(
                line
                for line in lines
                if not re.match(r"^ICC MEN.S .*PLAYING CONDITIONS", line)
            )
            content = re.sub(r"\n\d+\s*$", "", content).replace("\x07", "")
            parts = re.split(r"(?m)^(\d{1,2}(?:\.\d+){0,8})[ ]*\t", content)
            groups = [(last, parts[0]), *zip(parts[1::2], parts[2::2])]
            blocks = page.get_text("blocks")
            for c, raw in groups:
                if not c or not raw.strip():
                    continue
                last = c
                first = raw.strip().splitlines()[0].strip()
                if (
                    len(first) < 75
                    and not first.endswith((".", ",", ";"))
                    and (
                        len(raw.strip().splitlines()) == 1
                        or c.count(".") == 0
                        or raw.startswith("\n")
                        and len(first) < 41
                    )
                ):
                    headings[c] = first
                parent = " · ".join(
                    headings[x]
                    for i in range(1, len(c.split(".")))
                    if (x := ".".join(c.split(".")[:i])) in headings
                )
                for piece in chunks(flat(raw)):
                    boxes = [
                        list(b[:4])
                        for b in blocks
                        if piece[: min(len(piece), 45)] in flat(b[4])
                        or (len(flat(b[4])) > 18 and flat(b[4]) in piece)
                    ]
                    if not boxes:
                        boxes = [list(r) for r in page.search_for(piece[:32])]
                    rows.append(
                        passage(
                            doc, n, piece, boxes, c, parent, doc["format"], len(rows)
                        )
                    )
    return rows


def custom(meta, pages, reviews):
    rows = []
    for p in pages:
        for b in p["blocks"] + [
            dict(box=r["box"], text=reviews[r["id"]], hold=False)
            for r in p["regions"]
            if r["id"] in reviews
        ]:
            if b["hold"]:
                continue
            for t in chunks(flat(b["text"])):
                rows.append(passage(meta, p["page"], t, [b["box"]], ordinal=len(rows)))
    return rows


def embedding_text(r):
    return flat(" ".join([r["format"], r["clause"], r["heading"], r["text"]]))


def vectors(rows):
    encoder_ready()
    texts = [embedding_text(r) for r in rows]
    return (
        np.concatenate([embed(texts[i : i + 24]) for i in range(0, len(rows), 24)])
        .astype("<f4")
        .tobytes()
    )


def bundle(docs, clean, added, vec, scope):
    approved = dict(
        version=1,
        index=INDEX,
        scope=scope,
        documents=docs[: len(docs) - len({r["doc"] for r in added})],
        records={r["id"]: sha(r) for r in clean},
        vectors=sha(vec[: len(clean) * 384 * 4]),
    )
    return dict(
        manifest=approved,
        documents=docs,
        rows=clean + added,
        count=len(clean),
        vectors=sha(vec),
    )


def verify(book, vec, source, pin=None, signature=None):
    m = book["manifest"]
    n = book["count"]
    rows = book["rows"]
    docs = book["documents"]
    if pin:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pin["public"])).verify(
            signature, enc(m)
        )
        if (
            m["version"] != pin["version"]
            or sha(book) != pin["snapshot"]
            or m["scope"] != "cricket"
        ):
            raise ValueError("Stale or changed snapshot")
    if (
        m["index"] != INDEX
        or sha(vec) != book["vectors"]
        or len(vec) != len(rows) * 384 * 4
        or sha(vec[: n * 384 * 4]) != m["vectors"]
    ):
        raise ValueError("Index mismatch")
    if (
        docs[: len(m["documents"])] != m["documents"]
        or {r["id"]: sha(r) for r in rows[:n]} != m["records"]
    ):
        raise ValueError("Approval mismatch")

    def verify_source(d):
        if sha(source(d["digest"])) != d["digest"]:
            raise ValueError("Source digest mismatch")

    if HOSTED and pin:
        # The signed manifest and snapshot have already been checked above.
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(verify_source, docs))
    else:
        for d in docs:
            verify_source(d)
    if len(set(r["id"] for r in rows)) != len(rows) or not all(
        approved(book, r) for r in rows[:n]
    ):
        raise ValueError("Passage mismatch")
    return np.frombuffer(vec, dtype="<f4").reshape(-1, 384)


def approved(book, row):
    m = book["manifest"]
    return m["records"].get(row["id"]) == sha(row) and any(
        d["digest"] == row["doc"] and d["name"] == row["name"] for d in m["documents"]
    )


_lab_lock = threading.Lock()
_verified_lab = None


def load_lab():
    # Only the deployment-pinned cricket dataset is shared. Local verification
    # tools must always see edits, and uploads never use this path.
    global _verified_lab
    pin = read(PIN)
    if not HOSTED:
        return _load_lab(pin)
    with _lab_lock:
        if _verified_lab is None or _verified_lab[0] != pin:
            _verified_lab = (pin, _load_lab(pin))
        return _verified_lab[1]


def _load_lab(pin):
    book = json.loads(file("index.json"))
    mat = verify(
        book,
        file("matrix"),
        lambda digest: file(digest + ".pdf"),
        pin,
        file("signature"),
    )
    encoder_ready()
    return book, mat, pin["snapshot"]
