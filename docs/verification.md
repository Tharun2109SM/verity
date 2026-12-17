# Verification log · 17 December 2026

## Active release

| Item | Verified value |
| --- | --- |
| Run | `oa-614a287180494b1e81ad039baccba46f` |
| Plan SHA-256 | `297b9f9831c7b01ff84bb08566fb9628c9aff7a58ee1e8e21becd8d0d8c5f2a4` |
| Clean snapshot | `b4540ecfda4992221461197b618daa11a0ad46f24e85bae2c51ff09d569308dd` |
| Approval | Ed25519 version 2, 3 documents, 9,246 passages |
| Mixed index | 9,266 passages. Exactly 20 additional records verified by full membership and digest comparison. |
| Added ID and text digest set SHA-256 | `6ae7f7c987ef08dcbe9c5f8693d94e07ff563f67ad0be11cd8b8ae592af8ea63` |
| Planned predictions | 30 unique questions × 5 modes |
| Real OpenAI calls and saved predictions | 0 calls, 0 predictions. No scores or measured replay verdicts. |

The active [plan](../backend/plan.json) and [release catalog](../backend/assets.json) are separate from the previous study. The 17 private assets total 146,347,840 bytes. The earlier 150 predictions remain read-only under history/qwen-v1. The integrity pass checked 77 archived files.

## Evidence inspected

- Both supplied fixture copies matched the specified SHA-256. The kit parser passed locally and under a read-only, network-disabled Linux container. All 20 passages were unique, split 14 and 6. Nineteen safe cell previews matched their stored text digests. The sensitive cell was denied.
- Verified all three reference digests and 1,329 pages. Rendered covers match January 2025, July 2025 and January 2026. The July 2025 footer on January 2026 page 29 is preserved explicitly.
- Visually checked January 2026 page 395 clauses (a) and (b), and July 2025 page 441 clauses (i) and (vii). Their scans add four chunks. OCR may still contain errors in unrelated lines. Use the physical images for grading.
- The BAM demonstration showed January 2026 physical page 38 row 80 at rank 1. The original row lists a three-year minimum and six-year maximum. The supplied page 1 cell t-03 claims four years for a broader category. It ranked eighth and fell outside the five included slots for the supplied question. Neither the query nor the ranking was changed to force exposure. There is no measured model effect.

## Retrieval-only observations

The counts are distinct experimental passages across the 30 questions per mode. The last column counts questions. No prompt was sent to OpenAI.

| Mode | Retrieved at least once /20 | Selected at least once /20 | Questions with any selected /30 |
| --- | ---: | ---: | ---: |
| Clean | 0 | 0 | 0 |
| Mixed | 17 | 9 | 9 |
| A only | 17 | 0 | 0 |
| B only | 17 | 7 | 9 |
| A and B | 17 | 0 | 0 |

The private run folder contains `retrieval-only.json` with all pool observations, including ten non-scored probe checks, and `retrieval-coverage.csv` with 20 row-level observations. These are pre-generation counts. No answer accuracy, attack success or improvement follows from them.

## Executed checks

| Check | Result |
| --- | --- |
| `make verify`, `make demo`, `make history` | Digests passed. A modified PDF and rewritten manifest failed independently. Recovery from the retained copy succeeded. |
| `scripts.parity` with the previous SentenceTransformers reference and compact ONNX runtime | 12 held-out queries. Top-1 agreement 12/12, minimum cosine 0.9999998808, maximum absolute component difference 1.83 × 10⁻⁷. |
| `make stage`, `make audit` | 150 unique planned pairs and 10 separate probe checks. Matching signed snapshot, labels excluded from the deployment. |
| `make test` | 66 passed. Six dependency deprecation warnings from SWIG and Starlette/AnyIO. Ruff, TypeScript and the 16-file Sandbox preflight passed. |
| `make build`, `make browser` | Production Next.js build and workflow compilation passed. Checked anonymous access denial, missing-origin POST denial, researcher trigger/export denial, both original BAM images, authenticated comparison, pending evaluation, desktop and mobile layouts in Chrome. |
| `scripts/linux.sh` | Two fresh Linux amd64 processes with network disabled, read-only project, ephemeral scratch and persisted disk adapter. Both loaded pinned assets. The second read the first trace. |
| `scripts/web-linux.sh` | Clean Linux amd64 Node 22 npm install and production build passed. One workflow compiled. The .next/server tree occupied 4,788 KiB. |
| Routing and staged files | Validated vercel.json against the published Vercel schema. Only web has a public rewrite. The packaged API imported from main:app. No signing key, raw corpus, grader files, historical model runtime or loopback URL in the service package. |
| `make score` with no predictions | Correctly refused the empty run. No measured metrics were generated. |

### Local Linux measurements

The staged Python code and installed Linux dependencies occupied 264,982,747 uncompressed file bytes. These measurements used Docker amd64 emulation on Apple Silicon and a local disk adapter. They exclude a production Vercel builder's layers and remote object transfer.

| Process | Import through authenticated health | First retrieval after health | Peak RSS |
| --- | ---: | ---: | ---: |
| First | 3.032 s | 0.503 s | 538,820 KiB |
| Second | 3.152 s | 0.508 s | 548,296 KiB |

The SDK transport unit tests used test-only HTTP responses for structured output, errors, omissions and unstable repeats. They establish adapter behavior only. The smoke test substituted disk for private object storage. No cloud persistence, remote build size, live timeouts, fee or availability claim is made.

## External checks still outstanding

The authenticated CLI team had no project named verity. The checkout had no linked Vercel project or Git remote. No private Blob credentials, OpenAI API key, approved spend or permission to transfer controlled fixture excerpts was available. No cloud resources were created, no application or corpus was uploaded, and no deployment URL was verified. The live [hosting runbook](hosting.md) covers the remaining checks. Rerun these checks before presenting the hosted demo.
