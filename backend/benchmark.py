"""One immutable run. Only the owner workflow can claim a prediction."""

import os
import time

from . import model, storage
from .common import DATA, FIXTURE, ROOT, inventory, now, read, sha
from .search import PARAMS

PLAN = ROOT / "backend/plan.json"


def config(db):
    return dict(
        model=model.settings(),
        retrieval=PARAMS,
        snapshot=db.index["clean"].snapshot,
        indexes={k: v.version for k, v in db.index.items()},
        fixture=FIXTURE,
        clean=[x["sha256"] for x in inventory()],
        approval=read(ROOT / "backend/pin.json"),
        questions=sha((DATA / "questions.json").read_bytes()),
        code={
            f: sha((ROOT / "backend" / (f + ".py")).read_bytes())
            for f in [
                "search",
                "attendance",
                "policy",
                "engine",
                "applicability",
                "trust",
                "model",
                "display",
                "benchmark",
                "common",
                "storage",
                "replay",
            ]
        },
    )


def plan():
    return read(PLAN)


def prefix(p):
    return "runs/" + p["id"] + "/"


def allowed(db, p):
    return (
        os.getenv("ENABLE_BENCHMARK") == "1"
        and model.enabled(True)
        and not db.trust.error
        and p["config"] == config(db)
        and not storage.local()
    )


def reviewed_plan():
    p = plan()
    if storage.local() and not storage.keys(prefix(p) + "claims/"):
        previous = storage.load("reviews/v22-plan")
        if previous and storage.load(prefix(previous) + "report"):
            return previous
    return p


def progress(db, owner):
    p = reviewed_plan()
    root = prefix(p)
    done = storage.keys(root + "done/")
    errors = storage.keys(root + "errors/")
    locks = storage.keys(root + "claims/")
    report = storage.load(root + "report") if len(done) == 150 else None
    return dict(
        run=dict(
            id=p["id"],
            config=p["config"],
            frozen=p["frozen"],
            completed=len(done),
            missing=150 - len(done),
            errors=len(errors),
            total=150,
            claimed=len(locks),
            owner=owner,
            enabled=owner and allowed(db, p),
            estimated_max=300 if p.get("evaluation") == "V2.2" else 210,
        ),
        **(report or {"summary": None, "judgments": []}),
    )


def start(db, run):
    p = plan()
    if run != p["id"] or not allowed(db, p):
        raise PermissionError
    root = prefix(p)
    storage.reserve(root + "launch/" + str(int(time.time() // 60)) + "/", 2)
    key = root + "started"
    try:
        storage.write(key, dict(started=now(), plan=sha(p)))
    except storage.Duplicate:
        if (storage.load(key) or {}).get("plan") != sha(p):
            raise PermissionError
    finished = set_done(root)
    return [i for i in range(150) if root + "done/" + str(i) not in finished]


def set_done(root):
    return set(storage.keys(root + "done/"))


def pair(db, run, n):
    p = plan()
    root = prefix(p)
    if (
        run != p["id"]
        or not 0 <= n < 150
        or not allowed(db, p)
        or (storage.load(root + "started") or {}).get("plan") != sha(p)
    ):
        raise PermissionError
    key = root + "done/" + str(n)
    if storage.load(key):
        return "complete"
    spec = p["pairs"][n]
    q = next(x for x in read(DATA / "questions.json") if x["id"] == spec["qid"])
    claim = root + "claims/" + str(n)
    raw = root + "predictions/" + str(n)
    t = storage.load(raw)
    if not t:
        try:
            storage.write(claim, dict(at=now(), **spec))
        except storage.Duplicate:
            # Never retry a possibly billed call after a worker crash.
            return "uncertain"
        from types import SimpleNamespace

        from . import attendance

        item = SimpleNamespace(
            question=q["question"],
            edition=q["session"],
            programme=None,
            component=None,
            detail=None,
        )
        t = attendance.dispatch(db, item, spec["mode"], save=False, scored=True)
        if t["preview"]:
            raise ValueError("Cannot checkpoint a preview")
        t.update(run=run, qid=q["id"], plan=sha(p))
        storage.write(raw, t)

    def ensure(key, data):
        try:
            storage.write(key, data)
        except storage.Duplicate:
            if storage.load(key) != data:
                raise ValueError("Checkpoint mismatch")

    ensure("traces/" + t["trace_id"], t)
    if t["status"] == "error":
        ensure(root + "errors/" + str(n), t["error"])
    ensure(key, dict(trace_id=t["trace_id"], digest=sha(t), status=t["status"]))
    return t["status"]
