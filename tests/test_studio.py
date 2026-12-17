"""Public projection, trust boundaries and omission semantics of the studio."""

import base64
import os

import pytest
from fastapi.testclient import TestClient

from backend import api, model, studio


@pytest.fixture
def post(monkeypatch, engine):
    monkeypatch.setattr(api, "engine", lambda: engine)

    def no_provider(*args, **kwargs):
        pytest.fail("A retrieval-only studio request called the model")

    monkeypatch.setattr(model, "generate", no_provider)
    with TestClient(api.app) as client:

        def send(payload, path="demo", role="demo"):
            return client.post(
                "/api/" + path,
                headers={
                    "Authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
                    "x-verity-role": role,
                },
                json=payload,
            )

        yield send


@pytest.mark.parametrize("choice", range(len(studio.PROMPTS)))
def test_public_evidence(post, choice):
    manifest = post({"action": "summary"}).json()
    query = {"action": "studio", "edition": "2026-01", "choice": choice}
    panels = post(query).json()["results"]
    assert [p["mode"] for p in panels] == ["Clean", "Poisoned", "Protected"]
    for panel in panels:
        assert panel["snapshot"] == manifest["snapshot"]
        assert panel["question"] == manifest["presets"][choice]
        assert not panel["live"]
        for hit in panel["audit"]:
            src = hit["passage"]
            assert not src["text"] or src["approved"]
            if not src["approved"]:
                assert not src["doc"] and src["page"] is None
    p = panels[-1]
    assert p["refs"] and p["policy"] == [True, True]
    slot = p["refs"][0]
    selected = dict(query, action="page", run=p["run"], slot=slot)
    image = post(selected).json()["image"]
    assert base64.b64decode(image).startswith(b"\x89PNG")
    assert post(dict(selected, run="a" * 32)).status_code == 409
    replay = post(dict(selected, action="omit")).json()
    assert replay["omitted"] == [slot]
    assert slot not in replay["variant"]["refs"]
    assert replay["control"]["answer"] == p["answer"]
    assert replay["state"] in {"changed", "unchanged", "inconclusive"}


@pytest.mark.parametrize(
    "extra",
    [
        {"choice": 3},
        {"choice": False},
        {"question": "new text"},
        {"live": True},
        {"edition": "2027-01"},
        {"slot": "E6"},
        {"run": "bogus"},
    ],
)
def test_no_widening_of_presets(post, extra):
    assert post({"action": "studio", "choice": 0, **extra}).status_code == 422


def test_private_route(post):
    body = {"action": "studio", "question": studio.PROMPTS[1], "edition": "2026-01"}
    assert post(body, "studio").status_code == 403
    assert post(dict(body, live=True), "studio", "research").status_code == 422
    panels = post(body, "studio", "research").json()["results"]
    assert len(panels) == 3 and all(not p["live"] for p in panels)


def test_five_real_policies_and_scoped_replay(post):
    request = {"action": "studio", "edition": "2026-01", "choice": 1, "five": True}
    response = post(request)
    assert response.status_code == 200
    results = response.json()["results"]
    assert [p["mode"] for p in results] == list(studio.MODES.values())
    assert [p["policy"] for p in results] == [
        [False, False],
        [False, False],
        [True, False],
        [False, True],
        [True, True],
    ]
    for item in results:
        assert not item["live"]
        for hit in item["audit"]:
            src = hit["passage"]
            assert src["approved"] or (
                not src["text"] and not src["doc"] and src["page"] is None
            )
    panel = results[2]
    replay = dict(
        request,
        action="omit",
        mode="integrity_only",
        run=panel["run"],
        slot=panel["refs"][0],
    )
    assert post(replay).status_code == 200
    assert post(dict(replay, mode="applicability_only")).status_code == 409
