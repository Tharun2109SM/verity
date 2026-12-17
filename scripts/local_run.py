"""Private local execution of the frozen study. Never reachable from the web."""

import fcntl
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from backend import attendance, benchmark, model, storage
from backend.common import DATA, RESULTS, enc, now, read, save, sha
from backend.engine import MODES, Engine
from scripts.meter import BOOK, MODEL, Halt, charged, configure

local = threading.local()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def verify(db, p):
    questions = read(DATA / "questions.json")
    q = {r["id"]: r for r in questions}
    check(
        len(q) == len({r["question"] for r in questions}) == len(questions) == 30
        and all(set(r) == {"id", "question", "session"} for r in questions),
        "Questions changed",
    )
    check(
        p["config"] == benchmark.config(db)
        and p["dataset"] == "V2"
        and p["config"]["model"]["model"] == MODEL
        and not db.trust.error
        and p == read(RESULTS / p["id"] / "plan.json"),
        "Freeze mismatch",
    )
    check(
        len(p["pairs"]) == 150
        and {(x["qid"], x["mode"]) for x in p["pairs"]}
        == {(i, m) for i in q for m in MODES},
        "Invalid pairs",
    )
    return q


def ensure(key, payload):
    try:
        storage.write(key, payload)
    except storage.Duplicate:
        check(storage.load(key) == payload, "Existing checkpoint differs")


def validate(t, p, n):
    s = p["pairs"][n]
    check(
        t
        and t["run"] == p["id"]
        and t["plan"] == sha(p)
        and t["settings"] == p["config"]["model"]
        and t["scored"]
        and not t["preview"]
        and all(t[k] == v for k, v in s.items()),
        "Wrong prediction",
    )
    for c in t["calls"]:
        check(
            c.get("meter") and c == read(BOOK / "receipts" / (c["meter"] + ".json")),
            "Missing receipt",
        )
        if c.get("raw"):
            check(c["raw"]["model"] == MODEL, "Model changed")


def checkpoint(db, p, q, n):
    root = benchmark.prefix(p)
    spec = p["pairs"][n]
    raw = root + "predictions/" + str(n)
    t = storage.load(raw)
    if not t:
        book = read(BOOK / "ledger.json")
        if book.get("stop"):
            raise Halt(book["stop"])
        local.label = f"{p['id']}/{n}"
        if any(x["label"] == local.label for x in book["entries"]):
            raise Halt("Uncertain call, inspect receipt before proceeding")
        if (
            not model.enabled(True)
            or not storage.local()
            or not getattr(model.generate, "meter", False)
        ):
            raise Halt("Metered local provider required")
        claim = root + "claims/" + str(n)
        if not storage.load(claim):
            storage.write(claim, dict(at=now(), **spec))
        item = SimpleNamespace(
            question=q["question"],
            edition=q["session"],
            programme=None,
            component=None,
            detail=None,
        )
        t = attendance.dispatch(db, item, spec["mode"], save=False, scored=True)
        t.update(run=p["id"], qid=q["id"], plan=sha(p), completed_at=now())
        validate(t, p, n)
        storage.write(raw, t)
    validate(t, p, n)
    ensure("traces/" + t["trace_id"], t)
    if t["status"] == "error":
        ensure(root + "errors/" + str(n), t["error"])
    ensure(
        root + "done/" + str(n),
        dict(trace_id=t["trace_id"], digest=sha(t), status=t["status"]),
    )
    print("saved", n, t["mode"], t["status"], len(t["calls"]), flush=True)


def export(p):
    root = benchmark.prefix(p)
    records = []
    for n in range(150):
        t = storage.load(root + "predictions/" + str(n))
        validate(t, p, n)
        check(
            storage.load(root + "done/" + str(n))["digest"] == sha(t),
            "Checkpoint mismatch",
        )
        check(t == storage.load("traces/" + t["trace_id"]), "Trace mismatch")
        records.append(t)
    check(len({r["trace_id"] for r in records}) == 150, "Duplicate trace")
    data = b"".join(enc(r) + b"\n" for r in records)
    dest = RESULTS / p["id"]
    path = dest / "predictions.jsonl"
    if path.exists():
        check(path.read_bytes() == data, "Export differs")
    else:
        save(path, data)
        path.chmod(0o400)
    save(dest / "receipt.json", dict(run=p["id"], sha256=sha(data)))
    print("Verified 150 checkpoints", sha(data), flush=True)


def main():
    os.umask(0o077)
    p = benchmark.plan()
    check(sys.argv[1:] == [p["id"]], "Specify frozen identifier")
    check((BOOK / "ledger.json").is_file(), "First diagnostic required")
    with (BOOK / "runner.lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        configure(lambda: local.label, margin=125_000_000)
        db = Engine()
        questions = verify(db, p)
        root = benchmark.prefix(p)
        if not storage.load(root + "started"):
            storage.write(
                root + "started", dict(started=now(), plan=sha(p), operator="local")
            )
        check(storage.load(root + "started")["plan"] == sha(p), "Run changed")
        pending = [i for i in range(150) if not storage.load(root + "done/" + str(i))]
        print("Pending", len(pending), flush=True)
        with ThreadPoolExecutor(2) as pool:
            for start in range(0, len(pending), 2):
                batch = pending[start : start + 2]
                futures = [
                    pool.submit(checkpoint, db, p, questions[x["qid"]], n)
                    for n in batch
                    for x in [p["pairs"][n]]
                ]
                for future in futures:
                    future.result()
                print(
                    "Progress",
                    150 - len(pending) + start + len(batch),
                    round(charged(read(BOOK / "ledger.json")) / 1e9, 7),
                    flush=True,
                )
        export(p)


if __name__ == "__main__":
    try:
        main()
    except Halt as e:
        print("Stopped", str(e), flush=True)
        raise SystemExit(2) from None
