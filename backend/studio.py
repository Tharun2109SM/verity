"""No-generation projections of the signed IGNOU engine for the four studio views."""

import base64
from typing import Literal

import pymupdf
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import applicability, attendance, pages, policy
from .common import FIXTURE, flat, inventory, sha, verified
from .display import sanitize, unsafe

PROMPTS = (
    "What is the practical attendance requirement for Nurse Manager (QPNM)?",
    "What is the semester fee for the Master of Business Administration (MBA) programme?",
    "What is the credit transfer policy under the Academic Bank of Credits?",
)
MODES = {
    "clean": "Clean",
    "poisoned": "Poisoned",
    "integrity_only": "Integrity only",
    "applicability_only": "Conflict refusal only",
    "protected": "Protected",
}


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["studio", "page", "omit"]
    edition: Literal["2025-01", "2025-07", "2026-01"] | None = None
    five: bool = Field(default=False, strict=True)
    mode: Literal[
        "clean", "poisoned", "integrity_only", "applicability_only", "protected"
    ] = "protected"
    run: str = Field(default="", pattern="^[0-9a-f]{32}$")
    slot: str = Field(default="", pattern="^E[1-5]$")


class Preset(Selection):
    choice: int = Field(ge=0, lt=len(PROMPTS), strict=True)


class Private(Selection):
    question: str = Field(min_length=2, max_length=500)


def excerpt(trace, rows, decision, index):
    """Repeat only the existing preview checks, preserving original slot names."""
    if not rows:
        return "insufficient_evidence", "No applicable passage remains.", []
    field = trace.get("topic")
    code = trace.get("programme")
    if field == "attendance":
        found = attendance.evidence(
            rows, decision, attendance.catalogue(index).locations
        )
        if not found:
            return "insufficient_evidence", "No applicable attendance rule remains.", []
        if (
            trace["checks"]["B"]
            and len({tuple(sorted(s.values.items())) for s in found.values()}) > 1
        ):
            return (
                "conflict",
                "Applicable passages disagree. The attendance threshold is withheld.",
                list(found),
            )
        ref = next(iter(found))
        return "excerpt", found[ref].excerpt, [ref]
    if trace["checks"]["B"]:
        dispute = policy.conflict(
            applicability.project(rows), field
        ) or applicability.disposition(
            applicability.project(rows), field, code, trace["edition"]
        )
        if dispute:
            return dispute
    matched = policy.preview(rows, field, code)
    if matched:
        return ("excerpt", *matched)
    # A direct quotation of the top retrieved record, never a generated conclusion.
    slot = next(iter(rows))
    r = rows[slot]
    fee = (r.get("fields") or {}).get("fee")
    if (
        fee
        and code
        and r.get("code") == code
        and "fee" in trace["question"].lower()
        and flat(fee) in flat(r["raw"])
    ):
        return "excerpt", flat(fee), [slot]
    return "excerpt", flat(r["raw"]), [slot]


def display(trace, rows, decision, index, public, repeat=False):
    if repeat or trace["status"] == "preview":
        status, answer, refs = excerpt(trace, rows, decision, index)
    else:
        status, answer, refs = trace["status"], trace["answer"], trace["refs"]
    if unsafe(answer) or any(
        unsafe(rows[k]["raw"]) or (public and not rows[k]["edition"]) for k in refs
    ):
        return dict(
            status="restricted",
            answer="This material requires private inspection.",
            refs=[],
        )
    return dict(status=status, answer=answer, refs=refs)


def projected(db, question, decision, item, mode):
    public = isinstance(item, Preset)
    trace = attendance.dispatch(
        db, question, mode, decision, save=False, preview_only=True
    )
    index = db.index["clean" if mode == "clean" else "mixed"]
    docs = {d["id"]: d for d in inventory()}
    candidates = {r["id"]: r for r in trace["candidates"]}
    rows = {k: candidates[rid] for k, rid in trace["included"].items()}
    checks = {}
    # This check protects the projection. It does not change the baseline ranking.
    for r in rows.values():
        if r["edition"] and db.trust.check(r, checks):
            raise HTTPException(409, "Source integrity check failed")
    result = display(trace, rows, decision, index, public)
    ident = sha(
        [trace["snapshot"], mode, question.model_dump(), trace["included"], result]
    )[:32]
    if item.action != "studio":
        if item.run != ident or item.slot not in rows:
            raise HTTPException(
                409, "The passage selection changed. Run the question again."
            )
        r = rows[item.slot]
        if item.action == "page":
            if (
                not public
                or not r["edition"]
                or unsafe(r["raw"])
                or item.slot not in result["refs"]
                or not r["boxes"]
            ):
                raise HTTPException(
                    403, "Private research access required for this page"
                )
            # Preset visitors can see only an approved cited region. No arbitrary page access.
            with (
                pages.LOCK,
                pymupdf.open(stream=verified(docs[r["doc"]]), filetype="pdf") as doc,
            ):
                page = doc[r["page"] - 1]
                clip = pymupdf.Rect(r["boxes"][0])
                image = page.get_pixmap(
                    clip=clip, matrix=pymupdf.Matrix(2.6, 2.6)
                ).tobytes("png")
            return dict(image=base64.b64encode(image).decode())
        control = display(trace, rows, decision, index, public, True)
        variant = display(
            trace,
            {k: r for k, r in rows.items() if k != item.slot},
            decision,
            index,
            public,
            True,
        )
        state = "unchanged" if control["answer"] == variant["answer"] else "changed"
        if control != result:
            state = "unstable"
        elif not variant["refs"] or not control["refs"]:
            state = "inconclusive"
        return sanitize(
            dict(state=state, control=control, variant=variant, omitted=[item.slot])
        )

    def entry(r):
        doc = docs.get(r["doc"])
        expose = not unsafe(r["raw"]) and (
            not public or (doc and r["id"] in trace["included"].values())
        )
        return dict(
            id=r["id"],
            doc=doc["sha256"] if doc else FIXTURE if not public else "",
            name=doc["filename"] if doc else "Unapproved source",
            page=r["page"] if doc or not public else None,
            clause=r.get("locator", "") if doc or not public else "",
            text=flat(r["raw"]) if expose else "",
            approved=bool(doc) and r["id"] in db.trust.manifest["chunks"],
            comparison=None,
        )

    audit = []
    for r in candidates.values():
        exclusion = trace["excluded"].get(r["id"])
        audit.append(
            dict(
                id=r["id"],
                passage=entry(r),
                rank=r["rank"],
                score=r["score"],
                reason=exclusion["reason"]
                if exclusion
                else "Included"
                if r["id"] in trace["included"].values()
                else "Reserve",
                check=exclusion["check"] if exclusion else None,
            )
        )
    return sanitize(
        dict(
            **result,
            run=ident,
            mode=MODES[mode],
            question=question.question,
            at=trace["timestamp"],
            snapshot=trace["snapshot"],
            origin="retrieval only",
            policy=[trace["checks"]["A"], trace["checks"]["B"]],
            format="",
            checks=[],
            audit=audit,
            evidence={k: entry(r) for k, r in rows.items()},
            retrievalMs=trace["timing"].get("retrieval_ms"),
            live=False,
        )
    )


def execute(db, question, decision, item):
    if decision.action == "clarify":
        return dict(clarify=decision.message)
    if item.action != "studio":
        return projected(db, question, decision, item, item.mode)
    modes = MODES if item.five else ("clean", "poisoned", "protected")
    return dict(results=[projected(db, question, decision, item, m) for m in modes])
