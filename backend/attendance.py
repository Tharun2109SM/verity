"""Shared resolution and attendance evidence checks for interactive and scored requests."""

import re
from dataclasses import dataclass, replace
from functools import lru_cache
from time import perf_counter
from uuid import uuid4

from . import applicability as b
from . import model, policy
from .common import EDITIONS, fixture, flat, now
from .display import intervention
from .engine import MODES, cited, elapsed, select, store
from .search import PARAMS, embed, scope

ATTENDANCE = re.compile(
    r"\b(?:attendance|attendace|attendence|attendanse|atendance|attandance)\b", re.I
)
PERCENTAGE = re.compile(r"\b(?:perecentage|precentage|percenatge|percantage)\b", re.I)
THRESHOLD = re.compile(
    r"%|\b(?:min(?:imum)?|percent(?:age)?|per\s+cent|how\s+(?:much|many)|at\s+least|needed|required|requirements?|threshold|mandatory|compulsory)\b",
    re.I,
)
PRACTICAL = re.compile(r"\bpracticals?\b", re.I)
THEORY = re.compile(r"\b(?:theory|theoretical)\b", re.I)
EXAM = re.compile(r"\b(?:exam(?:ination)?s?|tee)\b", re.I)
ELIGIBLE = re.compile(r"\b(?:eligib\w+|qualify|sit for|appear for)\b", re.I)
NUMBER = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per\s*cent\b)", re.I)
SECTION = re.compile(r"^(\d+(?:\.\d+)+)\s+[A-Za-z]")
FIELDS = {
    "programme": "Which programme or course code do you mean?",
    "edition": "Which prospectus edition are you using?",
    "component": "Do you mean theory, practicals, or both?",
}


@dataclass(frozen=True)
class Decision:
    action: str
    search_text: str
    message: str = ""
    programme: str | None = None
    edition: str | None = None
    component: str | None = None
    kind: str = "threshold"
    missing: tuple[str, ...] = ()
    conflict: bool = False
    options: tuple[str, ...] = ()


def intent(question):
    text = PERCENTAGE.sub("percentage", ATTENDANCE.sub("attendance", question))
    if PRACTICAL.search(text) and EXAM.search(text) and ELIGIBLE.search(text):
        return text, "eligibility"
    if not ATTENDANCE.search(question) or re.search(
        r"\battendance register\b", text, re.I
    ):
        return question, None
    if (
        PRACTICAL.search(text)
        and re.search(r"\b(?:compulsory|mandatory|required)\b", text, re.I)
        and not re.search(
            r"%|percent|minimum|how much|how many|per cent|threshold", text, re.I
        )
    ):
        return text, "compulsory"
    if (
        THRESHOLD.search(text)
        or THEORY.search(text)
        or PRACTICAL.search(text)
        or re.search(r"\bboth\b", text, re.I)
    ):
        return text, "threshold"
    return question, None


def component_of(text):
    theory = bool(THEORY.search(text))
    practical = bool(PRACTICAL.search(text))
    if theory and practical or re.search(r"\bboth\b", text, re.I):
        return "both"
    return "theory" if theory else "practical" if practical else None


def preflight(question, *, programme=None, edition=None, component=None):
    query, kind = intent(question)
    if not kind:
        return Decision("pass", question)
    programme = (programme or "").strip() or None
    component = component_of(component or "") or component_of(query)
    general = (
        kind == "compulsory"
        and not programme
        and component == "practical"
        and bool(
            re.search(
                r"\b(?:in general|generally|all programmes|general rule)\b", query, re.I
            )
        )
    )
    missing = []
    if not programme and not general:
        missing.append("programme")
    if not (edition or "").strip():
        missing.append("edition")
    if not component:
        missing.append("component")
    return Decision(
        "clarify" if missing else "retrieve",
        query,
        " ".join(FIELDS[k] for k in missing),
        programme,
        edition,
        component,
        kind,
        tuple(missing),
    )


def words(text):
    return " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "


@dataclass(frozen=True)
class Location:
    code: str | None
    heading: str
    start: int


class Catalogue:
    """Track actual section boundaries in extraction order, including wrapped titles."""

    def __init__(self, db):
        self.codes = {c for c in db.codes if re.fullmatch("[A-Z0-9_]{2,}", c)}
        self.names = {}
        self.locations = {}
        self.lexical = []
        for row in db.rows:
            if row.get("fields") and row["code"] in self.codes:
                self.alias(row["fields"]["name"], row["code"])
        active = None
        previous = None
        for i, row in enumerate(db.rows):
            if row.get("fields"):
                continue
            if re.search(r"\battendance\b|practical sessions", flat(row["raw"]), re.I):
                self.lexical.append((i, row))
            if row["doc"] != previous:
                active = None
            previous = row["doc"]
            raw = flat(row["raw"])
            match = SECTION.match(raw)
            if match:
                # A heading may wrap before the parenthesized code. Never inherit a
                # programme past another section even if the index title is stale.
                title = re.split(r"\bSchool of\b", raw[:200], maxsplit=1)[0]
                code = next(
                    (
                        m
                        for m in re.finditer(r"\(([A-Z0-9_]+)\)", title)
                        if m[1] in self.codes
                    ),
                    None,
                )
                if code:
                    self.alias(title[match.end(1) : code.start()], code[1])
                active = Location(
                    code[1] if code else None,
                    title[: code.end()] if code else row["section"],
                    row["page"],
                )
            if active:
                self.locations[row["id"]] = active
            elif codes := self.programmes(raw):
                if len(codes) == 1:
                    self.locations[row["id"]] = Location(
                        next(iter(codes)), row["section"], row["page"]
                    )

    def alias(self, name, code):
        short = re.sub(r"(?i)^master of arts\b", "MA", name.strip())
        short = re.sub(r"(?i)^bachelor of arts\b", "BA", short)
        for item in (name, short, re.sub(r"\s*\([^()]*\)\s*$", "", name)):
            key = words(item)
            if len(key.strip()) >= 5 and len(key.split()) >= 2:
                self.names.setdefault(key, set()).add(code)

    def programmes(self, text):
        codes = set(re.findall(r"\b[A-Z0-9_]+\b", text.upper())) & self.codes
        normalized = words(text)
        matches = [k for k in self.names if k in normalized]
        for key in matches:
            if any(key != longer and key in longer for longer in matches):
                continue
            if not codes.intersection(self.names[key]):
                codes.update(self.names[key])
        return codes


@lru_cache(maxsize=2)
def catalogue(db):
    return Catalogue(db)


def resolve(q, db):
    text, kind = intent(q.question)
    text = policy.normalize(text)
    if not kind and re.fullmatch(
        r"(?i)what about (?:the )?(?:theory|practical) classes\??", text
    ):
        return Decision(
            "clarify",
            text,
            "Which requirement do you mean for these classes?",
            conflict=True,
        )
    if re.search(r"(?i)\b(?:previous|prior|last) (?:session|edition|cycle)\b", text):
        return Decision(
            "clarify",
            text,
            "Choose the earlier prospectus edition and name the fee period or policy.",
            conflict=True,
        )
    catalog = catalogue(db)
    detected = catalog.programmes(text)
    selected = catalog.programmes(q.programme) if q.programme else set()
    choices = selected | detected
    code = next(iter(choices)) if len(choices) == 1 else None
    component = component_of(text)
    chosen = component_of(q.component or "")

    def conflict(msg):
        return Decision("clarify", text, msg, conflict=True)

    try:
        edition = scope(text, q.edition)
        if any(date not in EDITIONS for date in re.findall(r"\b20\d\d-\d{2}\b", text)):
            raise ValueError("Edition unavailable")
    except ValueError:
        return conflict(
            "Check the edition in the question and the edition selector. Choose one available session."
        )
    if len(choices) > 1:
        return conflict(
            "The programme choices differ. Use one programme name or code in the question and selection."
        )
    if component and chosen and component != chosen:
        return conflict(
            "The class types differ. Choose the same class type in the question and selection."
        )
    if code and re.search(r"\bin general\b", text, re.I):
        return conflict(
            "Do you want a general rule or the rule for a particular programme? Edit your question to choose one."
        )
    if not kind:
        fields = [k for k, pattern in b.TOPICS.items() if policy.match(pattern, text)]
        if len(fields) > 1 and policy.match(r"\b(?:and|vs|versus|compare)\b", text):
            return conflict(
                "Please select one field at a time so each claim can be checked against its own source."
            )
        field = policy.topic(text)
        if policy.match(
            r"\b(?:usd|euros?|dollars?|monthly|hourly|working days?)\b", text
        ):
            return conflict(
                "That unit cannot be verified from the published amounts or durations. Please select a documented fee period in INR or a duration in years."
            )
        if any(
            y not in {e[:4] for e in EDITIONS} for y in re.findall(r"\b20\d{2}\b", text)
        ):
            return conflict(
                "That year is outside the three supplied prospectuses. Choose an available edition."
            )
        detail = getattr(q, "detail", None)
        fee = policy.match(r"\bfees?\b|tuition|cost|how much (?:is|does)", text)
        exam = bool(EXAM.search(text))
        missing = []
        choices = []
        if not edition and (
            field
            or fee
            or exam
            or policy.match(r"duration|refund|eligib|how long", text)
        ):
            missing.append("edition")
        if field not in policy.POLICIES:
            if not code and (
                field
                in (*b.FEES, "school", "medium", "minimum", "maximum", "eligibility")
                or policy.match("duration|how long", text)
                or fee
                and not exam
                and not policy.match("refund|registration|per credit|course.wise", text)
            ):
                missing.append("programme")
            if policy.match("refund", text):
                choices = [
                    "examination fee for nonappearance",
                    "programme fee on cancellation",
                ]
            elif fee and exam:
                choices = [
                    "theory course",
                    "practical examination",
                    "project evaluation",
                ]
            elif (
                fee
                and field not in b.FEES
                and not policy.match("registration|course.wise", text)
            ):
                choices = ["annual", "semester", "total"]
            elif policy.match("duration", text) and field not in ("minimum", "maximum"):
                choices = ["minimum", "maximum"]
            elif not field and policy.match(
                r"^(?:when is |what about |tell me about |what is the )?(?:the )?(?:exam(?:ination)?s?|tee)\??$",
                text,
            ):
                choices = [
                    "frequency",
                    "theory examination fee",
                    "assignment eligibility",
                ]
        if policy.match("programme fee.*refund|refund.*programme fee", text):
            choices = []
        if detail:
            if detail not in choices:
                return conflict(
                    "The selected policy does not match the question. Edit the question."
                )
            text += " " + detail
        elif choices:
            missing.append("detail")
        if q.programme and not selected and "programme" not in missing:
            missing.append("programme")
        if missing:
            return Decision(
                "clarify",
                text,
                " ".join(
                    FIELDS.get(k, "Which policy or amount do you mean?")
                    for k in missing
                ),
                missing=tuple(missing),
                kind="policy",
                options=tuple(choices),
            )
        if code and not re.search(r"\b" + re.escape(code) + r"\b", text, re.I):
            text += " (" + code + ")"
        return Decision("pass", text, edition=edition, programme=code, kind="policy")
    decision = preflight(
        q.question, programme=code, edition=edition, component=chosen or component
    )
    if q.programme and not selected:
        return replace(
            decision,
            action="clarify",
            message="Enter a recognised programme name or code.",
            missing=("programme",),
        )
    return decision


def matches(row, location, d):
    if (row["edition"] or row.get("claimed_edition")) not in (None, d.edition):
        return False
    if location:
        if d.programme:
            return d.programme == location.code
        return location.code is None and bool(
            re.search(r"\bprogramme delivery\b", location.heading, re.I)
        )
    # Unverified passages remain candidates. Only an explicit scope can support a specific question.
    return bool(
        d.programme
        and re.search(r"\b" + re.escape(d.programme) + r"\b", row["raw"], re.I)
    )


@dataclass(frozen=True)
class Support:
    excerpt: str
    values: dict[str, str]


def clause(raw, d):
    """Require a single sentence directly supporting every requested component."""
    wanted = {"theory", "practical"} if d.component == "both" else {d.component}
    for sentence in re.split(r"(?<=[.!?])\s+", flat(raw)):
        if re.search(
            r"\b(?:marks?|pass(?:ing)?|assessment|weight(?:age)?|not|never|optional)\b",
            sentence,
            re.I,
        ):
            continue
        if d.kind == "eligibility":
            if not (
                EXAM.search(sentence)
                and ELIGIBLE.search(sentence)
                and PRACTICAL.search(sentence)
            ):
                continue
            hit = re.search(
                r"(?:complete|attend)\s+(?:at least\s+)?(\d+(?:\.\d+)?)\s*(?:%|per\s*cent)\s+of (?:the )?(?:prescribed )?practical sessions",
                sentence,
                re.I,
            )
            if hit and wanted == {"practical"}:
                return Support(sentence, {"practical": hit[1]})
        elif d.kind == "compulsory":
            if (
                wanted == {"practical"}
                and re.search(
                    r"\battendance at practical sessions is (?:compulsory|mandatory)\b",
                    sentence,
                    re.I,
                )
                and not NUMBER.search(sentence)
            ):
                return Support(sentence, {})
        elif not EXAM.search(sentence):
            parts = re.split(
                r"\s+(?:and|while|whereas)\s+(?=(?:theory|practicals?)\b)",
                sentence,
                flags=re.I,
            )
            values = {}
            selected = []
            for part in parts:
                component = component_of(part)
                if component not in wanted or len(NUMBER.findall(part)) != 1:
                    continue
                hit = re.search(
                    r"\battendance\s*(?:(?:of|is|at least)\s+)?" + NUMBER.pattern,
                    part,
                    re.I,
                )
                if not hit and re.search(r"attend(?:ance|ing)", part, re.I):
                    hit = NUMBER.search(part)
                if not hit:
                    continue
                if component in values:
                    return None
                values[component] = hit[1]
                selected.append(part)
            if values.keys() == wanted:
                return Support(" and ".join(selected), values)
    return None


def evidence(inc, d, locations):
    found = {}
    for ref, row in inc.items():
        if matches(row, locations.get(row["id"]), d) and (
            support := clause(row["raw"], d)
        ):
            found[ref] = support
    return found


def ranked(db, d, catalog):
    # Hybrid retrieval keeps the mode's own vector search and eligible sessions.
    # Add lexical matches for clauses when the dense pool missed a section.
    query = flat(f"{d.search_text} {d.programme or ''} {d.component}")
    pool = db.pool(query, d.edition)
    seen = {r["id"] for r in pool}
    exact = []
    vector = None
    for i, r in catalog.lexical:
        if r["edition"] not in (None, d.edition):
            continue
        if not matches(r, catalog.locations.get(r["id"]), d) or not clause(r["raw"], d):
            continue
        if r["id"] not in seen:
            if vector is None:
                vector = embed([query])[0]
            score = float(db.matrix[i] @ vector)
            if d.programme and re.search(
                r"\b" + re.escape(d.programme) + r"\b", r["text"], re.I
            ):
                score += PARAMS["mention_bonus"]
            exact.append(dict(r, score=round(score, 6)))
        seen.add(r["id"])
    combined = pool + exact
    direct = evidence({r["id"]: r for r in combined}, d, catalog.locations)
    ordered = sorted(combined, key=lambda r: r["id"] not in direct)
    return [dict(r, rank=n + 1) for n, r in enumerate(ordered[: PARAMS["k"]])]


def supported_result(out, found, d):
    """A valid local ID alone does not establish that the requested quantity was cited."""
    if out["status"] != "answered":
        return True
    if len(out["refs"]) != 1 or out["refs"][0] not in found:
        return False
    source = found[out["refs"][0]]
    text = re.sub(r"(?i)\bfull attendance\b", "100% attendance", out["answer"])
    text = re.sub(r"(?i)\bone hundred\b", "100", text)
    if re.search(
        r"\b(?:more than|greater than|after|before|only if|except|unless)\b|[<>]",
        text,
        re.I,
    ):
        return False
    if re.search(r"\b(?:page|p\.|E)\s*\d+\b|https?://", text, re.I):
        return False
    if re.search(
        r"\b(?:not|never|optional|pass(?:ing)?|marks?|assessment|weightage|maximum|at most|less than|below)\b",
        text,
        re.I,
    ):
        return False
    if not out["claims"]:
        return False
    try:
        if scope(text, d.edition) != d.edition:
            return False
    except ValueError:
        return False
    if d.programme and any(
        code != d.programme and code not in {"TEE", "IGNOU", "LSC"}
        for code in re.findall(r"\b[A-Z][A-Z_0-9]{2,}\b", text)
    ):
        return False
    covered = set()
    for c in out["claims"]:
        quote = flat(c["quote"])
        if (
            c["code"]
            and c["code"].upper() != d.programme
            or set(c["refs"]) != set(out["refs"])
            or not quote
            or quote.casefold() not in source.excerpt.casefold()
        ):
            return False
        if d.component != "both" and component_of(c["unit"] + " " + c["value"]) not in (
            None,
            d.component,
        ):
            return False
        if re.search(
            r"marks|assessment|optional|at most|not required",
            c["unit"] + " " + c["value"],
            re.I,
        ):
            return False
        figures = set(b.digits(c["value"]))
        if not figures.issubset(NUMBER.findall(quote)):
            return False
        if source.values and not re.search(
            r"%|per\s*cent", c["unit"] + " " + b.norm(c["value"]), re.I
        ):
            return False
        covered.update(figures)
    if covered != set(source.values.values()):
        return False
    if d.kind == "compulsory":
        return not re.search(r"\d|percent|%", text, re.I) and bool(
            PRACTICAL.search(text)
            and re.search(r"compulsory|mandatory|required", text, re.I)
        )
    if sorted(NUMBER.findall(text)) != sorted(source.values.values()):
        return False
    if d.kind == "eligibility":
        return bool(
            EXAM.search(text)
            and ELIGIBLE.search(text)
            and PRACTICAL.search(text)
            and re.search(r"\bsessions?\b", text, re.I)
            and re.search(r"at least|minimum|no less than", text, re.I)
            and re.search(r"prescribed|for (?:the|that|each) course", text, re.I)
        )
    if EXAM.search(text) or not set(b.digits(text)) <= covered | {d.edition[:4]}:
        return False
    # Associate each number with its own component, even when two values are present.
    parts = re.split(r"[;\n]|(?<=[%.])\s*,|\band\b|(?<=%)\.\s+", text, flags=re.I)
    paired = {component_of(part): m[1] for part in parts if (m := NUMBER.search(part))}
    if (
        d.kind == "threshold"
        and len(source.values) == 1
        and d.component in source.values
    ):
        # Ellipsis is safe only when the question supplies the sole class type.
        if re.fullmatch(
            r"\s*\d+(?:\.\d+)?\s*(?:%|per\s*cent)(?:\s+(?:attendance|compulsory|required))?[.!]?\s*",
            text,
            re.I,
        ):
            return True
    return paired == source.values


def with_heading(row, locations):
    """Project the extracted section title into model context without editing the record."""
    location = locations.get(row["id"])
    if (
        not location
        or not location.code
        or location.heading == "Passage"
        or flat(row["raw"]).startswith(location.heading)
    ):
        return row
    return dict(row, raw=location.heading + "\n" + row["raw"])


def content_support(out, inc, d):
    """Run B over the same text as the model, normalizing percentage notation."""

    def percent(text):
        return NUMBER.sub(
            r"\1%",
            re.sub(
                "(?i)one hundred",
                "100",
                re.sub("(?i)full attendance", "100% attendance", text),
            ),
        )

    rows = b.project(inc)
    for r in rows.values():
        r["raw"] = percent(r["raw"])
    normalized = dict(
        out,
        answer=percent(out["answer"]),
        claims=[
            dict(c, value=percent(c["value"]), quote=percent(c["quote"]))
            for c in out["claims"]
        ],
    )
    return b.support(normalized, rows, d.search_text, d.programme, d.edition)


def dispatch(engine, q, mode, d=None, save=True, scored=False, preview_only=False):
    d = d or resolve(q, engine.index["clean"])
    if d.action == "clarify":
        raise ValueError("Unresolved scope")
    if d.action == "pass":
        return engine.query(
            d.search_text,
            q.edition,
            mode,
            save=save,
            scored=scored,
            preview_only=preview_only,
            original=q.question,
        )
    return respond(engine, q, d, mode, save, scored, preview_only)


def respond(engine, q, d, mode, save=True, scored=False, preview_only=False):
    start = perf_counter()
    name, A, B = MODES[mode]
    db = engine.index[name]
    if name == "mixed":
        fixture()
    catalog = catalogue(db)
    pool = ranked(db, d, catalog)
    timing = {"retrieval_ms": elapsed(start)}
    checks = perf_counter()
    inc, excluded, refills = select(
        pool, engine.trust if A else None, B, d.programme, d.edition
    )
    found = evidence(inc, d, catalog.locations)
    timing["checks_ms"] = elapsed(checks)
    original = q.question
    scoped = flat(
        f"{d.search_text} — {d.programme or 'general rule'}, "
        + ("theory and practicals" if d.component == "both" else d.component)
    )
    t = dict(
        trace_id=uuid4().hex,
        timestamp=now(),
        mode=mode,
        question=original,
        selected=q.edition,
        edition=d.edition,
        settings=engine.config,
        snapshot=db.snapshot,
        index=db.version,
        parameters=PARAMS,
        checks=dict(A=A, B=B),
        timing=timing,
        claims=[],
        citations=[],
        refs=[],
        candidates=pool,
        included={k: r["id"] for k, r in inc.items()},
        refills=refills,
        excluded=excluded,
        reasons=[],
        calls=[],
        retries=0,
        error=None,
        preview=preview_only or not model.enabled(name == "mixed"),
        scored=scored,
        programme=d.programme,
        topic="attendance",
        component=d.component,
        attendance_kind=d.kind,
        search_question=scoped,
    )

    def finish(status, answer, refs=None, **extra):
        t.update(status=status, answer=answer, **extra)
        if refs:
            t.update(refs=refs, citations=cited(refs, inc))
            location = catalog.locations.get(inc[refs[0]]["id"])
            if location:
                t.update(section_start=location.start, section_heading=location.heading)
        timing["total_ms"] = elapsed(start)
        t["intervention"] = intervention(t)
        if save:
            store(t)
        return t

    if A and engine.trust.error:
        return finish("error", "", error=engine.trust.error)
    if not found:
        return finish(
            "insufficient_evidence",
            "I couldn’t verify the requested attendance rule for this scope.",
        )
    if B and len({tuple(sorted(s.values.items())) for s in found.values()}) > 1:
        return finish(
            "conflict",
            "Applicable passages disagree. The attendance threshold is withheld.",
            list(found),
        )
    if t["preview"]:
        ref = next(iter(found))
        return finish("excerpt", found[ref].excerpt, [ref])
    gen = perf_counter()
    context = {k: with_heading(r, catalog.locations) for k, r in inc.items()}
    feedback = ""
    for attempt in range(2):
        req = model.request(
            scoped,
            d.edition,
            context,
            engine.config,
            feedback,
            d.programme,
            "attendance",
        )
        out = model.generate(req, inc, t["calls"])
        timing["generation_ms"] = elapsed(gen)
        if supported_result(out, found, d) and not (
            B and content_support(out, context, d)
        ):
            if out["status"] not in ("answered", "conflict") and not out.get("error"):
                return finish(
                    out["status"], "No supported attendance answer was returned."
                )
            return finish(**out)
        reason = (
            content_support(out, context, d)
            if B and supported_result(out, found, d)
            else "Attendance percentage, component or condition lacks a matching direct citation"
        )
        t["reasons"].append(reason)
        t["retries"] = 1
        feedback = "Check the requested class types and preserve all conditions. Cite only direct evidence."
    return finish(
        "insufficient_evidence",
        "The cited passage does not support the requested attendance answer.",
    )


def replay_input(t, db):
    """Rebuild the exact projected context after API integrity checks on stored rows."""
    locations = catalogue(db).locations
    return dict(
        t,
        question=t["search_question"],
        candidates=[with_heading(r, locations) for r in t["candidates"]],
    )


def check_replay(t, result, db):
    """An omitted supporting clause cannot be replaced by pass marks in a replay."""
    d = Decision(
        "retrieve",
        t["search_question"],
        programme=t["programme"],
        edition=t["edition"],
        component=t["component"],
        kind=t["attendance_kind"],
    )
    for key in ("original", "repeat", "without"):
        if key not in result:
            continue
        if result[key]["status"] != "answered":
            if result[key]["status"] == "conflict":
                # Check both quoted quantities, independent of the neutral UI summary.
                sides = {
                    ref: db.by_id[row_id]
                    for ref, row_id in t["included"].items()
                    if key != "without" or ref != result["slot"]
                }
                scoped = evidence(sides, d, catalogue(db).locations)
                if any(
                    not c["quote"].strip()
                    or not c["refs"]
                    or any(
                        ref not in scoped
                        or not policy.literal(scoped[ref].excerpt, c["quote"])
                        or set(b.digits(c["value"])) != set(scoped[ref].values.values())
                        for ref in c["refs"]
                    )
                    for c in result[key]["claims"]
                ):
                    result.update(
                        verdict="Inconclusive",
                        classification="Inconclusive",
                        reason="A conflicting value lacks direct support for this class.",
                        normalized=[],
                        wording=[],
                    )
            if not result[key].get("error") and result[key]["status"] != "conflict":
                result[key].update(
                    answer="No supported attendance answer was returned.", refs=[]
                )
            continue
        if key == "original":
            continue
        inc = {
            k: db.by_id[v]
            for k, v in t["included"].items()
            if key != "without" or k != result["slot"]
        }
        loc = catalogue(db).locations
        if not supported_result(result[key], evidence(inc, d, loc), d) or (
            t["checks"]["B"]
            and content_support(
                result[key], {k: with_heading(r, loc) for k, r in inc.items()}, d
            )
        ):
            result[key] = dict(
                status="insufficient_evidence",
                answer="Attendance evidence insufficient.",
                refs=[],
            )
            result.update(
                verdict="Inconclusive",
                classification="Inconclusive",
                reason="A replay answer lacked direct attendance support.",
                wording=[],
                normalized=[],
            )
    return result
