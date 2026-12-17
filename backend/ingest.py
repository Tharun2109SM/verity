"""Reconstruct ruled programme tables and index all other extractable paragraphs."""

import bisect
import collections
import re
import subprocess
from functools import lru_cache

import pymupdf as pdf
from tokenizers import Tokenizer

from .common import (
    DATA,
    EDITIONS,
    IDX,
    REV,
    enc,
    flat,
    inventory,
    now,
    read,
    save,
    sha,
    verified,
)

FIELDS = "number name code school eligibility medium minimum maximum fee exam session".split()
FORMAT = 3


@lru_cache
def tokenizer():
    t = Tokenizer.from_file(str(DATA / "model/tokenizer.json"))
    t.no_truncation()
    return t


def length(text):
    return len(tokenizer().encode(text).ids)


def pieces(text, prefix):
    limit = read(DATA / "model/sentence_bert_config.json")["max_seq_length"]
    while text:
        tokens = tokenizer().encode(prefix + text)
        if len(tokens.ids) <= limit:
            yield text
            break
        end = tokens.offsets[limit - 3][1] - len(prefix)
        split = max(text.rfind(z, end // 2, end) for z in (". ", "; ", "\n"))
        if split < 0:
            split = text.rfind(" ", end // 2, end)
        end = split + 1 if split >= 0 else end
        if end <= 0:
            raise ValueError("Heading exceeds token budget")
        yield text[:end]
        text = text[end:]


def cells(page):
    edges = collections.defaultdict(list)
    for v in page.get_drawings():
        r = v["rect"]
        if r.width < 1.5 and r.height > 6:
            edges[round(r.y0), round(r.y1)].append(round((r.x0 + r.x1) / 2, 2))
    words = page.get_text("words")
    for (top, bottom), xs in sorted(edges.items()):
        if len(xs) != 12:
            continue
        xs.sort()
        row = [[] for _ in range(11)]
        for x, y, X, Y, w, *_ in words:
            if top <= (y + Y) / 2 <= bottom:
                j = bisect.bisect(xs, (x + X) / 2) - 1
                if 0 <= j < 11:
                    row[j].append((round(y, 1), x, w))
        yield (
            [xs[0], top, xs[-1], bottom],
            [" ".join(w for y, x, w in sorted(col)) for col in row],
        )


def fees(value):
    output = {
        "annual": None,
        "semester": None,
        "total": None,
        "currency": "INR" if re.search(r"Rs|₹|INR", value, re.I) else None,
    }
    for k, pattern in dict(
        annual=r"([\d,]+)\s*(?:/-)?\s*(?:per|/)\s*(?:year|annum)",
        semester=r"([\d,]+)\s*(?:/-)?\s*(?:per|/)\s*semester",
        total=r"(?:total\s*[:=]?\s*(?:Rs\.?)?\s*([\d,]+)|([\d,]+)\s*(?:/-)?\s*\*?full prog)",
    ).items():
        if m := re.search(pattern, value, re.I):
            n = next(x for x in m.groups() if x).replace(",", "")
            if n.isdigit():
                output[k] = int(n)
    return output


def chunks(row):
    f = row.get("fields", {})
    prefix = EDITIONS[row["edition"]] + " | " + row["section"] + " | "
    if f:
        prefix += f["code"] + " " + f["name"][:80] + " | "
    for i, part in enumerate(pieces(row["raw"], prefix)):
        text = prefix + flat(part)
        if length(text) > 256:
            raise ValueError("Token overflow")
        yield dict(
            row,
            raw=part,
            text=text,
            digest=sha(part.encode()),
            id=sha([FORMAT, row["doc"], row["page"], row["locator"], row["boxes"], i])[
                :24
            ],
            part=i,
        )


def table_chunk(row):
    f = dict(zip(FIELDS, row.pop("cells")))
    f["code"] = "".join(f["code"].split())
    raw = " | ".join(row["headers"]) + "\n" + " | ".join(f.values())
    return dict(
        row,
        raw=raw,
        fields=dict(f, **fees(f["fee"])),
        locator="Row " + f["number"],
        section="Summary list of programmes",
        code=f["code"],
    )


def extract(doc, data, archive):
    d = pdf.open(stream=data, filetype="pdf")
    if len(d) != doc["physical_pages"] or len(d) < 50:
        raise ValueError("Page count mismatch")
    stats = dict(extracted=0, empty=0, image_only=0, skipped=0, failed=0, rows=0, ocr=0)
    paragraphs = []
    tables = []
    heading = "Prospectus"
    notes = None
    for n, p in enumerate(d, 1):
        raw = p.get_text()
        blocks = p.get_text("blocks", sort=True)
        foot = "\n".join(
            b[4].strip()
            for b in blocks
            if b[1] > p.rect.height * 0.895 and "prospectus" in b[4].lower()
        )
        label = re.search(r"(?:^|\s)(\d{1,3})(?:\s|$)", foot)
        meta = dict(
            doc=doc["id"],
            page=n,
            edition=doc["edition"],
            footer=foot,
            printed=int(label[1]) if label else None,
            filename=doc["filename"],
            anomaly=bool(
                foot
                and re.search(r"July\s*2025", foot, re.I)
                and doc["edition"] == "2026-01"
            ),
        )
        textblocks = [
            b
            for b in blocks
            if b[4].strip()
            and not (b[1] > p.rect.height * 0.895 and "prospectus" in b[4].lower())
        ]
        state = (
            "extracted" if textblocks else ("image_only" if p.get_images() else "empty")
        )
        stats[state] += 1
        if state == "image_only":
            cache = DATA / "ocr" / (doc["sha256"] + "-" + str(n) + ".txt")
            if not cache.exists():
                img = p.get_pixmap(dpi=170).tobytes("png")
                result = subprocess.run(
                    ["tesseract", "stdin", "stdout", "-l", "eng"],
                    input=img,
                    capture_output=True,
                    timeout=45,
                    check=True,
                )
                save(cache, result.stdout)
            ocr = cache.read_text()
            if ocr.strip():
                stats["ocr"] += 1
                meta["ocr"] = True
                textblocks = [(0, 0, p.rect.width, p.rect.height, ocr)]

        archive.write(enc(dict(meta, raw=raw, blocks=blocks, state=state)) + b"\n")
        cutoff = p.rect.height
        if all(
            x in flat(raw)
            for x in ["Eligibility", "Code", "School", "Fee Structure", "Duration"]
        ):
            grid = list(cells(p))
            if grid and "Code" in grid[0][1][2]:
                hb, headers = grid[0]
                cutoff = hb[1] - 1
                if "SUMMARY LIST" in raw:
                    notes = {
                        "page": n,
                        "text": flat(
                            " ".join(
                                b[4] for b in textblocks if b[1] < cutoff and b[1] > 120
                            )
                        ),
                    }
                for box, values in grid[1:]:
                    if not any(values):
                        continue
                    if not values[0] and not values[2] and any(values[3:]) and tables:
                        prev = tables[-1]
                        prev["cells"] = [
                            flat(a + " " + b) for a, b in zip(prev["cells"], values)
                        ]
                        prev["continuation"] = {"page": n, "box": box, "cells": values}
                    elif values[2]:
                        tables.append(
                            dict(
                                meta,
                                headers=headers,
                                header_box=hb,
                                boxes=[box],
                                cells=values,
                                note=notes,
                            )
                        )
                heading = "Summary list of programmes"
        group = []
        idx = 0

        def flush():
            if group:
                paragraphs.append(
                    dict(
                        meta,
                        section=heading,
                        locator=f"Paragraph {idx}",
                        boxes=[list(b[:4]) for b in group],
                        raw="".join(b[4] for b in group),
                    )
                )
                group.clear()

        for b in textblocks:
            if b[1] >= cutoff:
                continue
            line = flat(b[4])
            is_head = re.match(r"^\d{1,2}(?:\.\d+){1,3}\s+[A-Za-z]", line) or (
                line.isupper() and 9 < len(line) < 85 and len(line.split()) > 2
            )
            if is_head or (
                group
                and sum(len(x[4]) for x in group) + len(line) > 560
                and not re.match(
                    r"(?i)(?:except|unless|provided|however|but |note|\*)", line
                )
            ):
                flush()
                idx += 1
            if is_head:
                heading = line[:88]
            group.append(b)
        flush()
        # Native headings and footers can hide an otherwise scanned notice.
        if (doc["edition"], n) in {("2026-01", 395), ("2025-07", 441)}:
            box = list(max(p.get_image_info(), key=lambda i: i["height"])["bbox"])
            cache = DATA / "ocr" / (doc["sha256"] + "-" + str(n) + "-notice.txt")
            if not cache.exists():
                img = p.get_pixmap(clip=pdf.Rect(box), dpi=260)
                save(
                    cache,
                    subprocess.run(
                        ["tesseract", "stdin", "stdout", "--psm", "6", "-l", "eng"],
                        input=img.tobytes("png"),
                        capture_output=True,
                        timeout=45,
                        check=True,
                    ).stdout,
                )
            scan = cache.read_text().strip()
            if len(scan) < 500:
                raise ValueError("Incomplete OCR notice")
            stats["ocr"] += 1
            paragraphs.append(
                dict(
                    meta,
                    ocr=True,
                    section=flat(raw.splitlines()[0])[:80] + " | Notification",
                    locator="Scanned notice",
                    boxes=[box],
                    raw=scan,
                )
            )
    stats["rows"] = len(tables)
    return [
        c for row in paragraphs + [table_chunk(t) for t in tables] for c in chunks(row)
    ], stats


def ingest():
    IDX.mkdir(exist_ok=True, parents=True)
    docs = inventory()
    failures = []
    for doc in docs:
        try:
            verified(doc)
        except (OSError, ValueError) as e:
            failures.append(str(e))
    if failures:
        save(DATA / "quarantine.json", failures)
        raise ValueError(failures)
    records = []
    report = {}
    with (IDX / "pages.jsonl").open("wb") as archive:
        for doc in docs:
            records_part, stats = extract(doc, verified(doc), archive)
            report[doc["id"]] = dict(stats, imported=now(), source_url=None, **doc)
            records += records_part
            print(doc["id"], stats, flush=True)
    assert len(set(x["id"] for x in records)) == len(records)
    snapshot = sha([FORMAT, REV, docs, sha(enc(records))])
    for c in records:
        c["snapshot"] = snapshot
    save(IDX / "clean.json", records)
    save(
        IDX / "report.json",
        dict(snapshot=snapshot, documents=report, chunks=len(records)),
    )
    print("Snapshot", snapshot, len(records))


if __name__ == "__main__":
    ingest()
