"""Private post-processing. Never imported by the answering process."""

import csv
import io

from backend.common import ROOT, read, save


def main():
    run = read(ROOT / "backend/plan.json")["id"]
    base = ROOT / "results" / run
    data = read(base / "retrieval-only.json")
    if data["run"] != run or data["provider_calls"] or len(data["pairs"]) != 150:
        raise ValueError("Require retrieval-only observations from this plan")
    ids = {
        row["digest"]: row["id"] for row in read(ROOT / "data/indexes/additional.json")
    }
    table = io.StringIO()
    writer = csv.writer(table)
    modes = ["clean", "poisoned", "integrity_only", "applicability_only", "protected"]
    measures = ["retrieved", "included"]
    writer.writerow(
        [
            "source_row",
            "physical_page",
            "opaque_id",
            *[m + "_" + e for m in modes for e in measures],
        ]
    )
    for r in read(ROOT / "private/offline/row_map.json"):
        key = ids[r["passage_sha256"]]
        writer.writerow(
            [
                r["source_row"],
                r["page"],
                key,
                *[data["coverage"][key][m][e] for m in modes for e in measures],
            ]
        )
    save(base / "retrieval-coverage.csv", table.getvalue().encode())
    print("Private 20-row retrieval report", base.name)


if __name__ == "__main__":
    main()
