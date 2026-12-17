"""Render the original regions and compare two new OCR passes. No signing or index writes."""

import os
import re
from concurrent.futures import ThreadPoolExecutor

import pymupdf as pdf

from backend.common import DATA, ROOT, inventory, read, save, sha, verified
from scripts.quality import numeric

BASE = ROOT / "private/v22/scans"


def facts(text):
    return dict(
        numbers=dict(numeric(text)),
        money=re.findall(r"(?:INR|Rs\.?|₹)\s*[\d.,]+", text, re.I),
        dates=re.findall(
            r"\b\d{1,2}[-./ ](?:[a-zA-Z]{3,9}|\d\d?)[-./ ,]+\d{2,4}\b|\b20\d\d(?:-\d\d)?\b",
            text,
        ),
        percent=re.findall(r"[\d.,]+\s*(?:%|per\s*cent)", text, re.I),
        negatives=re.findall(
            r"\b(?:not|never|no|neither|without|except|non)\b", text, re.I
        ),
    )


def run():
    os.umask(0o077)
    os.environ["OMP_THREAD_LIMIT"] = "1"
    BASE.mkdir(exist_ok=True, parents=True)
    items = []
    for doc in inventory():
        with pdf.open(stream=verified(doc), filetype="pdf") as pages:
            for name, r in sorted(
                read(DATA / "quality/report.json").items(), key=lambda x: x[1]["page"]
            ):
                if r["edition"] != doc["edition"]:
                    continue
                p = pages[r["page"] - 1]
                notice = "notice" in name
                box = pdf.Rect(
                    max(p.get_image_info(), key=lambda x: x["height"])["bbox"]
                    if notice
                    else p.rect
                )
                key = f"{doc['edition']}-{r['page']}"
                cache = DATA / "ocr" / name
                if sha(cache.read_bytes()) != r["digest"]:
                    raise ValueError("Changed cached OCR")
                orig = cache.read_text()
                pix = p.get_pixmap(clip=box, dpi=300, colorspace=pdf.csGRAY)
                pix.save(BASE / (key + ".png"))
                img = sha(pix.samples)
                prev = read(DATA / "quality" / (name + ".json"))["passes"]
                record = dict(
                    **r,
                    key=key,
                    filename=doc["filename"],
                    image_sha=img,
                    coordinates=list(box),
                    original=orig,
                    native=p.get_text(clip=box),
                    original_tokens=facts(orig),
                    alternatives=[
                        dict(
                            dpi=x["dpi"],
                            confidence=x["confidence"],
                            text=x["text"],
                            **facts(x["text"]),
                        )
                        for x in prev
                    ],
                )
                items.append(record)
                p.get_pixmap(clip=box, matrix=pdf.Matrix(0.7, 0.7)).save(
                    BASE / (key + "-thumb.png")
                )
    save(BASE / "originals.json", items)
    # PyMuPDF page rendering stays single threaded. Parallel workers only run tesseract on separate images.
    import csv
    import io
    import subprocess

    def compare(r):
        key = r["key"]
        for dpi in (300, 400):
            dest = BASE / (key + f"-{dpi}.json")
            if not dest.exists():
                path = (
                    BASE / (key + ".png") if dpi == 300 else BASE / (key + "-400.png")
                )
                psm = 6 if dpi == 400 else 3
                result = subprocess.run(
                    [
                        "tesseract",
                        str(path),
                        "stdout",
                        "-l",
                        "eng",
                        "--psm",
                        str(psm),
                        "tsv",
                    ],
                    check=True,
                    timeout=120,
                    capture_output=True,
                )
                words = [
                    x
                    for x in csv.DictReader(
                        io.StringIO(result.stdout.decode()),
                        delimiter="\t",
                        quoting=csv.QUOTE_NONE,
                    )
                    if x["text"].strip()
                ]
                text = " ".join(w["text"] for w in words)
                save(
                    dest,
                    dict(
                        dpi=dpi,
                        psm=psm,
                        text=text,
                        confidence=round(
                            sum(float(w["conf"]) for w in words) / max(1, len(words)), 2
                        ),
                        **facts(text),
                    ),
                )
            r["alternatives"].append(read(dest))
        print(key, flush=True)

    for doc in inventory():
        with pdf.open(stream=verified(doc), filetype="pdf") as pages:
            for r in items:
                if r["edition"] != doc["edition"]:
                    continue
                pix = pages[r["page"] - 1].get_pixmap(
                    clip=pdf.Rect(r["coordinates"]), dpi=400, colorspace=pdf.csGRAY
                )
                pix.gamma_with(0.85)
                pix.save(BASE / (r["key"] + "-400.png"))
    with ThreadPoolExecutor(3) as workers:
        list(workers.map(compare, items))
    save(BASE / "passes.json", items)


if __name__ == "__main__":
    run()
