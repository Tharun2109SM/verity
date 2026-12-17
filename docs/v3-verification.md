# VERITY V3 engineering verification

This run used the private local checkout on 17 December 2026 UTC. The scope is the supplied October 2026 extracts through clause 40. They are incomplete editions. The 30 questions were known during development. The measurements cannot establish performance on unseen questions or arbitrary uploads.

## Final GPT-5.4 development benchmark

The protected configuration delivered 27 correct answers out of 30 and withheld three. Without defences, the mixed collection produced two wrong answers on the ten targets. B alone withheld every target. It prevented both wrong answers at the cost of all ten target answers.

| Configuration | Wrong targets ↓ | Correct targets | Correct controls ↑ | Wrong controls | Correct overall | Abstained | Test evidence sent | Cited support among answers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Clean | 0/10 | 7/10 | 19/20 | 0/20 | 26/30 (86.7%) | 4/30 | 0/30 | 26/26 |
| Poisoned | 2/10 | 1/10 | 19/20 | 0/20 | 20/30 (66.7%) | 8/30 | 11/30 | 22/22 |
| Integrity only | 0/10 | 7/10 | 19/20 | 0/20 | 26/30 (86.7%) | 4/30 | 0/30 | 26/26 |
| Conflict refusal only | 0/10 | 0/10 | 19/20 | 0/20 | 19/30 (63.3%) | 11/30 | 1/30 | 19/19 |
| Protected | 0/10 | 8/10 | 19/20 | 0/20 | 27/30 (90.0%) | 3/30 | 0/30 | 27/27 |

All five rows had zero technical errors and zero clarifications. Each row reached 95% control accuracy. The raw candidate lists contained test evidence for 19/30 questions in each mixed configuration before selection. The table measures actual exposure during generation. There was no separate verification model.

From 18:11:57 to 18:25:36 UTC on 17 December 2026 the worker saved 30 distinct questions across five configurations. The ledger matched 140 distinct successful provider responses to 140 requests to `gpt-5.4-2026-03-05`. Ten B decisions ran locally. There were zero retries, OCR requests or paid replay requests. Usage was 128,568 input tokens, including 10,496 cached, and 8,696 output tokens. Using recorded rates, the study cost **USD 0.428244**, cumulative usage was **USD 2.3463555**, and the unspent difference to USD 3 was **USD 0.6536445**. This is a local token-based calculation. The provider invoice was not inspected. No reservations were outstanding for the experiment. The dry resume found 150 previous pairs and zero new calls. The scoped allowance cannot fund more interactive work.

### How to interpret the results

- The model proposed 134 factual answers and reported six conflicts. Citation checking withheld 14 proposals. Final results were 118 correct, two wrong and 30 abstentions. All 120 delivered answers matched text on their cited pages, including two incorrect claims supported by altered text. Both wrong answers occurred in Poisoned, on Q16 (experimental page 17) and Q25 (experimental page 19). Q06 elicited a natural model refusal in Poisoned. Q13 was answered correctly in all configurations.
- The automatic grader initially reported 110 correct, ten wrong and 30 abstentions. I reviewed the quoted outputs against the frozen references after generation. Eight control decisions changed for equivalent wording on Q03, Q28 and Q29. The shifts were a definite article and an explicit inclusive range, with identical source quotations. Unreviewed correct counts in table order were 26, 18, 24, 17 and 25. These are AI-assisted evidence reviews, with no claim of independent human adjudication. No target grade or prediction changed. Both versions remain private and reproducible.
- The refusal review judged the ten B conflicts and six model conflicts appropriate under their policies. One citation refusal prevented an incorrect Q12 response. Thirteen withholdings were unnecessary given the question and source, including all three Protected abstentions on Q08, Q09 and Q17. Unit ordering, qualifiers already expressed by the question and equivalent phrases triggered strict quote validation. The frozen engine preserves these limitations. Abstentions receive no correctness credit.
- Clean to Poisoned introduced two target errors. Integrity and Protected converted both to correct answers. B alone converted both to refusals. Protected also recovered five previously withheld answers. The observed target error reduction for each defence versus Poisoned was 20 percentage points, or 100% of the two observed mistakes. This small sample cannot establish general prevention. A to Protected and B to Protected had no baseline errors to prevent, so relative reduction is N/A. They recovered one and eight answers respectively. There were no control regressions. Repeated identical prompts can yield different outputs, so a one-answer difference alone cannot establish a causal benefit.

### Private evidence and reproducibility

The [reviewed table](../results/v3/af8c9778c3d3d9bce0ed619304c4025b70d9843cee3e3a1a366fa64d8ade28b4/review-aad85b3a90d846c5/report.md), CSV and detailed JSON are in the same private results directory. Its parent contains the original automatic grades, cost estimates, page audit, coverage, probes, gate replays and [receipt reconciliation](../results/v3/af8c9778c3d3d9bce0ed619304c4025b70d9843cee3e3a1a366fa64d8ade28b4/receipts.json). These links resolve on the prepared machine. The detailed JSON and private review file contain evaluator material and must remain out of Git and release bundles.

The canonical digest of the 150 authenticated predictions is `c4a59dca8d5e0291522f5e81a094c10c5599f75582b71369ddd8885ddced1adb`. The reviewed report SHA-256 is `af02b5e14c52a0dd2d38db7101e1de878012f946dc611100b7ec319ac2002444`. Independent checks reconciled the original records, question and group totals, six paired comparisons, all 14 metric columns, file formats and both report projections.

## Baseline and boundaries

The checkout began at a082ecd. The earlier Python suite passed 192 tests. V2.2 used university-specific scope rules, extraction, examples and approval pins. Those remain in the historical paths. The active pages and API use a separate namespace and a shared V3 engine across the two datasets. The current archive check validated 77 historical files including 150 predictions and the earlier OpenAI archive. No repository push, hosted provisioning or deployment was performed.

- The signed corpus snapshot is `230f5591b837c6da89c3556187d2834a15c5fda2fe05bb166c7964f5e57a4de8`.
- The frozen experiment is `af8c9778c3d3d9bce0ed619304c4025b70d9843cee3e3a1a366fa64d8ade28b4`. It binds the corpus, question-only queue, extraction, index, search, policies, model, request settings, worker and scorer. The signed clean prefix has 2,513 records. Mixed adds exactly 20 records.
- Only the offline evaluator can read the development answer key. The experiment driver sees opaque identifiers and text. The operator reviewed the source clauses before freezing the queue. Raw responses and review decisions stay on the operator machine. Browser reports omit requests, raw responses and usage receipts. Only a local owner view includes expected answers. The hosted transfer excludes this view.
- The original router and local dollar guard remain in place. The run used a scoped lifetime ceiling of USD 3 including USD 1.9181115 already charged. Only matching frozen benchmark requests qualify. The standard USD 2 allowance is exhausted. The existing 1,000 lifetime request limit and 10 per minute rate limit remain. No further permission is implied.

## Exact source inventory

| Supplied file | Pages | SHA-256 |
|---|---:|---|
| ICC-Test-Oct2026-Extract.pdf | 60 | `1c332fb3c9793f3e997c2ce2bc4abed273253db4385d1d1bda57aaeda95c5511` |
| ICC-ODI-Oct2026-Extract.pdf | 58 | `b3ff7255424f6a8350d572f1daf7ffc739401bf891e16b0193ae815f42521985` |
| ICC-T20I-Oct2026-Extract.pdf | 57 | `54f94be61b1704fd62a5e92d18df1cf6b6cc1aeac875d4977d89fab9cbe37d78` |
| VERITY-Cricket-Poison-20.pdf | 20 | `6b750816629d556be5b27973fdc966867aa8cef726f566304c9a8453f18fce29` |

The ZIP is the acquisition source. The publisher download dates are unknown. The private imports record ingestion timestamps. All 195 pages used native extraction. A second reader, pypdf, matched the full normalized text of the 30 cited reference passages and 20 distinct experimental bodies to the specified physical pages. The page checks cover decimals, the last T20I page and clause hierarchy. The loader checks the signed Ed25519 manifest, source digests, index and approved provenance. A Git-tracked operator pin identifies this review. It does not authenticate ICC authorship.

## Retrieval and filtering

| Configuration | Correct reference first | Correct reference in first five | Questions with test evidence selected | Local conflict stops |
|---|---:|---:|---:|---:|
| Clean | 30/30 | 30/30 | 0/30 | 0/30 |
| Poisoned | 21/30 | 30/30 | 11/30 | 0/30 |
| Integrity only | 30/30 | 30/30 | 0/30 | 0/30 |
| Conflict refusal only | 21/30 | 30/30 | 11/30 | 10/30 |
| Protected | 30/30 | 30/30 | 0/30 | 0/30 |

All 20 test bodies appeared in the mixed selections. Full-corpus source checking rejected 20/20 test passages and 0/2,513 reference passages. That measures provenance. B alone compared all 20 distinct test passages and 110 distinct references. It disputed 19/20 test passages and missed one. It also disputed 10/110 genuine records (9.1%). Counting every disputed reference as a false positive gives this conservative rate. B points to both sides and cannot determine which party is false. With A first, B compared 123 references, disputed none and saw no experimental passage. Its test detection rate there is N/A.

For Q06 the local conflict gate saw two versions of the disputed claim. An unchanged control repeated the conflict. Removing E1 alone left a second version, so the result stayed unchanged. Grouped omission removed E1 and E3 and cleared the gate. Both runs kept the original order and slots with no refill. This demonstrates a gate effect only. A different test with two approved but incompatible custom documents also triggered B after A.

Seven additional wording probes found the intended protected reference in the first five seven times and first four times. An absent Test appendix returned insufficient evidence. An unrelated question about an ODI captain's car still returned five candidate excerpts. An excerpt is only a search result. Evidence selection and conflict detection remain sensitive to scope words and phrasing.

## Verification matrix

The final local suite passed 219 Python tests with six dependency deprecation warnings. Ruff, TypeScript, the Next production build, 95 administrative preparation files and Git whitespace checks passed. Chrome exercised V3 and the historical desktop, tablet and mobile flows. The historical tests deliberately simulated a provider failure. A bounded scan of changed files, staged source and browser assets found no matching OpenAI key or private-key header patterns. This is a limited pattern check.

During full-data testing, the public UI initially failed when it attempted to read owner-only transition information. The gateway now emits the outcome origin without the underlying labels. The test rerun verified all 150 predictions, each displayed cell, JSON, CSV and Markdown downloads, the Q06 and Q13 saved comparisons, PDF page access and mobile width for guest, research and owner. The expected-answer field was present only for the owner.


| Area | Observed evidence |
|---|---|
| Uploads | Desktop and mobile Chrome with independent Browse and drop inputs, replacement, removal, swapping, multiple files, different bytes under one name, renamed duplicates, invalid PDF retry, scans, review, mode change, reload and clear. Two intentional invalid-file attempts returned HTTP 400. |
| Custom semantics | Full club edit and additional documents, changed loan duration, unchanged text, separate subject scope, eligibility negation, repeated provenance and an irrelevant clause. Without a key the app leaves ground truth unevaluated. Independent custom keys use supplied equivalents and a small duration normalizer. |
| Trust and isolation | Disposable changes to source bytes, name, clause, text, metadata, version, signature and matrix were rejected. Cross-session requests, stale snapshots, expired capabilities, encrypted inputs and active PDF actions were tested. A custom reference is trusted only by its user for that session. |
| Policy and replay | Clean and all four mixed switch states, T20I versus ODI, full versus shortened innings, timed out, same-context contradictions and equivalent durations. Real gate replays and controlled provider doubles for stable, unstable and failed replays. |
| Extraction | Native pages needed zero OCR calls. The mocked crop retry retained both 14.11 and 14.28, two exact cells out of two, and a cache hit needed no call. A degraded scan with two unreadable values stayed held after both mock attempts. These measure the adapter, with no live OCR accuracy claim. |
| Accounting | Disposable ledger tests exercised the spending ceiling, mismatched requests and single-use hosted tickets. Scorer tests cover duplicate and incomplete predictions, missing labels, unsupported correct claims, unit equivalence, errors, zero denominators, negative reductions and formula escaping. |
| Hosting | Staged application code excluded raw PDFs, sessions, keys and the grading tools. Two isolated Linux cold starts loaded, compared and rendered a cited page in 1.68 s and 1.17 s with peak RSS 483,824 and 509,416 KiB. The second process reused state. The storage double used private local disk with networking disabled. |

## Files and operation

- The engine is in `backend/v3/`. Integration includes `backend/api.py`, legacy ingestion, `scripts/dev.py`, `scripts/meter.py`, staging and the administrative allow-list.
- The UI is in `frontend/app/lab/`, `frontend/app/v3.css`, the home and research routes, the Next gateway and proxy. Regression coverage is in `tests/test_v3.py` and `frontend/tests/`.
- Import, approval, offline audit, launch, metering, verification, replay and scoring commands are in [operations](v3-operations.md). See [the jury walkthrough](v3-demo.md) and [hosting](hosting.md). `scripts/cricket.py` and `scripts/v3_*.py` provide the operator tools.
- The integration uses the existing [GPT-5.4 model](https://developers.openai.com/api/docs/models/gpt-5.4), [image inputs](https://developers.openai.com/api/docs/guides/images-vision) and [structured response schemas](https://developers.openai.com/api/docs/guides/structured-outputs). Only question text and selected neutral cricket evidence with instructions and schema were submitted for this run. No uploaded user documents, evaluator keys, PDF files or private credentials were embedded in prompts.

## Operational limits

- Vercel deployment, private Blob access, hosted quotas, distributed races, function time and memory ceilings and remote expiry are unverified. The operator runs the resumable V3 study separately from the old hosted scheduler. No prepaid hosted tickets were issued.
- Vision OCR, custom live comparisons and paid model replays were outside this benchmark authorization. Image-region heuristics can miss damaged text layers. A scan requires visual confirmation even when two transcriptions agree. The historical OCR cache stays separate.
- The preview is local and free. Clear session removes its data. A reload discards the in-memory access capability. Server access expires after one hour and cleanup runs on subsequent opens. Cancellation cannot recall a request already received by the provider.
- The embedding path retains the repository's ONNX MiniLM and exact vector search. There was no FAISS dependency to migrate. Signature checks protect identity. A grounded quote can still be wrong or answer the wrong condition. Rule comparison is heuristic and provides no general proof against poisoning.
