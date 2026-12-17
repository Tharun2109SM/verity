"""No provider or real ledger access."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.common import read
from scripts import meter
from scripts.score import costs


def usage():
    return dict(
        input_tokens=100,
        input_tokens_details={"cached_tokens": 30},
        output_tokens=20,
        output_tokens_details={"reasoning_tokens": 15},
        total_tokens=120,
    )


def request():
    return dict(model=meter.MODEL, store=False, max_output_tokens=2400)


def test_token_receipts():
    u = usage()
    assert meter.amount(u) == 70 * 2500 + 30 * 250 + 20 * 15000
    assert costs([{"usage": u}])["cost_usd"] == meter.amount(u) / 1e9
    with pytest.raises(ValueError):
        meter.amount(dict(u, total_tokens=1))


@pytest.mark.parametrize(
    "fields",
    [
        {"max_output_tokens": 2401},
        {"tools": ["file_search"]},
        {"store": True},
        {"model": "alternate"},
    ],
)
def test_meter_envelope(fields):
    with pytest.raises(meter.Halt):
        meter.bound({**request(), **fields})


def test_reservation_is_atomic(tmp_path):
    remaining = meter.bound(request())
    with meter.locked(tmp_path) as book:
        book["entries"].append(
            {"key": "prior", "reserved": meter.CAP - remaining, "start": 0}
        )

    def take(_):
        try:
            return meter.reserve(tmp_path, request(), "unit", 10)
        except meter.Halt:
            return None

    with ThreadPoolExecutor(4) as pool:
        ids = list(filter(None, pool.map(take, range(4))))
    assert len(ids) == 1
    assert meter.charged(read(tmp_path / "ledger.json")) == meter.CAP
    charge = meter.settle(tmp_path, ids[0], dict(attempted=True, error="Timeout"), 2)
    assert charge == meter.CAP
    with pytest.raises(meter.Halt, match="Already settled"):
        meter.settle(tmp_path, ids[0], dict(attempted=False), 2)
    with pytest.raises(meter.Halt, match="Timeout"):
        meter.reserve(tmp_path, request(), "unit", 10)


def test_missing_authorization(monkeypatch):
    monkeypatch.delenv("VERITY_AUTHORIZED_USD", raising=False)
    with pytest.raises(meter.Halt, match="authorization"):
        meter.configure(lambda: "unit")


def test_replay_restores_only_verifiable_conflicts(engine):
    import json

    from backend import api

    index = engine.index["mixed"]
    rows = [row for row in index.rows if row.get("code")][:2]
    claims = [
        dict(
            code=r["code"],
            value=r["code"],
            unit="",
            quote=r["raw"][:35],
            refs=[f"E{n}"],
        )
        for n, r in enumerate(rows, 1)
    ]
    obj = dict(status="conflict", answer="Conflicting evidence.", claims=claims)
    content = {"type": "output_text", "text": json.dumps(obj)}
    raw = {"output": [{"type": "message", "content": [content]}]}
    trace = dict(
        status="conflict",
        calls=[{"raw": raw}],
        candidates=rows,
        search_question="Attendance",
        claims=[],
        refs=[],
        included={"E1": rows[0]["id"], "E2": rows[1]["id"]},
    )
    ctx = api.replay_context(trace, index)
    assert ctx["refs"] == ["E1", "E2"] and trace["refs"] == trace["claims"] == []
    claims[0]["quote"] = "This string has no source."
    content["text"] = json.dumps(obj)
    with pytest.raises(ValueError, match="could not be verified"):
        api.replay_context(trace, index)
