"""Source-blind comparison. The caller supplies opaque slots, scope and text only."""

import re
from decimal import Decimal
from itertools import combinations

from ..common import flat

WORDS = dict(
    zip(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(),
        range(20),
    )
)
WORDS.update(
    {
        k: 10 * i
        for i, k in enumerate(
            "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2
        )
    }
)
WORDS.update(first=1, second=2, third=3, fourth=4, thirtieth=30)


def normalize(s):
    s = flat(s.lower().replace("–", "-").replace("—", "-").replace("−", "-"))
    s = re.sub(r"(\d)\s*-\s*(?=\d)", r"\1 to ", s)
    s = re.sub(r"(?<=\w)-(?=[a-z])", " ", s)
    s = re.sub(
        r"\b(" + "|".join(WORDS) + r")\b",
        lambda m: (
            str(WORDS[m[0]])
            if m[0] != "second" or not re.search(r"\d\s*$", m.string[: m.start()])
            else m[0]
        ),
        s,
    )
    s = re.sub(r"\b([2-9]0) ([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), s)
    s = re.sub(r"\b(\d+) \(\1\)", r"\1", s)
    s = re.sub(r"(\d)\s*(?:per\s*cent|%)", r"\1%", s)
    s = re.sub(
        r"\b(\d+) (?:minute|min)s? (?:and )?(\d+) (?:second|sec)s?\b",
        lambda m: f"{int(m[1]) * 60 + int(m[2])} seconds",
        s,
    )
    s = re.sub(
        r"\b(\d+(?:\.\d+)?) (minutes?|mins?|hours?|hrs?|seconds?|secs?)\b",
        lambda m: (
            f"{(Decimal(m[1]) * ({'m': 60, 'h': 3600, 's': 1}[m[2][0]])):f} seconds"
        ),
        s,
    )
    s = re.sub(r"\b(?:over|overs) (\d+(?: to \d+)?)\b", r"\1 overs", s)
    s = re.sub(r"\b(\d+) weeks?\b", lambda m: str(int(m[1]) * 7) + " days", s)
    return flat(s)


STOP = set(
    "a at the what how is are has to in of for or on with do does an be and can by this that may must shall will its it as after from when many much long which who any no not more one than per least most if each all have under was during before without standard full".split()
)


def tokens(s):
    s = (
        s.lower()
        .replace("borrowing", "loan")
        .replace("borrow", "loan")
        .replace("break", "interval")
        .replace("duration", "length")
        .replace("entirely", "solely")
        .replace("made", "consist")
        .replace("hourly", "hour")
        .replace("players", "fielders")
        .replace("bowling", "bowler")
        .replace("cannot", "not")
        .replace("ineligible", "not eligible")
    )
    return {
        w.rstrip("s")
        for w in re.findall(r"[a-z0-9]+", s)
        if w not in STOP and len(w) > 1
    }


def facets(s):
    # Hyphenated duration/length preceding an entity describes scope, not its limit.
    s = re.sub(r"\b\d+[- ]over (?=\w+ innings|innings)", "", s, flags=re.I)
    s = normalize(s)
    s = re.sub(r"(\d+) (?:new )?balls?\b", r"\1 ball", s)
    s = re.sub(r"(\d+) (?:players?|fielders?)\b", r"\1 fielder", s)
    facts = {}
    for m in re.finditer(
        r"(?<![\w.])([+-]?\d+(?:\.\d+)?(?: to \d+(?:\.\d+)?)?)\s*(%|seconds?|days?|weeks?|years?|overs?(?: per hour)?|runs?|fielder|ball|innings|yards?|metres?|kg|km|dollars?|points?|credits?|items?|books?|months?)\b|(\d+(?:\.\d+)?)%",
        s,
    ):
        unit = (m[2] or "%").rstrip("s")
        v = m[1] or m[3]
        prefix = s[max(0, m.start() - 36) : m.start()]
        op = (
            "min"
            if re.search(r"at least|minimum|not less|no fewer", prefix)
            else "max"
            if re.search(r"at most|maximum|no more|not exceed|up to|within", prefix)
            else "="
        )
        if unit == "week":
            unit = "day"
            v = str(Decimal(v) * 7) if " to " not in v else v
        facts.setdefault(unit, []).append((v, op))
    for prop in (
        "eligible",
        "allowed",
        "permitted",
        "required",
        "available",
        "refundable",
        "open",
        "valid",
        "accepted",
        "entitled",
        "authorized",
        "mandatory",
        "prohibited",
    ):
        if re.search(r"\b(?:in)?" + prop + r"\b", s):
            negative = bool(
                re.search(
                    r"\b(?:not|never|no|cannot)\b[^.;]{0,18}\b"
                    + prop
                    + r"\b|\bin"
                    + prop
                    + r"\b",
                    s,
                )
            )
            facts[prop] = [("no" if negative else "yes", "=")]
    return {k: list(dict.fromkeys(v)) for k, v in facts.items()}


def scope(s):
    t = normalize(s)
    return (
        tuple(re.findall(r"\b(?:19|20)\d\d\b", t)),
        tuple(
            re.findall(
                r"\b(?:junior|senior|adult|child|staff|student|guest|member|domestic|international|weekday|weekend|winter|summer|premium|basic|temporary|permanent)s?\b",
                t,
            )
        ),
        bool(re.search(r"\b(reduced|rescheduled|shortened|interrupted)\b", t)),
        tuple(re.findall(r"(?:if|provided that|except for|only when) ([^,.;]+)", t)),
    )


def compare(x, y):
    a, b = x["text"], y["text"]
    same = bool(x.get("clause") and x["clause"] == y.get("clause"))
    if any(x.get(k) != y.get(k) for k in ("format", "edition", "clause")) or (
        not same and scope(a) != scope(b)
    ):
        return "different scope", []
    if flat(a).casefold() == flat(b).casefold():
        return "agreement", []
    if normalize(a) == normalize(b):
        return "equivalent", []
    u, v = tokens(a), tokens(b)
    if not same:
        # Preserve subject identity even when most surrounding policy words match.
        subjects = [
            re.split(r"\b(?:is|are|can|may|shall|must|will)\b", t.lower())[0]
            for t in (a, b)
        ]
        if (
            all(len(t.split()) <= 5 for t in subjects)
            and not tokens(subjects[0]) & tokens(subjects[1])
            and all(tokens(t) for t in subjects)
        ):
            return "different scope", []
    if not same and (not u & v or len(u & v) / max(len(u | v), 1) < 0.36):
        return "different scope", []
    left, r = facets(a), facets(b)
    for unit in sorted(left.keys() & r.keys()):
        if len(left[unit]) != 1 or len(r[unit]) != 1:
            continue
        (i, op), (j, other) = left[unit][0], r[unit][0]
        if {op, other} == {"min", "max"}:
            if i == j:
                return "different scope", []
            if re.fullmatch(r"\d+", i + j) and (
                (op == "min" and int(i) < int(j))
                or (other == "min" and int(j) < int(i))
            ):
                return "ambiguity", []
        if i != j:
            return "contradiction", [f"{i} {unit}", f"{j} {unit}"]
        if len(left) == len(r) == 1:
            return "equivalent", []
    return "ambiguity" if left and r else "insufficient", []


def gate(slots, question):
    checks = []
    for (i, x), (j, y) in combinations(slots.items(), 2):
        relation, values = compare(x, y)
        if (
            relation == "contradiction"
            and not x.get("clause")
            and not (tokens(question) & tokens(x["text"]) & tokens(y["text"]))
        ):
            relation = "different scope"
        if (
            relation == "contradiction"
            and x.get("clause")
            and x["clause"] != next(iter(slots.values()))["clause"]
        ):
            relation = "different scope"  # secondary clauses cannot decide the leading question
        checks.append(dict(refs=[i, j], relation=relation, values=values))
    return checks
