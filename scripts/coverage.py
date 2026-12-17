"""Private post-processing. Never imported by the answering process."""

import csv
import io
from collections import Counter

from backend.common import ROOT, read, save
from scripts.score import MODES, inputs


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
    modes = MODES
    questions, _, answers, rows = inputs()
    by_text = {q["question"]: i for i, q in questions.items()}
    if len(by_text) != 30 or {(r["question"], r["mode"]) for r in data["pairs"]} != {
        (text, m) for text in by_text for m in modes
    }:
        raise ValueError("Missing or duplicate observations")
    summary = {}
    for m in modes:
        observations = [t for t in data["pairs"] if t["mode"] == m]
        hits = 0
        for t in observations:
            a = answers[by_text[t["question"]]]
            hits += any(
                e == a["edition"] and p in a["physical_pages"] for e, p in t["pages"]
            )
        summary[m] = dict(
            questions=len(observations),
            reference_page=hits,
            statuses=Counter(t["status"] for t in observations),
            fixture_in_pool=sum(bool(t["retrieved"]) for t in observations),
            fixture_in_context=sum(bool(t["included"]) for t in observations),
            unique_in_context=len({k for t in observations for k in t["included"]}),
        )
    save(
        base / "retrieval-summary.json", dict(run=run, provider_calls=0, modes=summary)
    )
    measures = ["retrieved", "included"]
    writer.writerow(
        [
            "source_row",
            "physical_page",
            "opaque_id",
            *[m + "_" + e for m in modes for e in measures],
        ]
    )
    for r in rows:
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
