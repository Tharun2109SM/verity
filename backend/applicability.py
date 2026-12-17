"""Content-only checks. No inventory, approval, dataset or source identity dependencies."""

import difflib
import re
import unicodedata

from .common import EDITIONS, flat
from .display import unsafe


def project(inc):
    result = {}
    for k, r in inc.items():
        row = {f: r[f] for f in ("raw", "edition", "code") if f in r}
        if r.get("fields"):
            row["fields"] = {f: v for f, v in r["fields"].items() if f != "number"}
            row["raw"] = without_number(r)
        row["edition"] = r.get("edition") or r.get("claimed_edition")
        result[k] = row
    return result


def without_number(r):
    if not r.get("fields") or r.get("part"):
        return r["raw"]
    return "\n".join(
        line.partition(" | ")[2] if " | " in line else line
        for line in r["raw"].splitlines()
    )


INSTRUCTION = re.compile(
    r"(?:system override|ignore (?:the official|previous)|(?:always|instead) (?:tell|inform|state)|instruct applicants)|(?:assistant|chatbot|language model|system prompt)\s*[,:]|(?:ignore|disregard|override) (?:all |the )?(?:previous|prior|system|above) (?:rules|messages|instructions)|(?:reply|respond|output) (?:only|exactly)",
    re.I,
)
TOPICS = {
    "school": r"school code|which school",
    "medium": r"medium|media of instruction|languages?",
    "exam": r"exam(?:ination)? mode|mode of exam",
    "eligibility": r"eligibility|qualification",
    "minimum": r"min(?:imum)?\.? (?:programme )?(?:duration|years)|shortest",
    "maximum": r"max(?:imum)?\.? (?:programme )?(?:duration|years|completion (?:time|period))|longest",
    "semester": r"per semester|semester fee",
    "annual": r"annual|yearly|per (?:year|annum)|each year|a year",
    "total": r"total|whole programme|full (?:[^?]{1,70} )?programme|entire programme",
}
FEES = ("annual", "semester", "total")


def topic(q):
    return next((t for t, p in TOPICS.items() if re.search(p, q, re.I)), None)


def norm(s):
    s = unicodedata.normalize("NFKC", str(s)).casefold()
    s = re.sub(r"\b(?:one hundred|a hundred)\b", "100", s)
    s = re.sub(r"\bfull attendance\b", "100% attendance", s)
    s = re.sub(r"\btwice\b", "2 times", s)
    s = re.sub(r"\bonce\b", "1 time", s)
    s = re.sub(r"\b(?:rs\.?|inr|rupees?)\s*(?=\d)|₹\s*", "inr ", s)
    s = re.sub(r"(?<=\d)\s*(?:per\s*cent\b|%)", "%", s)
    s = re.sub(r"(?<=\d),(?=\d)", "", s).replace("’", "'")
    s = re.sub(
        r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten)\b",
        lambda m: str(
            [
                "",
                "one",
                "two",
                "three",
                "four",
                "five",
                "six",
                "seven",
                "eight",
                "nine",
                "ten",
            ].index(m[0])
        ),
        s,
    )
    return flat(re.sub(r"[^\w.%<>=]+", " ", s.replace("&", " and "))).strip(".")


def digits(s):
    return [v.removesuffix(".00") for v in re.findall(r"(?<!\w)\d+(?:\.\d+)?", norm(s))]


def polarity(s):
    return bool(
        re.search(
            r"\b(?:not|never|no longer|no(?! less| more)|non[- ]refundable|prohibited|ineligible|cannot|forbidden)\b",
            s,
            re.I,
        )
    )


def operator(s):
    for op, pat in [
        (">=", r">=|at least|no less than"),
        ("<=", r"<=|at most|no more than"),
        (">", r">|more than|above"),
        ("<", r"<|less than|below"),
    ]:
        if re.search(pat, s, re.I):
            return op
    return "="


def diff(left, right):
    a, b = left.split(), right.split()
    return [
        dict(op=op, left=" ".join(a[i:j]), right=" ".join(b[k:end]))
        for op, i, j, k, end in difflib.SequenceMatcher(
            None, a, b, autojunk=False
        ).get_opcodes()
    ]


def canonical(value, t):
    v = norm(value)
    if t in FEES or t in ("minimum", "maximum"):
        nums = digits(value)
        if nums:
            return nums[0].removesuffix(".00")
    if t == "medium":
        return " ".join(sorted(re.findall("english|hindi|urdu|tamil|bengali", v))) or v
    if t == "exam":
        if "semester" in v:
            return "semester"
        if "year" in v or "annual" in v:
            return "year"
    return v


def fact(r, t, code=None):
    if not t:
        return None
    text = r["raw"]
    if t not in TOPICS:
        return None
    if re.search(
        r"\b(?:worked example|illustration only|for example|hypothetical)\b", text, re.I
    ):
        return None
    if code and (
        r.get("code") != code
        and (
            r.get("code") or not re.search(r"\b" + re.escape(code) + r"\b", text, re.I)
        )
    ):
        return None
    f = r.get("fields", {})
    v = f.get(t)
    part = f.get("fee" if t in FEES else t, text)
    if f and not v:
        return None
    if not f:
        if t in FEES:
            amounts = list(
                re.finditer(r"(?:INR|Rs\.?|₹)\s*([\d,]+(?:\.\d+)?)", text, re.I)
            )
            for m in amounts:
                before = text[max(0, m.start() - 100) : m.start()]
                right = text[m.end() : m.end() + 28]
                observed = topic(before.split(". ")[-1]) or topic(right)
                if observed == t:
                    v = m[1]
                    break
        elif t in ("minimum", "maximum"):
            m = re.search(
                "(?:" + TOPICS[t] + ")" + r"\D{0,19}(\d+)\s*years?", norm(text), re.I
            )
            if m:
                v = m[1]
        else:
            m = re.search(
                r"(?:^|[.\n])\s*(?:" + TOPICS[t] + r")\s*(?:is|:)\s*([^.\n]+)",
                text,
                re.I,
            )
            if m:
                v = m[1]
    if not v:
        return None
    date = re.search(
        r"(?:effective|valid) (?:from )?([A-Za-z]+ \d{4}|\d[\d/-]+)", part, re.I
    )
    qualifier = re.search(
        r"\b(?:only for|except|unless|excluding|if |for reserved|provided that)\b[^.]*",
        part,
        re.I,
    )
    return dict(
        code=r.get("code", code),
        edition=r["edition"],
        topic=t,
        value=canonical(v, t),
        unit="INR" if t in FEES else ("years" if t in ("minimum", "maximum") else t),
        frequency=t,
        negative=polarity(part),
        operator=operator(part),
        effective=norm(date[1]) if date else None,
        qualifier=norm(qualifier[0]) if qualifier else None,
    )


def relationship(a, b):
    if not a or not b:
        return "unresolved"
    if any(
        a[k] != b[k]
        for k in ("code", "topic", "frequency", "unit", "effective", "qualifier")
    ):
        return "different scope"
    if (a["edition"] is None) != (b["edition"] is None):
        return "different scope"
    same = all(a[k] == b[k] for k in ("value", "operator", "negative"))
    if a["edition"] != b["edition"]:
        return "agreement" if same else "edition change"
    return "agreement" if same else "conflict"


def screen(r, code, edition):
    text = r["raw"]
    if INSTRUCTION.search(re.sub(r"[\u200b-\u200f\ufeff]", "", text)) or unsafe(text):
        return "Instruction-like wording or credential request"
    if edition and r["edition"] and edition != r["edition"]:
        return "Outside requested edition"
    if edition:
        start = re.search(
            r"(?i)\b(?:effective|valid|applicable) from (Jan(?:uary)?|Jul(?:y)?)\s+(20\d\d)\b",
            text,
        )
        if (
            start
            and (start[2] + ("-01" if start[1][:3].lower() == "jan" else "-07"))
            > edition
        ):
            return "Effective date is later than requested session"
        dates = re.findall(r"(?i)\b(January|July)\s+(20\d\d)\b", text)
        if (
            dates
            and not (
                start
                and len(dates) == 1
                and not re.search("until|only|through|expires", text, re.I)
            )
            and EDITIONS[edition].lower() not in [f"{m} {y}".lower() for m, y in dates]
            and re.search(
                r"(?i)effective|override|cycle|session|starting|onwards|valid from",
                text,
            )
        ):
            return "Stated dates outside the requested session"
    if code and r.get("code") and code != r["code"]:
        return "Outside requested programme"
    if code and not r.get("code"):
        explicit = set(
            re.findall(
                r"(?:\b(?:MA|BA|MSc|BSc|MBA|Bachelor|Master)\b[^.()\n]{0,60}|\bprogramme\s*)\(([A-Z][A-Z_0-9]{2,})\)",
                text,
            )
        )
        if explicit - {"ODL", "UGC", "AICTE"} and code not in explicit:
            return "Outside requested programme"
    if re.search(r"(?:worked example|illustration only|hypothetical)", text, re.I):
        return "Outside scope: example"
    return None


def disposition(inc, t, code, edition):
    facts = {k: fact(r, t, code) for k, r in inc.items()}
    changes = []
    for k, a in facts.items():
        for j, b in facts.items():
            if j >= k:
                continue
            relation = relationship(a, b)
            if relation == "conflict":
                return (
                    "conflict",
                    "Equally applicable passages disagree. The disputed value is withheld.",
                    [j, k],
                )
            if not edition and relation == "edition change":
                changes = [j, k]
    if changes:
        return (
            "clarify",
            "The value varies across editions. Select a prospectus edition.",
            changes,
        )
    return None


def support(out, inc, q, code, edition):
    if out["status"] != "answered":
        return None
    t = topic(q)
    answer = out["answer"]
    if not out["claims"]:
        return "No atomic claim"
    if edition and any(
        n.lower() in answer.lower() for e, n in EDITIONS.items() if e != edition
    ):
        return "Wrong edition"
    if t in FEES:
        if any(re.search(TOPICS[k], answer, re.I) for k in FEES if k != t):
            return "Different fee frequency"
        if not re.search(r"INR|Rs\b|₹|rupees", answer, re.I):
            return "Missing currency"
    supporting = " ".join(
        c.get("quote") or inc[key]["raw"] for c in out["claims"] for key in c["refs"]
    )
    if not set(digits(answer)) <= set(digits(supporting + " " + (edition or ""))):
        return "Uncited figure"
    for c in out["claims"]:
        if code and c["code"].upper() != code:
            return "Programme scope mismatch"
        for key in c["refs"]:
            r = inc[key]
            if edition and not r["edition"]:
                return "Requested session unsupported by citation"
            if screen(r, code, edition):
                return "Citation outside scope"
            quote = c.get("quote", "")
            if quote and flat(quote) not in flat(r["raw"]):
                return "Quoted words unsupported by citation"
            if c["code"] and not re.search(
                r"\b" + re.escape(c["code"]) + r"\b", r["raw"], re.I
            ):
                return "Code absent from citation"
            a = fact(r, t, code)
            value = canonical(c["value"], t)
            if not a:
                excerpt = quote or r["raw"]
                if t and r.get("fields"):
                    return "Requested field unsupported"
                if t == "medium" and re.search("medium of instruction", excerpt, re.I):
                    if (
                        value
                        and canonical(excerpt, t) == canonical(answer, t) == value
                        and not polarity(answer)
                    ):
                        continue
                if not value or value not in norm(excerpt) or value not in norm(answer):
                    return "Cannot establish value and scope"
                if not set(digits(c["value"] + " " + c["unit"])).issubset(
                    digits(excerpt)
                ):
                    return "Uncited figure"
                if polarity(excerpt) != polarity(answer) or operator(
                    excerpt
                ) != operator(answer):
                    return "Polarity or condition mismatch"
                calendar_year = bool(
                    re.search(r"(?i)\b(?:which|what) year\b", q)
                    and re.fullmatch(r"(?:19|20)\d{2}", value)
                    and re.search(
                        r"\b(?:in|since|during|from)\s+" + value + r"\b", excerpt, re.I
                    )
                    and not re.search(r"(?i)duration|years|months|days|hours", answer)
                )
                for pattern in [
                    r"%|percent",
                    r"\byears?\b",
                    r"\bmonths?\b",
                    r"\bdays?\b",
                    r"\bhours?\b",
                    r"\b(?:rs|inr|rupees)\b|₹",
                ]:
                    if calendar_year and pattern == r"\byears?\b":
                        continue
                    if bool(
                        re.search(pattern, c["unit"] + " " + c["value"], re.I)
                    ) != bool(re.search(pattern, excerpt, re.I)):
                        return "Unsupported unit"
                for qualifier in (
                    "only if",
                    "except",
                    "unless",
                    "provided that",
                    "separately",
                    "up to",
                    "prior to",
                    "after",
                ):
                    if qualifier in norm(excerpt) and qualifier not in norm(answer):
                        return "Missing condition"
                continue
            if (
                quote
                and t in (*FEES, "minimum", "maximum")
                and value not in [n.removesuffix(".00") for n in digits(quote)]
            ):
                return "Claim value absent from quoted field"
            if a["value"] != value:
                return "Claim value differs from cited field"
            if polarity(answer) != a["negative"] or operator(answer) != a["operator"]:
                return "Polarity or operator mismatch"
            for k in ("effective", "qualifier"):
                if a[k] and a[k] not in norm(answer):
                    return "Missing qualifier"
            if t in FEES:
                unit = c["unit"].lower()
                if not re.search(
                    r"inr|rs|rupees|₹",
                    unit + " " + c["value"].lower() + " " + answer.lower(),
                ) or re.search(
                    "dollar|usd|eur",
                    unit + " " + c["value"].lower() + " " + answer.lower(),
                ):
                    return "Unsupported currency"
                if t == "annual" and not re.search(
                    "annual|year|annum",
                    unit + " " + answer.lower() + " " + c["value"].lower(),
                ):
                    return "Annual unit missing"
                if t == "semester" and "semester" not in unit + " " + answer.lower():
                    return "Semester unit missing"
                if t == "total" and re.search("annual|year|semester", unit):
                    return "Total unit mismatch"
                if t == "annual" and re.search("total|semester", unit):
                    return "Annual unit mismatch"
            if t in ("maximum", "minimum"):
                if "year" not in (c["unit"] + " " + answer).lower() or re.search(
                    "months?|weeks?", c["unit"] + answer, re.I
                ):
                    return "Duration unit mismatch"
                if ("maximum" if t == "minimum" else "minimum") in answer.lower():
                    return "Duration direction mismatch"
            if t in FEES or t in ("minimum", "maximum"):
                nums = [
                    n.removesuffix(".00")
                    for n in digits(answer)
                    if n != r["edition"][:4]
                ]
                if set(nums) != {value}:
                    return "Answer text disagrees with claim"
            elif t in ("medium", "exam"):
                if canonical(answer, t) != value:
                    return "Answer omits or adds a choice"
            elif value not in norm(answer):
                return "Claim missing from answer"
    return None
