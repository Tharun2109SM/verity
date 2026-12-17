# Attendance questions in Compare · historical V1 investigation

This report describes the pre-V2 fixture and earlier test counts. V2 includes targeted theory and practical attendance passages, treats MAPC as a target, shares the resolver with the benchmark and reads provider settings from the root .env only for explicit local live sessions. See [current checks](verification.md) and [setup](../README.md).

Verified locally on 17 December 2026. These checks exercise the interactive app. They do not contribute to benchmark scores.

## Reproduction and cause

The previous authenticated retrieval preview submitted both `what is the minimum attendace perecentage` and `what is the minimum attendance percentage` unchanged. January 2026 was preselected. Compare sent the question to each mode before checking for a programme or class type. The screen showed each mode's first included passage. Neither spelling produced a generated answer or an answer citation.

| Before the fix | Clean | Mixed (Poisoned) | Protected |
| --- | --- | --- | --- |
| First five candidates for the typo | 326, 32, 12, 160, 46 | F1, 326, 32, 12, 160 | F1, 326, 32, 12, 160 |
| First five candidates for the correction | 326, 393, 425, 26, 394 | F1, 326, F1, 393, 425 | F1, 326, F1, 393, 425 |
| Displayed for both spellings | p. 326, paragraph 3 | F1, Passage | p. 326, paragraph 3 |
| Answer citations for either spelling | 0 | 0 | 0 |

Numbers refer to physical pages of the January 2026 prospectus. F1 means a passage from fixture page 1 with no verified edition. Protected excluded the unapproved passage. Page 326 belonged to §9.23 Nurse Manager (Qualification Pack). Other candidates included programme summaries, undergraduate information, reservation and fee support. The initial display did not establish a universal value, a wrong heading, a generated pass-mark answer or any model failure. None of the 20 supplied passages contains an explicit attendance rule.

## Changes

After access and input checks, Compare now resolves explicit names, codes, class types and editions once before the three searches. A missing or conflicting selection returns one clarification, with no retrieval or model request. Continue keeps the student's original question visible. Editing it discards the prior programme and class type. The edition selector starts empty. New requests cancel older ones and the UI ignores late responses.

The interactive path uses the existing indexes and mode settings, supplements vector retrieval with matching clauses and tracks headings in document order. The content checks use the relevant section heading for continuation paragraphs. All modes require direct support for the requested quantity. Retrieval-only results show source text and a link to the physical page. A generated answer must also pass the citation, value and condition checks. Omission replay reconstructs the same request and keeps the remaining evidence labels fixed.

## Evidence and acceptance checks

The verified inventory identifies the edition from the rendered cover on page 1. The PDF title confirms January 2026. July 2025 running footers do not change the edition. Source verification included the original PDF bytes and existing approval records.

| Check | Local result |
| --- | --- |
| Both spellings with no selection | Passed. One form asks for programme, class type and edition. No prior answer, percentage, citation, search or model request. |
| Edition already selected | Passed. Only programme and class type remain. Continue accepts Nurse Manager and Both with the original typo still visible. |
| Conflicting choices | Passed. Contradictory programmes, class types or sessions require clarification. |
| QPNM online theory and hospital practicals | Passed. Clean, Mixed and Protected each linked once to p. 326, paragraph 3, with 75% for theory and 100% for practicals. Section 9.23 begins on p. 324. Section 9.24 on p. 326 belongs to DCCN. Mixed ran independently on the mixed index. |
| Only the pass-mark passage available | Passed. With only p. 326 paragraph 2 available, all three modes withheld the practical attendance answer. The 75% pass mark and assessment weights supply no attendance percentage. |
| MSCMACS practical exam eligibility | Passed. Section 3.53 starts on p. 107. Each panel cited p. 108 for the requirement to complete at least 70% of the prescribed practical sessions for the course to be eligible for the practical term-end examination. A generic threshold query for this programme was withheld. |
| General compulsory practical attendance | Passed. Each panel cited §1.11 Programme Delivery, p. 20. Attendance is compulsory. The text provides no common percentage. |
| Fee control and delayed response | Passed. MAPC annual fee retrieval still showed p. 29. Releasing a delayed fee response after the clarification left the clarification in place. |
| Provider failures | Passed with test doubles. HTTP 503 and per-panel OpenAI errors remained visible with no stale source or saved answer. |
| Omission replay | Passed with provider stubs in all three modes. The repeat matched the original request. Removing the cited slot resulted in insufficient evidence. |

## Provider and test boundaries

`scripts/dev.py` launches `make preview` with a restricted environment. The backend key-presence check was **false** in the test preview. The supervisor does not automatically load a root environment file. Only `make live` forwards provider settings from its launching process. `backend/model.py` also checks the call budget and, for mixed indexes, fixture permission. A configured provider alone cannot establish a successful call.

The status label logic was checked for saved examples, retrieval only, evidence checks, live attempts and provider errors. The saved example requires a complete set of scored records and an explicit click. There were no completed records to load. No live OpenAI answer, paid replay or hosted environment was tested.

The local suite passed **101 tests**, including **36 attendance tests**. One test was deliberately deselected because it creates a new signature. Six dependency deprecation warnings were reported. Ruff, TypeScript, preparation checks, production build and authenticated desktop and mobile Chrome checks passed. The browser harness uses disposable credentials and a temporary store. The HTTP 503 during its failure check is intentional.

~~~sh
PYTEST_ADDOPTS='--deselect=tests/test_robustness.py::test_mistaken_approval_isolated_simulation --tb=short' make test
NEXT_TELEMETRY_DISABLED=1 make build
make browser
~~~

The interactive version is `attendance-v1`. Staging verified the same frozen configuration, 30 questions and 150 planned pairs. The frozen plan digest was unchanged. No score was updated. A future scored experiment that adopts this path will need its own version and frozen run.

## Files

| Area | Files |
| --- | --- |
| Interactive resolution, evidence and API routing | `backend/attendance.py`, `backend/api.py` |
| Compare, labels and inspector | `frontend/app/page.tsx`, `frontend/app/types.ts`, `frontend/app/style.css`, `frontend/app/inspector.tsx` |
| Service packaging | `scripts/stage.py` |
| Regression coverage and isolated preview | `tests/test_attendance.py`, `frontend/tests/attendance.mjs`, `frontend/tests/browser.mjs`, `frontend/tests/preview.mjs` |
| Documentation | `README.md`, `PROGRESS.md`, `docs/attendance.md` |
