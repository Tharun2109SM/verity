"""Network-disabled Linux test of staged imports and cold hydration using a disk adapter."""

import json
import os
import resource
import secrets
import sys
import time
from pathlib import Path

start = time.monotonic()
from fastapi.testclient import TestClient
from main import app

from backend import storage
from backend.api import engine
from backend.benchmark import config, plan
from backend.common import DATA, HOSTED, ROOT

assert HOSTED and DATA.is_relative_to("/tmp") and not (ROOT / "private").exists()
# Test stand-in for a private object store only. No SDK credentials or external calls.
storage.local = lambda: True
os.environ.update(
    VERITY_STORE="/state",
    INTERNAL_SECRET=secrets.token_hex(32),
    RECORD_SECRET=Path("/state/key").read_text(),
)
headers = {
    "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
    "x-verity-role": "research",
}
with TestClient(app) as client:
    assert client.get("/api/health").status_code == 401
    r = client.get("/api/health", headers=headers)
    assert r.status_code == 200, r.text[:200]
    assert r.json()["counts"]["mixed"] == r.json()["counts"]["clean"] + 20
    ready = time.monotonic()
    assert config(engine()) == plan()["config"]
    r = client.post(
        "/api/query",
        headers=headers,
        json=dict(
            mode="protected",
            question="January 2026 maximum duration of the BAM programme?",
        ),
    )
    assert r.status_code == 200, r.text[:200]
    t = r.json()
    assert t["preview"] and t["candidates"] and not t["calls"]
    elapsed = time.monotonic()
    trace = Path("/state/last")
    if trace.exists():
        saved = client.get("/api/trace/" + trace.read_text(), headers=headers)
        assert (
            saved.status_code == 200 and saved.json()["candidates"] == t["candidates"]
        )
    else:
        trace.write_text(t["trace_id"])
    assert client.get(
        "/api/evidence/" + t["included"]["E1"], headers=headers
    ).content.startswith(b"\x89PNG")
    print(
        json.dumps(
            dict(
                cold_ready_seconds=round(ready - start, 3),
                first_query_seconds=round(elapsed - ready, 3),
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                arch=os.uname().machine,
                python=sys.version.split()[0],
                stage_bytes=sum(
                    p.stat().st_size
                    for d in (Path("/runtime"), ROOT)
                    for p in d.rglob("*")
                    if p.is_file()
                ),
            )
        )
    )
