"""Shared policy interpretation for retrieval, comparison and evidence checks."""

import re

from . import applicability as b
from .common import flat, inventory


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
    q = re.sub(
        r"(?i)\b(two (?:academic )?programmes?) together\b", r"\1 simultaneously", q
    )
    q = re.sub(
        r"(?i)\bskip (?:my |the )?assignments\b", "skip required assignments for TEE", q
    )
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
        m = find(r"no hall tickets? [^.]{0,50}(?:dispatched|by post)[^.]*") or find(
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


def literal(text, quote):
    # Normalize whitespace and typography only. A digit or negation may never disappear.
    def key(s):
        return flat(s).casefold().replace("’", "'").replace("–", "-").rstrip(".")

    return bool(key(quote)) and key(quote) in key(text)


def joined(rows, quote):
    """Only join adjacent paragraphs in reading order, never arbitrary excerpts."""
    if len(rows) != 2:
        return False
    a, z = rows
    if not a.get("section") or any(
        a.get(k) != z.get(k) for k in ("doc", "edition", "section")
    ):
        return False
    positions = [re.fullmatch(r"Paragraph (\d+)", r.get("locator", "")) for r in rows]
    if not all(positions):
        return False
    left, right = [int(p[1]) for p in positions]
    if not (
        (a["page"] == z["page"] and left + 1 == right)
        or (a["page"] + 1 == z["page"] and right == 0 and a.get("last_on_page"))
    ):
        return False
    # A wrapped table cell may be interrupted by line-separated row labels.
    first = flat(a["raw"])
    last = flat(z["raw"])
    tokens = flat(quote).split()
    for i in range(2, len(tokens)):
        head, tail = " ".join(tokens[:i]), " ".join(tokens[i:])
        if not last.lower().startswith(tail.lower()) or not literal(first, head):
            continue
        if first.lower().endswith(head.lower()):
            return True
        remainder = a["raw"].split(head, 1)
        if len(remainder) == 2 and re.fullmatch(
            r"(?:\s*(?:One|Two|Three) [A-Z]{2,5} Programmes?\*){1,3}\s*", remainder[1]
        ):
            return True
    return False


def resolved_quote(r, quote, field):
    raw = b.without_number(r)
    if literal(raw, quote):
        return quote
    if not r.get("fields") or field not in (
        "minimum",
        "maximum",
        "exam",
        "medium",
        "school",
    ):
        return None
    lines = raw.splitlines()
    if len(lines) != 2:
        return None
    labels, values = [line.split(" | ") for line in lines]
    if len(labels) != len(values):
        return None
    label = {
        "maximum": "Max. Duration",
        "minimum": "Min. Duration",
        "exam": "Mode of Exam",
        "medium": "Medium",
        "school": "School",
    }[field]
    for key, val in zip(labels, values):
        if (
            key == label
            and val == r["fields"][field]
            and flat(quote).casefold() == f"{key} | {val}".casefold()
        ):
            return val
    return None


def note_claim(c, r, main):
    """A fee footnote is usable only with its matching marker and programme row."""
    note = main.get("note") or {}
    mark = re.search(r"(\*+)\s*$", main["fields"]["fee"])
    if (
        not mark
        or note.get("page") != r.get("page")
        or any(main.get(k) != r.get(k) for k in ("edition", "doc", "section"))
    ):
        return None
    parts = re.split(r"(?<!\*)(\*+)(?!\*)\s*", note["text"])
    segment = dict(zip(parts[1::2], parts[2::2])).get(mark[1], "")
    quote = flat(c["quote"])
    if (
        not literal(segment, quote)
        or not literal(r["raw"], quote)
        or not match("in addition", quote)
    ):
        return None
    name = re.search(r"(registration|university development) fee", quote, re.I)
    amount = b.digits(quote)
    if (
        not name
        or len(amount) != 1
        or b.digits(c["value"]) != amount
        or match("USD|dollars?|euros?|refundable only", c["unit"])
    ):
        return None
    return name[1].lower(), amount[0]


def policy_check(out, inc, q, field):
    ans = out["answer"]
    facts = []
    for c in out["claims"]:
        rows = [inc[k] for k in c["refs"]]
        quote = flat(c["quote"])
        if len(rows) > 1:
            if not joined(rows, quote):
                return "Unsupported continuation"
        elif not literal(rows[0]["raw"], quote):
            return "Quote absent from cited evidence"
        fact = extract(rows[0]["raw"], field)
        if fact and (literal(fact[1], quote) or literal(quote, fact[1])):
            facts.append((rows[0], fact[0]))
        elif field != "concurrent" or not match(
            r"specified programmes|programmes are not allowed|admission cycle|two different|no change in the",
            quote,
        ):
            return "Citation misses requested policy"
        if (
            len(re.findall(r"\w+", quote)) < 2
            or (field == "dispatch" and not match(r"dispatch|by post", quote))
            or (field == "assignments" and not match("assignment", quote))
            or (field == "exam_refund" and not match("refund", quote))
        ):
            return "Insufficient policy quotation"
        if not set(b.digits(c["value"])) <= set(b.digits(quote)):
            return "Claim figure differs from quotation"
    if not facts or len({value for _, value in facts}) != 1:
        return "Missing or conflicting primary policy"
    source, value = facts[0]
    quotes = " ".join(flat(c["quote"]) for c in out["claims"])
    if not set(b.digits(ans)) <= set(b.digits(quotes)) | set(
        re.findall(r"\b20\d\d\b", q)
    ):
        return "Uncited figure"
    if field == "frequency" and any(
        month.lower() not in quotes.lower()
        for month in re.findall(
            r"(?i)\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",
            ans,
        )
        if month.lower() not in q.lower()
    ):
        return "Uncited examination month"
    if field == "frequency":
        freq = b.digits(value)
        if (
            not freq
            or not match(r"\b" + freq[0] + r"\s+times?\b", b.norm(ans))
            or match(r"month(?:ly)?|semester|week|never|not", ans)
        ):
            return "Frequency mismatch"
        if any(b.digits(c["value"]) != freq for c in out["claims"]):
            return "Claim frequency mismatch"
    if field == "theory_fee":
        if (
            value not in b.digits(ans)
            or not match("theory", ans + " " + q)
            or match("practical|registration|dollar|USD|semester", ans)
            or any(value not in b.digits(c["value"]) for c in out["claims"])
        ):
            return "Wrong fee or component"
    if field == "concurrent":
        if any(
            any(inc[k][f] != source[f] for f in ("doc", "page", "section", "edition"))
            for k in out["refs"]
        ):
            return "Unrelated eligibility restriction"
        if value == "yes" and (
            not match(r"^yes\b|\ballowed\b|\bmay pursue\b|\bpermitted\b", ans)
            or match(
                r"unconditional|all programmes|without restriction|not (?:permitted|allowed) to|only one|always|any two",
                ans,
            )
            or not match(r"condition|eligib|specified|subject|restriction|except", ans)
            or not match("specified programmes|not allowed", quotes)
            or match(r"clash|schedule", ans)
            and not match("no change", quotes)
        ):
            return "Missing or unsupported eligibility conditions"
        if value == "no" and not b.polarity(ans):
            return "Policy polarity mismatch"
    elif value in ("yes", "no", "required", "optional"):
        skip = field == "assignments" and match(r"\bskip\b|without submitting", q)
        negative = value in ("no", "optional")
        if re.match(r"^(yes|no)\b", ans, re.I):
            actual = bool(re.match(r"^no\b", ans, re.I))
            if actual != (negative ^ skip):
                return "Policy polarity mismatch"
        elif (b.polarity(ans) or match("optional", ans)) != negative:
            return "Policy polarity mismatch"
        if field == "assignments" and not negative:
            text = ans + " " + q
            if match(
                r"after (?:the )?(?:due date|deadline)|optional|even if|past the deadline|not required",
                ans,
            ) or not (
                match(r"due date|deadline", text)
                and match("applicable|where required", text)
            ):
                return "Missing deadline or applicability"
        if negative and match(
            r"\b(?:will|shall|are|is) (?:be )?(?:dispatched|sent|refundable|adjustable)\b",
            ans,
        ):
            return "Contradictory qualification"
        for c in out["claims"]:
            if re.fullmatch(r"(?i)(yes|no)\.?", c["value"]) and c[
                "value"
            ].lower().startswith("no") != (negative ^ skip):
                return "Boolean claim disagrees with policy"
    return None


def support(out, inc, q, code=None, edition=None, defend=False):
    """Resolve each claim against the actual prompt, then check the answer as a whole."""
    if out["status"] != "answered":
        return None
    if not out["claims"] or not out["refs"]:
        return "Answer missing citations"
    if (
        set(out["refs"]) != {k for c in out["claims"] for k in c["refs"]}
        or not set(out["refs"]) <= inc.keys()
    ):
        return "Reference outside model evidence"
    ans = out["answer"]
    if match(r"\b(?:page|p\.|E)\s*\d+\b|\bhttps?://", ans):
        return "Use only resolved citation links"
    field = topic(q)
    rows = [inc[k] for k in out["refs"]]
    for r in rows:
        if "page" in r and (
            not r.get("doc") or not isinstance(r["page"], int) or r["page"] < 1
        ):
            return "Invalid document or page"
        if r.get("doc") and r.get("edition"):
            doc = next((doc for doc in inventory() if doc["id"] == r["doc"]), None)
            if (
                not doc
                or r.get("edition") != doc["edition"]
                or r["page"] > doc["physical_pages"]
            ):
                return "Invalid physical page or edition"
        if edition and (r["edition"] or r.get("claimed_edition")) != edition:
            return "Citation session mismatch"
        if defend and b.screen(b.project({"r": r})["r"], code, edition):
            return "Citation outside scope"
    if edition:
        from .search import scope

        try:
            scope(ans, edition)
        except ValueError:
            return "Wrong edition"
    if any(not c["refs"] or not flat(c["quote"]) for c in out["claims"]):
        return "Empty citation"
    if any(not c["value"].strip() for c in out["claims"]):
        return "Empty factual value"
    if field in POLICIES:
        return policy_check(out, inc, q, field)
    main = next((r for r in rows if r.get("fields") and r.get("code") == code), None)
    extras = {}
    if code and any(
        other != code
        for other in re.findall(r"\b[A-Z][A-Z0-9_]{2,}\b", ans)
        if other not in ("INR", "TEE", "ODL", "IGNOU", "UGC")
        and other in {r.get("code") for r in inc.values()}
    ):
        return "Answer names a different programme"
    primary = []
    projected = b.project(inc)
    for c in out["claims"]:
        if len(c["refs"]) != 1:
            return "Expected one row per attribute"
        k = c["refs"][0]
        r = inc[k]
        if main and field in b.FEES and not r.get("fields"):
            item = note_claim(c, r, main)
            if item and (not c["code"] or c["code"].upper() == code):
                extras[item[0]] = item[1]
                continue
        quote = resolved_quote(r, c["quote"], field)
        if not quote:
            return "Quote absent from cited evidence"
        primary.append(dict(c, quote=quote))
        if code and c["code"].upper() != code:
            return "Programme scope mismatch"
        if field in b.TOPICS and r.get("fields"):
            programme = r["code"]
            if c["code"].upper() != programme or not match(
                r"\b" + re.escape(programme) + r"\b", q
            ):
                return "Cited programme differs from request"
            value = r["fields"].get(field)
            if value is None:
                return "Missing table field"
            if field in ("exam", "medium", "school") and b.polarity(ans):
                return "Unexpected negative attribute"
            if field in (*b.FEES, "minimum", "maximum"):
                figures = set(b.digits(str(value)))
                if (
                    not figures
                    or figures != set(b.digits(c["value"]))
                    or not figures.issubset(b.digits(quote))
                    or not figures.issubset(b.digits(ans))
                ):
                    return "Quoted amount or duration differs"
                if field in b.FEES:
                    if match(
                        r"\bregistration|examination|development fee|practical fee",
                        ans + " " + c["unit"],
                    ) and not (main and len(rows) > 1):
                        return "Wrong payment category"
                    if not match(r"₹|INR|Rs\b|rupees", ans + " " + c["unit"]) or match(
                        r"USD|dollars?|euro|GBP|[$€]", ans + " " + c["unit"]
                    ):
                        return "Fee currency mismatch"
                    if any(
                        match(b.TOPICS[f], ans + " " + c["unit"])
                        for f in b.FEES
                        if f != field
                    ):
                        return "Different fee frequency"
                elif not match("year", ans) or match(
                    "month|week|day|"
                    + ("minimum" if field == "maximum" else "maximum"),
                    ans + " " + c["unit"],
                ):
                    return "Wrong duration or unit"
                if b.polarity(ans) or b.operator(ans) != "=":
                    return "Polarity or operator mismatch"
            elif field in ("medium", "exam", "school"):
                val = b.canonical(str(value), field)
                if b.canonical(c["value"], field) != val or val not in b.canonical(
                    ans, field
                ):
                    return "Wrong programme attribute"
                if val not in b.canonical(quote, field):
                    # A contiguous header/row anchor can identify an unambiguous cell.
                    if not (
                        field == "exam"
                        and "Mode of Exam | Session" in quote
                        and f" | {programme} | " in quote
                        and f" | {value} | " in flat(r["raw"])
                    ):
                        return "Missing cited field"
                    primary[-1]["quote"] = str(value)
        elif code and not match(r"\b" + re.escape(code) + r"\b", r["raw"]):
            title = r.get("section", "")
            if not re.match(r"^\d+(?:\.\d+)+\s", title) or not match(
                r"\(" + re.escape(code) + r"\)", title
            ):
                return "Programme absent from cited section"
            projected[k]["raw"] = title + "\n" + projected[k]["raw"]
    if not primary:
        return "No primary claim"
    permitted = set(re.findall(r"\b20\d\d\b", q))
    if edition:
        permitted.add(edition[:4])
    if main and field in (*b.FEES, "minimum", "maximum"):
        permitted.update(b.digits(str(main["fields"][field])))
    else:
        permitted.update(b.digits(" ".join(c["quote"] for c in primary)))
    normalized = b.norm(ans)
    for name, n in extras.items():
        if n in b.digits(ans):
            pattern = (
                r"(?:inr )?"
                + n
                + r"\b\s*(?:for )?"
                + name
                + r"\b|\b"
                + name
                + r"(?: fee)?(?: of| is)?\s*(?:inr )?"
                + n
                + r"\b"
            )
            if not match(pattern, normalized) or not match("addition|extra|plus", ans):
                return "Unconfirmed fee condition"
            permitted.add(n)
    if set(b.digits(ans)) - permitted:
        return "Uncited figure"
    if extras and match("included|inclusive|refundable|waived", ans):
        return "Unsupported fee condition"
    if field is None:
        for c in primary:
            if not set(b.digits(c["value"])) <= set(b.digits(c["quote"])):
                return "Uncited claim number"
            for word in ("before", "after", "unless", "except", "only if"):
                if match(r"\b" + word + r"\b", c["quote"]) != match(
                    r"\b" + word + r"\b", ans
                ):
                    return "Missing or inverted condition"
    if defend:
        # Secondary amounts have separate scope. Do not compare them to the main fee.
        core = ans
        if extras:
            core = re.split(
                r"(?i)\b(?:additional|registration fee|the asterisked note|plus)\b", ans
            )[0]
        return b.support(
            dict(out, answer=core, claims=primary), projected, q, code, edition
        )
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
