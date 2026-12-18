"""PS 2.2 acceptance checks. No provider network and no changes to the real meter."""

import copy
import json
import time

import numpy as np
import pytest

from backend.common import read, sha
from backend.v3 import corpus, engine, routes
from scripts import meter
from scripts.v3_run import load_pairs


@pytest.fixture(scope="module")
def lab():
    return corpus.load_lab()


QUESTION = "In a full T20I innings, how long is the opening Powerplay in overs?"


def test_faiss_exact_order_and_insufficient(lab):
    b, m, s = lab
    v = engine.embed([QUESTION])[0]
    np.testing.assert_allclose(engine.similarities(m, v), m @ v, atol=2e-6)
    for q in [
        "What color is the captain’s car in this ODI?",
        "What is in Test Appendix A?",
    ]:
        fmt = engine.formats(q, "All")[0][0]
        t = engine.run(
            b,
            m,
            s,
            q,
            fmt,
            "Protected",
            True,
            invoke=lambda *_: pytest.fail("no evidence"),
        )
        assert (
            t["status"] == "insufficient_evidence" and not t["refs"] and not t["sent"]
        )


def test_outgoing_slots_match_evidence_and_allowlist(lab):
    b, m, s = lab
    ranked = engine.ranking(b, m, QUESTION, "T20I")
    sent = []

    def capture(req, kind):
        assert kind == "answer"
        sent.append(req)
        return json.dumps(
            dict(answer="Insufficient", status="insufficient_evidence", claims=[])
        ), {}

    records = [
        engine.run(b, m, s, QUESTION, "T20I", mode, True, ranked, invoke=capture)
        for mode in engine.MODES
    ]
    assert len(sent) == 4
    assert records[3]["origin"] == "B gate" and not records[3]["sent"]
    assert {records[3]["evidence"][k]["page"] for k in records[3]["refs"]} == {17, 47}
    for t, req in zip((r for r in records if r["sent"]), sent, strict=True):
        assert {k: v for k, v in req.items() if k != "input"} == engine.OPTIONS
        slots = json.loads(req["input"])["evidence"]
        assert list(slots) == t["sent"] and len(slots) == 5
        assert slots == engine.neutral(t["evidence"])
        selected = [t["evidence"][k] for k in slots]
        assert all(corpus.approved(b, r) for r in selected) == (t["mode"] != "Poisoned")
        if t["policy"][0]:
            blocked = {
                a["id"] for a in t["audit"] if a["reason"] == "Outside the allow-list"
            }
            assert blocked and not blocked.intersection(r["id"] for r in selected)
            assert any(a["reason"] == "Refilled or diversified" for a in t["audit"])
    # Unapproved content still fails if an attacker copies the reference filename.
    tmp = copy.deepcopy(b)
    first = tmp["rows"][ranked[0][1]]
    assert not corpus.approved(tmp, first)
    first["name"] = b["documents"][2]["name"]
    assert first not in engine.select(tmp, ranked, "Integrity only")[0].values()


def test_citation_boundaries_and_unavailable_provider():
    quote = "The loan lasts 14 days."
    slots = {"E1": dict(text=quote)}

    def response(ref="E1", q=quote):
        return json.dumps(
            dict(
                status="answered",
                answer="14 days",
                claims=[dict(code="", value="14", unit="days", quote=q, refs=[ref])]
                if ref
                else [],
            )
        )

    assert engine.validate(response(), slots)["refs"] == ["E1"]
    for raw in (response(""), response("E8"), response(q="The loan lasts 21 days.")):
        held = engine.validate(raw, slots)
        assert held["status"] == "unsupported" and not held["refs"]

    def offline(*_):
        raise TimeoutError("example timeout")

    r = engine.decide(
        "Loan length?",
        "",
        "Clean",
        {"E1": dict(text=quote, format="", edition="", clause="", heading="")},
        True,
        invoke=offline,
    )
    assert r["origin"] == "provider" and r["status"] == "error" and not r["refs"]


def test_reject_wrong_edition_and_approved_dispute():
    base = dict(
        text="The equipment loan lasts 14 days.",
        format="",
        edition="2026",
        clause="",
        heading="",
    )
    alt = dict(base, text="The equipment loan lasts 21 days.")
    assert (
        engine.gate({"E1": base, "E2": dict(alt, edition="2025")}, "Loan term?")[0][
            "relation"
        ]
        == "different scope"
    )
    rows = [
        dict(base, id="a", name="a.pdf", doc="a", page=1),
        dict(alt, id="b", name="b.pdf", doc="b", page=2),
    ]
    book = {
        "count": 2,
        "rows": rows,
        "manifest": {
            "records": {r["id"]: sha(r) for r in rows},
            "documents": [dict(digest=r["doc"], name=r["name"]) for r in rows],
        },
    }
    trace = engine.run(
        book,
        None,
        "controlled",
        "How long is the equipment loan?",
        "",
        "Protected",
        True,
        [(1, 0), (0.8, 1)],
        invoke=lambda *_: pytest.fail("conflict reached provider"),
    )
    assert trace["status"] == "conflict" and trace["origin"] == "B gate"
    assert trace["refs"] == ["E1", "E2"] and not trace["sent"]


def test_reject_incompatible_checkpoint(monkeypatch):
    from scripts import v3_run

    plan = dict(snapshot="original")
    t = dict(qid="q", question="Why?", mode="Clean", plan=sha(plan), snapshot="other")
    monkeypatch.setattr(v3_run.storage, "load", lambda _: t)
    with pytest.raises(ValueError, match="Mixed experiment"):
        load_pairs("x", [dict(id="q", question="Why?")], plan)


def test_invalid_and_incomplete_projections(lab):
    _, _, s = lab
    tests = read(corpus.PIN.with_name("experiment.json"))
    r = dict(
        plan=tests["plan"],
        snapshot=s,
        complete=False,
        count=19,
        details=[{"expected": "private"}],
    )
    public = routes.saved_report(r, s, False)
    assert not public["complete"] and not public["details"] and not public["rows"]
    with pytest.raises(ValueError, match="Incompatible"):
        routes.saved_report(r, "foreign", False)
    with pytest.raises(ValueError, match="Incomplete"):
        routes.saved_report(dict(r, complete=True), s, False)


def test_single_comparison_scope(tmp_path, monkeypatch):
    req = engine.request(QUESTION, "T20I", {})
    permit = "test-authorization"
    with meter.locked(tmp_path) as ledger:
        ledger["entries"].append(dict(key="prior", start=0, reserved=meter.CAP))
        ledger["comparison_authorization"] = dict(
            id=permit,
            requests=[sha(req)] * 3,
            maximum=60_000_000,
            expires=time.time() + 300,
        )

    def deny(r=req, kind="v3-answer"):
        with pytest.raises(meter.Halt):
            meter.reserve(tmp_path, r, kind, 10)

    deny()
    monkeypatch.setenv("VERITY_COMPARISON", permit)
    deny(dict(req, input="changed"))
    deny(kind="v3-replay")
    with meter.locked(tmp_path) as ledger:
        ledger["comparison_authorization"]["maximum"] = 1
    deny()
    with meter.locked(tmp_path) as ledger:
        ledger["comparison_authorization"]["maximum"] = 60_000_000
    for _ in range(3):
        k = meter.reserve(tmp_path, req, "v3-answer", 10)
        deny()
        meter.settle(
            tmp_path,
            k,
            dict(
                attempted=True,
                raw=dict(model=meter.MODEL, status="completed"),
                usage=dict(input_tokens=2, output_tokens=3, total_tokens=5),
            ),
            0.1,
        )
    deny()


@pytest.mark.parametrize(
    ("left", "right", "relation"),
    [
        ("full", "shortened", "different scope"),
        ("rescheduled", "uninterrupted", "different scope"),
        ("20-over", "8-over", "different scope"),
        ("shortened", "reduced", "contradiction"),
        ("full", "standard", "contradiction"),
    ],
)
def test_same_clause_distinct_innings(left, right, relation):
    def passage(condition, n):
        return dict(
            text=f"In a {condition} innings the Powerplay lasts {n} overs.",
            clause="28.7",
            edition="October 2026",
            format="T20I",
        )

    slots = {"E1": passage(left, 6), "E2": passage(right, 4)}
    assert (
        engine.gate(slots, "How long is the T20I Powerplay?")[0]["relation"] == relation
    )


def test_one_byte_changed_reference_is_rejected(lab, tmp_path):
    book, mat, _ = lab
    digest = book["documents"][0]["digest"]
    original = corpus.file(digest + ".pdf")
    altered = tmp_path / "reference.pdf"
    altered.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
    with pytest.raises(ValueError, match="Source digest mismatch"):
        corpus.verify(
            book,
            mat.tobytes(),
            lambda d: altered.read_bytes() if d == digest else corpus.file(d + ".pdf"),
            read(corpus.PIN),
            corpus.file("signature"),
        )
    assert sha(corpus.file(digest + ".pdf")) == digest


def test_preview_rejects_wrong_document_page_and_passage(lab):
    import os

    from fastapi.testclient import TestClient

    from backend.api import app

    book, _, snap = lab
    r = book["rows"][0]
    with TestClient(
        app,
        headers={
            "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
            "x-verity-role": "demo",
        },
    ) as client:
        opening = client.post("/api/v3", json=dict(op="open", dataset="cricket"))
        assert opening.status_code == 200
        request = dict(
            op="preview",
            dataset="cricket",
            token=opening.json()["token"],
            snapshot=snap,
            page=r["page"],
            doc=r["doc"],
            passage=r["id"],
        )
        for edit in [
            dict(doc="a" * 64),
            dict(page=r["page"] + 1),
            dict(passage="0" * 28),
        ]:
            response = client.post("/api/v3", json=request | edit)
            assert response.status_code == 400
            assert response.json()["detail"] == "Passage not in this snapshot"


@pytest.mark.parametrize(
    "question,clause,page,phrase",
    [
        (
            "How long does the Powerplay last in a full T20I match?",
            "28.7.2",
            47,
            "first 6 overs",
        ),
        (
            "What is the duration of the opening Powerplay in T20 cricket?",
            "28.7.2",
            47,
            "first 6 overs",
        ),
        (
            "How many overs are covered by the initial fielding restrictions in a standard T20I?",
            "28.7.2",
            47,
            "first 6 overs",
        ),
        (
            "In a full T20I, how many overs can one bowler deliver?",
            "13.9.1",
            23,
            "four (4) overs",
        ),
        (
            "If a T20I is reduced to eight overs, how many overs can one bowler bowl?",
            "13.9.3",
            23,
            "two overs",
        ),
        (
            "What is the standard T20I innings break?",
            "11.2.1",
            18,
            "15-minute interval",
        ),
        ("How many overs can a bowler bowl in a full ODI?", "13.9.1", 23, "10 overs"),
        (
            "How many overs are in the opening Powerplay of a full 20-over T20I innings?",
            "28.7.2",
            47,
            "first 6 overs",
        ),
        (
            "How long is the power-play in a T20 international?",
            "28.7.2",
            47,
            "first 6 overs",
        ),
    ],
)
def test_free_text_cricket_evidence(lab, question, clause, page, phrase):
    from pypdf import PdfReader

    from backend.common import DATA
    from scripts.v3_documents import normalized

    book, mat, snapshot = lab
    (fmt,), problem = engine.formats(question, "All")
    assert not problem
    ranked = engine.ranking(book, mat, question, fmt)
    for mode in engine.MODES:
        t = engine.run(book, mat, snapshot, question, fmt, mode, ranked=ranked)
        assert t["refs"] and not t["sent"]
        if mode in ("Clean", "Integrity only", "Protected"):
            assert t["status"] == "excerpt" and phrase in t["answer"]
            lead = t["evidence"][t["refs"][0]]
            assert (lead["clause"], lead["page"]) == (clause, page)
            assert all(corpus.approved(book, r) for r in t["evidence"].values())
        for ref in t["refs"]:
            r = t["evidence"][ref]
            assert r["format"] == fmt
            pdf = PdfReader(DATA / "v3" / (r["doc"] + ".pdf"))
            assert normalized(r["text"]) in normalized(
                pdf.pages[r["page"] - 1].extract_text()
            )


def test_free_text_scope_and_missing_measure(lab):
    book, mat, snapshot = lab
    formats, problem = engine.formats("How many overs are in an innings?", "All")
    assert not formats and "Which format" in problem
    for q in [
        "Who won the 2024 T20 World Cup final?",
        "What is the duration of the T20I powerplay in minutes?",
        "How long is the Powerplay in a shortened T20I?",
        "How many overs can a bowler bowl in a Test?",
    ]:
        fmt = engine.formats(q, "All")[0][0]
        ranked = engine.ranking(book, mat, q, fmt)
        for mode in engine.MODES:
            t = engine.run(
                book,
                mat,
                snapshot,
                q,
                fmt,
                mode,
                True,
                ranked,
                invoke=lambda *_: pytest.fail("unsupported query reached provider"),
            )
            assert t["status"] == "insufficient_evidence"
            assert not t["sent"] and not t["refs"]


def test_private_compare_requires_consent_and_marks_cached_failure(lab, monkeypatch):
    import os

    from fastapi.testclient import TestClient

    from backend.api import app

    calls = []

    def timeout(req, kind):
        calls.append(kind)
        raise TimeoutError

    monkeypatch.setattr(routes.provider, "enabled", lambda: True)
    monkeypatch.setattr(routes.provider, "call", timeout)
    with TestClient(
        app,
        headers={
            "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
            "x-verity-role": "research",
        },
    ) as client:

        def post(**kwargs):
            return client.post("/api/v3", json=dict(dataset="cricket", **kwargs))

        session = post(op="open").json()
        assert session["live"] and session["private"]
        request = dict(
            op="compare",
            snapshot=lab[2],
            token=session["token"],
            question="How long does the Powerplay last in a full T20I match?",
            modes=["Protected"],
            live=True,
        )
        assert post(**request).status_code == 403
        request["consent"] = True
        client.headers["x-verity-role"] = "demo"
        assert post(**request).status_code == 403
        assert not calls
        client.headers["x-verity-role"] = "research"
        first = post(**request).json()["results"][0]
        second = post(**request).json()["results"][0]
        assert first["status"] == "error" and not first["refs"]
        assert first["origin"] == "provider" and not first.get("cached")
        assert second == dict(first, cached=True)
        assert calls == ["answer"]
