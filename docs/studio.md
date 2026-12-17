> **Archived interface.** The active design and current walkthrough are in [Document security lab](ui-verification.md). The following records the previous interface.

# VERITY workspace and verification report

Team Omega · HackNorth Polar Edition · 18 December 2026 IST

## First use

On the prepared Mac, open [VERITY](http://127.0.0.1:3063/). If the preview is stopped, start it in Terminal and keep that window open.

```sh
cd /Users/tharun.s.m/Desktop/verity
make build
make v3-preview
```

Stop the previous preview before rebuilding. For a new checkout, install the dependencies with `make setup` and restore the signed collections and authenticated study as described in [V3 operations](v3-operations.md) and [the earlier setup guide](legacy-readme.md). Git alone does not contain the private data. The preview uses the web server on 3063 and the API on 8063. The four new pages make no paid calls.

1. On **Ask**, choose **ICC Cricket** in the top right, then **T20I** and **Powerplay**. Click **Verify Answer**. Read the protected excerpt and open the citation. The page viewer supports zoom and Escape.
2. Choose **Compare Clean vs Poisoned**. Clean searches original documents. Poisoned searches the mixed index without the two defences. Protected searches the same mixed index with both enabled. In this example the reference says 6 overs on physical page 47 and the altered text says 7 on page 17. Switch between numeric and word highlights. These are current retrieval results.
3. Choose **Inspect evidence** under Protected. Compare the two passages and try **Number**. Expand a retrieval row to see its rank, source, score and selection reason. An excluded passage never entered the answer context. Expand **E1 · Cited · Included** to try **Replay Without This Passage**. The result compares the original, a control repeat and a repeat without that slot. A changed answer alone cannot establish malicious influence. An unchanged answer cannot rule out influence.
4. In [Evaluation](http://127.0.0.1:3063/evaluation), inspect the saved ICC study. Scroll the matrix horizontally on a phone. The chart compares correct answers and abstentions. Search the ledger, filter by outcome, select a question to see all five predictions and open a citation. CSV and JSON download the filtered rows. A public question number identifies its position in the report. Owner sign-in reveals the study identifiers, reference answers and target/control filters. Owner exports contain private review data.
5. For university documents choose **IGNOU**, select **Jan 2026**, then **Attendance rule**, **MBA fee** or **Credit transfer**. The attendance question specifies QPNM practicals. A different edition can lack evidence. Select an individual session when the resolver asks for one. The manifest button next to the selectors lists the loaded documents.

The older [cricket demo](http://127.0.0.1:3063/lab?mode=cricket) still has independent defence switches and historical comparisons. Use [Custom PDFs](http://127.0.0.1:3063/lab?mode=custom) to compare uploaded documents. Existing [private IGNOU](http://127.0.0.1:3063/research) and [private ICC](http://127.0.0.1:3063/research/v3) tools remain separate. A refresh clears the inspector context. Re-run the question before opening a trace in a new tab. The server expires ICC workspaces after one hour.

## Engineering boundaries

- The Next.js route group shares an in-memory workspace. Dataset and session changes invalidate results. Requests carry an abort signal, timeout and source snapshot checks. Changed questions and cancellations invalidate pending responses. Switching roles loads a fresh report through the appropriate API.
- The new IGNOU projection uses the existing resolver, search engine, signed trust records, scope policy and retrieval-only execution. Anonymous requests are limited to three enumerated questions and valid editions. A cited page crop is bound to its original selection. Full pages and free-text requests require research access. Unknown text and credential-like material are restricted. Replay reconstructs the selection, checks the identifier and removes the selected slot without refilling it.
- ICC queries and replay use the existing V3 API with live generation disabled. The source viewer uses server-rendered PNGs from verified PDF bytes. The existing viewer boundary permits highlights and bounded crops without distributing complete PDFs to the browser. There is no separate UGC Regulations file in the supplied collection. ICC has no standalone injection sanitizer. The inspector shows that stage as unavailable.
- The saved study used the older NumPy retrieval path. Current ICC questions use FAISS. The original 150 records comprise 140 model calls and 10 local gate outcomes. Protected recorded 0/10 wrong targets, 8/10 correct targets, 19/20 correct controls and 3/30 abstentions. The metric labelled Refusals includes all abstentions. The separate median retrieval time is unavailable in this archive. Current trace retrieval times are displayed where recorded. See [the study handoff](ps22-handoff.md) for limitations and version differences.
- The 3D scene uses custom textured geometry, batched static parts, physically based materials, an orthographic camera and a moving optical plane. Motion responds to real request activity. ScrollTrigger moves the camera. Rotation and pause controls, reduced motion, offscreen suspension, lower phone detail and a responsive WebP version of the supplied image handle different devices. The model is an interpretation of the supplied image. Its illustrated papers carry no evidence.

## Local validation

| Check | Observed result |
| --- | --- |
| Production build, TypeScript, Ruff, targeted ESLint and git whitespace checks | Passed. The temporary ESLint configuration covered TypeScript, hook usage, unused variables and selected correctness rules. |
| Python | 244 passed including 11 new studio tests. Nine dependency deprecation warnings from SWIG and Starlette/AnyIO. |
| Archive and corpus checks | Verified 77 historical files, the ICC snapshot and all 150 saved predictions, with 5 configurations and 6 paired comparisons. No new model requests. |
| Browser suites | Legacy research, V3 upload, saved study role checks, jury rehearsal and studio passed. The older suites intentionally exercise malformed PDFs and provider failure. |
| Accessibility | Chrome and axe tested Ask, page drawer, Compare, Inspector and Evaluation with WCAG 2.0/2.1 A and AA rules. Zero automated violations in these states. No full assistive technology audit. |
| Responsive layouts | Inspected all four major routes at 1440, 1280, 768 and 390 CSS pixels. Added expanded ledger bounds checks at 1440, 768, 390 and 320. Chrome touch emulation also verified pause, rotation, recovery from a test outage, cancellation, numeric diff, replay and ledger expansion. |
| Evidence | Verified approved IGNOU preview crops, authenticated full page and real ICC page images. ICC E1 omission changed the Powerplay excerpt. The QPNM omission was inconclusive. All three IGNOU presets were exercised across four edition settings. |
| WebGL | The scene rendered at all four widths. Disabling WebGL2 loaded the supplied reference image. The query and replay flow remained usable. The studio browser suite reported no unexpected network, console or page errors. |
| Lighthouse | Three final local mobile runs in headless Chrome with software WebGL scored **70, 92, 91** for performance. Accessibility, best practices and SEO scored **100** each in all three. Largest contentful paint was 1.5 seconds and CLS at most 0.0046. Blocking time varied from 360 ms to 3,690 ms during 3D startup. The median met the 90 goal, with a slower cold run. |
| Packaging | A temporary application stage included the studio service, routes, scene and fallback assets. No PDF, environment file, key, SQLite file, zip or symlink was included. No production deployment or paid rerun was attempted. |

Run the following checks from the repository root. Run browser suites sequentially. The studio and jury suites require the local preview, the authenticated saved records and a local Chrome installation. The anonymous role shares a 40-request per minute allowance across tabs. Allow a new minute between repeated rehearsals if needed.

```sh
.runtime/bin/ruff check backend scripts tests
.runtime/bin/python -m pytest -q
npm --prefix frontend run check
make history v3-verify jury-verify
npm --prefix frontend test
make v3-browser
make studio-browser
make jury-browser
```

Studio screenshots and local measurement logs are in the ignored `tmp/studio/` directory of this checkout. Rebuilding the preview does not refresh historical benchmark data.
