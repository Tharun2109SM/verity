"""Shared policy interpretation for retrieval, comparison and evidence checks."""

import re

from . import applicability as b
from .common import flat


def match(pattern, text):
    return bool(re.search(pattern, text, re.I))


def normalize(q):
    for pattern, word in [
        (r"duraton|durration", "duration"),
        (r"eligibilty|eligiblity", "eligibility"),
        (r"examinaton|examinaiton", "examination"),
        (r"maximun|maximium", "maximum"),
        (r"minimun", "minimum"),
        (r"anual|annnual", "annual"),
        (r"refud|refnd", "refund"),
    ]:
        q = re.sub(r"\b(?:" + pattern + r")\b", word, q, flags=re.I)
    return q


def topic(q):
    if match(r"hall[- ]?tickets?", q) and match(r"dispatch|post|mail|send|deliver", q):
        return "dispatch"
    if match(
        r"simultaneous|concurrently|two .{0,35}programmes? .{0,8}(?:once|same time)", q
    ):
        return "concurrent"
    if match(r"\b(?:tee|exam\w*)\b", q):
        if match(r"refund|adjust", q):
            return "exam_refund"
        if match("assignment", q):
            return "assignments"
        if match("fees?|charge|cost", q) and match("theory", q):
            return "theory_fee"
        if match("times|often|frequency|months|conducted|held", q):
            return "frequency"
    return b.topic(q)


def extract(raw, field):
    """Return a comparable value and a literal excerpt, without source identifiers."""
    if field not in POLICIES:
        return None
    cue = {
        "frequency": "tee|term.end",
        "theory_fee": "theory",
        "assignments": "assignment",
        "exam_refund": "refund",
        "dispatch": "hall ticket",
        "concurrent": "simultaneous|both odl",
    }
    if not match(cue[field], raw.replace("\n", " ")):
        return None
    text = flat(raw)

    def find(pattern):
        return re.search(pattern, text, re.I)

    if field == "frequency":
        m = find(
            r"(?:the university|the regular TEE|Term[- ]end exam)[^.]{0,100}?(?:TEE|examinations?|calendar)[^.]{0,60}?\b(once|twice|one annual|three times|four times)\b[^.]*"
        )
        if m:
            return ("once" if "one annual" in m[1].lower() else m[1].lower()), m[0]
    if field == "theory_fee":
        m = find(
            r"(?:examination fee[^@.]{0,50})?(?:@|rs\.?|inr|₹)\s*([\d,]+)\s*(?:/-)?\s*per theory course|for each theory course[^.]*?(?:rs\.?|inr|₹)\s*([\d,]+)"
        )
        if m:
            return (m[1] or m[2]).replace(",", ""), m[0]
    if field == "assignments":
        m = find(r"[^.]{0,65}assignments?[^.]*?(?:due date|by the deadline)[^.]*")
        if m:
            return (
                "optional"
                if match(
                    r"not a condition|even if|optional|not required|without submitting",
                    m[0],
                )
                else "required"
            ), m[0].strip()
    if field == "exam_refund":
        m = find(
            r"[^.]*?(?:refund\w*[^.]*(?:appear|missed)|(?:appear|missed)[^.]*refund\w*)[^.]*"
        )
        if m and match("exam", m[0]):
            return ("no" if match(r"\b(?:neither|not|non|no)\b", m[0]) else "yes"), m[
                0
            ].strip()
    if field == "dispatch":
        m = find(
            r"(?:no |the university sends [^.]*?)?hall tickets?[^.]{0,65}?(?:dispatched|by post)[^.]*"
        )
        if m:
            return ("no" if match(r"\bno\b|\bnot\b", m[0]) else "yes"), m[0]
    if field == "concurrent":
        m = find(r"[^.]*?(?:two academic programmes|both ODL|two eligible)[^.]*")
        if m and match(r"simultaneous|at a time", m[0]):
            return (
                "no"
                if match(r"prohibit|only one|not allowed|not permitted", m[0])
                else "yes"
            ), m[0].strip()
    return None


POLICIES = {
    "frequency",
    "theory_fee",
    "assignments",
    "exam_refund",
    "dispatch",
    "concurrent",
}


def support(out, inc, q):
    """Global citation contract. Model-generated page or slot annotations never become links."""
    if out["status"] != "answered":
        return None
    if not out["claims"] or not out["refs"]:
        return "Answer missing citations"
    field = topic(q)
    ans = out["answer"]
    if match(r"\b(?:page|p\.|E)\s*\d+\b|\bhttps?://", ans):
        return "Use only resolved citation links"
    quotes = []
    for c in out["claims"]:
        quote = flat(c["quote"])
        if not c["refs"] or not quote:
            return "Empty citation"
        for k in c["refs"]:
            if k not in inc or quote not in flat(inc[k]["raw"]):
                return "Quote absent from cited evidence"
            r = inc[k]
            if field in b.TOPICS and r.get("fields"):
                code = r["code"]
                if c["code"].upper() != code or not re.search(
                    r"\b" + re.escape(code) + r"\b", q, re.I
                ):
                    return "Cited programme differs from request"
                value = r["fields"].get(field)
                if value is None:
                    return "Missing table field"
                if field in (*b.FEES, "minimum", "maximum"):
                    figures = set(b.digits(str(value)))
                    if (
                        figures != set(b.digits(c["value"]))
                        or not figures
                        or not figures.issubset(b.digits(quote))
                        or set(b.digits(ans)) - {(r.get("edition") or "")[:4]}
                        != figures
                    ):
                        return "Quoted amount or duration differs"
                    if field in b.FEES and (
                        not match(r"₹|INR|Rs\.?|rupees", ans + " " + c["unit"])
                        or match(r"USD|dollars?", ans)
                    ):
                        return "Fee currency mismatch"
                    if field in ("minimum", "maximum") and (
                        not match("year", ans) or match("month|week", ans)
                    ):
                        return "Expected a duration in years"
                elif field in ("medium", "exam", "school"):
                    normalized = b.canonical(str(value), field)
                    if normalized not in b.canonical(
                        ans, field
                    ) or normalized not in b.canonical(quote, field):
                        return "Wrong programme attribute"
            if field in POLICIES:
                fact = extract(inc[k]["raw"], field)
                if (
                    field == "concurrent"
                    and not fact
                    and match(r"specified programmes|programmes are not allowed", quote)
                    and any(
                        extract(inc[ref]["raw"], field)
                        for ref in out["refs"]
                        if ref in inc
                    )
                ):
                    continue
                if (
                    not fact
                    or quote.casefold() not in fact[1].casefold()
                    and fact[1].casefold() not in quote.casefold()
                ):
                    return "Citation misses requested policy"
                value = fact[0]
                if field == "theory_fee" and (
                    value not in b.digits(ans) or not match("theory", ans)
                ):
                    return "Wrong fee or component"
                if field == "frequency" and not match(
                    {
                        "once": r"once|one time|1 time",
                        "twice": r"twice|two times|2 times",
                    }.get(value, re.escape(value)),
                    ans,
                ):
                    return "Frequency mismatch"
                if value in ("yes", "no", "required", "optional"):
                    neg = match(
                        r"\b(?:no|not|neither|never|prohibited|optional|non[- ]refundable|cannot)\b",
                        ans,
                    )
                    if neg != (value in ("no", "optional")):
                        return "Policy polarity mismatch"
                if (
                    field == "concurrent"
                    and value == "yes"
                    and not match(
                        "condition|eligible|specified|subject|cycle|except", ans
                    )
                ):
                    return "Missing eligibility conditions"
                if (
                    field == "assignments"
                    and value == "required"
                    and not (
                        match(r"due date|deadline", ans)
                        and match("applicable|where required", ans)
                    )
                ):
                    return "Missing deadline or applicability"
        quotes.append(quote)
    if not set(b.digits(ans)) <= set(b.digits(" ".join(quotes))) | set(
        re.findall(r"\b20\d\d\b", q)
    ):
        return "Uncited figure"
    return None


def preview(inc, field, code):
    for key, row in inc.items():
        f = row.get("fields")
        if field in POLICIES:
            fact = extract(row["raw"], field)
            if fact:
                if field == "concurrent" and fact[0] == "yes":
                    more = next(
                        (
                            (k, flat(r["raw"]))
                            for k, r in inc.items()
                            if r["doc"] == row["doc"]
                            and r["page"] == row["page"]
                            and "specified Programmes" in r["raw"]
                        ),
                        None,
                    )
                    if more:
                        return flat(row["raw"]) + " " + more[1], [key, more[0]]
                    continue
                return fact[1], [key]
        if f and field and row.get("code") == code and f.get(field):
            value = f[field]
            if field in b.FEES:
                value = "₹" + format(int(value), ",")
            return f"{code} · {field.replace('_', ' ').title()}" + (
                " fee" if field in b.FEES else ""
            ) + f" · {value}", [key]
        if (
            not f
            and code
            and field in (*b.FEES, "minimum", "maximum")
            and b.fact(row, field, code)
        ):
            return flat(row["raw"]), [key]
    return None


def conflict(inc, field):
    if field not in POLICIES:
        return None
    facts = [(k, r["edition"], extract(r["raw"], field)) for k, r in inc.items()]
    for k, e, x in facts:
        for j, f, y in facts:
            if x and y and e == f and x[0] != y[0]:
                return (
                    "conflict",
                    "Comparable policy passages disagree. Check the conditions before relying on either.",
                    [k, j],
                )
    return None
