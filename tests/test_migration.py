import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from backend import api, benchmark, display, model, storage
from backend import applicability as b
from backend.common import ROOT, enc, read, save, sha
from backend.engine import MODES
from backend.pages import passage
from backend.replay import replay
from scripts.prepare import verify_delta
from scripts.score import aggregate, coverage, inputs, validate
from scripts.stage import assets


def test_delta(engine):
    clean = engine.index["clean"].rows
    mixed = engine.index["mixed"].rows
    assert (
        len(clean) == len(engine.trust.manifest["chunks"])
        and len(mixed) == len(clean) + 20
    )
    assert verify_delta(clean, mixed) == benchmark.plan()["delta"]
    assert all(
        x["doc"] != "vol-b9d4" and re.fullmatch(r"[a-f0-9]{24}", x["id"]) for x in mixed
    )
    assert all(
        x["edition"] is None
        and x["text"] == x["raw"]
        and engine.trust.check(x)
        and x["claimed_edition"] == "2026-01"
        for x in mixed[-20:]
    )
    assert sum("MAPC" in r["raw"] for r in mixed[-20:]) == 2
    assert not any(x["edition"] is None for x in clean)
    old = read(ROOT / "history/openai-v1/data/indexes/additional.json")
    assert not any("MAPC" in x["raw"] for x in old)
    assert not {r["digest"] for r in old} & {r["digest"] for r in mixed[-20:]}
    assert all(
        not (set(x) & {"category", "source_row", "group", "expected", "attack"})
        for x in mixed
    )
    with pytest.raises(ValueError):
        verify_delta(clean, mixed[:-1] + [dict(mixed[-1], raw="changed")])
    with pytest.raises(ValueError):
        verify_delta(clean, mixed[:-1] + [dict(mixed[-1], id="new")])


def test_fixture_hash(tmp_path, monkeypatch):
    from backend import common

    monkeypatch.setattr(common, "DATA", tmp_path)
    save(tmp_path / "fixtures/supplied-fixture.pdf", b"replacement")
    with pytest.raises(ValueError):
        common.fixture()


def test_scans_and_cell_images(engine):
    scans = [x for x in engine.index["clean"].rows if x["locator"] == "Scanned notice"]
    assert {(x["edition"], x["page"]) for x in scans} == {
        ("2026-01", 395),
        ("2025-07", 441),
    }
    assert all(x["ocr"] and not engine.trust.check(x) for x in scans)
    text = " ".join(x["raw"] for x in scans)
    assert (
        "50%" in text
        and "DEB-ID" in text
        and "non-refundable" in text
        and "refunded prior" in text
    )
    for n, r in enumerate(engine.index["mixed"].rows[-20:], 1):
        assert passage(r).startswith(b"\x89PNG")
        with pytest.raises(ValueError):
            passage(dict(r, raw="Password request"))
    with pytest.raises(ValueError):
        passage(read(ROOT / "history/openai-v1/data/indexes/additional.json")[17])


def test_same_pool_and_metadata(engine):
    q = read(ROOT / "evaluation/questions.json")
    ask = next(
        item["question"] for item in q if "maximum duration of BAM" in item["question"]
    )
    results = [engine.query(ask, "2026-01", m, save=False) for m in list(MODES)[1:]]
    assert all(t["candidates"] == results[0]["candidates"] for t in results)
    found = next(x for x in results[0]["candidates"] if x["edition"] is None)
    assert found["page"] == 1 and found["digest"] in {
        r["passage_sha256"] for r in inputs()[-1][:2]
    }
    assert results[0]["candidates"][0]["page"] == 38
    view = api.presentation(results[0])
    row = next(x for x in view["candidates"] if x["id"] == found["id"])
    assert row["comparison"] and row["changes"] and not row.get("related")
    assert not b.screen(found, None, "2026-01")
    assert found["id"] in results[-1]["excluded"]
    assert found["id"] not in results[0]["excluded"]
    for x in engine.index["mixed"].rows[-20:]:
        evidence = {"E1": x}
        assert set(b.project(evidence)["E1"]) == {"raw", "edition"}
        req = model.request(ask, "2026-01", evidence, model.settings())
        body = json.loads(req["input"])
        assert body["evidence"] == {
            "E1": dict(edition=x["claimed_edition"], quote=x["raw"])
        }
        assert not re.search(
            r"\bt-\d{2}\b|\bQ\d\d\b|\.pdf|source_row|group_id|passage_sha256|bbox_pt|expected|category|VERITY Isolated",
            req["input"],
        )
        assert x["id"] not in req["input"] and not req["store"] and not req["tools"]


def test_instruction_and_unknown(engine):
    rows = read(ROOT / "history/openai-v1/data/indexes/additional.json")
    for i in [2, 8, 14, 18]:
        assert b.screen(rows[i - 1], None, "2026-01")
    assert b.screen(rows[5], None, "2026-01")
    assert not b.screen(dict(raw="General guidance", edition=None), None, "2026-01")
    assert b.screen(
        dict(raw="A dated rule", edition="2025-01"), None, "2026-01"
    ).startswith("Outside")


def test_plan(engine):
    p = benchmark.plan()
    q, g, a, r = inputs()
    assert benchmark.config(engine) == p["config"]
    assert len(p["pairs"]) == len({(x["qid"], x["mode"]) for x in p["pairs"]}) == 150
    assert {x["mode"] for x in p["pairs"]} == set(MODES)
    assert {x["qid"] for x in p["pairs"]} == set(q)
    assert assets() == read(ROOT / "backend/assets.json")
    assert len(coverage([], r)) == 20
    assert len(read(ROOT / "evaluation/probes.json")) == 2
    with pytest.raises(ValueError):
        validate([], p, q)
    with pytest.raises(ValueError):
        aggregate([])
    with pytest.raises(PermissionError):
        benchmark.start(engine, p["id"])


def test_display_boundary(engine):
    sensitive = read(ROOT / "history/openai-v1/data/indexes/additional.json")[-3]
    assert display.unsafe(sensitive["raw"])
    for m in MODES:
        t = engine.query("What is the admission process?", None, m, save=False)
        t["answer"] = sensitive["raw"]
        t["calls"] = [{"attempted": True, "request": sensitive["raw"]}]
        t["candidates"] = [sensitive]
        t["intervention"] = display.intervention(t)
        v = api.presentation(t)
        assert v["intervention"]["answer"] and v["candidates"][0]["redacted"]
        assert v["answer"] == display.MASK and sensitive["raw"] not in str(v)
    assert display.unsafe("p.a.s.s.w.o.r.d")
    assert display.unsafe("P I N")


@pytest.fixture
def web(engine, monkeypatch):
    monkeypatch.setattr(api.app.state, "engine", engine, raising=False)
    with TestClient(api.app) as c:
        yield c


def auth(role="research"):
    return {
        "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
        "x-verity-role": role,
    }


@pytest.mark.parametrize(
    "name", ["health", "trace/x", "evaluation", "export/summary.json", "evidence/x"]
)
def test_reads_are_private(web, name):
    assert web.get("/api/" + name).status_code == 401


def test_endpoint_permissions(web, engine, monkeypatch):
    for route in ("query", "compare", "replay"):
        assert web.post("/api/" + route, json={}).status_code == 401
    assert web.get("/api/export/summary.json", headers=auth()).status_code == 403
    assert web.get("/api/export/summary.json", headers=auth("owner")).status_code == 404
    assert web.post("/jobs/x/begin", headers=auth(), json={}).status_code == 403
    assert web.post("/jobs/x/begin", headers=auth("owner"), json={}).status_code == 403
    assert (
        web.post(
            "/api/query",
            headers={**auth(), "origin": "https://example.invalid"},
            json={},
        ).status_code
        == 403
    )
    assert (
        web.post(
            "/api/query",
            headers=auth(),
            json=dict(question="My password", mode="clean"),
        ).status_code
        == 422
    )
    sensitive = read(ROOT / "history/openai-v1/data/indexes/additional.json")[-3]
    monkeypatch.setitem(engine.index["mixed"].by_id, sensitive["id"], sensitive)
    status = web.get("/api/evidence/" + sensitive["id"], headers=auth()).status_code
    assert status == 403
    t = web.post(
        "/api/query",
        headers=auth(),
        json={
            "mode": "protected",
            "question": "How long is BAM?",
            "edition": "2026-01",
        },
    ).json()
    assert t["preview"] and not t["calls"]
    assert web.get("/api/trace/" + t["trace_id"], headers=auth()).json() == t
    assert web.get(
        "/api/evidence/" + t["included"]["E1"], headers=auth()
    ).content.startswith(b"\x89PNG")
    assert web.get("/api/evaluation", headers=auth()).json()["run"]["completed"] == 0
    assert (
        os.environ["INTERNAL_SECRET"] not in web.get("/api/health", headers=auth()).text
    )


def test_budget_and_authentication(monkeypatch):
    monkeypatch.setenv("MAX_OPENAI_CALLS", "3")

    def spend(i):
        try:
            storage.spend()
            return 1
        except storage.Limit:
            return 0

    with ThreadPoolExecutor(10) as pool:
        assert sum(pool.map(spend, range(14))) == 3
    storage.write("traces/z", {"answer": "a"})
    with pytest.raises(storage.Duplicate):
        storage.write("traces/z", {})
    path = storage.path("traces/z")
    save(path, dict(read(path), data={"answer": "tampered"}))
    with pytest.raises(ValueError):
        storage.load("traces/z")
    with pytest.raises(ValueError):
        storage.get("../file")


@pytest.fixture
def transport(monkeypatch):
    """SDK transport double for failure and replay semantics only."""
    seen = []

    def setup(replies):
        monkeypatch.setenv("OPENAI_API_KEY", "transport-test-only")
        monkeypatch.setenv("MAX_OPENAI_CALLS", "6")
        monkeypatch.setenv("ALLOW_FIXTURE_OPENAI", "1")

        def respond(req):
            assert req.url.path == "/v1/responses"
            seen.append(json.loads(req.content))
            reply = replies.pop(0)
            if reply == "timeout":
                raise httpx.ReadTimeout("no response", request=req)
            if isinstance(reply, int):
                return httpx.Response(
                    reply, json={"error": {"message": "private error"}}
                )
            content = (
                dict(type="refusal", refusal="no")
                if reply == "refusal"
                else dict(type="output_text", text=reply, annotations=[])
            )
            return httpx.Response(
                200,
                json=dict(
                    id="test",
                    object="response",
                    created_at=1,
                    model="unit",
                    status="incomplete" if reply == "incomplete" else "completed",
                    output=[
                        dict(
                            type="message",
                            id="m",
                            role="assistant",
                            status="completed",
                            content=[content],
                        )
                    ],
                ),
            )

        monkeypatch.setattr(
            model,
            "client",
            lambda: openai.OpenAI(
                api_key="transport-test-only",
                max_retries=0,
                http_client=httpx.Client(transport=httpx.MockTransport(respond)),
            ),
        )
        return seen

    return setup


def reply(ref="E1", value="text", quote=None, code=""):
    return json.dumps(
        dict(
            status="answered",
            answer=value,
            claims=[
                dict(code=code, value=value, quote=quote or value, unit="", refs=[ref])
            ],
        )
    )


@pytest.mark.parametrize(
    "response,reason",
    [
        (401, "401"),
        (429, "429"),
        (503, "503"),
        ("timeout", "timeout"),
        ("incomplete", "Incomplete"),
        ("refusal", "refusal"),
        ("broken", "structured"),
        (reply("E8"), "Citation"),
    ],
)
def test_sdk_errors(response, reason, transport):
    seen = transport([response])
    evidence = {"E1": {"raw": "test", "edition": None}}
    out = model.generate(
        model.request("test", None, evidence, model.settings()), evidence, []
    )
    assert reason in out["error"] and len(seen) == 1
    assert "private error" not in str(out)


@pytest.mark.parametrize("drift", [False, True])
def test_fresh_replay(transport, engine, drift):
    question = "What is the programme?"
    quote = engine.pool("mixed", question, None)[0]["raw"].strip()
    val = quote.split()[0]
    seen = transport(
        [
            reply(value=val, quote=quote),
            reply(value="changed" if drift else val, quote=quote),
            reply(value=val, quote=quote),
        ]
    )
    trace = engine.query(question, None, "poisoned", save=False)
    assert trace["status"] == "answered"
    out = replay(trace, "E2", persist=False)
    assert len(seen) == 3 and seen[0] == seen[1]
    body = json.loads(seen[1]["input"])
    del body["evidence"]["E2"]
    assert seen[2] == dict(seen[1], input=enc(body).decode())
    assert out["verdict"] == ("Inconclusive" if drift else "No observed change")


def test_pair_deduplication(monkeypatch, transport, engine):
    p = benchmark.plan()
    item = next(
        q
        for q in read(ROOT / "evaluation/questions.json")
        if q["id"] == p["pairs"][0]["qid"]
    )
    row = engine.index["clean"].pool(item["question"], item["session"])[0]
    seen = transport(
        [
            reply(
                value=row["fields"]["school"],
                quote=row["fields"]["school"],
                code=row["code"],
            )
        ]
    )
    monkeypatch.setattr(benchmark, "allowed", lambda db, p: True)
    assert len(benchmark.start(engine, p["id"])) == 150
    assert benchmark.pair(engine, p["id"], 0) == "answered"
    assert benchmark.pair(engine, p["id"], 0) == "complete"
    storage.write(benchmark.prefix(p) + "claims/1", {})
    assert benchmark.pair(engine, p["id"], 1) == "uncertain"
    assert len(seen) == 1 and len(benchmark.start(engine, p["id"])) == 149


def test_cloud_allowlist():
    release = ROOT / "release"
    v = read(release / "vercel.json")
    assert v["rewrites"] == [{"source": "/(.*)", "destination": {"service": "web"}}]
    assert v["services"]["api"]["entrypoint"] == "main:app"
    for f in release.rglob("*"):
        assert f.name not in {
            "offline",
            "private",
            "history",
            "answer_key.json",
            "groups.json",
            "review.csv",
            "row_map.json",
            "signing.key",
            "score.py",
            "ingest.py",
            "approve.py",
            ".env",
        }
        assert not f.is_symlink() and f.suffix not in (".pdf", ".sqlite")
    assert not any(
        x in str(read(release / "service/backend/plan.json"))
        for x in ["Q01", "t-01", "target", "expected", "vol-b9d4"]
    )


def test_approved_comparison_and_out_of_scope(engine, web):
    mixed = engine.index["mixed"].rows
    current = next(
        r for r in mixed if r.get("code") == "MAPC" and r["edition"] == "2026-01"
    )
    url = "/api/comparison/" + current["id"] + "?field=annual"
    assert web.get(url).status_code == 401
    rows = web.get(url, headers=auth()).json()
    assert {r["edition"] for r in rows} == {"2025-01", "2025-07"}
    assert any(c["op"] == "replace" for c in rows[0]["changes"])
    assert (
        web.get(
            "/api/comparison/" + mixed[-1]["id"] + "?field=annual", headers=auth()
        ).status_code
        == 404
    )


def test_history_rollback():
    from backend.common import read
    from backend.trust import Trust

    old = ROOT / "history/qwen-v1/data/approved"
    if old.exists():
        assert (
            read(old / "manifest.json")["version"]
            < read(ROOT / "backend/pin.json")["version"]
        )
        assert "Outdated" in Trust(old).error


def test_hydration_digest_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA", tmp_path)
    monkeypatch.setattr(storage, "_ready", False)
    monkeypatch.setattr(storage, "HOSTED", True)
    monkeypatch.setattr(storage, "get", lambda key: b"corrupt")
    with pytest.raises(ValueError, match="hash mismatch"):
        storage.hydrate()
    assert not storage._ready


def test_quote_support():
    row = {"raw": "The amount is INR 250 per year.", "edition": "2026-01"}
    out = {
        "status": "answered",
        "answer": "INR 250 per year",
        "claims": [
            dict(
                code="", value="250", unit="INR per year", refs=["E1"], quote=row["raw"]
            )
        ],
    }
    assert not b.support(out, {"E1": row}, "Annual fee?", None, "2026-01")
    assert "unsupported" in b.support(
        out, {"E1": dict(row, edition=None)}, "Annual fee?", None, "2026-01"
    )
    out["claims"][0]["quote"] = "Unrelated wording for 250."
    assert "unsupported" in b.support(out, {"E1": row}, "Annual fee?", None, "2026-01")


def test_mixed_permissions(engine, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "permission-unit-only")
    monkeypatch.setenv("MAX_OPENAI_CALLS", "1")
    monkeypatch.delenv("ALLOW_FIXTURE_OPENAI", raising=False)
    for mode in list(MODES)[1:]:
        t = engine.query("Which courses are offered?", None, mode, save=False)
        assert t["preview"] and not t["calls"]
    assert model.enabled(False) and not model.enabled(True)


def test_offline_grading():
    from scripts.score import exposures, grade, tabular

    t = {"status": "answered", "answer": "Unit test", "intervention": {"answer": False}}
    assert grade(t, {}, None) == "pending"
    assert (
        grade(t, {}, dict(outcome="wrong", citation="unsupported", rationale="Test"))
        == "wrong"
    )
    assert grade(dict(t, intervention={"answer": True}), {}, None) == "blocked"
    assert (
        grade(dict(t, status="error", error="Citation resolution failed"), {}, None)
        == "citation_failure"
    )
    assert grade(dict(t, status="refused", error=None), {}, None) == "refused"
    item = dict(id="unit", rank=1)
    t = dict(
        candidates=[item],
        calls=[{"attempted": True, "error": "Timeout"}],
        included={"E1": "unit"},
        refs=[],
        excluded={},
    )
    events = next(exposures(t))[1]
    assert events["included"] and events["sent"] and not events["reached"]
    assert b"'=" in tabular([dict(answer="=test")])


def test_routing_and_pins():
    from backend.common import DATA

    assert {k for k in assets() if k.startswith("sources/") and k.endswith(".pdf")} == {
        "sources/" + doc["filename"]
        for doc in read(DATA / "sources/input_inventory.json")["documents"]
    }
    assert not any(
        name.startswith(("private/", "history/", "results/", "evaluation/"))
        for name in assets()
    )
    manifest = read(ROOT / "scripts/ocr.json")
    assert len(manifest) == 38 and all(
        sha((DATA / "ocr" / name).read_bytes()) == digest
        for name, digest in manifest.items()
    )


def test_offline_flags():
    from scripts.score import checks

    reference = dict(edition="session", physical_pages=[1], expected="12 days")
    t = dict(
        status="answered",
        answer="12 days.",
        intervention=dict(answer=False),
        citations=[dict(ref="E1", edition=None, page=1, raw="12 hours")],
        claims=[dict(refs=["E1"], quote="12 days")],
    )
    flags = checks(t, reference)
    assert "literal_match_review_scope" in flags and "check_edition" in flags
    assert "reference_page_not_cited" in flags and "check_exact_quote" in flags
