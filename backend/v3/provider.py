"""V3 calls use the original locked lifetime ledger. No raw private inputs in the ledger."""

import os
import time

from .. import model
from ..common import HOSTED
from . import billing, hosted
from .vision import MODEL


def enabled():
    if HOSTED:
        return os.getenv("VERITY_V3_ESCROW") == "1" and model.enabled(True)
    return (
        not HOSTED
        and bool(getattr(model.generate, "meter", False))
        and model.enabled(True)
    )


def call(req, kind, *, plan=None):
    if not enabled():
        raise ValueError("Live provider disabled. Use retrieval only.")
    try:
        if HOSTED:
            k = hosted.reserve(req, kind)
        else:
            from scripts import meter

            if not (meter.BOOK / "ledger.json").is_file():
                raise ValueError("Missing experiment ledger")
            k = meter.reserve(
                meter.BOOK,
                req,
                "v3-" + kind,
                int(os.environ["CALLS_PER_MINUTE"]),
                plan=plan,
            )
    except billing.Halt as e:
        raise ValueError(str(e)) from None
    start = time.monotonic()
    record = dict(attempted=False)
    try:
        with model.client() as client:
            record["attempted"] = True
            response = client.responses.create(**req, service_tier="default")
        raw = response.model_dump(mode="json")
        record.update(raw=raw, usage=raw.get("usage"))
        if (
            raw.get("model") != MODEL
            or raw.get("status") != "completed"
            or not record["usage"]
        ):
            raise ValueError("Incomplete provider response")
        return response.output_text, dict(
            meter=k,
            kind=kind,
            usage=record["usage"],
            cost=billing.amount(record["usage"]) / 1e9,
            status=raw["status"],
            response=raw["id"],
        )
    except Exception:
        record["error"] = "Provider error or timeout"
        error = ValueError(record["error"])
        if record["attempted"]:
            error.receipt = dict(
                meter=k, kind=kind, status="error", usage=record.get("usage")
            )
        raise error from None
    finally:
        try:
            if HOSTED:
                hosted.settle(k, record, time.monotonic() - start)
            else:
                meter.settle(meter.BOOK, k, record, time.monotonic() - start)
        except billing.Halt:
            raise ValueError("Uncertain provider charge") from None
