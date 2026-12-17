"""Stage only allow-listed application code. No uploads, evaluator or signing material."""

from backend.common import ROOT, read, sha
from backend.v3 import corpus
from scripts.stage import stage
from scripts.v3_run import setup


def main():
    _, _, s, _, plan = setup()
    active = read(corpus.PIN.with_name("experiment.json"))
    if active["snapshot"] != s or active["plan"] != sha(plan):
        raise ValueError("Snapshot or experiment mismatch")
    dest = ROOT / "release-v3"
    if dest.is_symlink():
        raise ValueError("Unsafe stage destination")
    stage(dest)
    for p in dest.rglob("*"):
        if (
            p.is_symlink()
            or p.suffix in (".pdf", ".pem", ".key", ".zip", ".sqlite")
            or p.name.startswith(".env")
            or "evaluator" in p.name
        ):
            raise ValueError("Excluded material in stage")
    print("V3 release verified against", active["plan"])


if __name__ == "__main__":
    main()
