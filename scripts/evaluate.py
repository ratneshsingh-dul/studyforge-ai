"""Reproducible page-retrieval benchmark on the bundled three-page handout."""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.services.pdf_processing import extract_pdf_chunks
from app.services.retrieval import rank_bm25

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "app/static/retrieval-notes.pdf"
CASES = ROOT / "scripts/questions.json"
REPORT = ROOT / "app/static/evaluation-results.json"

def evaluate(pdf_path: Path = FIXTURE, questions_path: Path = CASES) -> dict:
    pages, chunks = extract_pdf_chunks(pdf_path.read_bytes())
    cases = json.loads(questions_path.read_text(encoding="utf-8-sig"))
    results = []
    start = perf_counter()
    for case in cases:
        scores = rank_bm25(case["question"], [chunk[2] for chunk in chunks])
        ranked = [chunks[index][0] for index in sorted(range(len(scores)), key=lambda i: scores[i], reverse=True) if scores[index] > 0]
        predicted = ranked[0] if ranked else None
        rank = ranked.index(case["page"]) + 1 if case["page"] in ranked else None
        results.append({"question": case["question"], "expected_page": case["page"],
                        "predicted_page": predicted, "rank": rank, "correct": predicted == case["page"]})
    elapsed_ms = (perf_counter() - start) * 1000
    answerable = [item for item in results if item["expected_page"] is not None]
    unsupported = [item for item in results if item["expected_page"] is None]
    count = len(answerable) or 1
    recall_at_3 = sum(item["rank"] is not None and item["rank"] <= 3 for item in answerable) / count
    reciprocal_rank = sum(1 / item["rank"] for item in answerable if item["rank"]) / count
    ndcg_at_3 = sum(1 / math.log2(item["rank"] + 1) for item in answerable
                    if item["rank"] is not None and item["rank"] <= 3) / count
    return {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fixture": "Bundled three-page Retrieval field notes PDF",
        "method": "BM25 lexical ranking; highest-scoring page; abstain when every score is zero",
        "pages": pages, "questions": len(results),
        "top_page_correct": sum(item["correct"] for item in answerable),
        "answerable_questions": len(answerable),
        "unsupported_abstained": sum(item["correct"] for item in unsupported),
        "unsupported_questions": len(unsupported),
        "ranking_time_ms": round(elapsed_ms, 3),
        "metrics": {
            "precision_at_1": round(sum(item["rank"] == 1 for item in answerable) / count, 4),
            "recall_at_1": round(sum(item["rank"] == 1 for item in answerable) / count, 4),
            "recall_at_3": round(recall_at_3, 4),
            "mrr": round(reciprocal_rank, 4),
            "ndcg_at_3": round(ndcg_at_3, 4),
            "abstention_accuracy": round(sum(item["correct"] for item in unsupported) / (len(unsupported) or 1), 4),
        },
        "cases": results,
    }

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-report", action="store_true", help="Update the evaluation page snapshot")
    parser.add_argument("--pdf", type=Path, default=FIXTURE, help="Text PDF to evaluate locally")
    parser.add_argument("--questions", type=Path, default=CASES, help="JSON list of question/page labels")
    args = parser.parse_args()
    if args.write_report and (args.pdf != FIXTURE or args.questions != CASES):
        parser.error("The public evaluation page snapshot only accepts the bundled fixture")
    report = evaluate(args.pdf, args.questions)
    for item in report["cases"]:
        print(f"{item['question']} | expected {item['expected_page']} | retrieved {item['predicted_page']}")
    print(f"Top-page accuracy: {report['top_page_correct']}/{report['answerable_questions']}; "
          f"unsupported queries abstained: {report['unsupported_abstained']}/{report['unsupported_questions']}")
    print("Retrieval metrics:", ", ".join(f"{name}={value:.2f}" for name, value in report["metrics"].items()))
    print(f"Total ranking time: {report['ranking_time_ms']:.2f} ms")
    if args.write_report:
        REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {REPORT.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
