"""Explicit operator-only private Blob provisioning. Never executed during a build."""

import os
import sys
import time
from uuid import uuid4

from backend import storage
from backend.common import ROOT, now, read, sha
from backend.v3 import corpus
from scripts import meter


def main(action):
    if (
        os.getenv("AUTHORIZE_PRIVATE_UPLOAD") != "1"
        or not os.getenv("BLOB_READ_WRITE_TOKEN")
        or storage.local()
    ):
        raise PermissionError("Explicit Blob upload authorization required")
    if action == "assets":
        book, _, snap = corpus.load_lab()
        for name in [
            "signature",
            "index.json",
            "matrix",
            *[d["digest"] + ".pdf" for d in book["documents"]],
        ]:
            data = corpus.file(name)
            key = "v3/cricket/" + name
            try:
                storage.put(key, data)
            except storage.Duplicate:
                pass
            if sha(storage.get(key)) != sha(data):
                raise ValueError("Remote asset mismatch")
        plan = read(corpus.PIN.with_name("experiment.json"))["plan"]
        for prefix in ("saved", "reports", "offline"):
            folder = ROOT / ".local-store/v3" / prefix
            for p in folder.glob(snap + "-" + plan + "*"):
                import hmac

                from backend.common import enc

                key = "v3/" + prefix + "/" + p.name
                blob = read(p)
                mac = hmac.digest(
                    read(ROOT / ".local-store/access.json")["RECORD_SECRET"].encode(),
                    enc([key, blob["data"]]),
                    "sha256",
                ).hex()
                if not hmac.compare_digest(mac, blob["mac"]):
                    raise ValueError("Invalid local record")
                if not storage.load(key):
                    storage.write(key, blob["data"])
    elif action == "ticket":
        if (
            os.getenv("VERITY_AUTHORIZED_USD") != "2"
            or os.getenv("AUTHORIZE_V3_TICKET") != "1"
            or not (meter.BOOK / "ledger.json").exists()
        ):
            raise PermissionError("Explicit budget allocation required")
        reserved = int(sys.argv[2])
        key = uuid4().hex
        if not 0 < reserved <= meter.CAP:
            raise ValueError("Invalid nanodollar amount")
        with meter.locked(meter.BOOK) as book:
            if (
                book.get("stop")
                or meter.charged(book) + reserved > meter.CAP
                or len(book["entries"]) >= meter.REQUEST_LIMIT
            ):
                raise ValueError("Request or spending ceiling")
            book["entries"].append(
                dict(
                    key=key,
                    label="v3-hosted-escrow",
                    at=now(),
                    start=time.time(),
                    reserved=reserved,
                )
            )
        storage.write("v3/tickets/" + key, dict(reserved=reserved, model=meter.MODEL))
    else:
        raise ValueError("Use assets or ticket")


if __name__ == "__main__":
    main(sys.argv[1])
