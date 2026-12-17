"""Operator-only reproducible release. No signing and no cloud access."""

import os
import shutil
import sys
from uuid import uuid4

from backend.benchmark import PLAN, config
from backend.common import DATA, ROOT, inventory, now, read, save, sha
from backend.engine import MODES, Engine
from scripts.prepare import verify_delta


def assets():
    names = [
        "sources/input_inventory.json",
        "model/tokenizer.json",
        "model/model.onnx",
        "fixtures/supplied-fixture.pdf",
        "approved/manifest.json",
        "approved/signature",
        "indexes/report.json",
        "questions.json",
    ]
    names += ["sources/" + x["filename"] for x in inventory()]
    names += [
        "indexes/" + name + suffix
        for name in ("clean", "additional")
        for suffix in (".npy", ".meta", ".json")
    ]
    hashes = {name: sha((DATA / name).read_bytes()) for name in names}
    for line in (ROOT / "scripts/model.sha256").read_text().splitlines():
        digest, name = line.split()
        path = name.removeprefix("data/")
        if path in hashes and hashes[path] != digest:
            raise ValueError("Unexpected model artifact")
    return hashes


def stage():
    dest = ROOT / "release"
    # Recreate only our generated service folders. Preserve project link and local env.
    for d in ["service", "frontend"]:
        path = dest / d
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True)
    service = dest / "service"
    (service / "backend").mkdir()
    for f in [
        "__init__.py",
        "api.py",
        "attendance.py",
        "applicability.py",
        "benchmark.py",
        "common.py",
        "display.py",
        "engine.py",
        "model.py",
        "pages.py",
        "replay.py",
        "search.py",
        "storage.py",
        "trust.py",
        "pin.json",
        "assets.json",
        "plan.json",
    ]:
        shutil.copy(ROOT / "backend" / f, service / "backend" / f)
    (service / "main.py").write_text(
        "import os\nos.environ['VERITY_HOSTED']='1'\nfrom backend.api import app\n"
    )
    (service / ".python-version").write_text("3.12\n")
    shutil.copy(ROOT / "requirements.txt", service)
    for f in [
        "next.config.ts",
        "package.json",
        "package-lock.json",
        "postcss.config.mjs",
        "tsconfig.json",
        "proxy.ts",
        "internal.ts",
        "workflow.ts",
    ]:
        shutil.copy(ROOT / "frontend" / f, dest / "frontend" / f)
    shutil.copytree(
        ROOT / "frontend/app",
        dest / "frontend/app",
        ignore=shutil.ignore_patterns("*.map", ".DS_Store", ".well-known"),
    )
    shutil.copy(ROOT / "vercel.json", dest)
    (dest / ".vercelignore").write_text(
        ".env*\n**/.env*\n**/.next\n**/node_modules\n**/__pycache__\n*.pdf\n.git\n"
    )
    print(
        "Deployment source bytes",
        sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()),
    )


def main():
    if os.environ.get("VERCEL") or os.environ.get("VERITY_HOSTED"):
        raise ValueError("Run offline")
    source = ROOT / "evaluation/questions.json"
    questions = read(source)
    if (
        len(questions) != 30
        or len({x["id"] for x in questions}) != 30
        or any(set(q) != {"id", "question", "session"} for q in questions)
    ):
        raise ValueError("Invalid question file")
    save(DATA / "questions.json", source.read_bytes())
    assets()  # verify the model before opening any inference runtime
    db = Engine(preparing=True)
    clean = db.index["clean"].rows
    if db.trust.error or len(clean) != len(db.trust.manifest["chunks"]):
        raise ValueError("Approval invalid")
    checked = {}
    for r in clean:
        if err := db.trust.check(r, checked):
            raise ValueError(err)
    delta = verify_delta(clean, db.index["mixed"].rows)
    frozen = config(db)
    pairs = [dict(qid=q["id"], mode=m) for q in questions for m in MODES]
    if PLAN.exists() and "--new-run" not in sys.argv:
        p = read(PLAN)
        if p["config"] != frozen or p["pairs"] != pairs:
            raise ValueError(
                "Changed configuration. Explicitly freeze a new run with --new-run."
            )
    else:
        p = dict(
            id="oa-" + uuid4().hex,
            config=frozen,
            delta=delta,
            pairs=pairs,
            frozen=now(),
        )
        save(ROOT / "results" / p["id"] / "plan.json", p)
        save(PLAN, p)
    save(ROOT / "backend/assets.json", assets())
    print(p["id"], len(pairs), "planned pairs")
    stage()


if __name__ == "__main__":
    main()
