import json
from pathlib import Path
from typing import Any


def load_benchmark(path: str | Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as file:
        return json.load(file)


def calculate_metrics(audit_result: dict[str, Any], benchmark: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare RDKit tool output with manually assigned benchmark labels."""
    predicted = {row.get("index"): row for row in audit_result.get("records", [])}

    correct_validity = 0
    for i, item in enumerate(benchmark, start=1):
        row = predicted.get(i, {})
        if bool(row.get("valid")) == bool(item["expected_valid"]):
            correct_validity += 1
    validity_accuracy = correct_validity / len(benchmark) if benchmark else 0.0

    # Evaluate duplicate detection only between benchmark entries known to be valid.
    tp = fp = fn = 0
    for i in range(len(benchmark)):
        if not benchmark[i]["expected_valid"]:
            continue
        for j in range(i + 1, len(benchmark)):
            if not benchmark[j]["expected_valid"]:
                continue

            true_same = benchmark[i]["reference_identity"] == benchmark[j]["reference_identity"]
            row_i = predicted.get(i + 1, {})
            row_j = predicted.get(j + 1, {})
            pred_same = (
                bool(row_i.get("valid"))
                and bool(row_j.get("valid"))
                and bool(row_i.get("inchikey"))
                and row_i.get("inchikey") == row_j.get("inchikey")
            )

            if true_same and pred_same:
                tp += 1
            elif not true_same and pred_same:
                fp += 1
            elif true_same and not pred_same:
                fn += 1

    precision = tp / (tp + fp) if tp + fp else (1.0 if tp + fn == 0 else 0.0)
    recall = tp / (tp + fn) if tp + fn else 1.0
    duplicate_f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    audit_score = 0.5 * validity_accuracy + 0.5 * duplicate_f1

    return {
        "validity_accuracy": round(validity_accuracy, 4),
        "duplicate_precision": round(precision, 4),
        "duplicate_recall": round(recall, 4),
        "duplicate_f1": round(duplicate_f1, 4),
        "audit_score": round(audit_score, 4),
        "duplicate_pair_counts": {"true_positive": tp, "false_positive": fp, "false_negative": fn},
        "records_received": len(predicted),
    }
