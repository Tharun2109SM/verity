# Operating VERITY V3

## Private inputs and trust

The public [NASA example](../examples/nasa-iss/) works without the private archive. The signed ICC benchmark requires the supplied four-file archive. The ICC materials are October 2026 men's playing-condition extracts through clause 40. The file inventory, names, page counts and mandatory SHA-256 digests live in scripts/cricket.py. Acquisition dates and original publisher URLs are unknown. Import timestamps are recorded separately in data/v3/imports. The three reference PDFs were read natively and their 30 cited rules were checked against the supplied development appendix. The 20 one-page experimental bodies were extracted separately. No external rulebook is needed.

The prepared machine already contains these artefacts. On a new machine, restore the private data/v3 directory from the same approved backup or import the archive, then restore the original signed index.json, signature and matrix. Reuse the published pin. For exact historical functionality also restore the earlier private backup according to legacy-readme.md. Start preview once to initialize local access if needed. A backup of authenticated reports requires the corresponding server-side RECORD_SECRET. Never initialize a new spending ledger to replace a missing or used one.

    make setup
    make v3-import ZIP="$HOME/Downloads/VERITY-Cricket-4PDFs.zip"
    make v3-index
    make v3-verify
    .runtime/bin/python -m scripts.v3_freeze /secure/path/to/VERITY-V3-Codex-Master-Prompt.md --reviewed

Import validates every digest before writing. Index creates candidates only. An offline operator with the original private signing domain can reproduce a missing approved bundle by reviewing the candidate digest and running the following command. It refuses replacement of a different pin. Never sign a changed file as a substitute. Use the archived matrix if numerical differences occur on another platform.

    .runtime/bin/python -m scripts.cricket approve 230f5591b837c6da89c3556187d2834a15c5fda2fe05bb166c7964f5e57a4de8

The approval key is outside the repository under ~/.verity-cricket. Only the offline command reads it. The service verifies Ed25519 over the clean manifest with a separately pinned public key, signed vector prefix and version. A second fingerprint covers the full book and mixed vector digest. This pins the experiment without approving its additions. The web process never signs uploads. Custom snapshots are immutable, server-authenticated records bound to the current capability and selected reference fingerprints.

## No-cost verification

    make history v3-verify
    make jury-verify
    .runtime/bin/python -m scripts.v3_probes
    make build
    make v3-preview

In a second terminal run the following commands. The saved browser test expects the server on 3063. It blocks all model requests. Other browser tests start a temporary server pair on 3373 and 8373.

    .runtime/bin/python -m pytest -q
    .runtime/bin/ruff check backend scripts tests
    npm --prefix frontend run check
    node admin/prepare.mjs --check
    make v3-browser
    npm --prefix frontend test
    make jury-browser

The MiniLM ONNX model is pinned in backend/assets.json. The shared engine uses FAISS IndexFlatIP for exact inner products over normalized dense vectors, combined with lexical relevance. The saved 150 outcomes used the previous NumPy implementation. The saved offline example and retrieval drill-down stay with that study. Native metadata includes 1-based page numbers, page rectangles and clause ancestry. The clean search excludes all experimental rows. Retrieval and deterministic checks can run without a provider. The leading excerpt is labelled as such. Public results cannot spend.

A enables the session reference allow-list or signed cricket allow-list. B receives only opaque evidence slots with text, clause, format, edition and heading. B can diversify within a bounded evidence set. It compares normalized facts without access to filenames, signature status, ranking labels or evaluator data. The controls are independent. Both off reuse the Poisoned result. Replay retains original slot IDs. The control runs first, followed by a single omission or grouped source omission. Replays of locally blocked requests run only the gate.

## Frozen paid experiment

The 30 questions with opaque IDs in data/v3/questions.json are separate from private/v3/evaluator.json. The latter stays outside the runtime. The candidate evaluator accepts the supplied appendix only after the operator verifies all rows. The application never imports the appendix. This is a known development benchmark. Additional non-benchmark checks live in tests/test_v3.py.

The completed benchmark used a scoped USD 3 cumulative ceiling. General interactive, replay, scan and historical work retain the exhausted USD 2 allowance. One subsequent comparison was separately authorized for up to USD 0.06 within the cumulative ceiling. All three ordered request slots have been used. The remaining difference to USD 3 carries no blanket authorization. Keep the original ledger and launch with `make v3-preview`.

For any separately authorized future demonstration, prepare a new bounded authorization against the existing locked ledger first. An API key or the old run ID alone cannot authorize any new spend. The metered operator entry point is `VERITY_AUTHORIZED_USD=2 .runtime/bin/python -m scripts.dev --v3 --metered`. It retains the ordinary limit. The private research page also requires **Allow external processing** before **Live Compare · paid**. Each paid request sends the question and selected passages to OpenAI. Never share the operator credentials or expose the ledger in the browser.

Use `make jury-verify` for read-only reconciliation of the authenticated historical plan, 150 checkpoints, token receipts, evaluator decisions, exports and public projections. It creates independent proof under `results/jury/<current-plan>/` and refuses to replace different proof. The private comparison test is checked against the original receipts and newly reconstructed requests when its evidence is present. The live screenshot and original version stay in their own directory. See the [handoff](ps22-handoff.md).

The current runner pins code, model, options, corpus and queue separately from the published historical plan. `make v3-offline` writes retrieval traces to the current version. `make v3-replay` reads those traces. `make v3-estimate` estimates the current version only. None of these commands grants permission to generate. Do not launch a new study with the old run ID, replace the frozen plan or regenerate the original exports for a rehearsal.

## Uploaded material

A browser holds a short-lived, MAC-bound capability in memory. Switching datasets creates a fresh workspace. The session lifetime is one hour. Clear session invalidates access and removes the session's objects. Expiry denies access immediately and cleanup occurs on subsequent opens. Refreshing a tab discards the capability. Use Clear session before leaving if immediate removal matters.

A PC or Mac running the local preview keeps the private files under .local-store/v3/sessions. Hosted mode uses private Blob. The browser receives rendered pages, not executable PDF streams. Untrusted content is rendered as escaped React text. Upload limits are eight files per comparison, 3 MB per file, 64 pages per file, 1,200 passages and bounded page/image/stream complexity. V3_FILE_BYTES, V3_PAGES and V3_FILES adjust server limits. Keep any hosted payload small enough for the gateway after Base64 expansion.

Native extraction runs first. Any available text outside held regions remains searchable. To review a scanned page, choose View original, then Verify text. In an authorized metered session Vision OCR sends just the rendered region and nearby context after consent. No uploaded filename, key or private session identifier goes into the model input. The model receives an opaque crop identifier. The cache includes image render settings, content digest, scope, page, region, exact model, instructions and schema. One retry is permitted for unreadable or conflicting digits. Matching transcripts do not approve a scan. A person must verify the original before a held transcription enters a snapshot. Review changes require a fresh comparison.

For a custom evaluation, run each free-text question in five-way live mode first. Paste an independent array of objects in Evaluation with unique id, question, expected, alternatives, group and references. References are passage fingerprints shown under Inspect evidence. The key stays in the browser. Ground-truth metrics remain unavailable without labels. Use alternate phrasings for valid equivalent answers that the simple normalizer cannot recognize.

## Hosted target

Use only release-v3 for V3. No deployment or provisioning is part of a local build.

    make v3-stage
    make v3-linux

The Linux smoke check uses Docker, the preinstalled tmp/linux/runtime and an isolated storage adapter. It mounts only serving code and selected private assets with networking disabled. It does not verify Vercel service bindings, private Blob permissions, deployed expiry, concurrency, function limits or billing. The release omits all uploads, PDFs, secrets, private keys and grading tools.

Use the private bindings in docs/hosting.md. After separate authorization, the existing scripts.publish operator can provision pinned legacy assets and model files. scripts.v3_transfer assets verifies V3 objects and copies the signed bundle, original source bytes and sanitized reports to private Blob with an explicit AUTHORIZE_PRIVATE_UPLOAD permission. The destination needs separate server credentials and HMAC material. No private answer key or operator review is uploaded. The hosted comparison service has no dependency on the laptop. A new V3 benchmark is scheduled by the offline operator, not by the legacy hosted study workflow.

Hosted paid actions default to disabled. They require VERITY_V3_ESCROW, the provider settings, explicit consent, private role and individual one-use prepaid tickets. Offline allocation reserves the full ticket against the original shared allowance before upload. The hosted service creates a non-overwriting claim, enforces provider request limits and records the actual receipt. Unused surplus stays reserved to prevent double spending. No hosted tickets have been issued in this upgrade. The benchmark-only extension cannot fund them.
