"""Local-only OpenAI experiment meter. One persistent task ceiling across all workers."""

import fcntl
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from backend import model, storage
from backend.common import HOSTED, ROOT, now, read, save, sha
from backend.v3.billing import CAP, MODEL, RATES, REQUEST_LIMIT, Halt, amount, bound

BOOK = ROOT / ".local-store/activation-v2"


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


BENCHMARK_CAP = 3_000_000_000


def benchmark_bound(req):
    import tiktoken

    from backend.common import enc
    from backend.v3.engine import OPTIONS

    bound(req)
    if not isinstance(req["input"], str) or req != {**OPTIONS, "input": req["input"]}:
        raise Halt("Only frozen V3 text requests")
    os.environ["TIKTOKEN_CACHE_DIR"] = str(ROOT / ".local-store/v3-tokenizer")
    if tiktoken.__version__ != "0.14.0":
        raise Halt("Tokenizer changed")
    codec = tiktoken.encoding_for_model(MODEL)
    if codec.name != "o200k_base":
        raise Halt("Unexpected tokenizer")
    count = len(codec.encode_ordinary(enc(req).decode()))
    return count, (count + 720) * RATES["input"] + req["max_output_tokens"] * RATES[
        "output"
    ]


def reserve(folder, req, tag, rpm, margin=0, *, plan=None):
    ceiling = CAP
    comparison = (
        os.getenv("VERITY_COMPARISON") if tag == "v3-answer" and not plan else None
    )
    if plan:
        if (
            tag != "v3-benchmark"
            or os.getenv("VERITY_V3_RUN") != plan
            or os.getenv("VERITY_V3_TOTAL") != "3"
            or len(plan) != 64
        ):
            raise Halt("No benchmark authorization")
        estimate = benchmark_bound(req)[1]
        ceiling = BENCHMARK_CAP
    else:
        estimate = bound(req)
    while True:
        with locked(folder) as book:
            if book.get("stop"):
                raise Halt(book["stop"])
            if len(book["entries"]) >= REQUEST_LIMIT:
                raise Halt("Task request ceiling reached")
            if plan:
                authorization = book.get("cricket_authorization", {})
                if (
                    authorization.get("plan") != plan
                    or authorization.get("total") != ceiling
                    or sha(req) not in authorization.get("requests", [])
                ):
                    raise Halt("Unapproved benchmark request")
                if (
                    sum(x.get("plan") == plan for x in book["entries"])
                    >= authorization["max_calls"]
                ):
                    raise Halt("Frozen calls exhausted")
            if comparison:
                # Local operator pre-authorization for one ordered, bounded comparison.
                permit = book.get("comparison_authorization", {})
                hashes = permit.get("requests", [])
                used = [r for r in book["entries"] if r.get("comparison") == comparison]
                if (
                    HOSTED
                    or permit.get("id") != comparison
                    or permit.get("expires", 0) <= time.time()
                    or not 1 <= len(hashes) <= 3
                    or len(used) >= len(hashes)
                    or hashes[len(used)] != sha(req)
                    or any(r.get("status") != "completed" for r in used)
                    or sum(r["reserved"] for r in used) + estimate
                    > min(60_000_000, permit.get("maximum", 0))
                ):
                    raise Halt("Comparison authorization unavailable or used")
                ceiling = BENCHMARK_CAP
            if charged(book) + estimate + margin > ceiling:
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
                        **({"plan": plan} if plan else {}),
                        **({"comparison": comparison} if comparison else {}),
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
    uvicorn.run(
        "backend.api:app",
        host="127.0.0.1",
        port=int(os.environ.get("VERITY_PORT", "8022")),
        access_log=False,
    )
