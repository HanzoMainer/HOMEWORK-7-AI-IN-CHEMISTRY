import json
from pathlib import Path

from agent import run_agent
from evaluate import calculate_metrics, load_benchmark

ROOT = Path(__file__).resolve().parent


def main():
    benchmark = load_benchmark(ROOT / "data" / "benchmark.json")
    smiles_list = [row["smiles"] for row in benchmark]

    results = []
    for use_skill, label in [(False, "baseline"), (True, "with_skill")]:
        print(f"\n=== Running: {label} ===")
        run = run_agent(smiles_list, use_skill=use_skill, label=label)
        if run["tool_result"] is None:
            metrics = {"error": "Agent did not return a readable audit_molecules tool result"}
        else:
            metrics = calculate_metrics(run["tool_result"], benchmark)
        run["metrics"] = metrics
        results.append(run)
        print("tool calls:", run["tool_calls"])
        print("skill loaded:", run["skill_loaded"])
        print("metrics:", json.dumps(metrics, ensure_ascii=False, indent=2))
        print("request logs:", run["log_dir"])

    out = ROOT / "experiment_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {out}")


if __name__ == "__main__":
    main()
