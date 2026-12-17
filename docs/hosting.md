# Private Vercel deployment

## Topology and boundaries

Use the generated `release/` directory as the project root. It contains only the two service roots and routing configuration. The [Vercel Services](https://vercel.com/docs/services) rewrite targets Next.js exclusively. A [service binding](https://vercel.com/docs/services/bindings) provides BACKEND_URL to server-side web code. Python starts at `service/main.py` with `main:app`. Neither the public browser nor the Python service needs a workstation URL. Workflows use the same binding.

The frontend checks HTTP Basic authentication over HTTPS. Research and owner are separate roles with independent high-entropy secrets. Keep Vercel Deployment Protection enabled as an additional layer. The proxy and route handler both check credentials. POSTs require the same Origin, application/json and a custom header. Only allowlisted operations are forwarded. FastAPI independently authenticates the service bearer and role. Jobs require owner authorization and a run-bound ticket. The workflow SDK handles its own internal routes. Use Vercel Firewall rate limits for anonymous attempts. The backend limits authenticated traffic to 120 requests per role per minute. Shared roles are suitable for a small research team. They do not identify individuals.

Private Blob contains 17 content-addressed assets, saved traces, replays, quota reservations, workflow claims, raw predictions, completion markers and reviewed reports. The public verification key, approval version, snapshot, code digests and asset hashes ship in the release outside Blob. Cold workers verify every asset before parsing or loading it. The temporary directory can disappear between calls. A warm worker reuses the index. Page generation and A check the relevant source bytes. A checksum on the supplied PDF only verifies reproducibility.

Serving needs neither the signing key, evaluator files, source-control access, a local database nor a running laptop. Storage writes disable overwrite and random suffixes. Records use a key-bound HMAC. A privileged store administrator can delete data, including quota markers. Use dedicated private stores, restrict admin access, preserve an independent read-only first-run export and enforce provider-side account limits. Keep different environments and tests in separate stores.

## Setup and authorization

Before provisioning, confirm the intended team, cost authorization, document rights, approved OpenAI use and private deployment policy. Inspect existing projects and protections before linking. Use a current CLI supporting Services. Avoid reusing or modifying unrelated projects.

1. Run `make stage` in the reviewed checkout. Check `release/vercel.json` and the generated allowlist. In the intended team create or select a private project and link **release/**. Set project root to that directory's contents. Use the declared service frameworks and leave public routing limited to web. Keep preview and production credentials isolated.
2. Connect a dedicated [private Vercel Blob store](https://vercel.com/docs/vercel-blob). Provision the following server-side variables privately. Do not prefix secrets with NEXT_PUBLIC_, place them in the release, copy them into chat or log them. The environment template has no credential values.

| Variable | Use |
| --- | --- |
| RESEARCH_ACCESS and OWNER_ACCESS | Independent, random, 32 or more characters each. Basic usernames are research and owner. |
| INTERNAL_SECRET | Separate 32+ character secret shared between web and API. |
| RECORD_SECRET | Separate stable 32+ character HMAC key. Preserve across deploys to verify historic records. |
| BLOB_READ_WRITE_TOKEN | Dedicated private store token. Keep label files in a separate security domain entirely. |
| OPENAI_API_KEY | Restricted OpenAI project key. Leave absent for retrieval-only access. |
| OPENAI_MODEL | Frozen default `gpt-5.4-mini-2026-03-17`. Verify account access before use. Re-freeze for any change. |
| MAX_OPENAI_CALLS | Store-wide lifetime ceiling. Defaults to zero and is capped at 1,000. Includes interactive calls, retries, errors and replays. |
| CALLS_PER_MINUTE | Shared per-minute ceiling. Defaults to 10 and is capped at 30. |
| ALLOW_FIXTURE_OPENAI | Set to 1 only with permission to send selected controlled excerpts to OpenAI. Otherwise all mixed-mode calls stay disabled. |
| ENABLE_BENCHMARK | Defaults off. Set to 1 only when the owner can start a paid workflow. The trigger also requires the matching plan and explicit confirmation. |

3. With explicit authorization for private cloud processing, supply the store token to an isolated operator process. Run `AUTHORIZE_PRIVATE_UPLOAD=1 .runtime/bin/python -m scripts.publish`. This uses authenticated direct-to-private-Blob uploads from the operator process and verifies downloaded bytes. Large PDFs and model weights bypass function request bodies. No browser receives the token. The operator need only run during setup.
4. Deploy the staged directory as a protected preview. For a linked project, use `cd release` followed by `npx vercel@latest deploy`. Verify the actual service roots, binding, project ID and protection settings. Use the dashboard to inspect the built function sizes and limits. FastAPI and web routes have a 240-second duration setting. Each SDK request has a 45-second read timeout, a 5-second connection timeout and zero automatic retries. Web calls abort after 225 seconds. Test actual hosted latency before the demo.
5. Run `make smoke` from the repository root with VERITY_URL set to the operator-verified HTTPS vercel.app deployment and RESEARCH_ACCESS provided privately. If needed, supply VERCEL_AUTOMATION_BYPASS_SECRET privately for Vercel protection. The script tests access and verified asset readiness without generation. Only after funding and disclosure approval, `AUTHORIZE_PAID_SMOKE=1 make smoke` requests a protected answer, a private preview and a paired replay, at most four calls. Repeat with TRACE_TO_VERIFY set after a fresh deployment using the same authorized store and RECORD_SECRET. Inspect runtime logs for correct binding and lack of local connections. Keep preview and production separate. Promote only an accepted deployment.

## Heavy preparation

The present assets were built and reviewed locally. The optional cloud rebuild uses [Vercel Sandbox](https://vercel.com/docs/sandbox/sdk/javascript). Run `node admin/prepare.mjs --check` to validate the job inputs without creating a sandbox. After cost and data authorization, use a restricted operator environment authenticated to the intended Vercel project and run `AUTHORIZE_SANDBOX=1 node admin/prepare.mjs`. It allocates four vCPUs with a 30-minute timeout, installs dependencies, denies network egress, then transfers only allowlisted inputs. The reference parser and private row map are preparation inputs. The job gets no answer key, grading groups, signing key, provider credential or web-store token. It runs the parser, OCR and embedding build, retrieves the output under a new private/sandbox-* directory and stops the sandbox.

Inspect that directory in a separate review checkout. Copy the reviewed indexes and OCR into that checkout's data directory, verify hashes and preview the scanned notices. Perform approval and freeze there. Rebuilds may differ by OCR or platform. Never promote changed OCR or vectors without review. An approved release can operate independently for its full lifetime.

## Recovery and limits

The [Workflow SDK](https://workflow-sdk.dev/docs/getting-started/next) schedules one pair per step with a 13-second pause. A repeated launch sees outstanding pairs only. A claim without a recorded prediction is ambiguous after a crash. It remains unresolved so an automatic retry cannot incur a second charge for the same pair. Inspect private provider receipts and workflow logs. Resume to recover a saved prediction missing a completion marker. If the response was lost, preserve the incomplete run and explicitly allocate a separate authorized run. Never delete reservations to make a benchmark appear complete. Provider errors are durable outcomes.

The local adapter uses exclusive file creation and disk reads for the same interface. It cannot verify Vercel's live concurrency, cache behavior, workflow recovery, remote egress or billing. See the [function limits](https://vercel.com/docs/functions/limitations) and measure the actual deployed service before relying on it.
