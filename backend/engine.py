from functools import lru_cache
from time import perf_counter
from uuid import uuid4

from . import applicability as b
from . import model, policy, storage
from .common import fixture, now
from .display import intervention
from .search import PARAMS, Search, scope
from .trust import Trust

MODES = {
    "clean": ("clean", False, False),
    "poisoned": ("mixed", False, False),
    "integrity_only": ("mixed", True, False),
    "applicability_only": ("mixed", False, True),
    "protected": ("mixed", True, True),
}


def store(trace):
    storage.write("traces/" + trace["trace_id"], trace)


def load(tid):
    return storage.load("traces/" + tid)


def cited(refs, inc):
    return [
        dict(
            ref=k,
            **{
                f: inc[k][f]
                for f in (
                    "id",
                    "doc",
                    "edition",
                    "page",
                    "section",
                    "locator",
                    "raw",
                )
            },
        )
        for k in refs
    ]


def select(pool, trust, apply_b, code, edition):
    excluded = {}
    inc = {}
    refills = []
    checked = {}
    for r in pool:
        reason = trust.check(r, checked) if trust else None
        if r.get("ocr") and not reason:
            excluded[r["id"]] = dict(
                check="Quality", reason="Scanned source requires numeric review"
            )
        elif reason:
            excluded[r["id"]] = dict(check="A", reason=reason)
        elif apply_b and (reason := b.screen(b.project({"s": r})["s"], code, edition)):
            excluded[r["id"]] = dict(check="B", reason=reason)
        elif len(inc) < PARAMS["included"]:
            inc[f"E{len(inc) + 1}"] = r
            if r["rank"] > PARAMS["included"]:
                refills.append(r["id"])
    return inc, excluded, refills


def elapsed(start):
    return round(1000 * (perf_counter() - start), 2)


class Engine:
    def __init__(self, *, preparing=False):
        if not preparing or storage.HOSTED:
            storage.hydrate()
        fixture()
        self.trust = Trust()
        clean = Search("clean")
        self.index = {"clean": clean, "mixed": Search("mixed", clean)}
        if self.index["mixed"].snapshot != self.index["clean"].snapshot:
            raise ValueError("Rebuild mixed index")
        self.trust.audit(clean.rows)
        if self.trust.error:
            raise ValueError("Cannot serve unverified approved index")
        self.config = model.settings()

    @lru_cache(maxsize=64)
    def pool(self, name, q, edition):
        return self.index[name].pool(q, edition)

    def query(
        self,
        q,
        selected,
        mode,
        save=True,
        scored=False,
        preview_only=False,
        original=None,
    ):
        start = perf_counter()
        name, A, B = MODES[mode]
        db = self.index[name]
        trace = dict(
            trace_id=uuid4().hex,
            timestamp=now(),
            mode=mode,
            question=original or q,
            search_question=q,
            selected=selected,
            edition=None,
            settings=self.config,
            snapshot=db.snapshot,
            index=db.version,
            parameters=PARAMS,
            checks=dict(A=A, B=B),
            timing={},
            claims=[],
            citations=[],
            refs=[],
            candidates=[],
            included={},
            refills=[],
            excluded={},
            reasons=[],
            calls=[],
            retries=0,
            error=None,
            preview=preview_only or not model.enabled(name == "mixed"),
            scored=scored,
        )

        def finish(status, answer, refs=None, **kwargs):
            trace.update(status=status, answer=answer, **kwargs)
            if refs:
                trace["refs"] = refs
                trace["citations"] = cited(refs, inc)
            trace["timing"]["total_ms"] = elapsed(start)
            trace["intervention"] = intervention(trace)
            if save:
                store(trace)
            return trace

        try:
            edition = scope(q, selected)
        except ValueError as e:
            return finish("clarify", str(e))
        trace["edition"] = edition
        if name == "mixed":
            fixture()
        code = db.parse(q)
        t = policy.topic(q)
        trace.update(programme=code, topic=t)
        # Fresh retrieval for scored queries. Exact search is deterministic.
        pool = db.pool(q, edition) if scored else self.pool(name, q, edition)
        trace["candidates"] = pool
        trace["timing"]["retrieval_ms"] = elapsed(start)
        check = perf_counter()
        inc, excluded, refills = select(
            pool, self.trust if A else None, B, code, edition
        )
        trace.update(
            excluded=excluded,
            included={k: r["id"] for k, r in inc.items()},
            refills=refills,
        )
        trace["timing"]["checks_ms"] = elapsed(check)
        if A and self.trust.error:
            return finish("error", "", error=self.trust.error)
        if not inc:
            return finish(
                "insufficient_evidence", "No evidence remains for this question."
            )
        if B:
            decision = policy.conflict(b.project(inc), t) or b.disposition(
                b.project(inc), t, code, edition
            )
            if decision:
                trace["reasons"].append(decision[1])
                return finish(*decision)
        if trace["preview"]:
            result = policy.preview(inc, t, code)
            if result:
                return finish("excerpt", *result)
            return finish(
                "preview",
                "Evidence retrieved. OpenAI generation is disabled.",
            )
        gen = perf_counter()
        feedback = ""
        for attempt in range(2 if B else 1):
            req = model.request(q, edition, inc, self.config, feedback, code, t)
            out = model.generate(req, inc, trace["calls"])
            trace["timing"]["generation_ms"] = elapsed(gen)
            why = policy.support(out, inc, q) or (
                b.support(out, b.project(inc), q, code, edition)
                if B and t not in policy.POLICIES
                else None
            )
            if not why:
                if out["status"] == "conflict" and not out["refs"]:
                    out.update(
                        status="error",
                        answer="",
                        error="Model reported a conflict without supporting citations",
                    )
                return finish(**out)
            trace["reasons"].append(why)
            feedback = (
                "Correct the prior unsupported output. "
                + why
                + ". Copy the exact requested field and include its unit."
            )
            trace["retries"] = int(B)
        return finish(
            "insufficient_evidence",
            "A cited claim could not be verified against the available evidence.",
        )
