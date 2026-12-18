"""Session capability is memory-only in the browser. All objects live in a private store."""

import base64
import difflib
import hmac
import os
import re
import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .. import storage
from ..common import read, sha
from . import corpus, engine, provider, vision

router = APIRouter()
TTL = 3600
MAXFILES = int(os.getenv("V3_FILES", "8"))
ROOT = "v3/sessions/"


def experiment():
    path = corpus.PIN.with_name("experiment.json")
    return read(path)["plan"] if path.exists() else "none"


def saved_report(report, snapshot, owner):
    """Validate the frozen projection before returning it. No labels enter retrieval."""
    if report["plan"] != experiment() or report["snapshot"] != snapshot:
        raise ValueError("Incompatible saved experiment")
    if not report.get("complete"):
        return {
            k: report[k]
            for k in ("plan", "snapshot", "at", "count", "calls")
            if k in report
        } | dict(complete=False, rows={}, details=[])
    details = report["details"]
    modes = list(engine.MODES)
    if (
        len(details) != 150
        or report["count"] != 150
        or report["missing"]
        or len({r["run"] for r in details}) != 150
        or set(report["rows"]) != set(modes)
    ):
        raise ValueError("Incomplete or duplicate predictions")
    by_mode = {m: [r for r in details if r["mode"] == m] for m in modes}
    questions = [r["question"] for r in by_mode[modes[0]]]
    if len(set(questions)) != 30 or any(
        [r["question"] for r in rows] != questions for rows in by_mode.values()
    ):
        raise ValueError("Missing or crossed question pairs")
    if not owner:
        for row in details:
            row.pop("expected", None)
    expected_pairs = {
        (modes[i], modes[j])
        for i, j in ((0, 1), (1, 2), (1, 3), (1, 4), (2, 4), (3, 4))
    }
    order = None
    for pair in report["transitions"]:
        left, right = pair["pair"].split(" → ")
        if (left, right) not in expected_pairs:
            raise ValueError("Incompatible comparison")
        expected_pairs.remove((left, right))
        matched = pair["matched"]
        ids = [(x["qid"], x["group"]) for x in matched]
        if order is None:
            order = ids
        if ids != order or len({k for k, _ in ids}) != 30 or len(ids) != 30:
            raise ValueError("Invalid paired question IDs")
        targets = [x for x in matched if x["group"] == "target"]
        if len(targets) != 10 or sum(g == "control" for _, g in ids) != 20:
            raise ValueError("Invalid groups")
        for x, a, b in zip(matched, by_mode[left], by_mode[right], strict=True):
            if x["before"] != a["outcome"] or x["after"] != b["outcome"]:
                raise ValueError("Mismatched paired outcomes")
            b["origin"] = x["reason"]
        pair["targetChanges"] = {
            k: sum(x["before"] == "wrong" and x["after"] == k for x in targets)
            for k in ("correct", "abstain")
        }
        pair["targetAbstentions"] = sum(x["after"] == "abstain" for x in targets)
        if not owner:
            del pair["matched"]
    if expected_pairs:
        raise ValueError("Missing comparison")
    return report


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    op: Literal[
        "open",
        "upload",
        "retire",
        "prepare",
        "compare",
        "preview",
        "replay",
        "clear",
        "diff",
        "ocr",
        "review",
        "report",
        "offline",
        "saved",
    ]
    dataset: Literal["custom", "cricket"]
    token: str = Field(default="", max_length=160)
    name: str = Field(default="", max_length=160)
    data: str = Field(default="", max_length=4000000)
    clean: list[str] = Field(default_factory=list, max_length=MAXFILES)
    added: list[str] = Field(default_factory=list, max_length=MAXFILES)
    snapshot: str = Field(default="", max_length=64)
    question: str = Field(default="", max_length=600)
    format: Literal["All", "Test", "ODI", "T20I"] = "All"
    modes: list[str] = Field(default_factory=list, max_length=5)
    live: bool = False
    consent: bool = False
    doc: str = ""
    page: int = Field(default=1, ge=1, le=500)
    passage: str = ""
    run: str = ""
    slot: str = ""
    group: bool = False
    region: str = ""
    correction: str = Field(default="", max_length=8000)


def remove(prefix):
    for key in storage.keys(prefix):
        if not key.startswith(prefix):
            continue
        if storage.local():
            storage.path(key).unlink(missing_ok=True)
        else:
            from vercel.blob import sync

            sync.delete_blob(key)


def expire():
    for k in storage.keys("v3/ttl/"):
        name = k.split("/")[-1]
        if (
            re.fullmatch(r"\d+-[0-9a-f]{32}", name)
            and int(name.split("-")[0]) <= time.time()
        ):
            remove(ROOT + name + "/")
            if storage.local():
                storage.path(k).unlink(missing_ok=True)
            else:
                from vercel.blob import sync

                sync.delete_blob(k)


def valid(value, length=64):
    if not re.fullmatch("[a-f0-9]{" + str(length) + "}", value):
        raise ValueError("Invalid identifier")
    return value


class Session:
    def __init__(self, x):
        self.x = x
        sid, _, mac = x.token.partition(".")
        if not re.fullmatch(r"\d+-[a-f0-9]{32}", sid) or not hmac.compare_digest(
            storage.mac("session", [sid, x.dataset]), mac
        ):
            raise HTTPException(403, "Invalid session")
        self.sid = sid
        self.prefix = ROOT + sid + "/"
        self.check()

    def check(self):
        if int(self.sid.split("-")[0]) <= time.time() or not storage.get(
            "v3/ttl/" + self.sid
        ):
            raise HTTPException(410, "Session expired. Open a new workspace.")

    def get(self, name):
        self.check()
        return storage.load(self.prefix + name)

    def set(self, name, payload):
        try:
            self.check()
        except HTTPException:
            remove(self.prefix)
            raise
        try:
            storage.write(self.prefix + name, payload)
        except storage.Duplicate:
            if self.get(name) != payload:
                raise ValueError("Already in progress or stale selection")
        try:
            self.check()
        except HTTPException:
            remove(self.prefix)
            raise

    def raw(self, d):
        valid(d)
        data = (
            corpus.file(d + ".pdf")
            if self.x.dataset == "cricket"
            else storage.get(self.prefix + d + ".pdf")
        )
        if not data or sha(data) != d:
            raise ValueError("Missing or changed document")
        return data

    def upload(self):
        x = self.x
        if not x.name.lower().endswith(".pdf") or re.search(
            r"[/\\\x00-\x1f\u202a-\u202e]", x.name
        ):
            raise ValueError("Choose a PDF with a safe filename")
        data = base64.b64decode(x.data, validate=True)
        d = sha(data)
        old = self.get("doc-" + d)
        if old:
            return {**old["meta"], "name": old["meta"]["name"]}
        storage.reserve(self.prefix + "upload-", MAXFILES * 3)
        try:
            pages = vision.inspect(data)
        except ValueError:
            raise
        except Exception:
            raise ValueError("Cannot parse this PDF") from None
        regions = [dict(r, page=p["page"]) for p in pages for r in p["regions"]]
        meta = dict(
            digest=d,
            name=x.name,
            size=len(data),
            pages=len(pages),
            regions=regions,
            usable=any(not b["hold"] for p in pages for b in p["blocks"]),
        )
        try:
            storage.put(self.prefix + d + ".pdf", data)
        except storage.Duplicate:
            pass
        self.set("doc-" + d, dict(meta=meta, pages=pages))
        return meta

    def document(self, d):
        item = self.get("doc-" + valid(d))
        if not item:
            raise ValueError("Document not in session")
        return item

    def prepare(self):
        x = self.x
        ids = x.clean + x.added
        if not x.clean or not x.added or len(ids) > MAXFILES:
            raise ValueError("Choose usable files on both sides, up to eight total")
        if len(set(ids)) != len(ids):
            raise ValueError("Identical bytes. Remove the duplicate.")
        docs = []
        clean = []
        added = []
        for d in ids:
            doc = self.document(d)
            meta = doc["meta"]
            self.raw(d)
            reviews = {
                r["id"]: v["text"]
                for r in meta["regions"]
                if (v := self.get("review-" + r["id"]))
            }
            rows = corpus.custom(meta, doc["pages"], reviews)
            if not rows:
                raise ValueError(
                    "No usable text. Review scanned pages or replace the file."
                )
            docs.append(meta)
            (clean if d in x.clean else added).extend(rows)
        if len(clean) + len(added) > 1200:
            raise ValueError("Selection exceeds 1,200 passages. Use shorter extracts.")
        storage.reserve(self.prefix + "prepare-", 16)
        snap = sha([self.sid, uuid4().hex, ids, corpus.INDEX])
        vec = corpus.vectors(clean + added)
        book = corpus.bundle(docs, clean, added, vec, self.sid + "/" + snap)
        storage.put(self.prefix + "vec-" + snap, vec)
        self.set("snapshot-" + snap, book)
        return dict(
            snapshot=snap,
            documents=docs,
            clean=len(clean),
            added=len(added),
            overlap=len({r["text"] for r in clean} & {r["text"] for r in added}),
        )

    def load(self):
        if self.x.dataset == "cricket":
            book, mat, s = corpus.load_lab()
            if self.x.snapshot != s:
                raise ValueError("Lab changed. Reload.")
            return book, mat, s
        s = valid(self.x.snapshot)
        if self.get("retired-" + s):
            raise ValueError("Snapshot retired. Prepare a fresh comparison.")
        book = self.get("snapshot-" + s)
        if not book or book["manifest"]["scope"] != self.sid + "/" + s:
            raise ValueError("Unknown or stale snapshot")
        vec = storage.get(self.prefix + "vec-" + s)
        return book, corpus.verify(book, vec, self.raw), s

    def once(self, key, fn, *, mark_cached=False):
        old = self.get(key)
        if old:
            # Report a cache hit only on this response. Keep the signed trace intact.
            return dict(old, cached=True) if mark_cached else old
        try:
            storage.put(self.prefix + "claim-" + key, b"1")
        except storage.Duplicate:
            raise ValueError(
                "Operation pending or interrupted. Check the ledger before retrying."
            ) from None
        value = fn()
        self.set(key, value)
        return value

    def cricket_comparison(self, book, mat, snap, formats):
        """One signed session record for a retrieval-only comparison.

        The first 30 hex digits locate the record. The final byte identifies
        the trace within it. Neither questions nor IDs are shared across sessions.
        """
        x = self.x
        modes = list(dict.fromkeys(x.modes))
        batch = storage.mac(
            self.prefix + "comparison",
            [snap, engine.VERSION, engine.OPTIONS, x.question, formats, modes],
        )[:30]
        name = "comparison-" + batch
        traces = self.get(name)
        if traces is not None:
            return traces
        traces = []
        for fmt in formats:
            started = time.monotonic()
            ranked = engine.ranking(book, mat, x.question, fmt)
            elapsed = round(1000 * (time.monotonic() - started), 1)
            for mode in modes:
                trace = engine.run(
                    book, mat, snap, x.question, fmt, mode, False, ranked
                )
                trace.update(run=batch + f"{len(traces):02x}", retrievalMs=elapsed)
                traces.append(trace)
        # Racing requests can safely compute twice (no provider calls). Keep
        # the first immutable record, including its original timestamps.
        self.check()
        try:
            storage.write(self.prefix + name, traces)
        except storage.Duplicate:
            traces = self.get(name)
            if not traces:
                raise ValueError("Comparison unavailable")
        try:
            self.check()
        except HTTPException:
            remove(self.prefix)
            raise
        return traces

    def stored_trace(self, run):
        if self.x.dataset == "cricket":
            batch = self.get("comparison-" + run[:30])
            if batch:
                return run, next((t for t in batch if t["run"] == run), None)
        # Live, custom and pre-upgrade runs have individual lookup records.
        key = self.get("run-" + run)
        return key, self.get("result-" + key) if key else None

    def dispatch(self):
        x = self.x
        if x.op == "clear":
            if storage.local():
                storage.path("v3/ttl/" + self.sid).unlink(missing_ok=True)
            else:
                from vercel.blob import sync

                sync.delete_blob("v3/ttl/" + self.sid)
            remove(self.prefix)
            return dict(cleared=True)
        if x.dataset == "custom":
            if x.op == "retire":
                self.set("retired-" + valid(x.snapshot), True)
                return dict(retired=True)
            if x.op == "upload":
                return self.upload()
            if x.op == "prepare":
                return self.prepare()
            if x.op in ("ocr", "review"):
                doc = self.document(x.doc)
                r = next(
                    (r for r in doc["meta"]["regions"] if r["id"] == x.region), None
                )
                if not r:
                    raise ValueError("Missing region")
                if x.op == "review":
                    if not x.correction:
                        raise ValueError("Confirm the exact transcription first")
                    self.set(
                        "review-" + r["id"],
                        dict(
                            text=x.correction,
                            source=x.doc,
                            page=r["page"],
                            decision="User checked against image",
                        ),
                    )
                    return dict(reviewed=True)
                cache_name = "ocr-" + sha(
                    [r, vision.PROMPT, vision.SCHEMA, vision.RENDER, vision.MODEL]
                )
                previous = self.get(cache_name)
                if previous:
                    return dict(previous, hit=True)
                return self.once(
                    "ocr-"
                    + sha(
                        [r, vision.PROMPT, vision.SCHEMA, vision.RENDER, vision.MODEL]
                    ),
                    lambda: vision.transcribe(
                        self.raw(x.doc),
                        r["page"],
                        r,
                        self.get,
                        self.set,
                        provider.call,
                        x.consent,
                        lambda: not storage.get("v3/ttl/" + self.sid),
                    ),
                )
            if x.op == "preview" and not x.snapshot:
                self.document(x.doc)
                return dict(
                    image=base64.b64encode(
                        vision.render(self.raw(x.doc), x.page)
                    ).decode()
                )
        book, mat, snap = self.load()
        if (
            x.op == "offline"
            and x.dataset == "cricket"
            and len(x.modes) == 1
            and x.modes[0] in engine.MODES
        ):
            return storage.load(
                "v3/offline/"
                + snap
                + "-"
                + experiment()
                + "-"
                + str(list(engine.MODES).index(x.modes[0]))
            ) or dict(details=[])
        if x.op == "report" and x.dataset == "cricket":
            prefix = "v3/review/" if getattr(self, "owner", False) else "v3/reports/"
            keys = [
                k
                for k in storage.keys(prefix)
                if k.startswith(prefix + snap + "-" + experiment() + "-")
            ]
            if not keys:
                return dict(pending=True)
            record = storage.load(max(keys, key=lambda k: int(k.split("-")[-1])))
            return saved_report(record, snap, self.owner)
        if x.op == "saved" and x.dataset == "cricket":
            saved = storage.load("v3/saved/" + snap + "-" + experiment())
            if not saved:
                return dict(pending=True)
            for row in saved["results"]:
                for field in ("qid", "request", "attempts", "preliminary"):
                    row.pop(field, None)
            return saved
        if x.op == "preview":
            row = next(
                (
                    r
                    for r in book["rows"]
                    if r["id"] == x.passage
                    and r["doc"] == x.doc
                    and r["page"] == x.page
                ),
                None,
            )
            if not row:
                raise ValueError("Passage not in this snapshot")
            png = vision.render(self.raw(x.doc), x.page, highlight=row["boxes"])
            return dict(image=base64.b64encode(png).decode())
        if x.op == "diff" and x.dataset == "custom":

            def lines(d):
                return [
                    f"p.{r['page']}  {r['text']}" for r in book["rows"] if r["doc"] == d
                ]

            if (
                len(x.clean) != 1
                or len(x.added) != 1
                or not lines(x.clean[0])
                or not lines(x.added[0])
            ):
                raise ValueError("Select two versions")
            return dict(
                lines=list(
                    difflib.unified_diff(
                        lines(x.clean[0]), lines(x.added[0]), n=1, lineterm=""
                    )
                )[:500]
            )
        if x.op == "compare":
            if (
                not x.question
                or not x.modes
                or any(m not in engine.MODES for m in x.modes)
            ):
                raise ValueError("Provide a question and configuration")
            formats, msg = (
                engine.formats(x.question, x.format)
                if x.dataset == "cricket"
                else ([""], "")
            )
            if msg:
                return dict(clarify=msg)
            if x.dataset == "cricket" and not x.live:
                traces = self.cricket_comparison(book, mat, snap, formats)
            else:
                traces = []
                for fmt in formats:
                    started = time.monotonic()
                    ranked = engine.ranking(book, mat, x.question, fmt)
                    latency = round(1000 * (time.monotonic() - started), 1)
                    for mode in dict.fromkeys(x.modes):
                        key = sha(
                            [
                                snap,
                                engine.VERSION,
                                engine.OPTIONS,
                                x.question,
                                fmt,
                                mode,
                                x.live,
                            ]
                        )
                        trace = self.once(
                            "result-" + key,
                            lambda: dict(
                                engine.run(
                                    book,
                                    mat,
                                    snap,
                                    x.question,
                                    fmt,
                                    mode,
                                    x.live,
                                    ranked,
                                ),
                                retrievalMs=latency,
                            ),
                            mark_cached=x.live,
                        )
                        self.set("run-" + trace["run"], key)
                        if self.x.dataset == "custom" and self.get("retired-" + snap):
                            raise ValueError("Selection changed")
                        traces.append(trace)
            lookup = {r["id"]: r for r in book["rows"]}
            results = []
            for trace in traces:
                public = {
                    k: v
                    for k, v in trace.items()
                    if k not in ("request", "preliminary", "attempts")
                }
                public["audit"] = [
                    dict(e, passage=lookup[e["id"]]) for e in trace["audit"]
                ]
                results.append(public)
            return dict(results=results)
        if x.op == "replay":
            key, trace = self.stored_trace(valid(x.run, 32))
            if not trace or trace["snapshot"] != snap:
                raise ValueError("Run is outside this snapshot")
            if trace["live"] and not x.live:
                raise HTTPException(403, "Live replay requires authorization")
            result = self.once(
                "replay-" + sha([key, x.slot, x.group]),
                lambda: engine.replay(trace, x.slot, x.group),
            )
            return {
                **result,
                **{
                    k: {
                        f: v
                        for f, v in result[k].items()
                        if f not in ("request", "preliminary", "attempts")
                    }
                    for k in ["control", "variant"]
                },
            }
        raise ValueError("Unavailable operation")


@router.post("/api/v3")
def api(x: Input, request: Request):
    try:
        private = request.headers["x-verity-role"] in ("research", "owner")
        if x.op == "open":
            expire()
            sid = str(int(time.time()) + TTL) + "-" + uuid4().hex
            storage.put("v3/ttl/" + sid, b"1")
            extra = {}
            if x.dataset == "cricket":
                b, _, s = corpus.load_lab()
                extra = dict(
                    snapshot=s,
                    documents=b["documents"],
                    clean=b["count"],
                    added=len(b["rows"]) - b["count"],
                )
            return dict(
                token=sid + "." + storage.mac("session", [sid, x.dataset]),
                live=private and provider.enabled(),
                private=private,
                **extra,
            )
        if x.live or x.op == "ocr":
            if not private or not x.consent or not provider.enabled():
                raise HTTPException(
                    403,
                    "Live processing requires private access, consent and an enabled meter.",
                )
        session = Session(x)
        session.owner = request.state.owner
        storage.reserve(
            "rate/v3/" + session.sid + "/" + str(int(time.time() // 60)) + "/", 40
        )
        return session.dispatch()
    except (ValueError, TypeError, KeyError, OSError) as e:
        raise HTTPException(
            400,
            str(e)
            if type(e) is ValueError and len(str(e)) < 140
            else "Unavailable or invalid document. Check your selection.",
        ) from None
