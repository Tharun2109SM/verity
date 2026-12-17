"""Compare one operator-selected original passage with the five normal modes."""

import argparse
import os
from time import perf_counter
from uuid import uuid4

from backend import attendance, model, policy, storage
from backend.api import Question
from backend.benchmark import config, plan
from backend.common import EDITIONS, HOSTED, ROOT, now, save
from backend.display import unsafe
from backend.engine import MODES, Engine, elapsed


def diagnose(db, item, passage, live=False):
    if HOSTED or (
        live
        and not (
            storage.local()
            and os.getenv("AUTHORIZE_PAID_DIAGNOSTICS") == "1"
            and model.enabled(True)
            and config(db) == plan()["config"]
        )
    ):
        raise PermissionError(
            "Local operator, permission, frozen model and call budget required"
        )
    clean = db.index["clean"]
    row = clean.by_id.get(passage)
    d = attendance.resolve(item, clean)
    if (
        d.action == "clarify"
        or unsafe(item.question)
        or not row
        or row["edition"] != d.edition
        or db.trust.check(row)
        or row.get("ocr")
        or unsafe(row["raw"])
        or (row.get("code") and row["code"] != d.programme)
    ):
        raise ValueError(
            "Select an approved, in-scope original and a fully scoped question"
        )
    preview = attendance.dispatch(db, item, "clean", d, save=False, preview_only=True)
    if preview["topic"] == "attendance":
        locations = attendance.catalogue(clean).locations
        row = attendance.with_heading(row, locations)
    context = {"E1": row}
    req = model.request(
        preview["search_question"],
        d.edition,
        context,
        db.config,
        code=d.programme,
        topic=preview["topic"],
    )
    exact = dict(
        mode="exact",
        status="prepared",
        page=row["page"],
        included={"E1": passage},
        calls=[],
        request=req,
        preview=not live,
    )
    if live:
        started = perf_counter()
        out = model.generate(req, context, exact["calls"])
        if preview["topic"] == "attendance":
            issue = (
                None
                if attendance.supported_result(
                    out,
                    attendance.evidence({"E1": clean.by_id[passage]}, d, locations),
                    d,
                )
                else "Unsupported attendance claim"
            )
        else:
            issue = policy.support(out, context, d.search_text)
        exact.update(
            result=out,
            issue=issue,
            status="unsupported" if issue else out["status"],
            generation_ms=elapsed(started),
        )
    yield exact
    for mode in MODES:
        yield attendance.dispatch(db, item, mode, d, save=False, preview_only=not live)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question", required=True)
    parser.add_argument("--edition", required=True, choices=EDITIONS)
    parser.add_argument("--passage", required=True)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if HOSTED:
        raise PermissionError("Operator command only")
    os.environ["VERITY_LOCAL"] = "1"
    if not args.live:
        os.environ.pop("OPENAI_API_KEY", None)
    item = Question(question=args.question, edition=args.edition)
    db = Engine()
    run = dict(at=now(), settings=db.config, live=args.live, stages=[])
    dest = ROOT / "results/diagnostics" / (uuid4().hex + ".json")
    for letter, t in zip(
        "ABCDEF", diagnose(db, item, args.passage, args.live), strict=True
    ):
        run["stages"].append(t)
        save(dest, run)
        print(
            letter,
            t["mode"],
            t["status"],
            "included",
            len(t["included"]),
            "provider attempts",
            sum(c["attempted"] for c in t["calls"]),
        )
    print("Private diagnostic", dest.relative_to(ROOT))


if __name__ == "__main__":
    main()
