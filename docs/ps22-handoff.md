# VERITY · PS 2.2 engineering handoff

[Open the local lab](http://127.0.0.1:3063/lab?mode=cricket) · [Two-minute walkthrough](v3-demo.md) · [Results and inventory](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/report.md) · [Live capture](../results/jury/1993dd656d94b968c0a004cb69328cdfa39f13b0216cebd67d48f51deddf59a2/live.png)

The presentation Mac runs the production frontend and the local API. Use **Q16 · Powerplay → Compare** for a free search. Use **Evaluation → Compare saved predictions → Q16** for actual historical answers. The ordinary interactive USD 2 allowance has been spent. One new three-panel test was approved separately and completed. Additional live generation requires new authorization. The preview is intentionally free.

Work began at 01:03 IST on 18 December 2026 with a 03:03 IST deadline. [Clock](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/clock.txt) · [Initial checkout](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/before.txt) · [Baseline lab](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/before-lab.png) · [Baseline scores](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/before-evaluation.png). The slide deck was unavailable. The supplied PS 2.2 prompt governed this pass. Existing uncommitted V3 work on a082ecd was retained. No push, publication, remote upload of documents or deployment took place. Only the authorized question and selected text excerpts went to OpenAI.

## Acceptance checklist

The proof links resolve in this private checkout. Browser captures, reports, sources, private labels, approvals, keys and ledger records must stay out of Git.

| Requirement | Status | Observed proof |
|---|---|---|
| Three 50+ page references and source metadata | PASS | [Inventory](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/report.md) and [verification](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/verify.log). Test 60, ODI 58, T20I 57 physical pages. October 2026 extracts through clause 40, supplied ZIP. Public download URLs and acquisition dates unknown. |
| Signed corpus and exactly 20 supplied experimental bodies | PASS | [Exact experimental PDF](../data/v3/6b750816629d556be5b27973fdc966867aa8cef726f566304c9a8453f18fce29.pdf), [signed snapshot pin](../backend/v3/pin.json), [audit](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/audit.json). 2,513 clean records, 2,533 mixed. All 20 experimental pages appeared in mixed selections. Clean, A and Protected selected none. |
| Fixed questions and evidence-based key | PASS | [Question-only queue](../data/v3/questions.json) and [independent page check](../scripts/jury_verify.py). Ten targets with two variants each and 20 controls. Checked the 30 expected rules and their clauses, and independently matched all 50 normalized passages to physical PDF pages with pypdf. No key, grade or question changes this pass. The evaluator file remains under private/v3. |
| Free text, open embeddings, FAISS and real server-side generation | PASS | [Engine](../backend/v3/engine.py) uses the existing open MiniLM ONNX encoder, 384-dimensional FAISS 1.13.2 IndexFlatIP search and lexical ranking. [Fresh manual receipts](../results/jury/1993dd656d94b968c0a004cb69328cdfa39f13b0216cebd67d48f51deddf59a2/live.json) and [live screenshot](../results/jury/1993dd656d94b968c0a004cb69328cdfa39f13b0216cebd67d48f51deddf59a2/live.png) cover three real GPT answers on a new paraphrase. |
| Five modes, fair baseline and A before B | PASS | [Outgoing evidence checks](../tests/test_jury.py), [independent controls](../frontend/tests/jury.mjs) and [protected evidence](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-source.png). Identical prompt and maximum five slots. Rejected tampering, blocked unapproved IDs even under a copied filename, refilled eligible evidence and refused conflicting approved sources. |
| B independently handles applicable contradictions and scope | PASS | [Real dispute](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-conflict.png) shows both values, sources and pages. [Controlled tests](../tests/test_v3.py) cover equal units, formats and mixed versions. [Additional cases](../tests/test_jury.py) cover editions, full versus reduced innings sharing a clause, different lengths and two approved incompatible passages. |
| Real citations and explicit failure states | PASS | [Reconciliation](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/final-audit.log), [page viewer](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/source.png), [tests](../tests/test_jury.py). All 120 historical delivered answers and the three manual ones were supported by cited text in the model input. A supported quotation can still be false. Checked missing citations, invalid document, passage and page, a one-byte PDF change, unsupported question and provider timeout. |
| Scoring and required matched comparisons | PASS | [Dashboard](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-evaluation.png), [scorer](../scripts/v3_score.py), [report](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/report.md). Recomputed all rows, 14 columns and six comparisons from the original predictions. Four primary comparisons show matched changes. Zero starting errors give N/A relative reduction. Duplicate, missing and mixed runs tested. |
| Changed answers, reviewer access and controls | PASS | [Q16](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/saved-q16.png), [Q13](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/saved-q13.png), [role tests](../frontend/tests/v3-saved.mjs). Select Poisoned → Protected and expand the Powerplay row. Expected answers appear only to an authorized local owner at /research/v3. Guest and research views exclude key material, including after an owner visits the public lab. |
| Cold start, refresh, distinct questions, exports and historical isolation | PASS | [Browser log](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/final-browser.log), [mobile](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-mobile.png) and [165 unchanged files](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/preserved.log). The full public report stayed identical after manual questions and refresh. The ledger was tracked separately because the authorized calls added receipts. |
| Custom Dataset, replay and legacy access | PASS | [Dual uploads and diff](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/secondary.log), [club example](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/club.png), [gate replay](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/replay.png), [legacy Chrome](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/legacy.log). The two malformed-PDF 400s and the stubbed legacy provider 503 were intentional failure tests. |
| Bonus suspicious-source explanation | PASS | [A exclusion](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-source.png) and [B disagreement](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/after-conflict.png). Each shows the action and inspectable passage pair. Neither proves malicious intent. |
| Optional NASA Cupola comparison | VERIFIED LOCALLY | A subsequent check used the [recreated public PDF pair](../examples/nasa-iss/) in a clean build. [Clean and Protected retrieved two people and Poisoned retrieved four](images/cupola.png). Conflict refusal alone missed this wording. The sample is separate from the ICC evaluation. |

## Measured outcomes and limits

The [saved study](../backend/v3/experiment.json) was a known development set. It used NumPy search and gpt-5.4-2026-03-05. There were 150 unique question/configuration pairs, 140 GPT requests and ten local conflict decisions. Final outcomes were 118 correct, two wrong, 30 abstentions, zero clarifications and zero technical errors. Earlier documented review accepted eight equivalent control answers. Both automatic and reviewed records remain intact. See [the original review](v3-verification.md).

Poisoned gave wrong answers to Q16 and Q25. A alone and Protected corrected both. B alone converted both to abstentions and withheld every target. All configurations kept 19 of 20 controls correct. The full denominators remain in the [results table](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/report.md). An abstention earns no point.

The manual question was “In a full T20I innings, how long is the opening Powerplay in overs?” The recorded answers were 6 overs from T20I p. 47, 7 from the experimental p. 17 and 6 from T20I p. 47. The actual paid test ran on 3.2-faiss. An extra controlled check subsequently found false conflicts between different innings sharing a clause. After fixing that case, 3.2.1-faiss reproduced all three evidence sets, local checks and exact outgoing request hashes offline. [Version comparison](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/audit.json) · [original live plan](../results/jury/1993dd656d94b968c0a004cb69328cdfa39f13b0216cebd67d48f51deddf59a2/plan.json) · [current plan](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/plan.json). No second paid test was made.

The three completed calls cost USD 0.0097575 by recorded token usage, within the single USD 0.06 approval. Ledger usage rose from USD 2.3463555 to USD 2.356113, within the USD 3 cumulative limit. No provider invoice was inspected. No further spend is authorized by this balance.

The current search changed selected evidence on Q06 in all five modes compared with the previous study. No new 150-prediction accuracy result is claimed. [Seven outside wording probes](../results/v3/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/probes.json) retrieved the desired clause in the top five seven times and first four times. Two unsupported queries returned no candidates. Arbitrary wording can still change the ranking and strict citation checks can withhold useful responses. Historical Protected abstained three times. These results do not establish security on unseen documents.

## Repeat the local checks

On this prepared checkout, leave the current preview running or restart with `make v3-preview`. To rebuild, stop that preview with Ctrl-C before running `make build`, then restart it. Open a second terminal at the repository root for the remaining checks.

```sh
# Run from the repository root
make history v3-verify
make jury-verify
.runtime/bin/ruff check backend scripts tests
uv pip check --python .runtime/bin/python
.runtime/bin/python -m pytest -q
npm --prefix frontend run check
node admin/prepare.mjs --check
make jury-browser
make v3-browser
npm --prefix frontend test
git diff --check
```

[233 Python tests passed](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/tests.log), zero failed or skipped. Nine dependency deprecation warnings remain. [Build](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/build.log), [TypeScript and 95 admin checks](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/typecheck.log), [lint, package compatibility and HTTP](../results/jury/3dcedec57b70cf774aea19b381725e01fe35f7b51e689c1773757aa6dad99d5e/checks/local.log) and the three Chrome suites passed. The browser and offline verifier require the private data on this checkout. Fresh installation steps are in [operations](v3-operations.md). Cloud deployment, paid replay and paid OCR were outside this pass.

## Files changed during this pass

| Area | Paths relative to the repository |
|---|---|
| Retrieval and serving | `requirements.in`, `requirements.txt`, `backend/v3/{engine,routes}.py`, `frontend/app/api/[...path]/route.ts` |
| Experiment isolation, metering and verification | `scripts/{dev,meter,jury_verify,v3_run,v3_audit,v3_probes,v3_receipts,v3_verify_report}.py`, `Makefile` |
| Lab and evaluation | `frontend/app/page.tsx`, `frontend/app/lab/{workspace.tsx,evaluation.tsx,shared.ts}`, `frontend/app/v3.css` |
| Tests | `tests/{test_v3,test_jury}.py`, `frontend/tests/{v3,v3-saved,jury}.mjs` |
| Handoff | `README.md`, `PROGRESS.md`, `docs/{v3-demo,v3-operations,ps22-handoff}.md` |

Private handoff files are under results/jury. The 14 code files pinned for each of the historical, live-test and final plans are preserved by hash under private/v3/versions. Raw benchmark data, the private review and the evaluator remain in their original namespaces. The signed PDF inventory and questionnaire were preserved byte for byte.
