"""Spend a single pre-reserved private Blob ticket per call. Never mint tickets online."""

import re

from .. import storage
from ..common import now, sha
from .billing import MODEL, Halt, amount, bound


def reserve(req, kind):
    if storage.get("v3/budget/stop"):
        raise Halt("Hosted spending paused")
    needed = bound(req)
    for path in storage.keys("v3/tickets/"):
        if not re.fullmatch("v3/tickets/[a-f0-9]{32}", path):
            continue
        ticket = storage.load(path)
        if ticket["reserved"] < needed or ticket["model"] != MODEL:
            continue
        key = path.split("/")[-1]
        if storage.get("v3/claims/" + key):
            continue
        try:
            storage.write(
                "v3/claims/" + key,
                dict(at=now(), label=kind, request=sha(req), bound=needed),
            )
        except storage.Duplicate:
            continue
        try:
            storage.spend()
        except storage.Limit:
            raise Halt("Hosted rate or request limit reached") from None
        return key
    raise Halt("No pre-authorized hosted budget available")


def settle(key, record, elapsed):
    raw = record.get("raw", {})
    usage = record.get("usage")
    cost = amount(usage) if usage else None
    if (
        cost is None
        or cost > storage.load("v3/claims/" + key)["bound"]
        or raw.get("model") != MODEL
        or raw.get("service_tier") not in (None, "default")
    ):
        try:
            storage.put("v3/budget/stop", b"1")
        except storage.Duplicate:
            pass
    storage.write(
        "v3/receipts/" + key,
        dict(
            at=now(),
            ms=elapsed * 1000,
            usage=usage,
            cost=cost,
            status=raw.get("status"),
            response=raw.get("id"),
        ),
    )
