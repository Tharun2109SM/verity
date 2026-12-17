import json

import pymupdf
import pytest

from backend.common import IDX, inventory, read, verified
from backend.ingest import length
from backend.pages import render
from backend.search import scope


@pytest.mark.parametrize("doc", inventory(), ids=lambda d: d["edition"])
def test_original(doc):
    with pymupdf.open(stream=verified(doc), filetype="pdf") as f:
        assert len(f) == doc["physical_pages"] >= 50
        assert f[0].get_pixmap().width > 500


def test_all_pages_and_token_budget(engine):
    docs = read(IDX / "report.json")["documents"]
    pages = [
        json.loads(line) for line in (IDX / "pages.jsonl").read_bytes().splitlines()
    ]
    assert len(pages) == 1329 and len({(p["doc"], p["page"]) for p in pages}) == 1329
    assert all(
        d["skipped"] == d["failed"] == 0
        and d["extracted"] + d["image_only"] + d["empty"] == d["physical_pages"]
        for d in docs.values()
    )
    assert max(length(r["text"]) for r in engine.index["mixed"].rows) <= 256


@pytest.mark.parametrize(
    "ed,page,code,annual,total",
    [
        ("2025-01", 28, "MAPC", 10000, 20000),
        ("2025-01", 28, "MAEC", 9200, 18400),
        ("2025-07", 29, "MAPC", 10500, 21000),
        ("2025-07", 29, "MAEC", 9500, 19000),
        ("2026-01", 29, "MAPC", 10500, 21000),
        ("2026-01", 29, "MAEC", 9500, 19000),
    ],
)
def test_column_isolation(engine, ed, page, code, annual, total):
    (row,) = [
        x
        for x in engine.index["clean"].rows
        if x["edition"] == ed and x.get("code") == code
    ]
    assert row["page"] == row["printed"] == page
    assert row["locator"] == ("Row 13" if code == "MAPC" else "Row 14")
    assert (row["fields"]["annual"], row["fields"]["total"]) == (annual, total)
    assert row["fields"]["session"] == "January & July" and "*" in row["fields"]["fee"]
    assert "Registration fee" in row["note"]["text"]
    if ed == "2026-01":
        assert row["anomaly"] and "July 2025" in row["footer"]


def test_preview_is_real_and_highlighted(engine):
    c = next(
        x
        for x in engine.index["clean"].rows
        if x.get("code") == "MAPC" and x["edition"] == "2026-01"
    )
    pix = pymupdf.Pixmap(render(c))
    with pymupdf.open(stream=verified(inventory()[2]), filetype="pdf") as doc:
        page = doc[28].get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5))
        assert pix.width == page.width and pix.height == page.height
        assert pix.pixel(300, 760) != page.pixel(300, 760)
        assert pix.pixel(300, 740) == page.pixel(300, 740)
    with pytest.raises(ValueError):
        render(dict(c, page=-1))


def test_foreign_edition():
    with pytest.raises(ValueError):
        scope("January 2026 programme fees", "2025-07")
    with pytest.raises(ValueError):
        scope("July 2026 fee")
    assert scope("January 2025 annual fee") == "2025-01"
