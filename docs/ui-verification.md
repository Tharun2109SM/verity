# VERITY document security lab

## Start locally

For a new public clone, follow the [NASA quick start](../README.md#run-locally). The ICC verification below uses a prepared machine with access to the signed collection and the saved study.

On the prepared Mac, open [Ask](http://127.0.0.1:3063/). The local preview uses port 3063 for Next.js and 8063 for Python. If the preview is stopped, run the following commands in Terminal. Stop an existing preview before rebuilding it.

```sh
# Run from the repository root
make build
make v3-preview
```

Keep Terminal open while using the app. Ctrl-C stops the preview. A fresh clone needs `make setup` and the signed data and private records described in [V3 operations](v3-operations.md). Private datasets, credentials and evaluation records stay outside Git.

## Try it

1. **Ask** starts with ICC Cricket. Type “In a full T20I innings, how many overs can one bowler bowl?” or select an example to fill the field. Press Enter or click **Compare answers**. Shift + Enter inserts a new line. **Open saved example** loads a previous retrieval. To use university documents, select IGNOU in the dark green menu and choose an edition. The three suggested questions are public. Other IGNOU questions require research sign-in.
2. **Compare** shows Clean using the reference documents, Poisoned using mixed documents and Protected applying both defences. The large numbers come from matching a single structured quantity to the exact cited passage in that comparison. Unmatched or qualified text stays visible. A refusal, a missing passage and a request failure are different outcomes.
3. Turn off **Source allow-list** to see conflict refusal alone. With only the allow-list active the third panel is Integrity only. With both off, Poisoned already represents the unprotected result. Select **Five-way view** for all five configurations. Ask computes them in one local retrieval request. Switching views uses those results. The separate [cricket lab](http://127.0.0.1:3063/lab?mode=cricket) requests the selected modes, so use **Compare answers** there after changing a setting.
4. A citation’s horizontal arrow selects the exact passage in the evidence band. The mint arrow opens the rendered page. Use zoom and Escape. When the trace has other accessible pages from the same file, the viewer can move between them. Public IGNOU previews are restricted to authorized cited regions. Full IGNOU pages require research access.
5. A panel’s diagonal arrow opens **Inspector**. Compare the original and altered text by word, sentence or number. Expand a retrieval record for its rank, identity, inclusion and exclusion details. **Replay Without This Passage** compares the original, the control repeat and an omission. A changed answer alone does not establish intent. Historical playback has no fresh replay action.
6. **Evaluation** shows the saved ICC study, including its timestamp, model and plan. Read wrong targets and correct controls separately. Scroll the tables horizontally, select a row, then expand a question for all five results. Filters apply to CSV and JSON exports. Only authorized owner views show the key and group labels. The detailed lab also retains Markdown export and all six paired comparisons.
7. **Custom dataset** has separate upload areas for your reference and experimental PDFs. You choose which file to trust. Uploading or dropping a file sends it to the application server. Review excluded scan regions if needed, then click **Prepare comparison**. Use **Compare document versions** for a text diff. The limit is eight PDFs, each up to 3,000,000 bytes and 64 pages, with 1,200 passages in total. Custom answers remain unscored without an independent key and sufficient evaluated predictions. Clear the session when finished. Reloading opens a new session.

## Implementation

| Area | Main files and behavior |
|---|---|
| Shell and typography | `frontend/app/layout.tsx` loads local Geist Sans, Geist Mono and Lenis CSS. `studio/header.tsx`, `studio/paper.css`, `studio/records.css`, `studio/research.css` and `v3.css` define the shared layout, responsive menu, panels, tables and dialogs. |
| State and motion | `studio/shell.tsx` keeps the current question and evidence in memory. `studio/scroll.tsx` owns a single Lenis 1.3.31 instance and its automatic animation clock. The [Lenis documentation](https://github.com/darkroomengineering/lenis) describes its wheel, touch and native nested scrolling options. Reduced motion destroys the controller without remounting forms. |
| Retrieval | `studio/composer.tsx`, `studio/results.tsx` and `studio/data.ts` validate run, snapshot and policy identity. `backend/studio.py` offers an opt-in five-mode projection of the existing IGNOU retrieval pipeline. Existing clients retain the three-mode default. |
| Inspection | `studio/inspector.tsx` and the shared viewer keep page requests lazy. The band shows selectable extracted text. ICC pages use the server’s recorded PDF rectangles. An unknown source alone does not establish a false claim. |
| Saved and custom data | `(studio)/evaluation/page.tsx` renders the stored scores and paired transitions. `lab/workspace.tsx`, `lab/uploads.tsx` and `lab/evaluation.tsx` handle custom sessions and the detailed public and private labs. |

## Local verification

The reference was inspected at 1440 × 930 CSS pixels. On the final Chrome capture the header measured 77 px, the question started at y=164 and the panels began at y=389. Each panel measured 446 × 329 px and the gaps measured 16 px. The citation rules aligned at y=659. The full-width evidence band began at y=754. The reference question returned 4, 5 and 4 overs, supported by pages 23, 3 and 23 respectively. The strip explicitly labels the extracted passage, so its type and spacing differ slightly from the original PDF image.

The historical study contains 150 predictions, 140 recorded model calls and 10 local gate outcomes. Protected recorded 0/10 wrong targets, 19/20 correct controls and 3/30 abstentions. The paired Poisoned to Protected comparison records two wrong targets becoming correct. Two targets were withheld by Protected. Ordinary question tests preserved the original timestamp and score tables. The saved study used the earlier NumPy retrieval path. Current ICC retrieval uses FAISS. These checks did not run another model benchmark.

### Observed results

| Check | Outcome |
|---|---|
| Production and code checks | Next.js production build, TypeScript, targeted ESLint, Ruff and whitespace checks passed. The isolated preparation check validated 95 files. |
| Python | 245 tests passed with nine dependency deprecation warnings. |
| Stored data | Verified 77 historical files and the ICC snapshot. The jury check reconciled all 150 saved predictions, five configurations, six paired comparisons and 50 independent passage matches. |
| Public UI | Chrome captured the five main screens at eight viewport sizes. No page-level horizontal overflow. The automated axe checks reported zero violations on these screens and the viewer. ICC omission replay returned Changed. IGNOU returned Inconclusive. |
| Motion and navigation | One active Lenis wheel handler, zero under reduced motion and one after switching back. Checked the header offset, native PDF, text field and table scrolling, Escape, focus return, Back and Forward. A delayed local response after user scrolling left Ask open with a link to the comparison. A response after switching datasets was discarded. |
| Research and upload labs | Guest, research and owner checks passed, including access restrictions, tamper detection, evidence, attendance clarification, file validation, replacement, removal, manual review and session isolation. |
| Supplemental local checks | Tested a long filename, an empty upload slot, format changes, keyboard navigation, touch emulation, 720 × 465 reflow and 2× visual zoom. A local scan of 49 static build assets found no matching credential values, private record patterns, PDFs or evaluator file signatures. |

### Reproduction

Run the following checks from the repository root. The studio, motion and jury browser suites need the prepared preview running. The legacy and upload suites start isolated local servers. Run them sequentially because they share ports and local request limits.

```sh
.runtime/bin/ruff check backend scripts tests
.runtime/bin/python -m pytest -q
npm --prefix frontend run check
node admin/prepare.mjs --check
make history v3-verify jury-verify
make studio-browser
make browser
make motion-browser
make v3-browser
make jury-browser
```

The studio suite captures Ask, Compare, Inspector, Evaluation and Custom dataset at 1440×930, 1366×768, 1280×850, 1024×768, 768×1024, 390×844, 360×800 and 720×465. It checks page overflow and uses axe for WCAG 2.0 and 2.1 A and AA rules on the main screens and viewer. The motion suite checks duplicate submissions, real evidence, switching policies, browser history, focus restoration, nested scrolling, native scrolling under reduced motion, live preference changes and stale results. The browser tests use a local 503 response for retry and hold an actual local response to test late arrival. The upload suite uses generated local test PDFs including malformed bytes. Paid OCR and live provider actions, production hosting and a physical-device accessibility audit are outside these checks.

Concurrent visual captures and browser tests reached the existing public limit of 40 requests per minute. Allow the next minute to start before retrying an affected suite. The limit and access configuration are unchanged.

The local comparison sheet, public page screenshots, and measured coordinates are in the ignored `tmp/locked/final/` folder. The reference and screenshots are absent from the site bundle. Earlier visual tests and 3D performance numbers in [the previous interface report](studio.md) apply to that earlier interface only.
