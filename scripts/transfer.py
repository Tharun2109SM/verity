"""Private operator bridge. Keep credentials and evaluator files in distinct processes."""

import os
import sys

from backend import storage
from backend.common import ROOT, enc, read, save, sha
from backend.display import sanitize


def transfer(action):
    p = read(ROOT / "backend/plan.json")
    base = ROOT / "results" / p["id"]
    root = "runs/" + p["id"] + "/"
    if storage.local() or not os.getenv("BLOB_READ_WRITE_TOKEN"):
        raise PermissionError("Admin store credentials required")
    if len(storage.keys(root + "done/")) != 150:
        raise ValueError("Incomplete checkpoints")
    if action == "download":
        records = []
        for n, spec in enumerate(p["pairs"]):
            pending = storage.load(root + "done/" + str(n))
            t = storage.load(root + "predictions/" + str(n))
            if (
                not pending
                or not t
                or sha(t) != pending["digest"]
                or t["plan"] != sha(p)
                or any(t[k] != v for k, v in spec.items())
            ):
                raise ValueError("Checkpoint mismatch")
            records.append(enc(t) + b"\n")
        data = b"".join(records)
        path = base / "predictions.jsonl"
        if path.exists() and path.read_bytes() != data:
            raise ValueError("Preserve first snapshot")
        save(path, data)
        save(base / "receipt.json", dict(run=p["id"], sha256=sha(data)))
        path.chmod(0o400)
    elif action == "publish-report":
        if os.getenv("AUTHORIZE_PRIVATE_UPLOAD") != "1":
            raise PermissionError
        report = read(base / "reviewed.json")
        if (
            set(report) != {"summary", "judgments", "coverage"}
            or len(report["judgments"]) != 150
            or len(report["coverage"]) != 20
            or any(
                key in enc(report)
                for key in [
                    b'"expected"',
                    b'"category"',
                    b'"topic"',
                    b'"related_rows"',
                    b'"source_row"',
                    b'"rationale"',
                    b'"group"',
                ]
            )
        ):
            raise ValueError("Restricted report")
        storage.write(root + "report", sanitize(report))
    else:
        raise ValueError("Expected download or publish-report")


if __name__ == "__main__":
    transfer(sys.argv[1])
