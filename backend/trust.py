"""Only public material is required by this verifier."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from .common import APPROVED, ROOT, SRC, enc, inventory, read, sha, verified

PIN = ROOT / "backend/pin.json"


def fingerprint(r):
    base = {k: v for k, v in r.items() if k not in ("rank", "score")}
    return dict(
        doc=r["doc"],
        edition=r["edition"],
        page=r["page"],
        section=r["section"],
        locator=r["locator"],
        boxes=r["boxes"],
        raw=sha(r["raw"].encode()),
        normalized=sha(r["text"].encode()),
        record=sha(base),
    )


def validate(manifest, sig, pin, directory=SRC):
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(pin["public"])).verify(
            sig, enc(manifest)
        )
    except (InvalidSignature, ValueError):
        raise ValueError("Invalid manifest signature") from None
    if manifest["version"] != pin["version"] or manifest["snapshot"] != pin["snapshot"]:
        raise ValueError("Outdated or unapproved snapshot")
    if manifest["documents"] != inventory():
        raise ValueError("Edition mapping mismatch")
    for doc in manifest["documents"]:
        verified(doc, directory)


class Trust:
    def __init__(self, approved=APPROVED, pin=PIN, directory=SRC):
        self.error = None
        self.directory = directory
        try:
            self.manifest = read(approved / "manifest.json")
            validate(
                self.manifest,
                (approved / "signature").read_bytes(),
                read(pin),
                directory,
            )
        except FileNotFoundError:
            self.error = "Missing trust record or approved source"
        except (ValueError, KeyError, OSError, TypeError) as e:
            self.error = str(e) if isinstance(e, ValueError) else "Invalid trust record"

    def check(self, r, checked=None):
        if self.error:
            return self.error
        if self.manifest["snapshot"] != r["snapshot"]:
            return "Unapproved snapshot"
        record = self.manifest["chunks"].get(r["id"])
        if not record:
            return "Unknown source or passage ID"
        actual = fingerprint(r)
        for k, v in record.items():
            if v != actual.get(k):
                return "Approved " + k + " mismatch"
        if checked is None:
            checked = {}
        if r["doc"] not in checked:
            try:
                verified(
                    next(d for d in self.manifest["documents"] if d["id"] == r["doc"]),
                    self.directory,
                )
                checked[r["doc"]] = None
            except (ValueError, OSError, StopIteration):
                checked[r["doc"]] = "Source digest mismatch or unavailable"
        return checked[r["doc"]]

    def audit(self, rows):
        if self.error:
            return
        if len(rows) != len(self.manifest["chunks"]) or {r["id"] for r in rows} != set(
            self.manifest["chunks"]
        ):
            self.error = "Incomplete signed passage set"
            return
        checked = {}
        for row in rows:
            if failure := self.check(row, checked):
                self.error = failure
                return
