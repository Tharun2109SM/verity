# VERITY · Private research workspace

VERITY compares answers grounded in three historical IGNOU prospectuses. The only experimental source is the supplied two-page fixture. The web application uses Next.js, a private FastAPI service, private Vercel Blob, Vercel Workflows and OpenAI Responses. Retrieval, signature checks and content checks run in Python.

**Source checkout** — This repository contains the application, tests and experiment configuration. The signed snapshot, PDFs, model weights, indexes and credentials stay in the private workspace. A fresh clone requires [private asset setup](#reconstruct-a-private-checkout) before running the app. The fresh experiment has **0 of 150 predictions**. The local preview makes no model calls.

| Resource | Purpose |
| --- | --- |
| [Verification log](docs/verification.md) | Measurements, controls, tests and outstanding cloud checks |
| [Attendance comparison](docs/attendance.md) | Interactive clarification, evidence checks and regression results |
| [Hosting and operations](docs/hosting.md) | Vercel setup, credentials, private upload, Sandbox and smoke tests |
| [Experiment protocol](docs/experiment.md) | Corpus, modes, evaluation, omission replay and grading |
| [Frozen plan](backend/plan.json) | Run ID, all 150 pairs and pinned configuration |
| [Progress](PROGRESS.md) | Implementation and external status |

## Run this workspace

Use Python 3.12 via uv, Node.js 22 or 24, npm and Make. Docker is required for isolated Linux checks and the offline scoring job. The prepared workspace already has dependencies, indexes and a frontend build. If the preview is already running, use the existing server.

    make preview

Open [the local preview](http://127.0.0.1:3000). Use the browser's HTTP authentication dialog with username **research** and the value of **RESEARCH_ACCESS** from the private local file `.local-store/access.json`. The supervisor generates local access values on first launch. Keep this file private. Use Ctrl-C in the launching terminal to stop both processes. If the build is missing, run `make setup` and `make build` first.

Select **BAM completion time**. Open the clean programme row, then compare its fields across editions. Under Evidence changes, inspect the experimental page 1 entry and its original cell. A claim about a broad degree category does not establish the rule for a particular programme. Use **MAPC fee control** for a different comparison. The Evaluation tab distinguishes pending predictions, completed records, errors and reviewed results.

For an explicitly authorized local provider test, set private environment variables in the launching process and run `make live`. The local supervisor passes provider variables only to Python. The owner workflow is disabled in local mode. See [the provider and cost gates](docs/hosting.md) before enabling any calls.

## Checks

    make verify
    make demo
    make test
    make audit
    make build
    make linux
    make history

Run `make build` before `make browser`. The browser suite starts a temporary authenticated preview on loopback ports 3373 and 8373, with its own disposable store and generation disabled. Install Chrome or set CHROMIUM_PATH. The Linux test uses an isolated filesystem adapter for Blob. The archive check requires the original history directory. The dry audit cannot call the provider. A normal test run never creates a benchmark record.

## Reconstruct a private checkout

Git excludes all PDFs, model files, extracted data, private evaluation keys, secrets, generated release contents, raw results and history. Keep access-controlled backups of these materials. Use the reviewed source bundle and fixture kit if reconstructing from code.

    make setup
    make import-kit KIT="/secure/path/VERITY_Fixture_Kit"
    make verify INPUTS="/secure/path/to/the/three/clean/copies"

For exact reproduction restore the reviewed `data/ocr`, `data/indexes` and `data/approved` directories matching the pinned release from private backup. Run `make stage`, `make build` and `make test`. A deployment only needs the staged sources and verified objects in the private store.

For a new extraction use the restricted [Sandbox job](docs/hosting.md), or run the following in a separate network-disabled preparation environment after installing Tesseract with English data. Review extracted rows and OCR against the page images. OCR output depends on engine and trained-data versions. The approval command checks all reviewed OCR hashes in `scripts/ocr.json`. Review any changes individually before changing that list.

    make ingest
    make prepare

Run approval only on a separate trusted operator machine with the reviewed source files. The existing key is outside the repository. A new key establishes a new trust root and must be independently reviewed. Use `make init-key` only for a new trust domain. Choose an approval version greater than the current pin. Version 3 below assumes the current version is 2.

    make approve VERSION=3
    make freeze
    make build
    make test
    make audit

`make stage` validates the current plan and assembles `release/` without changing its run ID. `make freeze` intentionally allocates a new run ID. Neither command starts generation. Never deploy the workspace root. Use [the deployment procedure](docs/hosting.md).

## Repository map

- `backend/ingest.py`, `search.py` and `scripts/prepare.py` handle extraction, embedding and the exact mixed-set difference.
- `backend/trust.py`, `applicability.py`, `display.py` and `scripts/approve.py` implement source integrity, evidence scope, display intervention and separate signing.
- `backend/engine.py`, `model.py`, `replay.py` and `pages.py` handle answering, paired calls and verified previews.
- `frontend/app`, `proxy.ts`, `internal.ts`, `workflow.ts` and `backend/api.py` provide the authenticated UI, service calls and owner workflow.
- `backend/storage.py`, `benchmark.py`, `scripts/stage.py`, `publish.py`, `transfer.py` and `score.py` implement durable records and restricted evaluation.
- `history/qwen-v1` contains the read-only historical run, original evaluation data, traces, replays, code and SHA-256 inventory. Its results belong to the previous experiment. The active app has no route to it.
