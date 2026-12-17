# Historical VERITY V2 instructions

These notes preserve the former launch and approval procedure. For V3 use the [current guide](../README.md). The retired OCR programs are available at commit a082ecd. The current checkout verifies the saved V2 scans and requires private access for the legacy lab.

Team Omega · HackNorth Polar Edition · PS 2.2

VERITY asks the same question against signed historical IGNOU prospectuses and a controlled mixed index. It shows where passages came from, which checks ran, what changed and when evidence is insufficient. The active V2 study uses only the supplied five-page research fixture. Treat these editions as historical documents.

## December 17 engineering review

[Open the private final audit](../results/validator-v22/FINAL_AUDIT.md) in the prepared checkout. It links the individual reports, evidence, limitations and [demonstration guide](demo.md). V2.1 remains immutable. V2.2 separates review of 150 saved outputs from the 34 new selected responses and the 30 development questions. The new 150-pair plan has dry retrieval results only. The presence of an updated plan does not indicate a full paid run.

## Run the prepared checkout

Start in the repository root. The prepared workspace has its local runtime and private data.

    make preview

Open the [homepage](http://127.0.0.1:3000) or [public lab](http://127.0.0.1:3000/lab). Both are anonymous. The lab runs five fixed scenarios, real retrieval and a disposable integrity test. It cannot request generation. For free text, full evidence inspection and evaluation history open [Research](http://127.0.0.1:3000/research). Use HTTP Basic username **research** and the value of **RESEARCH_ACCESS** from the private file `.local-store/access.json`. The supervisor creates local access secrets on first start. Keep that file off screen. Ctrl-C stops both loopback servers on ports 3000 and 8022.

**Preview is retrieval only.** The UI labels excerpts separately from live answers. No local language model is used. The open MiniLM encoder runs on the server. The application never requires the evaluator key to answer questions.

## Reproduce setup

Use Python 3.12 with uv, Node 22 or 24, npm, Make and Chrome. Docker is used for Linux packaging checks and the isolated offline scorer. A public source clone intentionally omits restricted materials. Obtain the matching private backup before attempting an exact rebuild.

1. Run `make setup` to install the pinned dependencies and verify the open encoder.
2. Run `make verify INPUTS="/secure/path/to/three-originals"`. Existing copies are checked in place. The import only writes missing exact matches.
3. Restore the approved `data/ocr`, `data/quality`, `data/indexes`, `data/approved`, `history/qwen-v1`, `history/openai-v1` and reviewed `private/offline` from secure backup. Preserve read-only permissions on the histories. Keep the evaluator material only on the operator machine. The two supplied files alone cannot recreate the independently reviewed controls or a previous signature.
4. Run `make import-kit KIT="$HOME/Downloads"` with `VERITY_poisoned_v2.pdf` and `VERITY_evaluator_key_v2.json` in that directory. The import checks both digests, five-page geometry, uniqueness and agreement. The operator verifies the separate reference review in the next step.
5. Run `make stage`, `make build`, then `make preview`. Staging checks the current frozen plan, verifies the full clean and mixed sets and builds the allowlisted `release/` directory. An already staged serving environment needs only its 19 pinned assets and server settings.

For a new extraction use a separate preparation copy. Run `make ingest`, `make quality` and `make prepare`. Review the pages, table associations and each OCR discrepancy before changing any approved hashes. See [trust and approval](security.md). `make freeze` allocates a **new** experiment ID. It does not sign data or call OpenAI. Keep earlier plans and results.

## No-cost checks

    make verify
    make test
    make audit
    make history
    make build
    make browser
    make linux

The browser harness starts isolated services on 3373 and 8373 with disposable credentials. Set CHROMIUM_PATH if Chrome is elsewhere. `make demo` uses the operator's retained verified backup under `~/.verity-demo` for a disposable file recovery exercise. The anonymous lab has an independent in-memory exercise. The dry diagnostic and retrieval summary are described in the [study protocol](experiment.md).

## Live operations

The [server settings](../.env.example) default to zero calls. For the completed study, `make preview` serves the saved results without enabling generation. The current local test session uses a separate, metered launch. With the local access file, original ledger and authorized testing budget intact, restart that session from the repository root with this command.

    VERITY_AUTHORIZED_USD=2 .runtime/bin/python -m scripts.dev --metered

The backend alone reads the API key. This opt-in mode uses the full frozen GPT-5.4 snapshot, enables controlled excerpt transfer and shares the original USD 2 ceiling across diagnostics, the benchmark, replay and subsequent authenticated interactions. Never reset the ledger to restart the session. A request can stop before reaching the ceiling when its conservative reservation will not fit. Opening Research and browsing stored results incur no model usage. Compare, a panel retry or Replay without can spend. The legacy `make live` launch refuses to run in a checkout with an active study ledger. The metered launch enforces both the dollar ceiling and 1,000 lifetime requests. The private balance updates periodically. Keep local access and provider secrets out of browser code and screenshots.

The active full plan is ungenerated. Do not run scoring or reconciliation against it as if it were the historical study. After a separately authorized complete run, `make score` performs the independent network-disabled review from frozen private inputs and recorded decisions. Use `.runtime/bin/python -m scripts.reconcile` to recheck receipts and authenticated checkpoints offline. Its optional `--install` argument installs the sanitized report in the local store and rejects a conflicting existing record. With the metered server running, `node frontend/tests/reviewed.mjs` checks the dashboard in Chrome and blocks any generation endpoint.

Use the [Vercel guide](hosting.md) to deploy only `release/` after authorization. Never upload this workspace root. The frozen V2.1 run has **150/150 reviewed predictions**. Its [private verification report](../results/oa-bf775c95aede47bcb6ba8620b16fb9e0/benchmark_verification.md) and [failure analysis](../results/oa-bf775c95aede47bcb6ba8620b16fb9e0/failure_analysis.md) are available in the prepared checkout. See the [verification report](verification.md), [progress checklist](../PROGRESS.md), [two-minute demo](demo.md), [architecture and threat model](security.md), [experiment design](experiment.md), [frozen plan](../backend/plan.json) and [attendance investigation](attendance.md).
