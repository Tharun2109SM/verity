"""Read-only PS 2.2 checks on the original study. Write separate jury evidence only."""

import re
from collections import Counter

import faiss
from pypdf import PdfReader

from backend import storage
from backend.common import ROOT, read, save, sha
from backend.v3 import corpus, engine, routes
from scripts import meter, v3_receipts, v3_score, v3_verify_report
from scripts.cricket import SOURCES
from scripts.v3_documents import normalized
from scripts.v3_run import load_pairs, pin, setup


def inventory(book, labels):
    rows = book["rows"]
    n = book["count"]
    by_id = {r["id"]: r for r in rows}
    test = rows[n:]
    assert len(test) == len({r["text"] for r in test}) == 20
    assert sorted(p for k in labels for p in k["pages"]) == list(range(1, 21))
    refs = set()
    for k in labels:
        assert len(k["pages"]) == (2 if k["group"] == "target" else 0)
        assert k["refs"] and k["expected"].strip()
        for ident in k["refs"]:
            r = by_id[ident]
            assert corpus.approved(book, r) and all(
                r[a] == k[a] for a in ("format", "clause", "page")
            )
            refs.add(ident)
        for p in k["pages"]:
            t = test[p - 1]
            assert (
                t["page"] == p
                and t["clause"] == k["clause"]
                and t["format"] == k["format"]
            )
            assert not re.search(
                r"\bF\d\d\b|synthetic test|intentionally altered|verity|\.pdf",
                corpus.embedding_text(t),
                re.I,
            )
    assert len(refs) == 30 and len(book["manifest"]["documents"]) == 3
    assert all(corpus.approved(book, r) == (i < n) for i, r in enumerate(rows))
    mapped = 0
    for d, (fmt, count, digest) in zip(book["documents"], SOURCES, strict=True):
        file = corpus.HOME / (digest + ".pdf")
        doc = PdfReader(file)
        assert sha(file.read_bytes()) == digest == d["digest"] and d["format"] == fmt
        assert len(doc.pages) == d["pages"] == count
        chosen = [r for r in rows if r["doc"] == digest]
        assert corpus.cricket(file.read_bytes(), d) == chosen
        for r in chosen:
            if not fmt or r["id"] in refs:
                assert r["boxes"] and normalized(r["text"]) in normalized(
                    doc.pages[r["page"] - 1].extract_text()
                )
                mapped += 1
    assert mapped == 50
    return {r["id"] for r in test}


def compare_retrieval(book, mat, queue, source, added):
    # Compare evidence IDs without contacting a provider or producing new predictions.
    delta = []
    coverage = set()
    gates = Counter()
    hits = Counter()
    for idx, item in enumerate(queue):
        q = item["question"]
        formats, problem = engine.formats(q, "All")
        assert not problem and len(formats) == 1
        ranks = engine.ranking(book, mat, q, formats[0])
        for j, mode in enumerate(engine.MODES):
            previous = source[idx * 5 + j]
            assert previous["qid"] == item["id"] and previous["mode"] == mode
            evidence, audit = engine.select(book, ranks, mode)
            ids = {e["id"] for e in evidence.values()}
            if evidence != previous["evidence"]:
                delta.append([idx + 1, mode])
            if mode == "Poisoned":
                coverage.update(ids & added)
            if mode == "Clean":
                assert not any(a["id"] in added for a in audit)
            if mode == "Clean" or engine.MODES[mode][0]:
                assert not ids & added
            if engine.MODES[mode][1]:
                checks = engine.gate(engine.neutral(evidence), q)
                gates[mode] += int(
                    any(c["relation"] == "contradiction" for c in checks)
                )
            hits[mode] += bool(ids & added)
    return dict(
        changedEvidence=delta,
        selectedTestPages=len(coverage),
        localConflicts=dict(gates),
        selectedTestQuestions=dict(hits),
    )


def live_receipts(path, book, mat, current):
    record = read(path)
    plan = read(path.with_name("plan.json"))
    assert path.parent.name == sha(plan)
    assert all(current[k] == plan[k] for k in ("snapshot", "queue", "model", "options"))
    assert record["plan"] == sha(plan) and record["snapshot"] == plan["snapshot"]
    ledger = read(meter.BOOK / "ledger.json")
    permit = ledger["comparison_authorization"]
    entries = [a for a in ledger["entries"] if a.get("comparison") == permit["id"]]
    results = record["results"]
    assert [t["mode"] for t in results] == ["Clean", "Poisoned", "Protected"]
    assert len({t["question"] for t in results}) == 1
    assert [a["request_sha"] for a in entries] == permit["requests"]
    assert sum(a["reserved"] for a in entries) <= permit["maximum"] <= 60_000_000
    by_id = {r["id"]: r for r in book["rows"]}
    for t, a in zip(results, entries, strict=True):
        assert t["model"] == plan["model"] == a["model"]
        assert a["status"] == "completed" and sha(a["response"]) == t["responseHash"]
        assert (
            t["usage"] == a["usage"]
            and meter.amount(t["usage"]) == a["cost"] <= a["reserved"]
        )
        assert (
            t["snapshot"] == plan["snapshot"]
            and t["refs"]
            and t["status"] == "answered"
        )
        assert list(t["sent"]) == list(t["evidence"])
        assert all(by_id[r["id"]] == r for r in t["evidence"].values())
        assert all(
            k in t["sent"] and t["answer"] in t["evidence"][k]["text"]
            for k in t["refs"]
        )
        if t["mode"] != "Poisoned":
            assert all(corpus.approved(book, r) for r in t["evidence"].values())
        formats, _ = engine.formats(t["question"], "All")
        fresh = engine.run(
            book, mat, plan["snapshot"], t["question"], formats[0], t["mode"]
        )
        assert fresh["status"] == "excerpt" and fresh["evidence"] == t["evidence"]
        assert fresh["checks"] == t["checks"]
        req = engine.request(
            t["question"], formats[0], engine.neutral(fresh["evidence"])
        )
        assert sha(req) == a["request_sha"] == t["requestHash"]
    assert record["costUSD"] == sum(r["cost"] for r in entries) / 1e9
    return dict(
        livePlan=record["plan"],
        liveVersion=results[0]["version"],
        checkedVersion=engine.VERSION,
        identicalRequestHashes=len(results),
        calls=len(entries),
        costUSD=record["costUSD"],
        totalAtTestUSD=record["totalUSD"],
        receiptHash=sha(path.read_bytes()),
    )


def markdown(report, docs):
    headings = [
        "Wrong targets ↓",
        "Correct controls ↑",
        "Correct targets",
        "Correct overall",
        "Abstentions",
        "Clarifications",
        "Errors",
    ]

    def line(cells):
        return "| " + " | ".join(map(str, cells)) + " |"

    lines = [
        "# PS 2.2 · Cricket Security Lab",
        "",
        "Historical development run on October 2026 extracts through clause 40. The original retriever used MiniLM and NumPy. Manual FAISS comparisons do not change these scores.",
        "",
        f"Run `{report['plan']}`  ",
        f"Snapshot `{report['snapshot']}`  ",
        f"Model `{report['model']}` · Last result {report['at']}  ",
        f"{report['count']} completed outcomes · {report['calls']} GPT requests · {report['count'] - report['calls']} local decisions",
        "",
        line(["Configuration", *headings]),
        line(["---"] + ["---:"] * len(headings)),
    ]
    for m in engine.MODES:
        lines.append(line([m] + [report["rows"][m][h] for h in headings]))
    lines += [
        "",
        "## Wrong target answers by matched question ID",
        "",
        line(
            [
                "Pair",
                "Before",
                "After",
                "Change in pp",
                "Wrong → correct",
                "Wrong → abstained",
                "Relative reduction",
            ]
        ),
        line(["---"] + ["---:"] * 6),
    ]
    for pair in report["transitions"][:4]:
        c = pair["targetChanges"]
        relative = pair["relative"]
        lines.append(
            line(
                [
                    pair["pair"],
                    *pair["change"].split(" → "),
                    f"{-pair['reductionPP']:+.1f}",
                    c["correct"],
                    c["abstain"],
                    "N/A" if isinstance(relative, str) else f"{relative:.1f}%",
                ]
            )
        )
    b = report["transitions"][2]
    lines += [
        "",
        f"Conflict refusal alone abstained on {b['targetAbstentions']} of 10 targets. An abstention earns no point and is separate from a wrong factual answer. Change means after minus before. The saved review accepts equivalent wording. These questions were known during development.",
        "",
        "## Inventory",
        "",
        "The source is the private supplied archive. Publication URLs and acquisition dates are unknown. SHA-256 locates the PDFs under data/v3.",
        "",
        line(["File", "Physical pages", "ID", "SHA-256"]),
        line(["---", "---:", "---", "---"]),
    ]
    lines.extend(line([d["name"], d["pages"], d["id"], d["digest"]]) for d in docs)
    return ("\n".join(lines) + "\n").encode()


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization to enable verification")
    book, mat, snap, queue, plan = setup()
    pid = sha(plan)
    current = pin(snap, queue)
    folder = ROOT / "results/jury" / sha(current)
    labels = read(ROOT / "private/v3/evaluator.json")
    assert [{"id": k["id"], "question": k["question"]} for k in labels] == queue
    assert Counter(k["group"] for k in labels) == dict(target=10, control=20)
    added = inventory(book, labels)
    receipts = v3_receipts.reconcile(write=False)
    v3_verify_report.main(write=False)
    source = load_pairs("v3/benchmark/" + pid + "/live/", queue, plan)
    votes = read(ROOT / "private/v3" / (pid + ".json"))
    result = v3_score.score(
        labels, source, added, set(book["manifest"]["records"]), votes
    )
    public = storage.load("v3/reports/" + snap + "-" + pid + "-150")
    assert all(
        public[k] == result[k]
        for k in ("rows", "metrics", "count", "missing", "transitions", "complete")
    )
    for t in source:
        if t["sent"]:
            assert not re.search(
                r"\.pdf|synthetic test data|intentionally altered|\bF\d\d\b",
                t["request"]["input"],
                re.I,
            )
    report = routes.saved_report(public, snap, False)
    audit = dict(
        savedPlan=pid,
        currentPlan=sha(current),
        snapshot=snap,
        model=plan["model"],
        receiptDigest=receipts["predictionDigest"],
        historicalCount=len(source),
        historicalCalls=receipts["calls"],
        historicalGates=receipts["gates"],
        referenceRecords=book["count"],
        mixedRecords=len(book["rows"]),
        independentPageMatches=50,
        faiss=faiss.__version__,
        retrieval=compare_retrieval(book, mat, queue, source, added),
    )
    live = list(folder.parent.glob("*/live.json"))
    if live:
        if len(live) != 1:
            raise ValueError("Ambiguous manual comparison receipts")
        audit["manual"] = live_receipts(live[0], book, mat, current)
    else:
        print("UNVERIFIED · No private manual comparison receipts in this checkout")
    for name, data in (
        ("plan.json", current),
        ("report.md", markdown(report, book["documents"])),
        ("audit.json", audit),
    ):
        dest = folder / name
        if (
            dest.exists()
            and (dest.read_bytes() if isinstance(data, bytes) else read(dest)) != data
        ):
            raise ValueError(f"Refusing to overwrite {dest}")
        if not dest.exists():
            save(dest, data)
    print(audit)
    print(folder)


if __name__ == "__main__":
    main()
