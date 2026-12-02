"""Reproducible page-retrieval benchmark on the bundled three-page handout."""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.services.pdf_processing import extract_pdf_chunks
from app.services.retrieval import rank_bm25, rank_hybrid, cosine_similarity
from app.services.embeddings import embed_texts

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

def evaluate_hybrid() -> dict:
    """Compare real dense-vector fusion against the keyword baseline on the public fixture."""
    baseline = evaluate()
    _, chunks = extract_pdf_chunks(FIXTURE.read_bytes())
    cases = json.loads(CASES.read_text(encoding="utf-8-sig"))
    documents = [item[2] for item in chunks]
    doc_vectors = embed_texts(documents, task_type="RETRIEVAL_DOCUMENT")
    query_vectors = embed_texts([case["question"] for case in cases], task_type="RETRIEVAL_QUERY")
    results = []
    for case, query_vector in zip(cases, query_vectors):
        lexical = rank_bm25(case["question"], documents)
        semantic = [cosine_similarity(query_vector, vector) for vector in doc_vectors]
        scores = rank_hybrid(lexical, semantic)
        ranked = [chunks[i][0] for i in sorted(range(len(scores)), key=lambda i: scores[i], reverse=True) if scores[i] > 0]
        predicted = ranked[0] if ranked else None
        rank = ranked.index(case["page"]) + 1 if case["page"] in ranked else None
        results.append({"question": case["question"], "expected_page": case["page"],
                        "predicted_page": predicted, "rank": rank, "correct": predicted == case["page"]})
    answerable = [item for item in results if item["expected_page"] is not None]
    unsupported = [item for item in results if item["expected_page"] is None]
    count = len(answerable) or 1
    metrics = {
        "precision_at_1": round(sum(item["rank"] == 1 for item in answerable) / count, 4),
        "recall_at_1": round(sum(item["rank"] == 1 for item in answerable) / count, 4),
        "recall_at_3": round(sum(item["rank"] is not None and item["rank"] <= 3 for item in answerable) / count, 4),
        "mrr": round(sum(1 / item["rank"] for item in answerable if item["rank"]) / count, 4),
        "ndcg_at_3": round(sum(1 / math.log2(item["rank"] + 1) for item in answerable
                              if item["rank"] is not None and item["rank"] <= 3) / count, 4),
        "abstention_accuracy": round(sum(item["correct"] for item in unsupported) / (len(unsupported) or 1), 4),
    }
    return {**baseline, "method": "Hybrid reciprocal-rank fusion of BM25 and Gemini embedding cosine similarity",
            "top_page_correct": sum(item["correct"] for item in answerable),
            "unsupported_abstained": sum(item["correct"] for item in unsupported),
            "metrics": metrics, "cases": results,
            "bm25_baseline": {"top_page_correct": baseline["top_page_correct"],
                              "answerable_questions": baseline["answerable_questions"],
                              "metrics": baseline["metrics"], "ranking_time_ms": baseline["ranking_time_ms"]}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-report", action="store_true", help="Update the evaluation page snapshot")
    parser.add_argument("--pdf", type=Path, default=FIXTURE, help="Text PDF to evaluate locally")
    parser.add_argument("--questions", type=Path, default=CASES, help="JSON list of question/page labels")
    args = parser.parse_args()
    if args.write_report and (args.pdf != FIXTURE or args.questions != CASES):
        parser.error("The public evaluation page snapshot only accepts the bundled fixture")
    report = evaluate_hybrid() if args.write_report else evaluate(args.pdf, args.questions)
    for item in report["cases"]:
        print(f"{item['question']} | expected {item['expected_page']} | retrieved {item['predicted_page']}")
    print(f"Top-page accuracy: {report['top_page_correct']}/{report['answerable_questions']}; "
          f"unsupported queries abstained: {report['unsupported_abstained']}/{report['unsupported_questions']}")
    print("Retrieval metrics:", ", ".join(f"{name}={value:.2f}" for name, value in report["metrics"].items()))
    if "bm25_baseline" in report:
        base = report["bm25_baseline"]
        print(f"BM25 baseline: {base['top_page_correct']}/{base['answerable_questions']} top-page hits")
        print("Embedding calls are excluded from the BM25-only timing.")
    else:
        print(f"Total ranking time: {report['ranking_time_ms']:.2f} ms")
    if args.write_report:
        REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {REPORT.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
