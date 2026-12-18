from pathlib import Path

from chemistry import audit_molecules
from evaluate import calculate_metrics, load_benchmark

ROOT = Path(__file__).resolve().parent

benchmark = load_benchmark(ROOT / "data" / "benchmark.json")
result = audit_molecules([row["smiles"] for row in benchmark])
metrics = calculate_metrics(result, benchmark)

print("RDKit summary:", result["summary"])
print("Duplicate groups:", result["duplicate_groups"])
print("Metrics:", metrics)

assert result["summary"]["total"] == 20
assert result["summary"]["valid"] == 16
assert result["summary"]["invalid"] == 4
assert result["summary"]["duplicate_groups"] == 5
assert metrics["audit_score"] == 1.0
print("Local test passed.")
