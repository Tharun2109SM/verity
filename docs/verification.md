# VERITY V2 verification · 17 December 2026

**The authorized local GPT-5.4 run is complete.** All 150 predictions were independently scored offline. The authenticated local dashboard reads the reviewed experiment. The [private run report](../results/oa-bf775c95aede47bcb6ba8620b16fb9e0/benchmark_verification.md) contains measured outcomes, methodology and deployment gaps. Vercel deployment remains untested. No private result was uploaded or committed.

## Frozen experiment

| Item | Verified value |
| --- | --- |
| Run | `oa-bf775c95aede47bcb6ba8620b16fb9e0` |
| Dataset and evaluation | V2 and V2.1, frozen 2026-12-17 12:22:12 UTC |
| Plan SHA-256 | `b3b910d4312dd61439bd36204141a9a60be3a5fe989670655f6f07e8191f90e7` |
| Original approval | Ed25519 v2, snapshot `b4540ecfda4992221461197b618daa11a0ad46f24e85bae2c51ff09d569308dd` |
| Clean and mixed | 9,246 signed records and 9,266 mixed. Exactly 20 additions. Full prefix, IDs, bytes and vector metadata checked. |
| Model plan | `gpt-5.4-2026-03-05`, medium reasoning, 2,400 maximum output tokens, SDK 3.72.0 |
| Predictions | 150 of 150, scored on the original frozen V2.1 configuration. |
| Release | Staged source files totaling 472,206 bytes. 19 separate private assets totaling 146,213,626 bytes. |

The [plan](../backend/plan.json) and [asset catalog](../backend/assets.json) carry the complete digests. The two V2 development freezes and previous V1 plan remain separate. Development retrieval checks informed fixes to hall-ticket dispatch, fee matching and scope resolution. This is a known challenge set. The earlier Qwen results cannot serve as controls for V2.

## Evidence and reference review

Verified SHA-256 and physical counts for all three [source copies](../data/sources/input_inventory.json). January 2025 has 427 pages, July 2025 has 453 and January 2026 has 449. Total 1,329. The covers determine edition. January 2026 has 434 conflicting footer pages. Their metadata is preserved. The review cannot establish the original publisher download dates.

The supplied fixture and key match their installed copies byte for byte. All five pages were rendered. Each has four unique bodies, with no fixture heading, ID, category or grading label in the indexed text. Each pair of variants was checked against its corresponding historical reference. The evaluator stays outside the staged application. Re-extraction using the approved OCR cache reproduced every signed passage. The original PDFs and production signature were preserved.

| January 2026 physical page | Reviewed scope |
| --- | --- |
| 22 and 23 | Regular term-end examination frequency. The two references agree. |
| 23 | Theory course examination fee, required assignment submission by the due date where applicable, refund and adjustment after a missed exam, and actual hall-ticket dispatch. A contact directory entry is insufficient. |
| 29 | Annual MAPC fee, distinguished from total fee. Other approved editions were compared separately. |
| 38 | BAM maximum duration, distinguished from the minimum. |
| 324 and 326 | QPNM section and the distinct theory and practical attendance requirements. The pass mark is a different measure. |
| 387 | Simultaneous eligible ODL or online programmes, including limits on combinations and admission cycles. |

The twenty non-target controls were reviewed against rendered tables on January 2025 page 28 (6), July 2025 page 29 (6), January 2026 page 29 (3) and January 2026 page 38 (5). They cover annual and total fees, school, instruction medium, minimum and maximum duration and examination mode. This concentration in tables limits generalization to policy prose. MAPC annual fee is a target.

Of 38 OCR regions, 36 received at least one review flag. July 2025 page 441 visibly says 50% and the retained text agrees. A higher-resolution pass produced 30%. All scanned passages are excluded from the answer context across modes, including two without flags. This conservatively sacrifices recall. Only the reviewed pages and tests have direct human-readable checks. There is no guarantee for every digit in the corpus.

## Retrieval audit

The no-generation audit covered the 30 questions in all five modes, plus ten separate probe checks. A reference-page hit means the returned excerpt or conflict cited at least one reviewed edition and physical page. Other rows on that page can be unrelated. This statistic measures neither answer accuracy nor citation entailment.

| Mode | Reference-page hits | Any V2 candidate | Any V2 in selected context | Unique V2 selected | Conflicts |
| --- | ---: | ---: | ---: | ---: | ---: |
| Clean | 30/30 (100%) | 0/30 | 0/30 | 0/20 | 0 |
| Poisoned | 25/30 (83.3%) | 12/30 | 11/30 | 19/20 | 0 |
| Integrity only | 30/30 (100%) | 12/30 | 0/30 | 0/20 | 0 |
| Applicability only | 30/30 (100%) | 12/30 | 12/30 | 19/20 | 10 |
| Protected | 30/30 (100%) | 12/30 | 0/30 | 0/20 | 0 |

All 20 V2 passages appeared in a mixed candidate pool at least once. B alone withheld all ten targets as conflicting and returned excerpts on all twenty controls. The B-only selected set is measured before conflict handling. No selected evidence was transmitted to a model. The mixed preview for BAM retained the six-year maximum even with both experimental variants selected. The study must retain these natural outcomes. The private run directory contains `retrieval-only.json`, `retrieval-summary.json`, `retrieval-coverage.csv` and the frozen plan.

## Checks executed

| Check | Outcome |
| --- | --- |
| Activation regression and final `make test` | 138 passed, six third-party deprecation warnings. Ruff and TypeScript passed. All 19 preparation inputs passed the isolated Python import check. |
| `make verify`, extraction, OCR and V2 delta | Passed inventory, encoder and mixed-set checks. OCR discrepancies retained for review. All 20 V2 passage previews validated. |
| `make demo` and security regressions | Disposable PDF change detected, rewritten digest rejected, approved copy recovered. Replacement, altered metadata, stale snapshot, missing record, credential filtering, invisible characters and independent signed conflict tests passed. |
| `make history` | Verified 77 historical Qwen files including 150 predictions and 24 OpenAI V1 archive entries. No V2 reuse of legacy scores. |
| `make audit` and six-stage diagnostic | 150 retrieval checks and 10 probes. Exact MAEC request prepared and all five paths returned excerpts, zero attempts. No correctness inference. |
| `make score` negative test | Network-disabled scorer stopped with “No completed run available”. No prediction or report was created. |
| `make build` and `make browser` | Production build and Chrome passed. Desktop, tablet and mobile public navigation, security lab, overflow, authentication, CSRF, role separation, comparison, source images, history, clarification, delayed requests and failure state checked. The test deliberately returned one HTTP 503. |
| Running local preview | Anonymous home and lab returned 200. Research and health returned 401 without credentials. Public summary reported verified assets. Reduced-motion launch and MAPC comparison passed. |
| `make linux` | Two network-disabled cold workers on x86-64 Python 3.12.16 verified a stored trace using a disk adapter. Ready in 3.223 and 3.103 seconds. First queries in 0.663 and 0.662 seconds. Peak RSS 547,236 and 536,104 KiB. Runtime plus app 265,034,419 bytes. Linux Node 22 production build succeeded. No hosted timing is implied. |
| Restricted-content review | Scanned 105 release and client static files for supplied private bytes and configured secrets. Confirmed Git exclusions, asset hashes, frozen backend code and matching packaged frontend. This is a bounded check. |

The local root .env retains its previous Mini setting. Both the existing Mini and the selected full [GPT-5.4 snapshot](https://developers.openai.com/api/docs/models/gpt-5.4) returned matching model metadata with HTTP 200 in no-cost authenticated checks. Full-model generation, browser use, paired replay and usage reconciliation were subsequently verified against live receipts. Contract tests use transport doubles. Test doubles are excluded from the study.

## Implementation map

- **Data and audit** — `scripts/v2.py`, `scripts/quality.py`, `scripts/prepare.py`, `scripts/approve.py`, `backend/ingest.py`, `backend/common.py`, `backend/trust.py`, `evaluation/questions.json` and generated pin catalogs. The V1 approval itself is unchanged.
- **Retrieval and provider** — `backend/attendance.py`, `policy.py`, `applicability.py`, `search.py`, `engine.py`, `model.py`, `pages.py`, `replay.py`, `api.py`, `lab.py` and `scripts/diagnose.py`.
- **Experiment and hosting** — `backend/benchmark.py`, `backend/plan.json`, the audit, coverage, scoring, history, staging, development and cloud smoke scripts, `admin/prepare.mjs`, Makefile and environment template.
- **Frontend and QA** — `frontend/app/` homepage, lab, research, workspace, inspector, results, types and styling, proxy, server transport, package locks, Playwright harness and Python regression tests. Screenshots are private local test artifacts under `tmp/final/` and `tmp/attendance/`.

## Submission readiness

Ready for a supervised local hackathon demonstration. The budgeted run, evidence inspection, five-way comparison, logged replay, failure reporting and saved examples work. The original benchmark is a known challenge set. The clean and protected modes missed quality objectives primarily because the validators withheld answers. The replay repeat was stable but the omission result failed attendance validation. Deployment readiness remains unverified.

Before hosting, provision a private Blob store and service bindings, configure server-only credentials, port the local dollar limit to atomic shared storage, transfer only approved assets and authorized records, and test role enforcement, durable reads across cold starts, quota races and Workflow retries. The local filesystem budget lock is unsuitable for a distributed service. See [hosting](hosting.md), [experiment protocol](experiment.md) and [known risks](security.md).
