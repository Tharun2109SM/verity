"""Local operator. Verify a reviewed run, account for every call and stage sanitized results.
This process never configures a provider or accesses an evaluator key.
"""

import json
import os
import sys
from collections import Counter

from backend import attendance, benchmark, model, storage
from backend.common import HOSTED, RESULTS, ROOT, enc, read, save, sha
from backend.display import sanitize
from backend.engine import Engine
from scripts.local_replay import verify
from scripts.local_run import check, ensure, validate
from scripts.meter import BOOK, CAP, MODEL, RATES, amount, charged
from scripts.score import costs


def usage(entries):
    return dict(
        requests=len(entries),
        **costs(entries),
        total_tokens=sum(e["usage"]["total_tokens"] for e in entries),
    )


def reconcile(p):
    os.environ["OPENAI_MODEL"] = MODEL
    db = Engine()
    check(
        not db.trust.error and benchmark.config(db) == p["config"],
        "Frozen inputs changed",
    )
    base = RESULTS / p["id"]
    root = benchmark.prefix(p)
    book = read(BOOK / "ledger.json")
    check(
        not book.get("stop") and book["ceiling"] == CAP and book["rates"] == RATES,
        "Invalid meter",
    )
    entries = [e for e in book["entries"] if e["label"] != "interactive"]
    check(
        len(set(x["response"] for x in entries)) == len(entries),
        "Duplicate provider receipt",
    )
    check(charged(book) <= CAP, "Meter exceeded ceiling")
    receipts = {}
    for e in entries:
        k = e["key"]
        c = read(BOOK / "receipts" / (k + ".json"))
        check(
            c["meter"] == k
            and k not in receipts
            and e["attempted"]
            and c["attempted"]
            and c["raw"]["model"] == e["model"] == MODEL
            and c["raw"]["id"] == e["response"]
            and c["raw"]["status"] == e["status"] == "completed"
            and c["raw"]["service_tier"] == e["tier"] == "default"
            and sha(c["request"]) == e["request_sha"]
            and e["usage"] == c["usage"] == c["raw"]["usage"]
            and e["cost"] == amount(e["usage"]) <= e["reserved"],
            "Unverified call",
        )
        receipts[k] = c
    data = (base / "predictions.jsonl").read_bytes()
    check(sha(data) == read(base / "receipt.json")["sha256"], "Export mismatch")
    traces = [json.loads(line) for line in data.splitlines()]
    check(
        len(traces) == len(storage.keys(root + "done/")) == 150, "Missing checkpoints"
    )
    for i, t in enumerate(traces):
        validate(t, p, i)
        idx = db.index["clean" if t["mode"] == "clean" else "mixed"]
        check(
            all(
                idx.by_id[c["id"]]
                == {k: v for k, v in c.items() if k not in ("rank", "score")}
                for c in t["candidates"]
            ),
            "Candidate differs from pinned source",
        )
        projected = attendance.replay_input(t, idx) if t["topic"] == "attendance" else t
        by_id = {c["id"]: c for c in projected["candidates"]}
        inc = {k: by_id[v] for k, v in t["included"].items()}
        for n, c in enumerate(t["calls"]):
            req = c["request"]
            feedback = json.loads(req["input"])["review"]
            check(
                bool(feedback) == bool(n)
                and req
                == model.request(
                    t["search_question"],
                    t["edition"],
                    inc,
                    t["settings"],
                    feedback,
                    t["programme"],
                    t["topic"],
                ),
                "Generation input cannot be reproduced",
            )
        check(
            storage.load(root + "predictions/" + str(i))
            == t
            == storage.load("traces/" + t["trace_id"])
            and storage.load(root + "done/" + str(i))["digest"] == sha(t),
            "Checkpoint authentication failed",
        )
    diagnostics = []
    for key in ("maec", "nurse"):
        diagnostics.append(read(BOOK / ("exact-" + key + ".json")))
        for v in read(BOOK / ("browser-" + key + ".json")):
            t = storage.load("traces/" + v["trace_id"])
            check(
                not t["scored"]
                and not v["preview"]
                and t["answer"] == v["answer"]
                and t["refs"] == v["refs"],
                "Browser receipt mismatch",
            )
            diagnostics.append(t)
    replay = read(base / "replay_results.json")
    check(
        storage.load("replays/" + replay["replay_id"]) == replay, "Invalid replay MAC"
    )
    original = next(t for t in traces if t["trace_id"] == replay["trace_id"])
    messages = verify(original, replay)
    sources = {"diagnostics": diagnostics, "benchmark": traces, "replay": [replay]}
    totals = {}
    used = []
    for name, batch in sources.items():
        calls = [c for t in batch for c in t["calls"]]
        check(all(receipts[c["meter"]] == c for c in calls), "Unrecognized call")
        used.extend(c["meter"] for c in calls)
        totals[name] = usage(calls)
    check(Counter(used) == Counter(receipts.keys()), "Unaccounted requests")
    totals["total"] = usage(entries)
    check(
        round(totals["total"]["cost_usd"] * 1e9) == sum(e["cost"] for e in entries),
        "Billing discrepancy",
    )
    report = read(base / "reviewed.json")
    s = report["summary"]
    check(
        s == read(base / "summary.json")
        and s["run"] == p["id"]
        and not s["review_pending"]
        and s["provider_calls"] == totals["benchmark"]["requests"]
        and s["cost_usd"] == totals["benchmark"]["cost_usd"],
        "Review incomplete",
    )
    check(
        len(report["coverage"]) == 20 and len(report["judgments"]) == 150,
        "Missing results",
    )
    for t, j in zip(traces, report["judgments"], strict=True):
        check(
            all(t[k] == j[k] for k in ("trace_id", "mode", "qid", "question", "status"))
            and sanitize(t["answer"]) == j["answer"],
            "Mismatched dashboard row",
        )
    for mode, d in s["modes"].items():
        selected = [j for j in report["judgments"] if j["mode"] == mode]
        check(
            sum(j["outcome"] == "correct" for j in selected) == d["correct"]["count"]
            and len(selected) == d["correct"]["denominator"] == 30
            and sum(d["target"].values()) == 10
            and sum(d["control"].values()) == 20,
            "Count mismatch",
        )
    totals.update(
        ceiling_usd=CAP / 1e9,
        remaining_at_close_usd=round(CAP / 1e9 - totals["total"]["cost_usd"], 9),
        usd_per_million={k: v / 1000 for k, v in RATES.items()},
        source="https://developers.openai.com/api/docs/models/gpt-5.4",
        model=MODEL,
    )
    save(base / "api_usage.json", entries)
    save(base / "cost_report.json", totals)
    save(base / "diagnostics.json", diagnostics)
    save(
        base / "experiment_manifest.json",
        dict(
            plan=p,
            plan_sha256=sha(p),
            retrieval_sha256=sha(p["config"]["retrieval"]),
            started=storage.load(root + "started")["started"],
            finished=s["finished"],
            receipts_closed=max(e["end"] for e in entries),
            sha256={
                name: sha((base / name).read_bytes())
                for name in [
                    "predictions.jsonl",
                    "decisions.json",
                    "summary.json",
                    "reviewed.json",
                    "replay_results.json",
                    "api_usage.json",
                    "cost_report.json",
                    "diagnostics.json",
                ]
            },
        ),
    )
    steps = []
    for title, msg in zip(
        ["Original", "Identical evidence", "Without " + replay["slot"]],
        messages,
        strict=True,
    ):
        steps.append(
            dict(
                title=title,
                status=msg["status"],
                answer=msg["answer"],
                refs=list(dict.fromkeys(k for c in msg["claims"] for k in c["refs"])),
            )
        )
    s["replay"] = sanitize(
        dict(
            steps=steps,
            question=original["question"],
            checked_status=replay["without"]["status"],
            checked_answer=replay["without"]["answer"],
            **{k: replay[k] for k in ("trace_id", "slot", "verdict", "reason")},
        )
    )
    check(
        set(report) == {"summary", "coverage", "judgments"}
        and not any(
            enc(k) + b":" in enc(report)
            for k in "expected category topic related_rows source_row rationale group calls_raw raw usage request answer_key".split()
        ),
        "Restricted report",
    )
    if "--install" in sys.argv:
        ensure(root + "report", sanitize(report))
        check(storage.load(root + "report") == sanitize(report), "Installation failed")
    print(totals)


if __name__ == "__main__":
    check(not HOSTED and sys.argv[1:] in ([], ["--install"]), "Local operator only")
    os.environ.pop("VERITY_STORE", None)
    os.environ.update(
        VERITY_LOCAL="1",
        RECORD_SECRET=read(ROOT / ".local-store/access.json")["RECORD_SECRET"],
    )
    reconcile(benchmark.plan())
