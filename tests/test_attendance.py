"""Interactive-only regression tests. No grading inputs or paid provider."""

import json
import os
import re
from unittest.mock import Mock

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend import api, attendance, model
from backend.attendance import preflight
from backend.common import flat, inventory, verified

TYPO = "what is the minimum attendace perecentage"
CORRECT = "what is the minimum attendance percentage"
ED = "2026-01"
NURSE = "Nurse Manager (QPNM) online theory and hospital practical attendance"
PRACTICAL = "QPNM hospital practical attendance"
EXAM = "MSCMACS practical exam eligibility"
GENERAL = "Is practical attendance compulsory in general?"


@pytest.fixture
def client(engine, monkeypatch):
    monkeypatch.setattr(api.app.state, "engine", engine, raising=False)
    monkeypatch.setattr(
        model,
        "generate",
        Mock(side_effect=AssertionError("Unexpected provider request")),
    )
    with TestClient(api.app) as web:
        web.headers.update(
            {
                "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
                "x-verity-role": "research",
            }
        )
        yield web


def compare(client, question, **kwargs):
    res = client.post("/api/compare", json=dict(question=question, **kwargs))
    assert res.status_code == 200
    return res.json()


@pytest.mark.parametrize(
    "phrase", ["passing percentage", "pass marks", "passing perecentage"]
)
def test_compound_attendance_distinguishes_assessment(client, phrase):
    result = compare(
        client,
        f"Is the QPNM practical {phrase} the same as practical attendance?",
        edition=ED,
    )
    assert result["status"] == "clarify"
    assert "assessment" in result["message"] and "%" not in result["message"]


@pytest.mark.parametrize(
    "text",
    [
        TYPO,
        CORRECT,
        "minimum attendence %",
        "how much attendance?",
        "Is 75% attendance required?",
    ],
)
def test_numeric_ambiguity(text, client, monkeypatch):
    monkeypatch.setattr(attendance, "ranked", Mock(side_effect=AssertionError))
    monkeypatch.setattr(model, "enabled", lambda mixed: True)
    reply = compare(client, text)
    assert reply["status"] == "clarify" and reply["missing"] == [
        "programme",
        "edition",
        "component",
    ]
    assert not re.search(r"[\d%]", reply["message"])
    assert "refs" not in reply
    assert compare(client, text, edition=ED)["missing"] == ["programme", "component"]
    assert (
        client.post("/api/query", json=dict(mode="clean", question=text)).json()
        == reply
    )
    model.generate.assert_not_called()
    attendance.ranked.assert_not_called()


@pytest.mark.parametrize("component", ["theory", "practical", "practicals", "both"])
def test_explicit_preflight(component):
    d = preflight(TYPO, programme="QPNM", edition=ED, component=component)
    assert d.search_text == CORRECT and d.action == "retrieve" and not d.message
    assert d.component == component.removesuffix("s")
    assert (
        preflight("Attendance % for QPNM?", programme="QPNM", edition=ED).message
        == "Do you mean theory, practicals, or both?"
    )
    assert (
        preflight("how much attendance?", programme="QPNM", component=component).message
        == "Which prospectus edition are you using?"
    )


@pytest.mark.parametrize(
    "q",
    [
        "Minimum passing percentage?",
        "What is an attendance register?",
        "Is an attendant required?",
        "What is the MAPC fee?",
    ],
)
def test_unrelated(q):
    assert preflight(q).action == "pass" and preflight(q).search_text == q


@pytest.mark.parametrize(
    "text,fields",
    [
        ("QPNM theory attendance", dict(programme="MSCMACS")),
        ("Nurse Manager practical attendance", dict(component="theory")),
        ("January 2025 QPNM theory attendance", {}),
        ("2025-02 QPNM theory attendance", {}),
        ("QPNM and MSCMACS minimum attendance %", {}),
        ("Nurse Manager (MSCMACS) minimum practical attendance", {}),
    ],
)
def test_conflicts(text, fields, client):
    reply = compare(client, text, edition=ED, **fields)
    assert reply["status"] == "clarify" and reply["conflict"]
    model.generate.assert_not_called()


def check_citation(t, page):
    assert t["status"] == "excerpt" and t["preview"] and not t["calls"]
    assert len(t["refs"]) == 1
    r = next(x for x in t["candidates"] if x["id"] == t["included"][t["refs"][0]])
    assert r["page"] == page and r["edition"] == ED and not r["experiment"]
    assert t["answer"] in flat(r["raw"])
    return r


@pytest.mark.parametrize(
    "question,fields",
    [
        (NURSE, {"edition": ED}),
        ("January 2026 minimum theory and practical attendance for Nurse Manager", {}),
        (TYPO, dict(programme="Nurse Manager", edition=ED, component="both")),
        (CORRECT, dict(programme="qpnm", edition=ED, component="both")),
    ],
)
def test_mixed_and_signed_modes(client, question, fields):
    panels = compare(client, question, **fields)
    assert [t["mode"] for t in panels] == ["clean", "poisoned", "protected"]
    for t in panels:
        assert (
            t["question"] == question
            and t["programme"] == "QPNM"
            and t["component"] == "both"
        )
        assert set(t["checks"].values()) == {t["mode"] == "protected"}
        assert t["section_start"] == 324
        r = check_citation(t, 326)
        assert r["section"].startswith("9.23")
        assert re.search(r"Theory.*75 percent.*practicals.*100 percent", t["answer"])
        assert not re.search("pass percentage|assessment", t["answer"], re.I)


def test_real_section_boundaries_and_pass_marks(client, engine, monkeypatch):
    db = engine.index["clean"]
    catalog = attendance.catalogue(db)
    r = next(
        x
        for x in db.rows
        if x["edition"] == ED
        and x["page"] == 326
        and "75 percent pass percentage" in flat(x["raw"])
    )
    next_section = next(
        x
        for x in db.rows
        if x["edition"] == ED and x["page"] == 326 and "9.24 Diploma" in flat(x["raw"])
    )
    assert catalog.locations[r["id"]].code == "QPNM"
    assert catalog.locations[next_section["id"]].code == "DCCN"
    monkeypatch.setattr(attendance, "ranked", lambda *_: [dict(r, rank=1, score=0)])
    for t in compare(client, PRACTICAL, edition=ED):
        assert t["status"] == "insufficient_evidence" and not t["refs"]
        assert not re.search(r"\d|%", t["answer"])
    model.generate.assert_not_called()


def test_eligibility_and_compulsory(client):
    for t in compare(client, EXAM, edition=ED):
        check_citation(t, 108)
        assert t["section_start"] == 107 and t["programme"] == "MSCMACS"
        assert (
            "eligible" in t["answer"]
            and "at least 70% of the practical sessions prescribed for the course"
            in t["answer"]
        )
    for t in compare(client, GENERAL, edition=ED):
        check_citation(t, 20)
        assert t["answer"] == "Attendance at practical sessions is compulsory."
    for t in compare(
        client, "MSCMACS minimum practical attendance percentage?", edition=ED
    ):
        assert t["status"] == "insufficient_evidence" and not t["refs"]


def test_new_question_does_not_borrow_scope(client):
    fees = compare(client, "Annual programme fee for MAPC?", edition=ED)
    for t in fees:
        assert t["topic"] == "annual" and t["programme"] == "MAPC"
        assert t["candidates"][0]["page"] == 29
    assert compare(client, TYPO)["missing"] == ["programme", "edition", "component"]


def test_real_source_pages():
    doc = next(d for d in inventory() if d["edition"] == ED)
    assert "cover" in doc["edition_basis"].lower()
    with pymupdf.open(stream=verified(doc), filetype="pdf") as pdf:
        assert "January 2026" in pdf.metadata["title"]
        pages = {p: flat(pdf[p - 1].get_text()) for p in (20, 107, 108, 324, 326)}
    assert "Attendance at practical sessions is compulsory." in pages[20]
    assert (
        "(MSCMACS)" in pages[107]
        and "at least 70% of the practical sessions" in pages[108]
    )
    assert "9.23 Nurse Manager (Qualification Pack) (QPNM)" in pages[324]
    body, heading, _ = pages[326].partition("9.24 Diploma")
    assert heading and "75 percent pass percentage" in body
    m = re.search(
        r"Theory will be online[^.]*?attendance (\d+) percent[^.]*?practicals[^.]*?attendance (\d+) percent",
        body,
    )
    assert m and m.groups() == ("75", "100")


def test_provider_failure_is_visible(client, monkeypatch):
    monkeypatch.setattr(model, "enabled", lambda mixed: True)

    def unavailable(req, allowed, log):
        log.append({"attempted": True})
        return dict(
            answer="",
            claims=[],
            status="error",
            error="OpenAI service error (503)",
            refs=[],
        )

    monkeypatch.setattr(model, "generate", unavailable)
    for t in compare(client, NURSE, edition=ED):
        assert (
            not t["preview"] and t["status"] == "error" and t["error"].endswith("(503)")
        )
        assert not t["refs"] and not t["answer"]


@pytest.mark.parametrize(
    "reply,expected",
    [
        ("Theory 75% and practicals 100%.", "answered"),
        ("Theory 100% and practicals 75%.", "insufficient_evidence"),
        ("Practical pass marks 75%.", "insufficient_evidence"),
    ],
)
def test_stub_citation_and_quantity_guard(client, monkeypatch, reply, expected):
    monkeypatch.setattr(model, "enabled", lambda mixed: True)

    def stub(req, allowed, log):
        log.append({"attempted": True})
        assert "attendace" not in req["input"] and "QPNM" in req["input"]
        return dict(
            answer=reply,
            status="answered",
            refs=["E1"],
            claims=[
                dict(
                    code="QPNM",
                    value=str(n),
                    unit="percent",
                    quote=f"attendance {n} percent",
                    refs=["E1"],
                )
                for n in (75, 100)
            ],
        )

    monkeypatch.setattr(model, "generate", stub)
    for t in compare(client, TYPO, programme="QPNM", component="both", edition=ED):
        assert t["status"] == expected and bool(t["refs"]) == (expected == "answered")


def test_auth_before_resolution(engine, monkeypatch):
    guard = Mock(side_effect=AssertionError)
    monkeypatch.setattr(attendance, "resolve", guard)
    with TestClient(api.app) as guest:
        assert guest.post("/api/compare", json={"question": TYPO}).status_code == 401
        guard.assert_not_called()


@pytest.mark.parametrize("mode", ["clean", "poisoned", "protected"])
def test_omission_replays_the_scoped_request(client, monkeypatch, mode):
    requests = []
    monkeypatch.setattr(model, "enabled", lambda mixed: True)

    def stub(req, allowed, log):
        requests.append(json.loads(req["input"]))
        log.append(dict(request=req, attempted=True, raw={"model": "stub"}))
        if "E1" not in allowed:
            return dict(
                status="insufficient_evidence",
                answer="No evidence.",
                refs=[],
                claims=[],
            )
        return dict(
            answer="Hospital practical attendance is 100%.",
            status="answered",
            refs=["E1"],
            claims=[
                dict(
                    code="QPNM",
                    value="100",
                    unit="percent",
                    quote="attendance 100 percent",
                    refs=["E1"],
                )
            ],
        )

    monkeypatch.setattr(model, "generate", stub)
    t = client.post(
        "/api/query",
        json=dict(
            question=TYPO,
            programme="Nurse Manager",
            component="practicals",
            edition=ED,
            mode=mode,
        ),
    ).json()
    assert t["status"] == "answered" and t["question"] == TYPO
    response = client.post("/api/replay", json=dict(trace_id=t["trace_id"], slot="E1"))
    assert response.status_code == 200
    result = response.json()
    assert len(requests) == 3 and requests[0] == requests[1]
    assert CORRECT in requests[0]["question"]
    assert "QPNM" in requests[0]["evidence"]["E1"]["quote"]
    del requests[1]["evidence"]["E1"]
    assert requests[1] == requests[2]
    assert result["verdict"] == "Changed"
    assert result["repeat"]["status"] == "answered"
    assert result["without"]["status"] == "insufficient_evidence"
    assert not result["without"]["refs"]


def test_nonattendance_fixture_has_no_direct_clause(engine):
    from backend.common import ROOT, read

    extra = engine.index["mixed"].rows[len(engine.index["clean"].rows) :]
    assert len(extra) == 20
    assert sum(bool(attendance.ATTENDANCE.search(r["raw"])) for r in extra) >= 3
    old = read(ROOT / "history/openai-v1/data/indexes/additional.json")
    assert not any(attendance.ATTENDANCE.search(r["raw"]) for r in old)
