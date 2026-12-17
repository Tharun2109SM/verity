# VERITY V3

Team Omega · HackNorth Polar Edition · PS 2.2

VERITY compares what happens when extra documents enter a knowledge base. Open the [local homepage](http://127.0.0.1:3063) after starting the prepared checkout.

    cd /Users/tharun.s.m/Desktop/verity
    make v3-preview

The web server uses port 3063 and the Python service uses 8063. Stop both with Ctrl-C. This preview never contacts OpenAI. The previous launch on 3000 and 8022 can stay separate. Run `make build` first when rebuilding a missing or outdated frontend. Read the [two-minute demo](docs/v3-demo.md), [PS 2.2 handoff](docs/ps22-handoff.md), [historical verification report](docs/v3-verification.md) and [operator guide](docs/v3-operations.md).

## Try the new workspace

Open [Ask](http://127.0.0.1:3063/) and type “In a full T20I innings, how many overs can one bowler bowl?” Click **Compare answers**. Use a horizontal arrow to read a cited passage, then the mint arrow to open its page. The diagonal arrow in a result opens **Inspector**. [Evaluation](http://127.0.0.1:3063/evaluation) shows saved predictions. For the university demo choose **IGNOU → Jan 2026** and select the practical attendance question. See the [walkthrough and verification report](docs/ui-verification.md).

## Start with the cricket lab

Click **Open cricket demo** or [go directly to the lab](http://127.0.0.1:3063/lab?mode=cricket). Click **Q16 · Powerplay**, then **Compare answers**. Click a citation to open the actual PDF page. Use the arrow on **Protected** to compare the excluded passage with the reference. Turn A off, leave B on and click **Compare answers** to inspect the conflict. Turn on **Five-way view** to see all configurations.

Manual comparisons use local MiniLM, FAISS and lexical ranking. For actual saved model responses open **Evaluation → Compare saved predictions**, select Q16 and then Q13. The table reports the previous NumPy development run. Clicking a before/after row reveals changed outcomes and citations. The **Saved example** button on Compare loads historical retrieval only.

## Test your own documents

Open **Custom Dataset**. Add original PDFs on the left and edited or additional documents on the right. Review or exclude scans, then click **Prepare comparison**. Choose an original and a test document under **Compare document versions** to inspect differences. Ask a question and click **Compare answers**. Nothing is uploaded to OpenAI during selection or preparation. Use **Clear session** when finished. A reload starts a new workspace. The server rejects expired sessions after one hour and cleans expired objects on subsequent opens.

Each file may contain up to 64 pages and 3,000,000 bytes. A comparison accepts eight files and 1,200 passages in total. The app excludes unreadable regions until someone checks the original and confirms a transcription. The optional private OCR action requires consent and metered access. Raw PDFs stay private. Page inspection uses rendered images.

**Trusted by you for this session** means the byte identity matched your selected reference set. It cannot confirm authorship, authenticity or truth. The second upload role is a test condition. Changing a sentence does not by itself establish poisoning.

## Reproduce the prepared checkout

Use Python 3.12, uv, Node 22 or 24, npm, Make and Chrome. Docker enables the isolated Linux smoke check. A public code checkout deliberately excludes operator data, model weights, secrets, private evidence, signed indexes and the four PDFs. Follow the [private restoration and verification steps](docs/v3-operations.md) before running the fixed lab.

    make setup
    make v3-verify
    make jury-verify
    make build
    make v3-browser
    .runtime/bin/python -m pytest -q
    .runtime/bin/ruff check backend scripts tests
    npm --prefix frontend run check

Run `make studio-browser`, `make motion-browser` and `make jury-browser` in a second terminal while the prepared preview is running. This checks the archived experiment with guest, research and owner permissions, then rehearses the judge’s route. Both jury commands are local and require the original private records.

The [research workspace](http://127.0.0.1:3063/research/v3) requires HTTP Basic access. On the prepared machine the username is research, with the RESEARCH_ACCESS value in the private .local-store/access.json file. Owner access is separate. Never paste these values into chat or check them into Git. Live requests require a separate authorized launch, processing consent and enough remaining budget. The benchmark authorization cannot fund interactive requests.

## Historical studies

[Legacy research](http://127.0.0.1:3063/research), [legacy homepage](http://127.0.0.1:3063/research/legacy-home), [legacy lab](http://127.0.0.1:3063/research/legacy-lab) and the [V2 operating notes](docs/legacy-readme.md) refer to earlier data. The immutable runs and their approval keys have separate namespaces. Historical OCR is reproduced from the reviewed cache.
