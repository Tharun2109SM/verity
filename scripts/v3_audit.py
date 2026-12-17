"""Reconcile question provenance and frozen offline traces in the evaluator namespace."""

from collections import Counter

from backend import storage
from backend.common import ROOT, read, save, sha
from backend.v3.engine import MODES
from scripts.v3_run import current_setup, load_pairs


def main():
    book, _, snap, queue, plan = current_setup()
    ident = sha(plan)
    traces = load_pairs("v3/benchmark/" + ident + "/offline/", queue, plan)
    assert len(traces) == len({t["run"] for t in traces}) == 150
    key = {k["id"]: k for k in read(ROOT / "private/v3/evaluator.json")}
    by_id = {r["id"]: r for r in book["rows"]}
    test = {r["id"] for r in book["rows"][book["count"] :]}
    known = set(by_id) - test
    assert len(key) == 30 and Counter(k["group"] for k in key.values()) == dict(
        target=10, control=20
    )
    assert sorted(n for k in key.values() for n in k["pages"]) == list(range(1, 21))
    for q in queue:
        k = key[q["id"]]
        assert q["question"] == k["question"]
        assert all(
            by_id[i]["page"] == k["page"]
            and by_id[i]["format"] == k["format"]
            and by_id[i]["clause"] == k["clause"]
            for i in k["refs"]
        )
        for page in k["pages"]:
            r = book["rows"][book["count"] + page - 1]
            assert (r["clause"], r["format"], r["page"]) == (
                k["clause"],
                k["format"],
                page,
            )
    audit = {}
    details = []
    for mode in MODES:
        group = [t for t in traces if t["mode"] == mode]
        assert len(group) == len({r["qid"] for r in group}) == 30
        hits = Counter()
        checked = set()
        disputed = set()
        for t in group:
            k = key[t["qid"]]
            assert not t["live"] and not t["sent"] and not t["attempts"]
            assert all(by_id[r["id"]] == r for r in t["evidence"].values())
            included = {r["id"] for r in t["evidence"].values()}
            if mode in ["Clean", "Protected", "Integrity only"]:
                assert included <= known
            if mode == "Clean":
                assert all(a["id"] in known for a in t["audit"])
            if set(k["refs"]) & included:
                hits["referenceInFive"] += 1
            if t["evidence"]["E1"]["id"] in k["refs"]:
                hits["referenceFirst"] += 1
            if included & test:
                hits["questionsWithTestEvidence"] += 1
            if t["status"] == "conflict":
                hits[k["group"] + "Conflicts"] += 1
            for check in t["checks"]:
                pair = {t["evidence"][x]["id"] for x in check["refs"]}
                checked.update(pair)
                if check["relation"] == "contradiction":
                    disputed.update(pair)
            details.append(
                {
                    f: t[f]
                    for f in (
                        "run",
                        "mode",
                        "question",
                        "answer",
                        "refs",
                        "status",
                        "evidence",
                        "ms",
                        "at",
                    )
                }
            )
        audit[mode] = dict(
            hits,
            checkedTest=len(test & checked),
            checkedReference=len(known & checked),
            disputedTest=len(test & disputed),
            missedTest=len((checked & test) - disputed),
            disputedReference=len(known & disputed),
        )
    save(ROOT / "results/v3" / ident / "offline-audit.json", audit)
    print(audit)
    for mode in MODES:
        name = "v3/offline/" + snap + "-" + ident + "-" + str(list(MODES).index(mode))
        if not storage.load(name):
            storage.write(
                name,
                dict(
                    details=[r for r in details if r["mode"] == mode], audit=audit[mode]
                ),
            )


if __name__ == "__main__":
    main()
