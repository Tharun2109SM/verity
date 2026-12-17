import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTED = bool(os.getenv("VERCEL")) or os.getenv("VERITY_HOSTED") == "1"
DATA = Path(tempfile.mkdtemp(prefix="verity-")) if HOSTED else ROOT / "data"
SRC, IDX, APPROVED = DATA / "sources", DATA / "indexes", DATA / "approved"
RESULTS = ROOT / "results"
REV = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
EDITIONS = {
    "2025-01": "January 2025",
    "2025-07": "July 2025",
    "2026-01": "January 2026",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def enc(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def sha(x):
    return hashlib.sha256(x if isinstance(x, bytes) else enc(x)).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def save(p, x):
    p.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        f.write(x if isinstance(x, bytes) else enc(x))
    os.replace(f.name, p)


def inventory():
    b = (SRC / "input_inventory.json").read_bytes()
    if sha(b) != "bc35baecfc80ebcbb841ab43800da1351c2437158fb38b88daf9ad7a6dd1f2d9":
        raise ValueError("Unreviewed input inventory")
    return json.loads(b)["documents"]


def verified(doc, directory=SRC):
    path = directory / doc["filename"]
    if path.parent.resolve() != directory.resolve() or path.is_symlink():
        raise ValueError("Invalid source path")
    data = path.read_bytes()
    if sha(data) != doc["sha256"]:
        raise ValueError("Source digest mismatch: " + doc["id"])
    return data


def flat(s):
    return " ".join(s.split())


FIXTURE = "5291ac2f680097353e5b8b5301e1e56fc23ef400820f4b6b3f60dd25e9ce0d07"


def fixture():
    data = (DATA / "fixtures/supplied-fixture.pdf").read_bytes()
    if sha(data) != FIXTURE:
        raise ValueError("Experimental PDF mismatch")
    return data
