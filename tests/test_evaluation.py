from scripts.evaluate import evaluate


def test_retrieval_report_is_consistent_with_labeled_cases():
    report = evaluate()
    assert report["pages"] == 3
    assert report["questions"] == 9
    assert report["answerable_questions"] == 7
    assert report["unsupported_questions"] == 2
    assert report["top_page_correct"] == 6
    assert report["unsupported_abstained"] == 2
    assert report["metrics"]["precision_at_1"] == round(6/7,4)
    assert report["metrics"]["recall_at_1"] == round(6/7,4)
    assert report["metrics"]["recall_at_3"] == round(6/7,4)
    assert report["metrics"]["mrr"] == round(6/7,4)
    assert report["metrics"]["ndcg_at_3"] == round(6/7,4)
    assert sum(case["correct"] for case in report["cases"]) == 8

def test_evaluation_page_and_report_are_served(client):
    assert client.get("/evaluation").status_code == 200
    report = client.get("/assets/evaluation-results.json")
    assert report.status_code == 200
    assert report.json()["questions"] == 9
