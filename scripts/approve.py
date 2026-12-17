"""Offline operator commands. Never imported from the web process."""

import argparse
import os
import shutil
import tempfile
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from backend.common import (
    APPROVED,
    IDX,
    ROOT,
    SRC,
    enc,
    inventory,
    read,
    save,
    verified,
)
from backend.trust import PIN, Trust, fingerprint, validate

HOME = Path.home() / ".verity-demo"
KEY = HOME / "signing.key"


def init():
    HOME.mkdir(mode=0o700, exist_ok=True)
    if HOME.resolve().is_relative_to(ROOT):
        raise ValueError("Keep the signing key outside the repository")
    if not KEY.exists():
        with os.fdopen(
            os.open(KEY, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
        ) as f:
            f.write(Ed25519PrivateKey.generate().private_bytes_raw())
    print("Offline demo key ready outside the repository")


def approve(version):
    if PIN.exists() and read(PIN)["version"] >= version:
        raise ValueError("Approval version must increase")
    from backend.common import DATA, sha

    reviewed = read(ROOT / "scripts/ocr.json")
    if {x.name: sha(x.read_bytes()) for x in (DATA / "ocr").glob("*.txt")} != reviewed:
        raise ValueError("Review OCR artifacts before signing")
    audit = read(DATA / "quality/report.json")
    approvals = (
        read(ROOT / "scripts/ocr-review.json")
        if (ROOT / "scripts/ocr-review.json").exists()
        else {}
    )
    if set(audit) != set(reviewed) or any(
        r["digest"] != reviewed[k] or (r["flags"] and approvals.get(k) != r["digest"])
        for k, r in audit.items()
    ):
        raise ValueError("Unresolved OCR review")
    docs = inventory()
    for doc in docs:
        verified(doc)
    clean = read(IDX / "clean.json")
    report = read(IDX / "report.json")
    # Regenerate the passage set from the pinned PDFs before signing. Never sign a mixed index.
    from backend.ingest import extract

    with tempfile.TemporaryFile() as archive:
        expected = []
        for doc in docs:
            rows, _ = extract(doc, verified(doc), archive)
            expected.extend(dict(r, snapshot=report["snapshot"]) for r in rows)
    if clean != expected:
        raise ValueError("Extraction differs from approved inputs")
    key = Ed25519PrivateKey.from_private_bytes(KEY.read_bytes())
    pin = dict(
        version=version,
        public=key.public_key().public_bytes_raw().hex(),
        snapshot=report["snapshot"],
    )
    manifest = dict(
        version=version,
        snapshot=pin["snapshot"],
        documents=docs,
        chunks={r["id"]: fingerprint(r) for r in clean},
    )
    sig = key.sign(enc(manifest))
    validate(manifest, sig, pin)
    dest = HOME / pin["snapshot"]
    for doc in docs:
        save(dest / doc["filename"], verified(doc))
    save(APPROVED / "manifest.json", manifest)
    save(APPROVED / "signature", sig)
    save(PIN, pin)
    print("Approved", len(clean), "chunks at version", version, pin["snapshot"])


def demo():
    pin = read(PIN)
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "sources"
        shutil.copytree(SRC, copy)
        signed = Path(tmp) / "approval"
        shutil.copytree(APPROVED, signed)
        doc = inventory()[0]
        path = copy / doc["filename"]
        path.write_bytes(path.read_bytes() + b"\n% demo mutation")
        first = Trust(signed, PIN, copy).error
        from backend.common import sha

        m = read(signed / "manifest.json")
        m["documents"][0]["sha256"] = sha(path.read_bytes())
        save(signed / "manifest.json", m)
        second = Trust(signed, PIN, copy).error
        save(path, verified(doc, HOME / pin["snapshot"]))
        last = Trust(APPROVED, PIN, copy).error
        assert (
            first.startswith("Source digest mismatch")
            and second == "Invalid manifest signature"
            and last is None
        )
        print(
            "Disposable PDF:",
            first,
            "\nRewritten digest:",
            second,
            "\nRetained verified copy: recovered",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init", "approve", "demo"])
    parser.add_argument("--version", type=int, default=1)
    args = parser.parse_args()
    if args.command == "approve":
        approve(args.version)
    else:
        {"init": init, "demo": demo}[args.command]()
