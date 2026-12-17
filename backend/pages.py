import threading

import pymupdf as pdf

from .common import inventory, verified

LOCK = threading.Lock()


def render(r, part="main"):
    doc = next((d for d in inventory() if d["id"] == r["doc"]), None)
    if not doc:
        raise ValueError("Local text only")
    page = r["page"]
    boxes = r["boxes"]
    if part == "note" and r.get("note"):
        page = r["note"]["page"]
        boxes = []
    elif part == "continuation" and r.get("continuation"):
        page = r["continuation"]["page"]
        boxes = [r["continuation"]["box"]]
    if not 1 <= page <= doc["physical_pages"]:
        raise ValueError("Page out of bounds")
    with LOCK, pdf.open(stream=verified(doc), filetype="pdf") as d:
        p = d[page - 1]
        for box in boxes:
            p.draw_rect(
                pdf.Rect(box),
                color=(0.78, 0.43, 0.04),
                fill=(1, 0.8, 0.12),
                width=0.8,
                fill_opacity=0.25,
            )
        if part in ("header", "row"):
            if not r.get("header_box"):
                raise ValueError("No table row")
            clip = pdf.Rect(r["header_box"] if part == "header" else boxes[0])
            return p.get_pixmap(
                clip=clip + (-1, -1, 1, 1), matrix=pdf.Matrix(3, 3)
            ).tobytes("png")
        for zoom in (2.5, 2.0, 1.5, 1.0):
            output = p.get_pixmap(matrix=pdf.Matrix(zoom, zoom)).tobytes("png")
            if len(output) < 4_300_000:
                return output
        raise ValueError("Preview too large")


def passage(r):
    from .common import FIXTURE, fixture, sha
    from .display import unsafe

    if r["doc"] != FIXTURE[:24] or unsafe(r["raw"]):
        raise ValueError("Restricted excerpt")
    with LOCK, pdf.open(stream=fixture(), filetype="pdf") as d:
        page = d[r["page"] - 1]
        box = pdf.Rect(r["boxes"][0])
        clipped = " ".join(page.get_text(clip=box).split()).replace(
            "Term- End", "Term-End"
        )
        if sha(clipped.encode()) != r["digest"]:
            raise ValueError("Excerpt location mismatch")
        return page.get_pixmap(clip=box, matrix=pdf.Matrix(4, 4)).tobytes("png")
