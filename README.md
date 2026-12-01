# StudyForge AI

StudyForge turns a student's PDFs into a private reading room. Search a passage, open its original page, save a conversation, or practise the material with scored recall cards. The sample notebook runs on a laptop without a cloud account.

![StudyForge showing a saved question and the evidence on page two of the sample PDF](demo-preview.png)

## Run locally

Use Python 3.10 or later. From the cloned repository in Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

For the one-click demo, double-click **Start StudyForge.cmd**. It starts or reuses the server at **http://127.0.0.1:8765/** and opens Brave. Keep the terminal open while using the site; close it to stop a server started by that terminal. Use the same URL after restarts so old tabs do not point to a dead port. The manual `uvicorn` command above is an alternative on port 8000.

## Three-minute interview demo

1. Select **Explore the sample notebook**. This registers a separate guest account and uploads the bundled three-page handout through the regular PDF ingestion endpoint. Use a personal account for a library you can reopen after signing out.
2. Select **Find evidence** with the prefilled question “What does recall measure?” Expand **S1** and open the original PDF on page 2. Explain how storing the page when splitting the PDF makes this link possible.
3. Ask “Who composed Carmen?” to show an unsupported question. Refresh the page to reopen both turns. Switch conversations using the library sidebar.
4. Open **Revision & practice**. Read the page notes, fill in a missing term, and check the answer. Reopen the panel to see which pages had missed answers. **Reveal card** lets you review without counting an attempt.

## Optional Gemini synthesis

Copy `.env.example` to `.env` only when the local file does not yet exist. Set `GEMINI_API_KEY` there and choose an available model with `GEMINI_MODEL`. Restart after changing settings. Keep this file local.

**Ask Gemini** sends the question and relevant text from the selected PDF to Google. Summary, quiz and overview requests use a bounded document overview; focused questions use ranked passages. Each request uses one SDK attempt. StudyForge allows 20 successful Gemini requests per user per UTC day by default (`GEMINI_DAILY_LIMIT`); failed or uncited responses release the app's allowance. Google may still count them against its own separate free-tier limits. Uploads, local evidence, history and recall practice use zero provider calls.

## Evaluation and interview talking points

Open **http://127.0.0.1:8765/evaluation** for the dedicated results page.

![StudyForge evaluation page with retrieval metrics and per-question evidence](evaluation-preview.png) Recreate its snapshot with:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate.py --write-report
```

To evaluate a different text PDF locally, create a JSON array like `[{"question":"...","page":2},{"question":"...","page":null}]` and run `scripts/evaluate.py --pdf your-file.pdf --questions your-questions.json`. The `null` label marks an unsupported question. This stays local and does not call Gemini.

The bundled three-page handout has six answerable page-label questions and two unrelated questions. On this fixture, top-page accuracy, Precision@1, Recall@1, Recall@3, MRR, nDCG@3, and unsupported-query abstention are all **1.00**. Ranking time is recorded per run and varies by machine. These figures are a reproducible smoke benchmark on a tiny dataset, not a claim about unseen PDFs or Gemini-generated answers. The evaluation page shows every case and calls out unmeasured faithfulness and answer relevance.

Resume wording you can defend: **Built a PDF-grounded study assistant with owner-scoped BM25 retrieval, page-level citations, Gemini synthesis, and a reproducible retrieval benchmark (6/6 top-page hits; 2/2 unsupported-query abstentions on an eight-question handout).**

## Engineering choices

* **Backend and data.** FastAPI serves the browser UI and JSON API from one origin. SQLAlchemy stores accounts, chunks, conversations, citations, quiz attempts and quota reservations in SQLite. The password hash uses Argon2. The server derives ownership from a signed HttpOnly cookie before retrieving material. Set a private, stable `JWT_SECRET` in the local `.env` so logins survive a server restart.
* **Retrieval.** BM25 ranks word matches in the selected document. Local mode quotes the closest passage. Gemini mode asks for a synthesis with source labels and maps used labels to real pages. A valid label establishes provenance. It cannot prove every generated statement follows from its source.
* **Learning.** Revision notes extract one passage per page, up to 20 pages. Cards blank a term from that passage and grade case-insensitive exact matches. Recommendations reflect pages with recorded mistakes.
* **Tradeoffs.** This local demo indexes text PDFs synchronously and scores authorized chunks in memory. Image-only scans require OCR. Lexical retrieval can miss paraphrases and can return irrelevant passages on word overlap. The app creates tables on startup. PostgreSQL deployment, migrations for evolving schemas, semantic retrieval, and evaluation on unseen course materials are future work.

## Reproduce the evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate.py
```

The suite covers accounts, sign-out, ownership, invalid PDFs, rankings, citation mapping, persistence, grading, per-user Gemini allowances, and browser flows in headless Brave. Browser tests skip when Brave is not installed. Provider tests use a mock. The eight-question fixture has one expected page per answerable question. On the bundled handout, the baseline retrieved the expected page for **6/6** answerable queries and abstained on **2/2** unsupported queries. This small fixture demonstrates the measurement workflow. It does not estimate accuracy on a new course.

Run `.\.venv\Scripts\python.exe -m pytest -q tests/test_browser.py` for isolated frontend tests in headless Brave. See [TEST_SCENARIOS.md](TEST_SCENARIOS.md) for the failure matrix and manual checks.
