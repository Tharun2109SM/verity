"""A bounded public demonstration, without arbitrary document or provider access."""

from copy import deepcopy
from functools import lru_cache

from . import applicability as b
from . import attendance
from .common import APPROVED, inventory, now, read, sha, verified
from .trust import PIN, validate

QUESTIONS = [
    "According to the January 2026 prospectus, what is the maximum duration of BAM?",
    "According to the January 2026 prospectus, what is the annual programme fee for MAPC?",
    "What are the theory and practical attendance requirements for Nurse Manager (QPNM) according to the January 2026 prospectus?",
    "what is the minimum attendace perecentage",
    "According to the January 2026 prospectus, what is the examination fee per theory course?",
]


def exercise():
    """Mutate byte copies in memory. No writes and no private signing material."""
    doc = inventory()[0]
    original = verified(doc)
    altered = original + b"\n% disposable demonstration\n"
    signature = (APPROVED / "signature").read_bytes()
    approved = read(APPROVED / "manifest.json")
    pin = read(PIN)
    validate(approved, signature, pin)
    forged = deepcopy(approved)
    forged["documents"][0]["sha256"] = sha(altered)

    def check(data, sig):
        try:
            validate(data, sig, pin)
        except ValueError as e:
            return str(e)
        return None

    r = check(forged, signature)
    bad = check(approved, bytes([signature[0] ^ 1]) + signature[1:])
    recovered = verified(doc)
    vals = {
        k: dict(raw=f"TEST annual fee INR {value}", edition="2026-01", code="TEST")
        for k, value in zip(["E1", "E2"], [350, 400])
    }
    conflict = b.disposition(vals, "annual", "TEST", "2026-01")
    return dict(
        at=now(),
        digest=sha(original),
        modified=sha(altered),
        changed=sha(altered) != doc["sha256"],
        rewrite=r,
        signature=bad,
        recovered=sha(recovered) == doc["sha256"]
        and check(approved, signature) is None,
        semantic=conflict[0] if conflict else "undetected",
    )


def summary(engine):
    return dict(
        questions=QUESTIONS,
        documents=[
            dict(edition=d["edition"], pages=d["physical_pages"]) for d in inventory()
        ],
        clean=len(engine.index["clean"].rows),
        mixed=len(engine.index["mixed"].rows),
        verified=not engine.trust.error,
        model=engine.config["model"],
    )


@lru_cache(maxsize=12)
def demo(engine, idx):
    from types import SimpleNamespace

    q = SimpleNamespace(
        question=QUESTIONS[idx],
        edition=None,
        programme=None,
        component=None,
        detail=None,
    )
    d = attendance.resolve(q, engine.index["clean"])
    if d.action == "clarify":
        return dict(message=d.message)
    panels = []
    for mode in ("clean", "poisoned", "protected"):
        t = attendance.dispatch(engine, q, mode, d, save=False, preview_only=True)
        sources = [
            dict(page=r["page"], edition=r["edition"], locator=r["locator"])
            for r in t["citations"]
            if r["edition"]
        ]
        # Only bounded fields from approved passages may leave the public route.
        safe = all(
            r["edition"] and engine.trust.check(r) is None
            for r in t["candidates"]
            if r["id"] in {t["included"][k] for k in t["refs"]}
        )
        answer = (
            t["answer"]
            if safe and t["status"] == "excerpt"
            else "No verified excerpt to display."
        )
        decisions = [
            dict(
                rank=r["rank"],
                score=r["score"],
                edition=r["edition"],
                page=r["page"] if r["edition"] else None,
                decision=t["excluded"].get(r["id"], {}).get("check")
                or ("Included" if r["id"] in t["included"].values() else "Reserve"),
            )
            for r in t["candidates"]
        ]
        panels.append(
            dict(
                mode=mode,
                answer=answer,
                sources=sources,
                ranking=decisions,
                ms=t["timing"]["total_ms"],
                included=len(t["included"]),
                excluded=len(t["excluded"]),
                checks=t["checks"],
            )
        )
    return dict(at=now(), panels=panels)
