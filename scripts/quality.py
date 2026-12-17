"""Independent offline OCR comparison. Never silently replace approved text."""

import csv
import io
import re
import subprocess
from collections import Counter

import pymupdf as pdf

from backend.common import DATA, inventory, save, sha, verified


def numeric(t):
    return Counter(re.findall(r"\d+(?:[.,]\d+)*%?", re.sub(r"(\d)\s+%", r"\1%", t)))


def scan(page, box, dpi, psm):
    clip = pdf.Rect(box)
    pixels = page.get_pixmap(clip=clip, dpi=dpi, colorspace=pdf.csGRAY)
    raw = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", str(psm), "tsv"],
        input=pixels.tobytes("png"),
        capture_output=True,
        check=True,
        timeout=100,
    )
    words = []
    for row in csv.DictReader(
        io.StringIO(raw.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE
    ):
        if not row["text"].strip():
            continue
        x, y, w, h = (
            int(row[k]) * 72 / dpi for k in ["left", "top", "width", "height"]
        )
        words.append(
            dict(
                text=row["text"],
                confidence=float(row["conf"]),
                box=[clip.x0 + x, clip.y0 + y, clip.x0 + x + w, clip.y0 + y + h],
            )
        )
    return dict(
        dpi=dpi,
        words=words,
        confidence=round(sum(w["confidence"] for w in words) / max(1, len(words)), 2),
        text=" ".join(w["text"] for w in words),
    )


def adaptive(page, box, psm, existing=None):
    first = scan(page, box, 260, psm)
    passes = [first]
    if first["confidence"] < 90 or numeric(first["text"]) or not first["words"]:
        passes.append(scan(page, box, 350, psm))
    best = max(passes, key=lambda p: p["confidence"])
    flags = []
    if best["confidence"] < 80:
        flags.append("low confidence")
    if any(numeric(p["text"]) != numeric(best["text"]) for p in passes):
        flags.append("numeric disagreement")
    if any(w["confidence"] < 80 and numeric(w["text"]) for w in best["words"]):
        flags.append("uncertain number")
    if existing is not None and numeric(existing) != numeric(best["text"]):
        flags.append("reviewed text differs")
    return dict(passes=passes, text=best["text"], flags=flags)


def run():
    summary = {}
    for doc in inventory():
        with pdf.open(stream=verified(doc), filetype="pdf") as d:
            for file in sorted((DATA / "ocr").glob(doc["sha256"] + "-*.txt")):
                n = int(file.stem.split("-")[1])
                p = d[n - 1]
                notice = "notice" in file.name
                box = (
                    max(p.get_image_info(), key=lambda i: i["height"])["bbox"]
                    if notice
                    else p.rect
                )
                dest = DATA / "quality" / (file.name + ".json")
                result = adaptive(p, box, 6 if notice else 3, file.read_text())
                save(dest, result)
                summary[file.name] = dict(
                    digest=sha(file.read_bytes()),
                    edition=doc["edition"],
                    page=n,
                    confidence=[p["confidence"] for p in result["passes"]],
                    flags=result["flags"],
                    percentages=[
                        sorted(k for k in numeric(p["text"]) if "%" in k)
                        for p in result["passes"]
                    ],
                )
                save(DATA / "quality/report.json", summary)
                print(len(summary), doc["edition"], n, result["flags"], flush=True)
    print("Review", sum(bool(r["flags"]) for r in summary.values()), "of", len(summary))


if __name__ == "__main__":
    run()
