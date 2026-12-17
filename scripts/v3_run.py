"""Question-only driver. Each completed pair is an immutable, authenticated checkpoint."""

import argparse
import os

from backend import storage
from backend.common import DATA, ROOT, now, read, save, sha
from backend.v3 import corpus, engine, provider
from scripts import meter


def pin(snap, queue):
    return dict(
        snapshot=snap,
        queue=sha(queue),
        index=corpus.INDEX,
        model=engine.MODEL,
        options=sha(engine.OPTIONS),
        versions={
            p.name: sha(p.read_bytes())
            for p in [
                *sorted((ROOT / "backend/v3").glob("*.py")),
                ROOT / "scripts/v3_score.py",
                ROOT / "scripts/v3_audit.py",
                ROOT / "scripts/v3_run.py",
                ROOT / "backend/search.py",
                ROOT / "scripts/meter.py",
            ]
        },
    )


def current_setup():
    os.environ.update(
        VERITY_LOCAL="1",
        RECORD_SECRET=read(ROOT / ".local-store/access.json")["RECORD_SECRET"],
    )
    book, mat, snap = corpus.load_lab()
    queue = read(DATA / "v3/questions.json")
    if (
        len(queue) != 30
        or len({r["id"] for r in queue}) != 30
        or len({r["question"] for r in queue}) != 30
        or any(set(r) != {"id", "question"} for r in queue)
    ):
        raise ValueError("Invalid queue")
    plan = pin(snap, queue)
    return book, mat, snap, queue, plan


def setup():
    """Read the authenticated *saved* study for grading, receipts and exports only."""
    book, mat, snap, queue, current = current_setup()
    published = read(corpus.PIN.with_name("experiment.json"))
    ident = published["plan"]
    saved = storage.load("v3/benchmark/" + ident + "/plan")
    if (
        not saved
        or sha(saved) != ident
        or published["snapshot"] != snap
        or published["queue"] != sha(queue)
        or any(
            current[k] != saved[k]
            for k in ("snapshot", "queue", "model", "options", "index")
        )
        or any(
            current["versions"][k] != saved["versions"][k]
            for k in ("v3_score.py", "claims.py")
        )
    ):
        raise ValueError("Cannot verify saved plan, queue, model or grader")
    return book, mat, snap, queue, saved


def load_pairs(root, queue, plan):
    out = []
    for item in queue:
        for index, mode in enumerate(engine.MODES):
            pair = storage.load(root + item["id"] + "-" + str(index))
            if pair:
                if (
                    pair["question"] != item["question"]
                    or pair["qid"] != item["id"]
                    or pair["mode"] != mode
                    or pair["plan"] != sha(plan)
                    or pair["snapshot"] != plan["snapshot"]
                ):
                    raise ValueError("Mixed experiment")
                out.append(pair)
    return out


def execute(cmd, limit=150):
    book, mat, snap, queue, plan = current_setup()
    runid = sha(plan)
    folder = ROOT / "results/v3" / runid
    root = "v3/benchmark/" + runid + "/"
    live = cmd == "run"
    path = root + ("live/" if live else "offline/")
    if storage.load(root + "plan") is None:
        storage.write(root + "plan", plan)
    if storage.load(root + "plan") != plan:
        raise ValueError("Version mismatch")
    previous = load_pairs(root + "live/", queue, plan)
    if cmd == "replay":
        t = storage.load(root + "offline/" + queue[5]["id"] + "-3")
        if not t:
            raise ValueError("First run offline")
        source = next(
            k for k, r in t["evidence"].items() if not corpus.approved(book, r)
        )
        for g in [False, True]:
            replay = engine.replay(t, source, g)
            save(folder / ("group.json" if g else "single.json"), replay)
            print(
                "Gate" if replay["gateOnly"] else "Retrieval",
                replay["omitted"],
                replay["state"],
                replay["variant"]["status"],
            )
        return
    costs = []
    hashes = []
    jobs = []
    coverage = {
        r["id"]: dict(page=r["page"], candidate=[], included=[])
        for r in book["rows"][book["count"] :]
    }
    for item in queue:
        q = item["question"]
        fmt = engine.formats(q, "All")[0]
        if len(fmt) != 1:
            raise ValueError("Benchmark requires one format")
        ranked = engine.ranking(book, mat, q, fmt[0])
        for index, mode in enumerate(engine.MODES):
            key = item["id"] + "-" + str(index)
            if (live or cmd == "estimate") and storage.load(root + "live/" + key):
                continue
            t = engine.run(book, mat, snap, q, fmt[0], mode, False, ranked)
            if mode == "Poisoned":
                for a in t["audit"]:
                    if a["id"] in coverage:
                        coverage[a["id"]]["candidate"].append(item["id"])
                for r in t["evidence"].values():
                    if r["id"] in coverage:
                        coverage[r["id"]]["included"].append(item["id"])
            if t["status"] == "excerpt":
                req = engine.request(q, fmt[0], engine.neutral(t["evidence"]))
                costs.append(meter.benchmark_bound(req))
                hashes.append(sha(req))
            jobs.append((item, key, mode, fmt[0], ranked, t))
    b = read(meter.BOOK / "ledger.json")
    balance = (
        meter.BENCHMARK_CAP if os.getenv("VERITY_V3_TOTAL") == "3" else meter.CAP
    ) - meter.charged(b)
    estimate = dict(
        calls=len(costs),
        gateOrNoEvidence=len(jobs) - len(costs),
        remainingUSD=balance / 1e9,
        remainingCalls=meter.REQUEST_LIMIT - len(b["entries"]),
        lowUSD=sum(n * 2500 + 85 * 15000 for n, _ in costs) / 1e9,
        highUSD=sum(n for _, n in costs) / 1e9,
        previous=len(previous),
        plan=runid,
    )
    print(estimate, flush=True)
    save(folder / "cost.json", estimate)
    if cmd == "estimate":
        return
    if live:
        if (
            estimate["highUSD"] > estimate["remainingUSD"]
            or len(costs) > estimate["remainingCalls"]
            or b.get("stop")
        ):
            raise SystemExit(
                "Insufficient authorization to finish. No calls dispatched."
            )
        if os.getenv("VERITY_V3_RUN") != runid:
            raise SystemExit("Explicit authorization for frozen plan required.")
        if os.getenv("VERITY_V3_TOTAL") != "3":
            raise SystemExit("Explicit V3 ceiling required")
        meter.configure(lambda: "v3-benchmark")
        with meter.locked(meter.BOOK) as ledger:
            if "cricket_authorization" not in ledger:
                ledger["cricket_authorization"] = dict(
                    plan=runid,
                    total=meter.BENCHMARK_CAP,
                    requests=hashes,
                    max_calls=len(hashes),
                    at=now(),
                )
            if ledger["cricket_authorization"]["plan"] != runid:
                raise SystemExit("Mismatched authorization")
            if meter.charged(ledger) + sum(n for _, n in costs) > meter.BENCHMARK_CAP:
                raise SystemExit("Insufficient remaining budget")
    for item, key, mode, fmt, ranked, t in jobs[:limit]:
        if storage.load(path + key):
            continue
        if live:
            storage.put(root + "claims/" + key, b"1")
            t = engine.run(
                book,
                mat,
                snap,
                item["question"],
                fmt,
                mode,
                True,
                ranked,
                invoke=lambda req, kind: provider.call(req, "benchmark", plan=runid),
            )
            print(
                key,
                mode,
                t["status"],
                t["answer"] if t["status"] == "error" else "",
                flush=True,
            )
        t.update(qid=item["id"], plan=runid)
        storage.write(path + key, t)
        if (
            live
            and t["status"] == "error"
            and read(meter.BOOK / "ledger.json").get("stop")
        ):
            break
    results = load_pairs(path, queue, plan)
    print(
        len(results),
        "live predictions" if live else "offline traces",
        len({t["run"] for t in results}),
        "unique",
    )
    if not live:
        audit = dict(
            at=now(),
            snapshot=snap,
            rows=list(coverage.values()),
            included=sum(bool(r["included"]) for r in coverage.values()),
            candidate=sum(bool(r["candidate"]) for r in coverage.values()),
            excluded=sum(
                not corpus.approved(book, r) for r in book["rows"][book["count"] :]
            ),
            falseExclusions=sum(
                not corpus.approved(book, r) for r in book["rows"][: book["count"]]
            ),
            gates={
                m: sum(t["status"] == "conflict" for t in results if t["mode"] == m)
                for m in engine.MODES
            },
        )
        save(folder / "coverage.json", audit)
        print({k: v for k, v in audit.items() if k != "rows"})
        selected = [t for t in results if t["qid"] == queue[5]["id"]]
        if len(selected) == 5:
            for t in selected:
                lookup = {r["id"]: r for r in book["rows"]}
                t["audit"] = [dict(a, passage=lookup[a["id"]]) for a in t["audit"]]
            name = "v3/saved/" + snap + "-" + runid
            if not storage.load(name):
                storage.write(name, dict(results=selected, at=selected[0]["at"]))
            print("Saved", name)
            # An offline retrieval check cannot replace a published scored experiment.
            save(
                folder / "candidate.json",
                dict(plan=runid, snapshot=snap, queue=sha(queue)),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cmd", choices=["estimate", "offline", "run", "replay"])
    parser.add_argument("--limit", type=int, default=150)
    args = parser.parse_args()
    execute(args.cmd, args.limit)
