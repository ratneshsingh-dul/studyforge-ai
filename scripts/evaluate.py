"""Page retrieval smoke benchmark on the bundled handout. No API calls."""
from pathlib import Path
import json
from time import perf_counter

from app.services.pdf_processing import extract_pdf_chunks
from app.services.retrieval import rank_bm25

root = Path(__file__).resolve().parents[1]
_, chunks = extract_pdf_chunks((root / "app/static/retrieval-notes.pdf").read_bytes())
cases = json.loads((root / "scripts/questions.json").read_text(encoding="utf-8-sig"))
hits = 0
abstained = 0
answerable = 0
start = perf_counter()
for case in cases:
    scores = rank_bm25(case["question"], [chunk[2] for chunk in chunks])
    predicted = chunks[scores.index(max(scores))][0] if max(scores) > 0 else None
    if case["page"] is None:
        abstained += predicted is None
    else:
        answerable += 1
        hits += predicted == case["page"]
    print(case["question"], "| expected", case["page"], "| retrieved", predicted)
print(f"Top-page accuracy: {hits}/{answerable}; unsupported queries abstained: {abstained}/{len(cases)-answerable}")
print(f"Total ranking time: {(perf_counter()-start)*1000:.2f} ms")
