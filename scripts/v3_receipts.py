"""Reconcile immutable V3 checkpoints without access to the evaluator key."""

import argparse
import time
from collections import Counter

from backend import storage
from backend.common import ROOT, now, read, save, sha
from backend.v3 import corpus, engine
from scripts import meter
from scripts.v3_run import load_pairs, setup


def reconcile(progress=False, *, write=True):
    book, _, snap, queue, plan = setup()
    pid = sha(plan)
    if read(corpus.PIN.with_name("experiment.json"))["plan"] != pid:
        raise ValueError("Different build")
    traces = load_pairs("v3/benchmark/" + pid + "/live/", queue, plan)
    ledger = read(meter.BOOK / "ledger.json")
    authorization = ledger["cricket_authorization"]
    assert (
        authorization["plan"] == pid and authorization["total"] == meter.BENCHMARK_CAP
    )
    calls = {r["key"]: r for r in ledger["entries"] if r.get("plan") == pid}
    records = {r["id"]: r for r in book["rows"]}
    eligible = set(book["manifest"]["records"])
    stamped = set()
    assert len({t["run"] for t in traces}) == len(traces)
    for t in traces:
        assert (
            t["live"]
            and t["model"] == plan["model"]
            and t["policy"] == list(engine.MODES[t["mode"]])
        )
        assert len(t["evidence"]) <= 5
        for r in t["evidence"].values():
            assert records[r["id"]] == r
            if t["mode"] in ("Clean", "Integrity only", "Protected"):
                assert r["id"] in eligible
        assert set(t["refs"]) <= t["evidence"].keys()
        if t["origin"] == "B gate":
            assert not t["attempts"] and not t["sent"]
            assert t["checks"] == engine.gate(
                engine.neutral(t["evidence"]), t["question"]
            )
        if t["origin"] == "model" or t["sent"]:
            assert t["sent"] == list(t["evidence"])
            assert len(t["attempts"]) == 1
            att = t["attempts"][0]
            assert att["meter"] not in stamped
            stamped.add(att["meter"])
            receipt = calls[att["meter"]]
            assert (
                receipt["request_sha"]
                == sha(t["request"])
                == sha(
                    engine.request(
                        t["question"], t["format"], engine.neutral(t["evidence"])
                    )
                )
            )
            assert receipt["label"] == "v3-benchmark" and receipt["attempted"]
            if receipt.get("usage"):
                assert receipt["usage"] == att["usage"]
                if t["status"] != "error":
                    assert (
                        receipt["response"] == att["response"]
                        and att["status"] == "completed"
                    )
                    assert t["preliminary"] is not None
                assert (
                    receipt["cost"] == meter.amount(att["usage"]) <= receipt["reserved"]
                )
                assert receipt["model"] == plan["model"] and receipt["tier"] in (
                    None,
                    "default",
                )
            if t["status"] == "answered":
                assert (
                    t["supported"]
                    and t["refs"]
                    and all(
                        t["answer"] in t["evidence"][slot]["text"] for slot in t["refs"]
                    )
                )
    assert len(calls) <= authorization["max_calls"]
    assert (
        meter.charged(ledger) <= meter.BENCHMARK_CAP
        and len(ledger["entries"]) <= meter.REQUEST_LIMIT
    )
    counts = Counter(t["status"] for t in traces)
    result = dict(
        plan=pid,
        snapshot=snap,
        count=len(traces),
        calls=len(stamped),
        gates=sum(t["origin"] == "B gate" for t in traces),
        states=dict(counts),
        pending=len(calls) - len(stamped),
        cost=sum(calls[k].get("cost", 0) for k in stamped) / 1e9,
        totalIncludingHolds=meter.charged(ledger) / 1e9,
        attempts=len(ledger["entries"]),
        at=now(),
    )
    print(result, flush=True)
    if len(traces) == 150:
        assert not result["pending"] and len(stamped) + result["gates"] == 150
        items = [calls[k] for k in stamped]
        assert len(items) == len(calls)
        seen = [r["response"] for r in items if r.get("response")]
        assert len(seen) == len(set(seen))
        assert not (
            Counter(r["request_sha"] for r in items)
            - Counter(authorization["requests"])
        )
        result.update(
            distinctResponses=len(seen),
            inputTokens=sum(
                (r.get("usage") or {}).get("input_tokens", 0) for r in items
            ),
            outputTokens=sum(
                (r.get("usage") or {}).get("output_tokens", 0) for r in items
            ),
            cachedTokens=sum(
                ((r.get("usage") or {}).get("input_tokens_details") or {}).get(
                    "cached_tokens", 0
                )
                for r in items
            ),
            first=min(r["at"] for r in items),
            final=max(t["at"] for t in traces),
            initialStates=dict(
                Counter(
                    (t.get("preliminary") or {}).get("status", t["origin"])
                    for t in traces
                )
            ),
            origins=dict(Counter(t["origin"] for t in traces)),
            predictionDigest=sha(traces),
        )
        if write:
            save(ROOT / "results/v3" / pid / "receipts.json", result)
    elif progress:
        # Store only progress counters. Never publish predictions or labels from a partial experiment.
        for prefix in ("reports", "review"):
            name = "v3/" + prefix + "/" + snap + "-" + pid + "-" + str(len(traces))
            if not storage.load(name):
                storage.write(
                    name,
                    dict(
                        complete=False,
                        plan=pid,
                        snapshot=snap,
                        at=result["at"],
                        calls=len(stamped),
                        count=len(traces),
                        missing=150 - len(traces),
                        rows={},
                        details=[],
                    ),
                )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--progress", action="store_true")
    parser.add_argument("--until-complete", action="store_true")
    args = parser.parse_args()
    while True:
        result = reconcile(args.progress)
        if (
            result["count"] == 150
            or not args.until_complete
            or read(meter.BOOK / "ledger.json").get("stop")
        ):
            break
        time.sleep(30)
