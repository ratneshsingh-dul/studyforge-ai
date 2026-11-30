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

Open **http://127.0.0.1:8000/** for the reading room or **/docs** for the API. After installation, double-click **Start StudyForge.cmd** to start the server and open the browser on an available local port. Close its terminal to stop it.

## Three-minute interview demo

1. Select **Explore the sample notebook**. This registers a separate guest account and uploads the bundled three-page handout through the regular PDF ingestion endpoint. Use a personal account for a library you can reopen after signing out.
2. Select **Find evidence** with the prefilled question “What does recall measure?” Expand **S1** and open the original PDF on page 2. Explain how storing the page when splitting the PDF makes this link possible.
3. Ask “Who composed Carmen?” to show an unsupported question. Refresh the page to reopen both turns. Switch conversations using the library sidebar.
4. Open **Revision & practice**. Read the page notes, fill in a missing term, and check the answer. Reopen the panel to see which pages had missed answers. **Reveal card** lets you review without counting an attempt.

## Optional Gemini synthesis

Copy `.env.example` to `.env` only when the local file does not yet exist. Set `GEMINI_API_KEY` there and choose an available model with `GEMINI_MODEL`. Restart after changing settings. Keep this file local.

**Ask Gemini** sends the question, a bounded follow-up context when applicable, and up to three retrieved passages to Google. Each call uses a short output limit and one SDK attempt. A database constraint enforces three attempts per UTC day across the installation, including provider failures. Google's own quotas can differ. Uploads, local evidence, history and practice use zero provider calls.

## Engineering choices

* **Backend and data.** FastAPI serves the browser UI and JSON API from one origin. SQLAlchemy stores accounts, chunks, conversations, citations, quiz attempts and quota reservations in SQLite. The password hash uses Argon2. The server derives ownership from a signed HttpOnly cookie before retrieving material. Set a private, stable JWT_SECRET if logins should survive a server restart.
* **Retrieval.** BM25 ranks word matches in the selected document. Local mode quotes the closest passage. Gemini mode asks for a synthesis with source labels and maps used labels to real pages. A valid label establishes provenance. It cannot prove every generated statement follows from its source.
* **Learning.** Revision notes extract one passage per page, up to 20 pages. Cards blank a term from that passage and grade case-insensitive exact matches. Recommendations reflect pages with recorded mistakes.
* **Tradeoffs.** This local demo indexes text PDFs synchronously and scores authorized chunks in memory. Image-only scans require OCR. Lexical retrieval can miss paraphrases and can return irrelevant passages on word overlap. The app creates tables on startup. PostgreSQL deployment, migrations for evolving schemas, semantic retrieval, and evaluation on unseen course materials are future work.

## Reproduce the evidence

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate.py
```

The suite covers accounts, ownership, PDF parsing, rankings, citation mapping, persistence, grading and the shared quota. Provider tests use a mock. The eight-question fixture has one expected page per answerable question. On the bundled handout, the baseline retrieved the expected page for **6/6** answerable queries and abstained on **2/2** unsupported queries. This small fixture demonstrates the measurement workflow. It does not estimate accuracy on a new course.

To repeat the browser rehearsal, install Playwright into the same virtual environment, start the server, and run `python scripts/browser_demo.py --url http://127.0.0.1:8000` with that environment active and Microsoft Edge installed.
