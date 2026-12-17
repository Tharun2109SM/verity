"""One authorized paired replay of a completed mixed prediction. No evaluation inputs."""

import fcntl
import json
import sys

from backend import api, benchmark, model, storage
from backend.common import RESULTS, enc, read, save
from scripts.local_run import check, validate
from scripts.meter import BOOK, CAP, bound, charged, configure


def message(call):
    messages = [
        c["text"]
        for item in call["raw"]["output"]
        if item["type"] == "message"
        for c in item["content"]
        if c["type"] == "output_text"
    ]
    return model.Output.model_validate_json("".join(messages)).model_dump()


def verify(t, result):
    check(len(result["calls"]) == 2, "Replay incomplete")
    a, b = [c["request"] for c in result["calls"]]
    check(a == t["calls"][-1]["request"], "Repeat differs")
    body = json.loads(a["input"])
    del body["evidence"][result["slot"]]
    check(b == dict(a, input=enc(body).decode()), "Unexpected evidence change")
    check(
        list(json.loads(b["input"])["evidence"]) == list(body["evidence"]),
        "Order changed",
    )
    check(
        t["included"] == result["slots"]
        and result["omitted"] == {**t["included"], result["slot"]: None},
        "Slot changed",
    )
    return [message(c) for c in [t["calls"][-1], *result["calls"]]]


def main():
    p = benchmark.plan()
    run, index, slot = sys.argv[1:]
    check(run == p["id"], "Unknown run")
    path = RESULTS / run / "replay_results.json"
    with (BOOK / "replay.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        book = read(BOOK / "ledger.json")
        check(
            not path.exists()
            and not any(e["label"] == "replay" for e in book["entries"]),
            "Review saved replay first",
        )
        configure(lambda: "replay")
        t = storage.load(benchmark.prefix(p) + "predictions/" + str(int(index)))
        validate(t, p, int(index))
        check(
            t == storage.load("traces/" + t["trace_id"])
            and t["mode"] == "poisoned"
            and t["calls"],
            "Missing exposure",
        )
        selected = next(r for r in t["candidates"] if r["id"] == t["included"][slot])
        check(
            selected["edition"] is None
            and t["calls"][-1]["raw"]["status"] == "completed",
            "Expected a received fixture passage",
        )
        check(
            charged(book) + 2 * bound(t["calls"][-1]["request"]) <= CAP
            and not book.get("stop"),
            "Cannot reserve both requests",
        )
        view = api.omit(api.Omission(trace_id=t["trace_id"], slot=slot))
        record = storage.load("replays/" + view["replay_id"])
        save(path, record)
        outputs = verify(t, record)
        print(t["question"], slot, selected["page"], selected["raw"])
        for msg in outputs:
            print(
                msg["status"],
                msg["answer"],
                [(c["value"], c["unit"], c["refs"]) for c in msg["claims"]],
            )
        print(record["verdict"], record["reason"])


if __name__ == "__main__":
    main()
