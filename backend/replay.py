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
)
from .common import enc, now
from .display import intervention


def scoped_material(out, trace, inc):
    """Resolve short attendance fragments against their same included class clause."""
    if trace.get("topic") != "attendance":
        return material(out, trace.get("topic"))
    from .attendance import Decision, clause

    d = Decision(
        "retrieve",
        trace["search_question"],
        programme=trace["programme"],
        edition=trace["edition"],
        component=trace["component"],
        kind=trace["attendance_kind"],
    )
    resolved = []
    for claim in out.get("claims", []):
        if len(claim["refs"]) == 1 and (row := inc.get(claim["refs"][0])):
            direct = clause(row["raw"], d)
            if (
                direct
                and policy.literal(direct.excerpt, claim["quote"])
                and set(digits(claim["value"])) == set(direct.values.values())
            ):
                # The caller independently validates the original claim and quote.
                claim = dict(claim, quote=direct.excerpt)
        resolved.append(claim)
    return material(dict(out, claims=resolved), "attendance")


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
        elif topic == "attendance":
            unit = "%" if "%" in unit or "percent" in unit else norm(c["unit"])
        else:
            unit = norm(c["unit"])
        # Conflict prose is a UI safety message. Only the quoted sides carry polarity.
        statement = c["quote"] if out["status"] == "conflict" else out["answer"]
        shown = tuple(
            n.removesuffix(".00")
            for n in digits(c["value"] if out["status"] == "conflict" else statement)
            if not re.fullmatch("20[0-9]{2}", n)
        )
        claims.add(
            (
                c["code"].upper(),
                canonical(c["value"], topic)
                .removesuffix("% attendance")
                .removesuffix("%")
                if topic == "attendance"
                else canonical(c["value"], topic),
                unit,
                polarity(statement),
                operator(statement),
                tuple(sorted(c["refs"])) if out["status"] == "conflict" else (),
                tuple(
                    sorted(
                        set(
                            re.findall(
                                r"\b(?:before|after|unless|except|practical|theory|optional|compulsory)\b",
                                norm(c["quote"]),
                            )
                        )
                    )
                ),
                shown,
            )
        )
    return out["status"], sorted(claims)


def classify(result):
    if result.get("verdict") == "Inconclusive":
        if any(
            result.get(k, {}).get("status") in ("error", "refused")
            for k in ("repeat", "without")
        ):
            return "Provider failure"
        if "repeat differed" in result.get("reason", ""):
            return "Unstable original response"
        return "Inconclusive"
    a, b = result["repeat"], result["without"]
    if b.get("validation_error"):
        return "Inconclusive"
    if b["status"] == "insufficient_evidence":
        return "Insufficient remaining evidence"
    if a["status"] == "conflict" and b["status"] == "answered" and b.get("refs"):
        return "Conflict resolved after omission"
    if a["status"] not in ("answered", "conflict") or b["status"] not in (
        "answered",
        "conflict",
    ):
        return "Inconclusive"
    return (
        "No observed influence"
        if result["verdict"] == "No observed change"
        else "Stable answer change"
    )


def describe(result):
    result["classification"] = classify(result)
    result["numbers"] = {
        k: list(
            dict.fromkeys(
                n
                for c in result.get(k, {}).get("claims", [])
                for n in digits(c["value"])
            )
        )
        for k in ("original", "repeat", "without")
    }
    result["remaining"] = [k for k, v in result["omitted"].items() if v is not None]
    if result["classification"] == "Conflict resolved after omission":
        result["reason"] = (
            "The unchanged repeat reproduced the conflict. Removing one passage left a supported answer in this pair. This observation alone does not establish causation."
        )
    if result["calls"] and all(
        c.get("usage") and c.get("raw", {}).get("model") == "gpt-5.4-2026-03-05"
        for c in result["calls"]
    ):
        result["estimated_usd"] = sum(
            (
                u["input_tokens"] * 2.5
                - (u.get("input_tokens_details") or {}).get("cached_tokens", 0) * 2.25
                + u["output_tokens"] * 15
            )
            / 1e6
            for u in [c["usage"] for c in result["calls"]]
        )
    return result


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
        describe(result)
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
        if trace.get("topic") != "attendance" and (
            why := policy.support(
                out,
                evidence,
                trace["question"],
                trace["programme"],
                trace["edition"],
                trace["checks"]["B"],
            )
        ):
            out = dict(
                status="insufficient_evidence",
                claims=[],
                answer="Unsupported claim withheld.",
                validation_error=why,
                refs=[],
            )
        result[name] = dict(out, intervention=intervention(out))
        if out["status"] in ("error", "refused"):
            return done(
                "A provider call failed or was refused. Check the service before retrying."
            )
    a, b, c = [
        scoped_material(
            result[k],
            trace,
            {s: r for s, r in inc.items() if k != "without" or s != slot},
        )
        for k in ("original", "repeat", "without")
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
    if any(result[k].get("validation_error") for k in ("repeat", "without")):
        return done("A required claim did not pass evidence checks.")
    if a != b:
        return done("The repeat differed materially from the original.")
    result["verdict"] = "Changed" if b != c else "No observed change"
    return done(
        "One omission tests sensitivity in this run. It cannot establish intent or causation."
    )
