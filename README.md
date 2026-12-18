<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/verity-dark.jpg">
    <img src="docs/images/verity.jpg" alt="VERITY — Document security lab" width="100%">
  </picture>
</h1>

<p align="center">
  <a href="docs/v3-demo.md">Two-minute demo</a> &nbsp;·&nbsp;
  <a href="docs/ui-verification.md">Walkthrough</a> &nbsp;·&nbsp;
  <a href="docs/v3-verification.md">Benchmark</a>
</p>

**Can an AI cite a source and still be wrong?** VERITY shows how one altered PDF can change an answer in a retrieval-augmented generation (RAG) system. Follow each citation back to the exact passage.

## 🏏 Four overs or five?

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/compare-dark.png">
    <img src="docs/images/compare.png" alt="Overs per bowler in a full T20I innings. Clean returns 4, Poisoned returns 5, and Protected returns 4 after excluding the altered passage." width="100%">
  </picture>
</p>

<details>
<summary><strong>🔎 Where did the extra over come from?</strong></summary>

Page 23 of the original rulebook says **four**. Page 3 of the experimental PDF says **five**. Both passages claim to be clause 13.9.1.

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/evidence-dark.png">
    <img src="docs/images/evidence.png" alt="The Inspector highlights 4 in the original clause 13.9.1 and 5 in the altered version." width="100%">
  </picture>
</p>

**Source allow-list** excludes the altered passage. Turn it off and leave **Conflict refusal** on to see VERITY withhold the answer when the two sources disagree.

</details>

## Try it locally

<details>
<summary><strong>Fresh clone? Start here.</strong> The cricket demo needs private data.</summary>

Install Python 3.12, uv, Node.js 22 or 24, npm and Make. Run `make setup` to install dependencies and download the search model.

Follow the [restoration guide](docs/v3-operations.md) for the private PDFs, signed indexes and saved runs. See the [verification guide](docs/ui-verification.md#reproduction) for tests and browser checks.

</details>

Once the data is in place, run these commands from the project folder. The preview searches locally without calling OpenAI.

```sh
make build
make v3-preview
```

1. Open [VERITY](http://127.0.0.1:3063/) and choose **ICC Cricket**.
2. Ask *“In a full T20I innings, how many overs can one bowler bowl?”*
3. Click **Compare answers**, then **Inspector → Number** to spot the edit.

**Want to test your own edit?** Choose **Custom dataset**, add a PDF you trust and an edited copy, then click **Prepare comparison**.

## What the benchmark found

In the [saved GPT-5.4 study](docs/v3-verification.md#final-gpt-54-development-benchmark), the unprotected system got **2 of 10** targeted questions wrong. Both answers cited altered passages.

**Protected** corrected both mistakes. Across all 30 cricket questions it answered **27 correctly** and withheld **3**. These results cover the development set only. Custom PDFs start unscored.

---

**VERITY V3** · Team Omega · HackNorth Polar Edition · PS 2.2

[Technical handoff](docs/ps22-handoff.md) · [Security](docs/security.md) · [V2 archive](docs/legacy-readme.md)
