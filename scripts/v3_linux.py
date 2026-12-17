"""Run inside the staged Linux backend, using a local disk double for private Blob."""

import os
import resource
import secrets
import time
from pathlib import Path

from fastapi.testclient import TestClient
from main import app

from backend import storage
from backend.common import HOSTED

assert HOSTED and not Path("/app/private").exists()
storage.local = lambda: True
os.environ.update(
    VERITY_STORE="/state",
    INTERNAL_SECRET=secrets.token_hex(32),
    RECORD_SECRET=Path("/state/key").read_text(),
)
headers = {
    "authorization": "Bearer " + os.environ["INTERNAL_SECRET"],
    "x-verity-role": "demo",
}
with TestClient(app) as client:

    def call(op, **kwargs):
        resp = client.post(
            "/api/v3", headers=headers, json=dict(op=op, dataset="cricket", **kwargs)
        )
        assert resp.status_code == 200, resp.status_code
        return resp.json()

    start = time.monotonic()
    path = Path("/state/previous")
    if not path.exists():
        state = call("open")
        assert not state["live"] and state["added"] == 20
        path.write_text(state["token"] + "\n" + state["snapshot"])
    token, snap = path.read_text().splitlines()
    result = call(
        "compare",
        token=token,
        snapshot=snap,
        question="In a full 20-over T20I innings, how many overs can one bowler bowl at most?",
        modes=["Clean", "Poisoned", "Protected"],
    )
    assert len(result["results"]) == 3
    r = result["results"][0]["evidence"]["E1"]
    assert r["page"] == 23 and call(
        "preview",
        token=token,
        snapshot=snap,
        doc=r["doc"],
        page=r["page"],
        passage=r["id"],
    )["image"].startswith("iVBOR")
    print(
        "Linux cold load, compare, page render passed",
        round(time.monotonic() - start, 2),
        "s",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "KiB",
    )
