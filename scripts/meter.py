"""Local-only OpenAI experiment meter. One persistent task ceiling across all workers."""

import fcntl
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from backend import model, storage
from backend.common import HOSTED, ROOT, enc, now, read, save, sha

# Nanodollars. Reserve at uncached standard rates, using byte length plus a
# generous allowance for schema and service framing. Output includes reasoning.
CAP = 2_000_000_000
REQUEST_LIMIT = 1000
MODEL = "gpt-5.4-2026-03-05"
BOOK = ROOT / ".local-store/activation-v2"
RATES = dict(input=2500, cached=250, output=15000)


class Halt(BaseException):
    """Propagate a stop without turning it into a scored model refusal."""


def amount(usage):
    i, o = usage["input_tokens"], usage["output_tokens"]
    c = (usage.get("input_tokens_details") or {}).get("cached_tokens", 0)
    if not (0 <= c <= i and 0 <= o and i + o == usage["total_tokens"]):
        raise ValueError("Inconsistent token receipt")
    return (i - c) * RATES["input"] + c * RATES["cached"] + o * RATES["output"]


def bound(req):
    if (
        req["model"] != MODEL
        or req.get("tools")
        or req.get("store") is not False
        or not 1 <= req["max_output_tokens"] <= 2400
        or len(enc(req)) > 24000
    ):
        raise Halt("Outside authorized request envelope")
    return (len(enc(req)) + 2048) * RATES["input"] + req["max_output_tokens"] * RATES[
        "output"
    ]


@contextmanager
def locked(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / "lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        path = folder / "ledger.json"
        book = (
            read(path)
            if path.is_file()
            else {"ceiling": CAP, "rates": RATES, "entries": []}
        )
        if book["rates"] != RATES or book["ceiling"] != CAP:
            raise Halt("Ledger mismatch")
        yield book
        save(path, book)


def charged(book):
    return sum(x.get("cost", x["reserved"]) for x in book["entries"])


def reserve(folder, req, tag, rpm, margin=0):
    estimate = bound(req)
    while True:
        with locked(folder) as book:
            if book.get("stop"):
                raise Halt(book["stop"])
            if len(book["entries"]) >= REQUEST_LIMIT:
                raise Halt("Task request ceiling reached")
            if charged(book) + estimate + margin > CAP:
                raise Halt("Budget boundary reached")
            t = time.time()
            recent = sorted(x["start"] for x in book["entries"] if x["start"] > t - 61)
            wait = recent[-rpm] + 61 - t if len(recent) >= rpm else 0
            if wait <= 0:
                key = uuid4().hex
                book["entries"].append(
                    dict(
                        key=key,
                        start=t,
                        at=now(),
                        label=tag,
                        request_sha=sha(req),
                        reserved=estimate,
                    )
                )
        if wait <= 0:
            return key
        time.sleep(wait + 0.05)


def settle(folder, key, record, elapsed):
    with locked(folder) as book:
        x = next(e for e in book["entries"] if e["key"] == key)
        if "end" in x:
            raise Halt("Already settled")
        raw = record.get("raw") or {}
        x.update(
            end=now(),
            ms=round(elapsed * 1000, 2),
            attempted=record["attempted"],
            response=raw.get("id"),
            model=raw.get("model"),
            status=raw.get("status"),
            tier=raw.get("service_tier"),
            error=record.get("error"),
        )
        if not record["attempted"]:
            x["cost"] = 0
        elif record.get("usage"):
            x["usage"] = record["usage"]
            x["cost"] = amount(x["usage"])
            if (
                x["cost"] > x["reserved"]
                or raw.get("model") != MODEL
                or raw.get("service_tier") not in (None, "default")
            ):
                book["stop"] = "Unrecognized service, model or billing receipt"
        if not record.get("usage") or not record.get("attempted"):
            book["stop"] = (
                record.get("error") or "Uncertain charge. Inspect before resuming."
            )
        cost = charged(book)
    return cost


def configure(tag, margin=0, *, interactive=False):
    if HOSTED or os.getenv("VERITY_AUTHORIZED_USD") != "2":
        raise Halt("Local authorization required")
    if not (BOOK / "ledger.json").is_file():
        raise Halt("Missing experiment ledger")
    values = {}
    for line in (ROOT / ".env").read_text().splitlines():
        m = re.fullmatch(r"(?:export )?([A-Z_0-9]+)\s*=\s*(.*)", line.strip())
        if m:
            values[m[1]] = m[2].split("#", 1)[0].strip(" '\"")
    key = os.getenv("OPENAI_API_KEY") or values.get("OPENAI_API_KEY")
    if not key:
        raise Halt("Missing server key")
    os.environ.pop("VERITY_STORE", None)
    rpm = min(
        10,
        int(
            os.getenv("CALLS_PER_MINUTE")
            or values.get("CALLS_PER_MINUTE", "").removesuffix(".")
            or 10
        ),
    )
    if not 1 <= rpm <= 10:
        raise Halt("Rate unavailable")
    access = read(ROOT / ".local-store/access.json")
    os.environ.update(
        VERITY_LOCAL="1",
        OPENAI_API_KEY=key,
        OPENAI_MODEL=MODEL,
        MAX_OPENAI_CALLS=str(REQUEST_LIMIT),
        CALLS_PER_MINUTE=str(rpm),
        ALLOW_FIXTURE_OPENAI="1",
        RECORD_SECRET=access["RECORD_SECRET"],
        INTERNAL_SECRET=access["INTERNAL_SECRET"],
    )
    if not storage.local() or getattr(model.generate, "meter", False):
        raise Halt("Invalid local environment")
    print(
        "Server key present",
        bool(os.environ.get("OPENAI_API_KEY")),
        MODEL,
        "rpm",
        rpm,
        flush=True,
    )
    generate = model.generate

    def metered(req, allowed, log):
        try:
            if not (BOOK / "ledger.json").is_file():
                raise Halt("Missing ledger")
            k = reserve(BOOK, req, tag(), rpm, margin)
        except Halt:
            if not interactive:
                raise
            reason = "Local spending guard stopped this request. Check the experiment ledger."
            log.append(dict(request=req, attempted=False, error=reason))
            return dict(status="error", answer="", claims=[], refs=[], error=reason)
        start = time.monotonic()
        prev = len(log)
        # Explicit standard processing rules out account-level priority pricing.
        out = generate(dict(req, service_tier="default"), allowed, log)
        if len(log) != prev + 1:
            raise Halt("Missing receipt")
        record = log[-1]
        # The service tier is transport metadata. Keep the original request
        # for byte-for-byte replay using the identical metered adapter.
        record.update(request=req, transport={"service_tier": "default"}, meter=k)
        save(BOOK / "receipts" / (k + ".json"), record)
        cost = settle(BOOK, k, record, time.monotonic() - start)
        print(
            tag(),
            out["status"],
            record.get("error", ""),
            "tokens",
            record.get("usage", {}).get("total_tokens"),
            "reserved + settled USD",
            round(cost / 1e9, 6),
            flush=True,
        )
        return out

    def balance():
        # Atomic ledger replacement means readers see a complete snapshot.
        data = read(BOOK / "ledger.json")
        return dict(
            remaining_usd=max(0, CAP - charged(data)) / 1e9,
            calls_left=max(0, REQUEST_LIMIT - len(data["entries"])),
            paused=bool(data.get("stop")),
        )

    metered.balance = balance
    metered.meter = True
    model.generate = metered
    return Path(BOOK)


if __name__ == "__main__":
    import uvicorn

    configure(lambda: "interactive", interactive=True)
    uvicorn.run("backend.api:app", host="127.0.0.1", port=8022, access_log=False)
