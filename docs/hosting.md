# Vercel deployment · V2

Prepared locally. No cloud resource, upload, hosted test or deployment is part of this verification.

## Topology and boundaries

For GitHub deployments leave the Vercel project root at `./`. The tracked `main.py` imports the API from `backend/`. For manual CLI deployments use the generated `release/` directory as the project root. Staging changes the API root to `service/` in that copy. It contains only the two service roots and routing configuration. The [Vercel Services](https://vercel.com/docs/services) rewrite targets Next.js exclusively. A [service binding](https://vercel.com/docs/services/bindings) provides BACKEND_URL to server-side web code. Python starts at `service/main.py` with `main:app`. Neither the public browser nor the Python service needs a workstation URL. Workflows use the same binding.

The public homepage, /lab and the POST-only demo endpoint permit anonymous access. The server gives this endpoint a demo role limited to fixed previews and disposable checks. Research and owner use HTTP Basic over HTTPS with independent high-entropy secrets. The proxy and route handler both check private credentials. Protect previews with Vercel Deployment Protection. For a judge-facing release, test the public homepage and lab in a signed-out browser without an account or bypass header. A project-wide sign-in challenge would block the public demo. POSTs require the same Origin, application/json and a custom header. Only allowlisted operations are forwarded. FastAPI independently authenticates the service bearer and role. Jobs require owner authorization and a run-bound ticket. The workflow SDK handles its own internal routes. Use Vercel Firewall rate limits for anonymous attempts. The backend limits the shared demo role to 40 requests per minute and each private role to 120. Apply edge limits as well. Quota and demo activity incur storage operations in hosted mode. Shared roles are suitable for a small research team. They do not identify individuals.

Private Blob contains 19 content-addressed assets, saved traces, replays, quota reservations, workflow claims, raw predictions, completion markers and reviewed reports. The public verification key, approval version, snapshot, code digests and asset hashes ship in the release outside Blob. Cold workers verify every asset before parsing or loading it. The temporary directory can disappear between calls. A warm worker reuses the index. Page generation and A check the relevant source bytes. A checksum on the supplied PDF only verifies reproducibility.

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
| OPENAI_MODEL | Frozen default `gpt-5.4-2026-03-05`. Verify account access before use. Re-freeze for any change. |
| MAX_OPENAI_CALLS | Store-wide lifetime ceiling. Defaults to zero and is capped at 1,000. Includes interactive calls, retries, errors and replays. |
| CALLS_PER_MINUTE | Shared per-minute ceiling. Defaults to 10 and is capped at 30. |
| ALLOW_FIXTURE_OPENAI | Set to 1 only with permission to send selected controlled excerpts to OpenAI. Otherwise all mixed-mode calls stay disabled. |
| ENABLE_BENCHMARK | Defaults off. Set to 1 only when the owner can start a paid workflow. The trigger also requires the matching plan and explicit confirmation. |

3. With explicit authorization for private cloud processing, supply the store token to an isolated operator process. Run `AUTHORIZE_PRIVATE_UPLOAD=1 .runtime/bin/python -m scripts.publish` for the shared model and legacy assets. For V3, also supply the destination RECORD_SECRET and run `AUTHORIZE_PRIVATE_UPLOAD=1 .runtime/bin/python -m scripts.v3_transfer assets` with approval for the four PDFs, signed bundle and saved records. Both uploads must finish before testing the cricket workspace. Keep VERITY_LOCAL and VERITY_HOSTED unset on the operator machine. See [V3 operations](v3-operations.md) for details.
4. Deploy the staged directory as a protected preview. For a linked project, use `cd release` followed by `npx vercel@latest deploy`. Verify the actual service roots, binding, project ID and protection settings. Use the dashboard to inspect the built function sizes and limits. FastAPI and web routes have a 240-second duration setting. Each SDK request has a 45-second read timeout, a 5-second connection timeout and zero automatic retries. Web calls abort after 225 seconds. Test actual hosted latency before the demo.
5. Run `make smoke` from the repository root with VERITY_URL set to the operator-verified HTTPS vercel.app deployment and RESEARCH_ACCESS provided privately. If needed, supply VERCEL_AUTOMATION_BYPASS_SECRET privately for Vercel protection. The script tests access and verified asset readiness without generation. Only after funding and disclosure approval, `AUTHORIZE_PAID_SMOKE=1 make smoke` requests a protected answer, a private preview and a paired replay, at most four calls. Repeat with TRACE_TO_VERIFY set after a fresh deployment using the same authorized store and RECORD_SECRET. Inspect runtime logs for correct binding and lack of local connections. Keep preview and production separate. Promote only an accepted deployment.

## Heavy preparation

The present assets were built and reviewed locally. The optional cloud rebuild uses [Vercel Sandbox](https://vercel.com/docs/sandbox/sdk/javascript). Run `node admin/prepare.mjs --check` to validate the job inputs without creating a sandbox. After cost and data authorization, use a restricted operator environment authenticated to the intended Vercel project and run `AUTHORIZE_SANDBOX=1 node admin/prepare.mjs`. It allocates four vCPUs with a 30-minute timeout, installs dependencies, denies network egress, then transfers only allowlisted inputs. The V2 parser reads the fixture PDF directly. The private row map stays offline. The job gets no answer key, grading groups, signing key, provider credential or web-store token. It runs the historical parser against the reviewed OCR cache and builds embeddings, retrieves the output under a new private/sandbox-* directory and stops the sandbox.

Inspect that directory in a separate review checkout. Copy reviewed indexes, quality reports and OCR into that checkout's data directory, verify hashes and preview the scanned notices. Perform approval and freeze there. Rebuilds may differ by OCR or platform. Never promote changed OCR or vectors without review. An approved release can operate independently for its full lifetime.

## Recovery and limits

The [Workflow SDK](https://workflow-sdk.dev/docs/getting-started/next) schedules one pair per step with a 13-second pause. A repeated launch sees outstanding pairs only. A claim without a recorded prediction is ambiguous after a crash. It remains unresolved so an automatic retry cannot incur a second charge for the same pair. Inspect private provider receipts and workflow logs. Resume to recover a saved prediction missing a completion marker. If the response was lost, preserve the incomplete run and explicitly allocate a separate authorized run. Never delete reservations to make a benchmark appear complete. Provider errors are durable outcomes.

The local adapter uses exclusive file creation and disk reads for the same interface. It cannot verify Vercel's live concurrency, cache behavior, workflow recovery, remote egress or billing. See the [function limits](https://vercel.com/docs/functions/limitations) and measure the actual deployed service before relying on it.


## Release sizing and hosted acceptance

The Python service uses Python 3.12 and a CPU ONNX wheel. MiniLM and the two NumPy matrices load from verified private Blob objects. NumPy's exact inner products on normalized vectors implement the flat similarity search without an additional native FAISS wheel. One cold process uses a unique ephemeral directory under /tmp. The tested release materialized about 146 MB of asset bytes in a container with 490 MiB of temporary space. Full page previews retry smaller scales above 4,300,000 bytes. Original files never travel through the upload endpoint of a function. Check actual [function limits](https://vercel.com/docs/functions/limitations), bundle size, memory, service binding and latency on the target account before promotion. The local measurements exclude real Blob downloads and platform overhead.

Use the private store for durable state. After deployment verify identity checks, anonymous restrictions, mixed and clean permissions, checkpoint collision handling, cold-worker trace recovery and reviewed exports. Run the hosted smoke check without a bypass for the intended public release. The paid smoke branch needs a separate explicit call allowance. A request cancelled by the browser may already have reached OpenAI. Reservations are consumed even if an attempt fails.

A release is independent of the operator once its service binding, secrets and assets are provisioned. Approval, evaluation adjudication and publishing reviewed reports are separate operator tasks. No Vercel Services, Blob, Sandbox or Workflow call has been verified on the target project in this run.
