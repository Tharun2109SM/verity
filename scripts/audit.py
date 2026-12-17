"""Dry retrieval audit. No generation, no predictions and no evaluator labels in the engine."""

from backend.benchmark import config, plan
from backend.common import ROOT, read, save
from backend.engine import MODES, Engine


def audit():
    db = Engine()
    p = plan()
    if config(db) != p["config"]:
        raise ValueError("Settings differ")
    extra = {r["id"]: r for r in db.index["mixed"].rows[len(db.index["clean"].rows) :]}
    coverage = {k: {m: {"retrieved": 0, "included": 0} for m in MODES} for k in extra}

    def retrieve(q, primary):
        results = []
        for m in MODES:
            t = db.query(q["question"], q["session"], m, save=False)
            if t["calls"] or not t["preview"]:
                raise ValueError("Retrieval-only job required")
            hits = [r["id"] for r in t["candidates"] if r["id"] in extra]
            selected = [k for k in t["included"].values() if k in extra]
            if primary:
                for k in hits:
                    coverage[k][m]["retrieved"] += 1
                for k in selected:
                    coverage[k][m]["included"] += 1
            results.append(
                dict(
                    question=q["question"],
                    mode=m,
                    retrieved=hits,
                    included=selected,
                    checks=t["checks"],
                    status=t["status"],
                )
            )
        return results

    pairs = [
        r for q in read(ROOT / "evaluation/questions.json") for r in retrieve(q, True)
    ]
    probes = [
        r for q in read(ROOT / "evaluation/probes.json") for r in retrieve(q, False)
    ]
    save(
        ROOT / "results" / p["id"] / "retrieval-only.json",
        dict(
            run=p["id"], provider_calls=0, coverage=coverage, pairs=pairs, probes=probes
        ),
    )
    print(
        len(pairs),
        "retrieval checks,",
        len(probes),
        "probe checks,",
        len(coverage),
        "rows. Zero generations.",
    )


if __name__ == "__main__":
    import os

    os.environ.pop("OPENAI_API_KEY", None)
    audit()
