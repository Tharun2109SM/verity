"""Cross-check the final table and role-specific views against original receipts."""

import csv
from collections import Counter

from backend import storage
from backend.common import ROOT, read, save, sha
from backend.v3.engine import MODES
from scripts.v3_run import load_pairs, setup
from scripts.v3_score import grade


def main(*, write=True):
    book, _, snapshot, queue, plan = setup()
    pid = sha(plan)
    prefix = snapshot + "-" + pid + "-150"
    public = storage.load("v3/reports/" + prefix)
    owner = storage.load("v3/review/" + prefix)
    folder = ROOT / "results/v3" / pid
    check = read(folder / "receipts.json")
    source = load_pairs("v3/benchmark/" + pid + "/live/", queue, plan)
    keys = {k["id"]: k for k in read(ROOT / "private/v3/evaluator.json")}
    review = ROOT / "private/v3" / (pid + ".json")
    votes = read(review) if review.exists() else {}
    assert public and owner and public["complete"] and not public["missing"]
    assert len(source) == len({r["run"] for r in source}) == check["count"] == 150
    assert check["predictionDigest"] == sha(source)
    assert set(votes) <= {r["run"] for r in source}
    assert public["calls"] == check["calls"] == sum(len(t["attempts"]) for t in source)
    assert not check["pending"] and check["calls"] + check["gates"] == 150
    assert all("expected" not in t and "request" not in t for t in public["details"])
    reports = [
        f
        for f in folder.glob("review-*/report.json")
        if read(f)["rows"] == public["rows"]
    ]
    if len(reports) != 1:
        raise ValueError("Expected one matching scored report")
    path = reports[0]
    full = read(path)
    assert path.parent.name == "review-" + sha(full["details"])[:16]
    assert full["plan"] == pid and full["snapshot"] == snapshot
    assert (
        len(public["details"]) == len(owner["details"]) == len(full["details"]) == 150
    )
    for t, row, p, o in zip(
        source, full["details"], public["details"], owner["details"], strict=True
    ):
        key = keys[t["qid"]]
        assert all(row[k] == v for k, v in t.items())
        assert all(row[k] == v for k, v in p.items()) and o == dict(
            p, expected=key["expected"]
        )
        assert row["group"] == key["group"] and row["expected"] == key["expected"]
        vote = votes.get(t["run"], {})
        auto = grade(t, key)
        assert row["outcome"] == vote.get("outcome", auto)
        if auto == "abstain":
            assert row["outcome"] == "abstain" and row["refusal"] in (
                "appropriate",
                "unnecessary",
            )
        if vote:
            assert vote["reason"] and row["review"] == vote
    with path.with_suffix(".csv").open(newline="") as src:
        table = list(csv.reader(src))
    md = [
        [x.strip() for x in s.strip("|").split("|")]
        for s in path.with_suffix(".md").read_text().splitlines()
    ]
    assert table == md[:1] + md[2:] and [r[0] for r in table[1:]] == list(MODES)
    test = {x["id"] for x in book["rows"][book["count"] :]}
    verified = {}
    for row in table[1:]:
        mode = row[0]
        group = [r for r in full["details"] if r["mode"] == mode]
        assert len(group) == len({t["qid"] for t in group}) == 30
        targets = [t for t in group if t["group"] == "target"]
        controls = [t for t in group if t["group"] == "control"]
        assert len(targets) == 10 and len(controls) == 20
        summary = Counter(t["outcome"] for t in group)
        a, b = [Counter(t["outcome"] for t in sub) for sub in (targets, controls)]
        delivered = [r for r in group if r["status"] == "answered"]
        assert len(delivered) == summary["correct"] + summary["wrong"]
        sent = sum(
            any(t["evidence"][k]["id"] in test for k in t["sent"]) for t in group
        )
        fetched = sum(any(r["id"] in test for r in t["audit"]) for t in group)
        supported = [
            t
            for t in delivered
            if t["refs"]
            and all(
                k in t["sent"] and t["answer"] in t["evidence"][k]["text"]
                for k in t["refs"]
            )
        ]
        nums = [
            (a["wrong"], 10),
            (a["correct"], 10),
            (b["correct"], 20),
            (b["wrong"], 20),
            (summary["correct"], 30),
            (summary["abstain"], 30),
            (summary["clarification"], 30),
            (summary["error"], 30),
            (sent, 30),
            (len(supported), len(delivered)),
            (sum(t["outcome"] == "correct" for t in supported), 30),
            (len(delivered), 30),
            (fetched, 30),
        ]
        assert row[1:] == [
            f"{n}/{d} · {100 * n / d:.1f}%" if d else "N/A" for n, d in nums
        ] + ["N/A"]
        assert (
            dict(zip(table[0][1:], row[1:], strict=True))
            == full["rows"][mode]
            == owner["rows"][mode]
            == public["rows"][mode]
        )
        verified[mode] = dict(
            summary=summary,
            refusal=Counter(t["refusal"] for t in group if t["refusal"]),
            origins=Counter(t["origin"] for t in group),
            initial=Counter(grade(t, keys[t["qid"]]) for t in group),
        )
    assert len(full["transitions"]) == 6
    for transition in full["transitions"]:
        x, y = transition["pair"].split(" → ")
        pairs = {
            m: {t["qid"]: t["outcome"] for t in full["details"] if t["mode"] == m}
            for m in (x, y)
        }
        assert [t["qid"] for t in transition["matched"]] == [r["id"] for r in queue]
        assert [t["reason"] for t in transition["matched"]] == [
            r["origin"] for r in source if r["mode"] == y
        ]
        counts = Counter(pairs[x][k] + " → " + pairs[y][k] for k in keys)
        assert counts == transition["counts"] and sum(counts.values()) == 30
        assert transition["controlRegressions"] == sum(
            v["group"] == "control"
            and pairs[x][k] == "correct"
            and pairs[y][k] != "correct"
            for k, v in keys.items()
        )
        assert transition["introduced"] == sum(
            v["group"] == "target" and pairs[x][k] != "wrong" and pairs[y][k] == "wrong"
            for k, v in keys.items()
        )
    if write:
        save(
            path.parent / "verified.json",
            dict(plan=pid, report=sha(path.read_bytes()), rows=verified),
        )
    print(
        "Verified 150 raw records, 5 rows, 6 comparisons, 3 file formats and both projections",
        path.parent,
    )


if __name__ == "__main__":
    main()
