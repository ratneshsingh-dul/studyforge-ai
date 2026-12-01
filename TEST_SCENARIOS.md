# StudyForge test scenarios

This is a practical failure matrix for the local demo. "Automated" means a test in `tests/`; "Manual" means a browser check remains useful. No finite suite covers every possible failure.

## Startup and browser

| Scenario | Expected result | Coverage |
|---|---|---|
| Fresh install and one-click launch | Server starts at `127.0.0.1:8765`, Brave opens | Manual |
| Launch while already running | Existing server reused; no second instance | Manual |
| Port 8765 occupied by another app | Clear error instead of opening wrong app | Manual |
| Server stopped while tab remains open | Clear reconnect message; no fake success | Automated browser |
| Refresh after login | Session and selected document load | Automated browser |
| New browser/profile without cookie | Welcome screen, private API returns 401 | Automated browser/backend |
| Narrow viewport or zoom | Controls remain reachable, no overlap | Manual |
| Keyboard navigation and focus | All controls usable without mouse | Manual |

## Authentication and privacy

| Scenario | Expected result | Coverage |
|---|---|---|
| Register valid account | Cookie set; library opens | Automated browser/backend |
| Duplicate email | 409; account unchanged | Automated backend |
| Invalid email or short password | Form/API validation | Automated backend |
| Wrong password | Error; no session created | Automated browser/backend |
| Sign out | HTTP 204; cookie removed; welcome shown | Automated browser/backend |
| Sign out when network fails | Error shown, signed-in view retained | Automated browser |
| Reload after sign out | Private API 401; welcome shown | Automated browser/backend |
| Access another user's PDF, session, revision, or delete | 404; no data leak | Automated backend |
| Restart server after login | Stable JWT secret keeps valid cookie | Manual |
| Expired or tampered cookie | API 401 | Manual |

## PDFs and retrieval

| Scenario | Expected result | Coverage |
|---|---|---|
| Upload valid text PDF | Indexed, listed, page links work | Automated browser/backend |
| Upload non-PDF extension | 415 | Automated backend |
| Upload corrupt PDF | 422, no partial document | Automated backend |
| Upload over size limit | 413 | Automated backend |
| Upload image-only scan | Clear unsupported/empty text error | Manual |
| Upload many-page PDF | Summary samples pages across document within bound | Automated backend |
| Ask matching question | Passage and correct PDF page cited | Automated browser/backend |
| Ask unsupported question | Abstain or no fabricated citation | Automated backend |
| Switch PDFs and conversations | Correct history for selected PDF | Manual |
| Delete PDF | File, sessions, practice removed; UI returns to empty state | Automated browser/backend |
| Source file missing on disk | 404, no server crash | Manual |

## Gemini and study tasks

| Scenario | Expected result | Coverage |
|---|---|---|
| Missing key | Helpful 503; local evidence still available | Automated backend |
| Answer with one citation | Mapped to real page | Automated backend |
| Grouped citations (`[S1, S2]`) | Both real pages mapped | Automated backend |
| Invented citation | Rejected | Automated backend |
| Summary request | Document overview used; cited response requested | Automated backend; live synthetic check |
| Quiz request | Questions, choices, answer key and citations requested | Automated backend; live synthetic check |
| Key concepts request | Broad document overview used | Automated browser/backend |
| Provider unavailable/timeout | 503; app allowance refunded | Automated backend for uncited response; manual provider outage |
| Uncited provider response | 503; app allowance refunded | Automated backend |
| Per-user daily allowance | One user cannot consume another user's allowance | Automated backend |
| Google free-tier rate limit | Provider error; retry later; local evidence remains | Manual |
| Large document beyond prompt budget | Page sampling bounded; answer must cite sampled pages | Automated backend for retrieval; manual quality review |

## Revision and reliability

| Scenario | Expected result | Coverage |
|---|---|---|
| Open revision tab | Notes and recall cards render | Automated browser/backend |
| Correct/incorrect card answer | Attempt and review pages update | Automated backend |
| Reveal without grading | Does not count as attempt | Manual |
| Missing card or another user's card | 404 | Manual |
| Empty/whitespace question or unknown mode | 422, no saved messages | Automated backend |
| Database unavailable | `/ready` reports 503 | Manual |
| Repeated start/stop and sign-in/out | No dead tab or stuck auth state | Manual |

## Run

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate.py
```

Browser tests use isolated temporary storage and headless Brave; they never use your real account, PDFs, or Gemini key. Gemini integration tests use mocks or synthetic notes. The private PDF has not been sent by this test suite.
