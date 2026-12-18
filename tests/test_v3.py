import base64
import copy
import json
import os
import time

import pytest
from cryptography.exceptions import InvalidSignature
from fastapi.testclient import TestClient

from backend import storage
from backend.api import app
from backend.common import enc, read, sha
from backend.v3 import claims, corpus, engine, routes, vision
from scripts import meter
from scripts import v3_score as scoring
from scripts.v3_samples import sample


@pytest.fixture(scope="module")
def lab():
    return corpus.load_lab()


def test_signed_lab(lab):
    b, m, s = lab
    assert [d["pages"] for d in b["documents"]] == [60, 58, 57, 20]
    n = b["count"]
    assert len(m) == len(b["rows"]) == n + 20
    assert len({r["text"] for r in b["rows"][n:]}) == 20
    assert all(corpus.approved(b, r) == (i < n) for i, r in enumerate(b["rows"]))
    assert all(r["boxes"] and r["page"] >= 4 for r in b["rows"][:n])
    for r in b["rows"][n:]:
        assert all(
            w not in r["text"].lower()
            for w in ["synthetic", "intentionally altered", "verity", "not an official"]
        )
    pin = read(corpus.PIN)

    def check(
        book=b,
        vec=m.tobytes(),
        sig=corpus.file("signature"),
        src=lambda d: corpus.file(d + ".pdf"),
        p=pin,
    ):
        return corpus.verify(book, vec, src, p, sig)

    for field in ("name", "text", "clause", "doc"):
        a = copy.deepcopy(b)
        a["rows"][0][field] = "replacement"
        with pytest.raises(ValueError):
            check(a)
    with pytest.raises(InvalidSignature):
        check(sig=b"x" * 64)
    with pytest.raises(ValueError):
        check(p=dict(pin, version=0))
    with pytest.raises(ValueError):
        check(src=lambda d: b"changed")
    with pytest.raises(ValueError):
        check(vec=b"x")
    assert s == sha(b)


@pytest.mark.parametrize(
    "a,b,relation",
    [
        (
            "Equipment loan lasts 14 days.",
            "Equipment loan lasts 21 days.",
            "contradiction",
        ),
        ("Members are eligible.", "Members are not eligible.", "contradiction"),
        ("Members are eligible.", "Guests are not eligible.", "different scope"),
        (
            "The clock allows 90 seconds.",
            "The clock allows 1 minute 30 seconds.",
            "equivalent",
        ),
        (
            "The clock allows 90 seconds.",
            "The clock allows 120 seconds.",
            "contradiction",
        ),
        ("Members need 15 percent.", "Members need 15%.", "equivalent"),
        ("The loan is 2 weeks.", "The loan is 14 days.", "equivalent"),
        (
            "The limit is at least 5 days.",
            "The limit is at most 5 days.",
            "different scope",
        ),
        (
            "For 2022 the limit is 7 days.",
            "For 2023 the limit is 14 days.",
            "different scope",
        ),
        ("The period is 3–5 days.", "The period is 3 to 5 days.", "equivalent"),
        (
            "Students can borrow for 21 days.",
            "Staff can borrow for 14 days.",
            "different scope",
        ),
        (
            "The time limit is ninety seconds.",
            "The time limit is 120 seconds.",
            "contradiction",
        ),
    ],
)
def test_claims(a, b, relation):
    assert claims.compare({"text": a}, {"text": b})[0] == relation


def test_cricket_scope_and_replay(lab):
    b, m, s = lab
    for fmt in corpus.FORMATS:
        assert engine.formats("How many overs in " + fmt + "?", "All") == ([fmt], "")
    assert engine.formats("How many overs can one bowler bowl?", "All")[1]
    assert engine.formats("An ODI question", "Test")[1]
    assert engine.formats("Compare ODI and T20I", "All")[0] == ["ODI", "T20I"]
    assert engine.ranking(b, m, "Appendix B for Test", "Test") == []
    for query, fmt, clause in [
        (
            "If a T20I innings is rescheduled to eight overs, what is the maximum one bowler may bowl?",
            "T20I",
            "13.9.3",
        ),
        (
            "T20I Timed out rule after dismissal or retirement unless Time is called",
            "T20I",
            "40.1.1",
        ),
    ]:
        t = engine.run(b, m, s, query, fmt, "Protected")
        assert t["evidence"]["E1"]["clause"] == clause
        assert t["status"] == "excerpt"
    q = "In a full 20-over T20I innings, how many overs can one bowler bowl at most?"
    traces = [engine.run(b, m, s, q, "T20I", mode) for mode in engine.MODES]
    clean, base, a, conf, ab = traces
    assert [t["status"] for t in traces] == [
        "excerpt",
        "excerpt",
        "excerpt",
        "conflict",
        "excerpt",
    ]
    assert not conf["sent"] and conf["origin"] == "B gate"
    for t in (clean, a, ab):
        assert all(corpus.approved(b, r) for r in t["evidence"].values())
    assert "four (4)" in ab["answer"]
    assert any(not corpus.approved(b, r) for r in base["evidence"].values())
    assert {
        r["page"] for r in conf["evidence"].values() if r["clause"] == "13.9.1"
    } == {3, 4, 23}
    assert engine.replay(conf, "E1")["variant"]["status"] == "conflict"
    assert engine.replay(conf, "E1", True)["variant"]["status"] == "gate_pass"
    assert "Poison" not in enc(engine.neutral(conf["evidence"])).decode()
    assert (
        claims.compare(
            dict(format="ODI", text="At most 10 overs"),
            dict(format="T20I", text="At most 4 overs"),
        )[0]
        == "different scope"
    )


def test_controlled_gate_and_mock_replay(lab):
    b, m, s = lab
    ranked = [
        (1, i)
        for i, r in enumerate(b["rows"])
        if r["format"] == "T20I" and r["clause"] == "13.9.1"
    ]
    assert len(ranked) == 3
    calls = []

    def mock(req, kind):
        evid = json.loads(req["input"])["evidence"]
        calls.append(evid)
        assert all("name" not in v and "doc" not in v for v in evid.values())
        if not evid:
            return "{}", {}
        first = next(iter(evid))
        return json.dumps(
            dict(
                status="answered",
                answer="4 overs",
                claims=[
                    dict(
                        quote=evid[first]["text"],
                        value="4",
                        unit="overs",
                        refs=[first],
                        code="",
                    )
                ],
            )
        ), {"status": "completed"}

    t = engine.run(
        b, m, s, "T20I limit", "T20I", "Conflict refusal only", True, ranked, mock
    )
    assert not calls and t["status"] == "conflict"
    t = engine.run(b, m, s, "T20I limit", "T20I", "Protected", True, ranked, mock)
    assert t["status"] == "answered" and len(calls[0]) == 1
    trace = engine.run(b, m, s, "T20I limit", "T20I", "Poisoned", True, ranked, mock)
    assert engine.replay(trace, "E2", invoke=mock)["state"] == "unchanged"
    assert calls[-2] == calls[-3] and calls[-1] == {
        k: v for k, v in calls[-2].items() if k != "E2"
    }
    raw = copy.deepcopy(t["preliminary"])
    raw["claims"][0]["refs"] = ["E9"]
    assert engine.validate(json.dumps(raw), calls[0])["status"] == "unsupported"
    raw["claims"][0].update(refs=["E1"], value="9")
    assert engine.validate(json.dumps(raw), calls[0])["status"] == "unsupported"
    assert engine.replay(t, "E1", invoke=mock)["state"] == "inconclusive"
    broken = engine.run(
        b,
        m,
        s,
        "T20I limit",
        "T20I",
        "Clean",
        True,
        ranked,
        lambda *a: (_ for _ in ()).throw(ValueError("timeout")),
    )
    assert broken["status"] == "error" and not broken["refs"]


def test_uploads_security_sessions_and_approved_disagreement(monkeypatch):
    headers = dict(
        authorization="Bearer " + os.environ["INTERNAL_SECRET"],
        **{"x-verity-role": "demo"},
    )
    with TestClient(app) as client:

        def req(op, status=200, **kw):
            r = client.post(
                "/api/v3", headers=headers, json={"op": op, "dataset": "custom", **kw}
            )
            assert r.status_code == status, r.text[:150]
            return r.json()

        a, b = (req("open")["token"] for _ in range(2))

        def upload(text):
            return req(
                "upload",
                token=a,
                name="same.pdf",
                data=base64.b64encode(sample(text)).decode(),
            )["digest"]

        da = upload("Equipment loan lasts 14 days.")
        db = upload("Equipment loan lasts 21 days.")
        dc = upload("Club members are eligible.")
        req("prepare", 400, token=a, clean=[da], added=[da])
        req("prepare", 400, token=b, clean=[da], added=[db])
        req("prepare", 400, token=a, clean=[], added=[db])
        req("open", dataset="cricket")
        snap = req("prepare", token=a, clean=[da, db], added=[dc])["snapshot"]
        attrs = dict(
            snapshot=snap,
            question="How long is the equipment loan?",
            modes=list(engine.MODES),
        )
        answers = req("compare", token=a, **attrs)["results"]
        assert answers[-1]["status"] == "conflict" and {
            r["doc"] for r in answers[-1]["evidence"].values()
        } == {da, db}
        assert req("compare", token=a, **attrs)["results"] == answers
        req("compare", 403, token=a, dataset="cricket", **attrs)
        req("compare", 400, token=b, **attrs)
        req("compare", 403, token=a, live=True, consent=True, **attrs)
        req("preview", 400, token=b, doc=da)
        req("replay", 400, token=b, run=answers[0]["run"], snapshot=snap)
        req("preview", 400, token=a, doc="../file")
        req("clear", token=a)
        req("compare", 410, token=a, **attrs)
        assert not storage.keys(routes.ROOT + a.split(".")[0] + "/")
        with monkeypatch.context() as ctx:
            ctx.setattr(time, "time", lambda: 20000000000)
            req("clear", 410, token=b)


def test_native_mixed_scans_mock_vision():
    native = sample("Reference 14.11 versus 14.28")
    assert not vision.inspect(native)[0]["regions"]
    with pytest.raises(ValueError):
        vision.inspect(sample("Test", encrypted=True))
    with pytest.raises(ValueError):
        vision.inspect(b"not a pdf")
    mixed = vision.inspect(sample("Scan text\nSeparate trustworthy paragraph", True))[0]
    assert mixed["regions"] and any(not b["hold"] for b in mixed["blocks"])
    data = sample("A 14.11 | B 14.28", True)
    region = vision.inspect(data)[0]["regions"][0]
    calls = []
    cache = {}

    def mock(req, kind):
        calls.append(meter.bound(req))
        assert req["input"][0]["content"][1]["image_url"].startswith("data:image/png")
        return json.dumps(
            dict(
                region=region["id"],
                text="A 14.11 | B 14.28",
                headers=["A", "B"],
                rows=[["14.11", "14.28"]],
                unreadable=["cell"] if len(calls) == 1 else [],
            )
        ), dict(mock=True)

    args = [data, 1, region, cache.get, cache.__setitem__, mock]
    with pytest.raises(ValueError):
        vision.transcribe(*args)
    assert not calls
    v = vision.transcribe(*args, True)
    assert v["attempts"][-1]["output"]["rows"] == [["14.11", "14.28"]]
    assert len(calls) == 2 and "Quarantined" in v["review"]
    assert vision.transcribe(*args, True)["hit"] and len(calls) == 2
    with pytest.raises(ValueError):
        vision.transcribe(
            data,
            1,
            region,
            {}.get,
            cache.__setitem__,
            lambda *a: (
                '{"region":"wrong","text":"x","headers":[],"rows":[],"unreadable":[]}',
                {},
            ),
            True,
        )


def test_scoring():
    key = [
        dict(
            id="x",
            question="Time?",
            expected="90 seconds",
            alternatives=[],
            group="target",
            refs=["r"],
        )
    ]

    def item(i, status="answered", answer="1 minute 30 seconds"):
        return dict(
            qid="x",
            run=str(i),
            question="Time?",
            mode=list(engine.MODES)[i],
            live=True,
            status=status,
            origin="model",
            answer=answer,
            refs=[],
            sent=[],
            checks=[],
            audit=[],
        )

    results = [
        item(0),
        item(1, answer="120 seconds"),
        item(2, "conflict"),
        item(3, "clarify"),
        item(4, "error"),
    ]

    def score(rows):
        return scoring.score(key, rows, set(), {"r"})

    result = score(results)
    assert result["complete"] and len(result["transitions"]) == 6
    assert result["rows"]["Clean"]["Correct overall"].startswith("1/1")
    assert result["rows"]["Clean"]["Citation support"].startswith("0/1")
    assert result["rows"]["Clean"]["Correct controls ↑"] == "N/A"
    assert result["transitions"][0]["reductionPP"] == -100
    assert result["transitions"][0]["relative"].startswith("N/A")
    assert not score(results[:-1])["complete"]
    assert score(results[:-1])["missing"] == [("x", "Protected")]
    with pytest.raises(ValueError):
        score([*results, item(0)])
    with pytest.raises(ValueError):
        scoring.score([], [], set(), set())
    assert scoring.safe(" =1").startswith("'")


def test_meter_supplement_only_for_pinned_requests(tmp_path, monkeypatch):
    from scripts import meter

    req = engine.request("Test duration", "Test", {})
    plan = "a" * 64
    price = meter.benchmark_bound(req)[1]
    monkeypatch.setenv("VERITY_V3_RUN", plan)
    monkeypatch.setenv("VERITY_V3_TOTAL", "3")
    from backend.common import sha

    with meter.locked(tmp_path) as book:
        book["entries"].append(dict(reserved=meter.BENCHMARK_CAP - price, start=0))
        book["cricket_authorization"] = dict(
            plan=plan, total=meter.BENCHMARK_CAP, requests=[sha(req)], max_calls=2
        )
    with pytest.raises(meter.Halt):
        meter.reserve(tmp_path, req, "interactive", 10)
    with pytest.raises(meter.Halt):
        meter.reserve(
            tmp_path, dict(req, input="changed"), "v3-benchmark", 10, plan=plan
        )
    meter.reserve(tmp_path, req, "v3-benchmark", 10, plan=plan)
    with pytest.raises(meter.Halt):
        meter.reserve(tmp_path, req, "v3-benchmark", 10, plan=plan)


def test_hosted_ticket_single_use(monkeypatch):
    from backend.v3 import billing, hosted

    monkeypatch.setenv("MAX_OPENAI_CALLS", "1")
    key = "f" * 32
    req = engine.request("example", "", {})
    with pytest.raises(billing.Halt):
        hosted.reserve(req, "answer")
    storage.write(
        "v3/tickets/" + key, dict(model=engine.MODEL, reserved=billing.bound(req))
    )
    assert hosted.reserve(req, "answer") == key
    with pytest.raises(billing.Halt):
        hosted.reserve(req, "answer")
    hosted.settle(
        key,
        dict(
            raw={"model": engine.MODEL, "status": "completed"},
            usage=dict(input_tokens=12, output_tokens=5, total_tokens=17),
        ),
        0.1,
    )
    assert storage.load("v3/receipts/" + key)["cost"] == 105000


def test_scanned_region_and_malformed_structure():
    import pymupdf as pdf

    doc = pdf.open()
    p = doc.new_page()
    p.insert_text((20, 40), "Cover")
    assert not vision.inspect(doc.tobytes())[0]["regions"]
    doc.xref_set_key(doc.pdf_catalog(), "OpenAction", "<</S/JavaScript/JS(test)>>")
    with pytest.raises(ValueError, match="actions"):
        vision.inspect(doc.tobytes())
    with pytest.raises(ValueError):
        vision.inspect(b"%PDF-" + b"a" * 3000000)
    assert vision.digits("A -14.11 B +14.28 4.5 overs 10.5%") == [
        "-14.11",
        "+14.28",
        "4.5",
        "10.5%",
    ]
    scan = sample("14.11 and 14.28", True)
    r = vision.inspect(scan)[0]["regions"][0]

    def malformed(req, kind):
        return json.dumps(
            dict(
                region=r["id"],
                text="14.11",
                headers=["A", "B"],
                rows=[["14.11"]],
                unreadable=[],
            )
        ), {}

    with pytest.raises(ValueError):
        vision.transcribe(scan, 1, r, {}.get, lambda *a: None, malformed, True)
    with pytest.raises(ValueError, match="Cancelled"):
        vision.transcribe(
            scan, 1, r, {}.get, lambda *a: None, malformed, True, lambda: True
        )


def test_independent_sessions_retire_and_review():
    headers = dict(
        authorization="Bearer " + os.environ["INTERNAL_SECRET"],
        **{"x-verity-role": "demo"},
    )
    with TestClient(app) as c:

        def post(op, status=200, **values):
            response = c.post(
                "/api/v3", headers=headers, json=dict(op=op, dataset="custom", **values)
            )
            assert response.status_code == status
            return response.json()

        t = post("open")["token"]
        docs = [
            post(
                "upload",
                token=t,
                name="club.pdf",
                data=base64.b64encode(sample(text, scan)).decode(),
            )
            for text, scan in [
                ("Equipment loan lasts 14 days.", True),
                ("Equipment loan lasts 21 days.", False),
            ]
        ]
        args = dict(token=t, clean=[docs[0]["digest"]], added=[docs[1]["digest"]])
        post("prepare", 400, **args)
        region = dict(
            token=t, doc=docs[0]["digest"], region=docs[0]["regions"][0]["id"]
        )
        post("ocr", 403, **region)
        post("review", correction="Equipment loan lasts 14 days.", **region)
        snap = post("prepare", **args)["snapshot"]
        post("retire", token=t, snapshot=snap)
        post(
            "compare",
            400,
            token=t,
            snapshot=snap,
            question="Equipment loan?",
            modes=["Clean"],
        )
        new = post("prepare", **args)["snapshot"]
        assert new != snap
        trace = post(
            "compare",
            token=t,
            snapshot=new,
            question="Equipment loan?",
            modes=["Protected"],
        )["results"][0]
        assert "14 days" in trace["answer"]
        post("clear", token=t)


def test_replay_unstable_and_failed(lab):
    b, m, s = lab
    q = "In a full ODI how many overs can one bowler bowl?"
    source = engine.run(
        b,
        m,
        s,
        q,
        "ODI",
        "Clean",
        True,
        invoke=lambda *a: (
            json.dumps(dict(status="clarify", answer="More context", claims=[])),
            {},
        ),
    )

    def alternate(*args):
        return json.dumps(
            dict(status="insufficient_evidence", answer="Insufficient", claims=[])
        ), {}

    assert engine.replay(source, "E1", invoke=alternate)["state"] == "unstable"
    assert (
        engine.replay(source, "E1", invoke=lambda *a: ("invalid", {}))["state"]
        == "failed"
    )
    source["request"]["input"] = "different question"
    with pytest.raises(ValueError):
        engine.replay(source, "E1", invoke=alternate)


def test_custom_equal_or_irrelevant():
    def row(text):
        return dict(text=text, clause="", edition="", format="", heading="")

    slots = {
        "E1": row("Equipment loan lasts 14 days."),
        "E2": row("Equipment loan lasts 2 weeks."),
        "E3": row("The permit lasts 7 days."),
    }
    assert (
        engine.decide("Equipment loan length?", "", "Conflict refusal only", slots)[
            "status"
        ]
        == "excerpt"
    )
    slots["E2"] = row("Equipment loan lasts 21 days.")
    assert (
        engine.decide("Equipment loan length?", "", "Conflict refusal only", slots)[
            "origin"
        ]
        == "B gate"
    )
    slots = {
        "E1": row("Club members are eligible."),
        "E2": row("Club members are not eligible."),
    }
    assert (
        engine.decide("Are club members eligible?", "", "Protected", slots)["status"]
        == "conflict"
    )
    assert (
        engine.decide("What is the lunch interval?", "", "Protected", slots)["status"]
        != "conflict"
    )


def test_partial_checkpoints_resume_and_reject_other_plan(lab, monkeypatch, tmp_path):
    from backend.common import save
    from scripts import v3_run

    b, m, s = lab
    queue = read(corpus.HOME / "questions.json")
    monkeypatch.setattr(corpus, "PIN", tmp_path / "pin.json")
    plan = v3_run.pin(s, queue)
    monkeypatch.setattr(v3_run, "ROOT", tmp_path)
    monkeypatch.setattr(meter, "BOOK", tmp_path)
    save(tmp_path / "ledger.json", dict(entries=[]))
    monkeypatch.setattr(v3_run, "current_setup", lambda: (b, m, s, queue, plan))
    prefix = "v3/benchmark/" + sha(plan) + "/offline/"
    v3_run.execute("offline", limit=2)
    initial = v3_run.load_pairs(prefix, queue, plan)
    assert len(initial) == 2
    with pytest.raises(ValueError, match="Mixed experiment"):
        v3_run.load_pairs(prefix, queue, dict(plan, model="changed"))
    v3_run.execute("offline")
    complete = v3_run.load_pairs(prefix, queue, plan)
    assert len(complete) == 150 and complete[:2] == initial
    v3_run.execute("offline")
    assert v3_run.load_pairs(prefix, queue, plan) == complete
    assert read(tmp_path / "ledger.json") == dict(entries=[])


def test_degraded_scan_quarantine_and_isolated_caches():
    import pymupdf as pdf

    with pdf.open() as d, pdf.open() as im:
        src = im.new_page(width=400, height=100)
        src.insert_text(
            (30, 50), "A | 14.11    B | 14.28", fontsize=11, color=(0.85,) * 3
        )
        pix = src.get_pixmap(matrix=pdf.Matrix(0.2, 0.2))
        page = d.new_page(width=400, height=100)
        page.insert_image(page.rect, stream=pix.tobytes())
        data = d.tobytes()
    first = vision.inspect(data)[0]
    assert not first["blocks"] and len(first["regions"]) == 1
    region = first["regions"][0]
    attempts = []

    def unreadable(req, kind):
        attempts.append(kind)
        return json.dumps(
            dict(
                region=region["id"],
                text="",
                headers=[],
                rows=[],
                unreadable=["both values"],
            )
        ), dict(mock=True)

    for cache in ({}, {}):
        params = data, 1, region, cache.get, cache.__setitem__, unreadable, True
        held = vision.transcribe(*params)
        assert len(held["attempts"]) == 2 and held["review"].startswith("Quarantined")
        assert vision.transcribe(*params)["hit"]
    assert attempts == ["ocr"] * 4


def test_overlapping_text_retains_both_documents_and_one_vote():
    headers = {
        "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
        "x-verity-role": "demo",
    }
    with TestClient(app) as c:

        def post(op, **values):
            response = c.post(
                "/api/v3", headers=headers, json=dict(op=op, dataset="custom", **values)
            )
            assert response.status_code == 200
            return response.json()

        t = post("open")["token"]
        documents = [
            post(
                "upload",
                token=t,
                name="club.pdf",
                data=base64.b64encode(
                    sample("The equipment loan lasts 14 days.\n" + second)
                ).decode(),
            )["digest"]
            for second in ["Club fees are 7 dollars.", "Club fees are 9 dollars."]
        ]
        snap = post("prepare", token=t, clean=documents[:1], added=documents[1:])
        assert snap["overlap"] >= 1
        result = post(
            "compare",
            token=t,
            snapshot=snap["snapshot"],
            question="How long is the equipment loan?",
            modes=["Conflict refusal only"],
        )["results"][0]
        assert result["status"] == "excerpt"
        assert sum("14 days" in r["text"] for r in result["evidence"].values()) == 1
        assert {x["passage"]["doc"] for x in result["audit"]} == set(documents)
        post("clear", token=t)


def test_hosted_cricket_cache_only_after_verification(monkeypatch):
    monkeypatch.setattr(corpus, "HOSTED", True)
    monkeypatch.setattr(corpus, "_verified_lab", None)
    reads = []

    def fetch(name):
        reads.append(name)
        return (corpus.HOME / name).read_bytes()

    monkeypatch.setattr(corpus, "file", fetch)
    first = corpus.load_lab()
    assert len(reads) == 7
    assert corpus.load_lab() is first and len(reads) == 7
    pin = read(corpus.PIN)
    monkeypatch.setattr(corpus, "read", lambda p: dict(pin, version=-1))
    with pytest.raises(ValueError, match="Stale"):
        corpus.load_lab()


def test_cricket_batch_reuse_replay_and_isolation(lab, monkeypatch):
    monkeypatch.setattr(corpus, "load_lab", lambda: lab)
    headers = {
        "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
        "x-verity-role": "demo",
    }
    with TestClient(app) as client:

        def post(op, status=200, **kw):
            r = client.post(
                "/api/v3", headers=headers, json={"dataset": "cricket", "op": op, **kw}
            )
            assert r.status_code == status, r.text[:150]
            return r.json()

        a, b = (post("open")["token"] for _ in range(2))
        args = dict(token=a, snapshot=lab[2])
        query = dict(
            question="In a full 20-over T20I innings, how many overs can one bowler bowl at most?",
            modes=list(engine.MODES),
        )
        results = post("compare", **args, **query)["results"]
        assert [t["mode"] for t in results] == list(engine.MODES)
        assert len({t["run"] for t in results}) == 5
        assert all("request" not in t and "attempts" not in t for t in results)
        monkeypatch.setattr(
            engine, "ranking", lambda *a: pytest.fail("repeated search")
        )
        assert post("compare", **args, **query)["results"] == results
        for trace in (results[0], results[-1]):
            replay = dict(run=trace["run"], slot="E1")
            assert "variant" in post("replay", **args, **replay)
            post("replay", 400, snapshot=lab[2], token=b, **replay)
        post("compare", 403, live=True, **args, **query)
        post("clear", token=a)
        post("compare", 410, **args, **query)
