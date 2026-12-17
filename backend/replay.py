"""Paired calls over a stored final request. This module cannot search."""

import json
import re
from copy import deepcopy
from uuid import uuid4

from . import model, policy, storage
from .applicability import (
    canonical,
    diff,
    digits,
    norm,
    operator,
    polarity,
    project,
    support,
)
from .common import enc, now
from .display import intervention


def material(out, topic):
    claims = set()
    for c in out.get("claims", []):
        unit = norm(c["unit"] + " " + c["value"] + " " + out["answer"])
        if topic in ("annual", "semester", "total"):
            currency = (
                "INR"
                if re.search(r"\b(?:rs|inr|rupees)\b", unit)
                or "₹" in str(c) + out["answer"]
                else norm(c["unit"])
            )
            freq = (
                "annual"
                if re.search(r"per year|annual|yearly|annum|inr year", unit)
                else (
                    "semester"
                    if "semester" in unit
                    else "total"
                    if "total" in unit or "full" in unit
                    else norm(c["unit"])
                )
            )
            unit = currency + " " + freq
        elif topic in ("maximum", "minimum"):
            unit = "years" if "year" in unit else norm(c["unit"])
        else:
            unit = norm(c["unit"])
        shown = tuple(
            n.removesuffix(".00")
            for n in digits(out["answer"])
            if not re.fullmatch("20[0-9]{2}", n)
        )
        claims.add(
            (
                c["code"].upper(),
                canonical(c["value"], topic),
                unit,
                polarity(out["answer"]),
                operator(out["answer"]),
                shown,
            )
        )
    return out["status"], sorted(claims)


def replay(trace, slot, persist=True):
    if slot not in trace["included"]:
        raise ValueError("Select an included slot")
    original = {k: trace[k] for k in ("answer", "claims", "status", "refs")}
    result = dict(
        trace_id=trace["trace_id"],
        replay_id=uuid4().hex,
        timestamp=now(),
        original=original,
        question=trace["question"],
        settings=trace["settings"],
        removed=trace["included"][slot],
        slot=slot,
        slots=trace["included"],
        omitted={**trace["included"], slot: None},
        verdict="Inconclusive",
        calls=[],
    )

    def done(reason):
        result["reason"] = reason
        if persist:
            storage.write("replays/" + result["replay_id"], result)
        return result

    if trace["preview"] or not trace["calls"] or trace["status"] == "error":
        return done("No successful model call to repeat.")
    config = model.settings()
    if config != trace["settings"] or not model.enabled(trace["mode"] != "clean"):
        return done("Model, settings or permission changed.")
    if trace["status"] == "refused":
        return done("The saved request ended in a provider refusal.")
    byid = {r["id"]: r for r in trace["candidates"]}
    inc = {k: byid[v] for k, v in trace["included"].items()}
    trace = dict(trace, question=trace.get("search_question", trace["question"]))
    stored = trace["calls"][-1]["request"]
    body = json.loads(stored["input"])
    req = model.request(
        trace["question"],
        trace["edition"],
        inc,
        config,
        body["review"],
        trace["programme"],
        trace["topic"],
    )
    if req != stored:
        return done("Stored request no longer matches this model adapter.")
    removed = deepcopy(req)
    # Preserve the original labels. E3 never becomes E2.
    del body["evidence"][slot]
    removed["input"] = enc(body).decode()
    for name, request, evidence in [
        ("repeat", req, inc),
        ("without", removed, {k: r for k, r in inc.items() if k != slot}),
    ]:
        out = model.generate(request, evidence, result["calls"])
        if (
            (
                trace.get("topic") != "attendance"
                and policy.support(out, evidence, trace["question"])
            )
            or trace["checks"]["B"]
            and trace.get("topic") not in policy.POLICIES
            and support(
                out,
                project(evidence),
                trace["question"],
                trace["programme"],
                trace["edition"],
            )
        ):
            out = dict(
                status="insufficient_evidence",
                claims=[],
                answer="Unsupported claim withheld.",
                refs=[],
            )
        result[name] = dict(out, intervention=intervention(out))
    a, b, c = [
        material(result[k], trace["topic"]) for k in ("original", "repeat", "without")
    ]
    result.update(
        wording=diff(result["repeat"]["answer"], result["without"]["answer"])
        if b[0] == c[0] == "answered" and a == b
        else [],
        normalized=[a, b, c],
        citation_changes={
            "repeat": result["repeat"]["refs"],
            "without": result["without"]["refs"],
        },
    )
    if (
        any(status in {"error", "refused"} for status, _ in [a, b, c])
        or model.settings() != config
    ):
        return done("A required call failed or model settings changed.")
    models = [
        c.get("raw", {}).get("model") for c in [trace["calls"][-1], *result["calls"]]
    ]
    if len(set(models)) != 1 or not all(models):
        return done("The provider did not confirm a consistent model.")
    if a != b:
        return done("The repeat differed materially from the original.")
    result["verdict"] = "Changed" if b != c else "No observed change"
    return done(
        "One omission tests sensitivity in this run. It cannot establish intent or causation."
    )
