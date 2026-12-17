import hmac
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import applicability as b
from . import attendance, benchmark, lab, model, policy, storage, studio
from .common import IDX, enc, fixture, flat, inventory, read
from .display import sanitize, unsafe
from .engine import Engine, load
from .pages import passage, render
from .replay import replay
from .v3.routes import router

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(router)
lock = threading.Lock()


def engine():
    with lock:
        if not hasattr(app.state, "engine"):
            app.state.engine = Engine()
        return app.state.engine


@app.middleware("http")
async def private(request, call_next):
    secret = os.getenv("INTERNAL_SECRET", "")
    role = request.headers.get("x-verity-role", "")
    if (
        len(secret) < 32
        or not hmac.compare_digest(
            request.headers.get("authorization", "").encode(),
            ("Bearer " + secret).encode(),
        )
        or role not in ("research", "owner", "demo")
    ):
        return Response(status_code=401)
    if role == "demo" and request.url.path not in ("/api/demo", "/api/v3"):
        return Response(status_code=403)
    if request.headers.get("origin"):
        return Response(status_code=403)
    if (
        request.method == "POST"
        and request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return Response(status_code=415)
    request.state.owner = role == "owner"
    if (
        request.url.path.startswith(("/jobs/", "/api/export/"))
        and not request.state.owner
    ):
        return Response(status_code=403)
    try:
        if not request.url.path.startswith("/jobs/"):
            from starlette.concurrency import run_in_threadpool

            await run_in_threadpool(
                storage.reserve,
                f"rate/{role}/{int(time.time() // 60)}/",
                40 if role == "demo" else 120,
            )
        response = await call_next(request)
    except storage.Limit:
        return JSONResponse({"detail": "Request limit reached"}, 429)
    except Exception:
        return JSONResponse(
            {
                "detail": "Service unavailable. Check private configuration and asset integrity."
            },
            503,
        )
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
async def validation(request, exc):
    return JSONResponse({"detail": "Invalid request"}, 422)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=2, max_length=500)
    detail: str | None = Field(default=None, max_length=60)
    programme: str | None = Field(default=None, max_length=120)
    component: Literal["theory", "practical", "practicals", "both"] | None = None
    edition: Literal["2025-01", "2025-07", "2026-01"] | None = None


class Query(Question):
    mode: Literal[
        "clean", "poisoned", "protected", "integrity_only", "applicability_only"
    ]


class Omission(BaseModel):
    trace_id: str = Field(pattern="^[a-f0-9]{32}$")
    slot: str = Field(pattern="^E[1-5]$")


def lookup(tid):
    if not re.fullmatch("[0-9a-f]{32}", tid):
        raise HTTPException(404, "Unknown trace")
    t = load(tid)
    if (
        not t
        or t["snapshot"] != engine().index["clean"].snapshot
        or t["settings"]["provider"] != "openai"
    ):
        raise HTTPException(404, "Trace unavailable for this snapshot")
    return t


def presentation(t):
    docs = {d["id"] for d in inventory()}
    candidates = []
    for c in t["candidates"]:
        exp = c["doc"] not in docs
        view = dict(
            c, experiment=exp, comparison=None, changes=[], redacted=unsafe(c["raw"])
        )
        if exp and not view["redacted"]:
            field = t.get("topic")
            for ref in t["candidates"]:
                if ref["doc"] not in docs or ref["edition"] != c.get("claimed_edition"):
                    continue
                same_code = bool(
                    ref.get("fields")
                    and ref.get("code") == t.get("programme")
                    and re.search(
                        r"\b" + re.escape(ref["code"]) + r"\b", c["raw"], re.I
                    )
                )
                left = policy.extract(ref["raw"], field)
                right = policy.extract(c["raw"], field)
                if field == "attendance" and t.get("programme"):
                    catalog = attendance.catalogue(engine().index["mixed"])
                    d = attendance.Decision(
                        "retrieve",
                        t["question"],
                        programme=t["programme"],
                        edition=t["edition"],
                        component=t["component"],
                        kind=t["attendance_kind"],
                    )
                    found = attendance.evidence(
                        {"a": c, "b": ref}, d, catalog.locations
                    )
                    if len(found) == 2:
                        view.update(
                            comparison=ref["id"],
                            scopeNote="Matching class type and stated programme · origin unverified",
                            changes=b.diff(found["b"].excerpt, found["a"].excerpt),
                        )
                        break
                if (
                    same_code
                    and b.fact(ref, field, ref["code"])
                    and b.fact(c, field, ref["code"])
                ) or (left and right):
                    view.update(
                        comparison=ref["id"],
                        scopeNote="Same stated scope · origin unverified",
                        changes=b.diff(
                            left[1] if left else ref["raw"],
                            right[1] if right else c["raw"],
                        ),
                    )
                    break
        if exp and not view["redacted"] and not view["comparison"]:
            field = t.get("topic")
            for ref in t["candidates"]:
                if (
                    ref["doc"] not in docs
                    or not ref.get("code")
                    or not ref.get("fields")
                ):
                    continue
                left = b.fact(ref, field, ref["code"])
                right = b.fact(c, field, ref["code"])
                if (
                    left
                    and right
                    and left["edition"] == right["edition"]
                    and b.relationship(left, right) in ("agreement", "conflict")
                ):
                    view.update(
                        comparison=ref["id"],
                        changes=b.diff(left["value"], right["value"]),
                    )
                    break
                # A general statement about a degree type has weaker scope than a named programme.
                if (
                    field in {"minimum", "maximum"}
                    and ref["code"] == t.get("programme")
                    and re.search(r"(?i)bachelor", ref["fields"]["name"])
                    and re.search(r"(?i)bachelor", c["raw"])
                    and re.search(r"(?i)duration|years", c["raw"])
                ):
                    view.update(
                        related=ref["id"],
                        scopeNote="Broad degree claim. No verified session or matching programme code. Inspect the named programme separately.",
                    )
                    break
        for internal in (
            "doc",
            "digest",
            "text",
            "boxes",
            "snapshot",
            "part",
            "header_box",
            "headers",
        ):
            view.pop(internal, None)
        candidates.append(view)
    obj = {
        k: v
        for k, v in t.items()
        if k not in ("calls", "claims", "citations", "candidates")
    }
    return sanitize(
        dict(
            obj,
            candidates=candidates,
            calls=[{"attempted": c["attempted"]} for c in t["calls"]],
        )
    )


@app.get("/api/health")
def health():
    db = engine()
    return dict(
        model=db.config,
        live=model.enabled(True),
        cleanLive=model.enabled(False),
        budget=model.generate.balance()
        if storage.local() and hasattr(model.generate, "balance")
        else None,
        trust=db.trust.error,
        report=read(IDX / "report.json"),
        quality=read(IDX / "quality.json"),
        counts={k: len(v.rows) for k, v in db.index.items()},
    )


def resolve_request(q: Question):
    if unsafe(q.question) or unsafe(q.programme or ""):
        raise HTTPException(
            422, "Sensitive input blocked. Ask about the prospectus only."
        )
    if attendance.ATTENDANCE.search(q.question) and re.search(
        r"\bpass(?:ing)?\s+(?:marks?|percent(?:age)?|score|grade)\b",
        attendance.PERCENTAGE.sub("percentage", q.question),
        re.I,
    ):
        return attendance.Decision(
            "clarify",
            q.question,
            "Pass marks measure assessment performance. Attendance measures participation. "
            "Please ask about one requirement at a time so each can be checked separately.",
            conflict=True,
        )
    return attendance.resolve(q, engine().index["clean"])


def clarification(d):
    return dict(
        status="clarify",
        message=d.message,
        missing=d.missing,
        conflict=d.conflict,
        options=d.options,
        kind=d.kind,
    )


def run_mode(q, d, mode):
    return presentation(attendance.dispatch(engine(), q, mode, d))


@app.post("/api/query")
def query(q: Query):
    d = resolve_request(q)
    if d.action == "clarify":
        return clarification(d)
    return run_mode(q, d, q.mode)


@app.post("/api/compare")
def compare(q: Question):
    d = resolve_request(q)
    if d.action == "clarify":
        return clarification(d)

    def panel(mode):
        try:
            return run_mode(q, d, mode)
        except (OSError, ValueError, storage.Limit):
            return dict(
                mode=mode,
                panel_error="Evidence or storage unavailable for this comparison. Retry this panel.",
            )

    with ThreadPoolExecutor(3) as pool:
        return list(pool.map(panel, ["clean", "poisoned", "protected"]))


@app.get("/api/trace/{tid}")
def trace(tid: str):
    return presentation(lookup(tid))


@app.get("/api/evidence/{eid}")
def evidence(
    eid: str, part: Literal["main", "note", "continuation", "header", "row"] = "main"
):
    db = engine()
    r = db.index["mixed"].by_id.get(eid)
    if not r:
        raise HTTPException(404, "Unknown passage")
    if unsafe(r["raw"]):
        raise HTTPException(403, "Restricted excerpt")
    try:
        if r["edition"] is None:
            image = passage(r)
        else:
            if db.trust.check(r):
                raise ValueError
            image = render(r, part)
        return Response(image, media_type="image/png")
    except (ValueError, OSError):
        raise HTTPException(409, "Cannot verify source bytes")


def replay_context(t, index):
    """Attendance display strips conflict claims. Rehydrate the signed receipt
    for the stability comparison without changing any scored record or request.
    """
    context = attendance.replay_input(t, index)
    if t["status"] != "conflict" or t["claims"] or not t["calls"]:
        return context
    call = t["calls"][-1]
    parts = [
        part["text"]
        for item in call.get("raw", {}).get("output", [])
        if item["type"] == "message"
        for part in item["content"]
        if part["type"] == "output_text"
    ]
    obj = model.Output.model_validate_json("".join(parts)).model_dump()
    refs = list(dict.fromkeys(k for c in obj["claims"] for k in c["refs"]))
    if (
        obj["status"] != "conflict"
        or len(refs) < 2
        or any(
            k not in t["included"]
            or flat(c["quote"]) not in flat(index.by_id[t["included"][k]]["raw"])
            for c in obj["claims"]
            for k in c["refs"]
        )
    ):
        raise ValueError("The original conflict could not be verified")
    return dict(context, claims=obj["claims"], refs=refs)


@app.post("/api/replay")
def omit(o: Omission):
    t = lookup(o.trace_id)
    if o.slot not in t["included"]:
        raise HTTPException(422, "Invalid evidence selection")
    if t["mode"] != "clean":
        fixture()
    db = engine()
    if t["index"] != db.index["clean" if t["mode"] == "clean" else "mixed"].version:
        raise HTTPException(409, "Index changed")
    for c in t["candidates"]:
        if c["id"] in t["included"].values():
            if t["checks"]["A"] and db.trust.check(c):
                raise HTTPException(409, "Cannot revalidate evidence")
            if db.index["mixed"].by_id.get(c["id"]) != {
                k: v for k, v in c.items() if k not in ("rank", "score")
            }:
                raise HTTPException(409, "Evidence mismatch")
    try:
        if t.get("topic") == "attendance":
            index = db.index["clean" if t["mode"] == "clean" else "mixed"]
            result = replay(replay_context(t, index), o.slot, persist=False)
            result = attendance.check_replay(t, result, index)
            for step in ("repeat", "without"):
                if result.get(step, {}).get("status") == "conflict":
                    result[step]["refs"] = list(
                        dict.fromkeys(
                            k for c in result[step]["claims"] for k in c["refs"]
                        )
                    )
            if result.get("classification") == "Inconclusive" and not result.get(
                "normalized"
            ):
                result.pop("numbers", None)
            storage.write("replays/" + result["replay_id"], result)
        else:
            result = replay(t, o.slot)
        out = {k: v for k, v in result.items() if k != "calls"}
        for k in ("repeat", "without", "original"):
            if k in out:
                out[k] = {f: x for f, x in out[k].items() if f != "claims"}
        if any(
            unsafe(result.get(k, {}).get("answer", ""))
            for k in ("original", "repeat", "without")
        ):
            out.pop("wording", None)
            out.pop("normalized", None)
        return sanitize(out)
    except ValueError:
        raise HTTPException(422, "Invalid replay request")


@app.get("/api/evaluation")
def evaluation(request: Request):
    return sanitize(
        dict(
            benchmark.progress(engine(), request.state.owner),
            archives=read(IDX / "archive.json"),
            revision=storage.load("reviews/v22-metrics") if storage.local() else None,
            prepared=benchmark.plan()["id"],
        )
    )


@app.get("/api/export/{name}")
def export(name: Literal["summary.json", "judgments.json", "coverage.json"]):
    report = storage.load(benchmark.prefix(benchmark.reviewed_plan()) + "report")
    if not report:
        raise HTTPException(404, "Report pending")
    return Response(
        enc(sanitize(report[name[:-5]])),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=" + name},
    )


@app.post("/jobs/{run}/begin")
def begin(run: str):
    try:
        return {
            "pending": benchmark.start(engine(), run),
            "ticket": storage.mac("workflow", run),
        }
    except PermissionError:
        raise HTTPException(403, "Benchmark unavailable")


class Ticket(BaseModel):
    ticket: str


@app.post("/jobs/{run}/{n}")
def run_job(run: str, n: int, t: Ticket):
    if not hmac.compare_digest(t.ticket, storage.mac("workflow", run)):
        raise HTTPException(403, "Ticket required")
    try:
        return {"state": benchmark.pair(engine(), run, n)}
    except PermissionError:
        raise HTTPException(403, "Benchmark unavailable")


@app.get("/api/comparison/{eid}")
def comparison(
    eid: str,
    field: Literal[
        "annual", "semester", "total", "minimum", "maximum", "medium", "exam", "school"
    ],
):
    """Inspect versions after answering. No additional retrieval for the model."""
    db = engine()
    clean = db.index["clean"]
    current = clean.by_id.get(eid)
    if not current or not current.get("fields"):
        raise HTTPException(404, "No approved table row")
    if db.trust.check(current):
        raise HTTPException(409, "Source cannot be revalidated")
    left = b.fact(current, field, current["code"])
    rows = []
    for item in clean.rows:
        if (
            item["edition"] == current["edition"]
            or item.get("code") != current["code"]
            or not item.get("fields")
            or b.norm(item["fields"]["name"]) != b.norm(current["fields"]["name"])
        ):
            continue
        if db.trust.check(item):
            raise HTTPException(409, "Source cannot be revalidated")
        right = b.fact(item, field, item["code"])
        if b.relationship(left, right) not in ("agreement", "edition change"):
            continue

        def value(x):
            return (
                " ".join([x["value"], x["unit"], x["frequency"]])
                if field in b.FEES
                else x["value"] + (" years" if field in ("minimum", "maximum") else "")
            )

        rows.append(
            dict(
                edition=item["edition"],
                page=item["page"],
                id=item["id"],
                changes=b.diff(value(left), value(right)),
            )
        )
    return sanitize(rows)


class Demo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["summary", "exercise", "compare"]
    choice: int = Field(default=0, ge=0, lt=len(lab.QUESTIONS), strict=True)


@app.post("/api/demo")
def public_demo(item: Demo | studio.Preset):
    db = engine()
    if isinstance(item, studio.Preset):
        q = Question(question=studio.PROMPTS[item.choice], edition=item.edition)
        return studio.execute(db, q, resolve_request(q), item)
    if item.action == "summary":
        result = lab.summary(db)
        result.update(snapshot=db.index["clean"].snapshot, presets=studio.PROMPTS)
        if storage.local():
            report = storage.load(
                benchmark.prefix(benchmark.reviewed_plan()) + "report"
            )
            result["reviewed"] = bool(report and report.get("summary"))
        return result
    if item.action == "exercise":
        return lab.exercise()
    return lab.demo(db, item.choice)


@app.post("/api/studio")
def private_studio(item: studio.Private):
    q = Question(question=item.question, edition=item.edition)
    return studio.execute(engine(), q, resolve_request(q), item)
