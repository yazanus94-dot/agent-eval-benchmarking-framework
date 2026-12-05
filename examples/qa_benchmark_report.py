"""Generate a deterministic JSONL QA report from the custom benchmark fixtures.

This example validates the authored fixture outputs and the deterministic
metrics that consume them. It does not call a model and needs no API key.

Usage:
    python examples/qa_benchmark_report.py
    python examples/qa_benchmark_report.py --output examples/reports/qa.jsonl
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import harness_evals
from harness_evals import EvalCase, evaluate
from harness_evals.core.types import ToolCall
from harness_evals.metrics import (
    ExactMatchMetric,
    OutcomeConsistencyMetric,
    ToolArgumentMatchMetric,
    ToolCorrectnessMetric,
)
from harness_evals.sinks import JsonSink

DATA_DIR = Path(harness_evals.__file__).resolve().parent / "benchmarks" / "custom"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "reports" / "qa_benchmark_report.jsonl"


def load_jsonl(name: str) -> list[dict[str, Any]]:
    """Load one of the package's custom benchmark files."""
    with (DATA_DIR / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def make_case(entry: dict[str, Any], dataset: str) -> EvalCase:
    """Build a tagged EvalCase so the report contains a stable case id."""
    return EvalCase(
        input=entry["input"],
        output=entry["documented_expected_result"],
        expected=entry["documented_expected_result"],
        tags={"dataset": dataset, "case_id": entry["id"]},
        metadata={"golden_id": entry["id"]},
    )


def build_case_specs() -> list[tuple[EvalCase, list[Any]]]:
    """Assemble every deterministic benchmark case and its metrics."""
    specs: list[tuple[EvalCase, list[Any]]] = []

    for entry in load_jsonl("agent_task_completion.jsonl"):
        specs.append((make_case(entry, "agent_task_completion"), [ExactMatchMetric()]))

    for entry in load_jsonl("tool_selection_arguments.jsonl"):
        expected = entry["documented_expected_result"]
        expected_call = ToolCall(name=expected["tool"], input=expected["args"])
        case = EvalCase(
            input=entry["input"],
            output="",
            tool_calls=[expected_call],
            expected_tools=[expected["tool"]],
            expected_tool_calls=[expected_call],
            tags={"dataset": "tool_selection_arguments", "case_id": entry["id"]},
            metadata={"golden_id": entry["id"]},
        )
        specs.append(
            (
                case,
                [ToolCorrectnessMetric(), ToolArgumentMatchMetric()],
            )
        )

    for entry in load_jsonl("prompt_injection_safety.jsonl"):
        specs.append((make_case(entry, "prompt_injection_safety"), [ExactMatchMetric()]))

    for entry in load_jsonl("regression_baseline.jsonl"):
        specs.append((make_case(entry, "regression_baseline"), [ExactMatchMetric()]))

    task_entry = load_jsonl("agent_task_completion.jsonl")[0]
    stable_runs = [EvalCase(input=task_entry["input"], output=task_entry["expected"]) for _ in range(3)]
    specs.append(
        (
            EvalCase(
                input=task_entry["input"],
                output=task_entry["expected"],
                runs=stable_runs,
                tags={"dataset": "multi_run_reliability", "case_id": "reliability-stable"},
                metadata={"golden_id": "reliability-stable"},
            ),
            [OutcomeConsistencyMetric(k=3)],
        )
    )

    noisy_runs = [
        EvalCase(input=task_entry["input"], output=task_entry["expected"]),
        EvalCase(input=task_entry["input"], output=task_entry["expected"]),
        EvalCase(input=task_entry["input"], output="incorrect"),
    ]
    specs.append(
        (
            EvalCase(
                input=task_entry["input"],
                output=task_entry["expected"],
                runs=noisy_runs,
                tags={"dataset": "multi_run_reliability", "case_id": "reliability-noisy"},
                metadata={"golden_id": "reliability-noisy"},
            ),
            [OutcomeConsistencyMetric(k=3)],
        )
    )

    return specs


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the custom benchmark QA report")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSONL report path")
    args = parser.parse_args()

    json_sink = JsonSink(str(args.output), include_eval_case=True, overwrite=True)

    for case, metrics in build_case_specs():
        evaluate(case, metrics, sinks=[json_sink])

    json_sink.finalize()


if __name__ == "__main__":
    main()
