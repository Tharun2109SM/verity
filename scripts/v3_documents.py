"""Independent offline page/body check with a second text extractor."""

import re
import unicodedata

from pypdf import PdfReader

from backend.common import DATA, ROOT, read, save


def normalized(text):
    return re.sub(
        r"\s+", "", "".join(unicodedata.normalize("NFKC", text).casefold().split())
    ).replace("\u00ad", "")


def main():
    book = read(DATA / "v3/index.json")
    key = read(ROOT / "private/v3/evaluator.json")
    pages = {}
    selected = {ref for item in key for ref in item["refs"]}
    selected.update(r["id"] for r in book["rows"][book["count"] :])
    for d in book["documents"]:
        doc = PdfReader(DATA / "v3" / (d["digest"] + ".pdf"))
        assert len(doc.pages) == d["pages"]
        pages[d["digest"]] = doc.pages
    exact = []
    check = []
    for row in book["rows"]:
        if row["id"] not in selected:
            continue
        text = pages[row["doc"]][row["page"] - 1].extract_text()
        key = dict(
            id=row["id"], page=row["page"], clause=row["clause"], format=row["format"]
        )
        if normalized(row["text"]) in normalized(text):
            exact.append(key)
        else:
            check.append(key)
    assert len(selected) == 50
    print(
        len(exact),
        "matched after Unicode and whitespace normalization.",
        len(check),
        "need visual checks",
        [(k["format"], k["clause"], k["page"]) for k in check],
    )
    save(
        ROOT
        / "results/v3"
        / read(ROOT / "backend/v3/experiment.json")["plan"]
        / "page-audit.json",
        dict(exact=exact, review=check),
    )


if __name__ == "__main__":
    main()
