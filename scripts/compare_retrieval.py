"""Measure offline policy retrieval against labeled Vietnamese questions."""

import argparse
import json
import math
import statistics
import sys
from datetime import date
from pathlib import Path
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.retrieval import BM25Retriever  # noqa: E402

CLOCK = date(2026, 11, 28)
K = 3


def key(source):
    return f"{source.policy_id}/{source.version}/{source.section}"


def score(search, cases, repeats):
    samples = []
    rows = []
    for case in cases:
        for _ in range(repeats):
            start = perf_counter_ns()
            results = search(case["query"], CLOCK, limit=K)
            samples.append((perf_counter_ns() - start) / 1_000_000)
        actual = [key(item) for item in results]
        expected = set(case["relevant"])
        first = next((i for i, result in enumerate(actual, 1) if result in expected), None)
        rows.append(
            {
                "id": case["id"],
                "expected": case["relevant"],
                "results": actual,
                "rr": 1 / first if first else 0,
                "recall": len(expected.intersection(actual)) / len(expected) if expected else None,
                "precision": len(expected.intersection(actual)) / len(actual) if actual else 0,
            }
        )
    relevant = [row for row in rows if row["expected"]]
    unsupported = [row for row in rows if not row["expected"]]
    return {
        "mrr_at_3": round(statistics.mean(row["rr"] for row in relevant), 3),
        "recall_at_3": round(statistics.mean(row["recall"] for row in relevant), 3),
        "precision_of_returned_at_3": round(statistics.mean(row["precision"] for row in relevant), 3),
        "supported_top_1": sum(row["rr"] == 1 for row in relevant),
        "supported_cases": len(relevant),
        "unsupported_answered": sum(bool(row["results"]) for row in unsupported),
        "unsupported_cases": len(unsupported),
        "p95_ms": round(sorted(samples)[math.ceil(0.95 * len(samples)) - 1], 3),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "challenge", "all"), default="all")
    parser.add_argument("--baseline-only", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cases = [
        json.loads(line)
        for line in (ROOT / "evaluation/policy_queries.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    retriever = BM25Retriever()
    methods = {"bm25": retriever.search_baseline}
    if not args.baseline_only:
        methods["policy_search"] = retriever.search

    splits = ("dev", "challenge") if args.split == "all" else (args.split,)
    report = {
        "as_of": CLOCK.isoformat(),
        "sections": len(retriever.active(CLOCK)),
        "k": K,
        "repeats": 20,
        "splits": {
            split: {
                name: score(search, [case for case in cases if case["split"] == split], repeats=20)
                for name, search in methods.items()
            }
            for split in splits
        },
    }
    if args.output:
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for split, results in report["splits"].items():
        for name, metrics in results.items():
            summary = {field: value for field, value in metrics.items() if field != "cases"}
            print(f"{split} / {name}: {json.dumps(summary)}")


if __name__ == "__main__":
    main()
