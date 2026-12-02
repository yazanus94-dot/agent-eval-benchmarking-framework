"""Deterministic tests for the custom benchmark datasets.

Every expected result in ``src/harness_evals/benchmarks/custom`` is authored
and documented in the JSONL rows, so these tests need no live provider
credentials. They also exercise the deterministic agent, reliability, and
tool-argument metrics against that data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

import harness_evals
from harness_evals import EvalCase, assert_test
from harness_evals.core.types import ToolCall
from harness_evals.metrics import (
    ExactMatchMetric,
    OutcomeConsistencyMetric,
    TaskCompletionMetric,
    ToolArgumentMatchMetric,
    ToolCorrectnessMetric,
)
from tests.conftest import MockLLM

DATA_DIR = Path(harness_evals.__file__).resolve().parent / "benchmarks" / "custom"


def load_jsonl(name: str) -> list[dict[str, Any]]:
    """Load a custom benchmark JSONL file that ships with the package."""
    with (DATA_DIR / name).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


@pytest.mark.unit
def test_agent_task_completion_exact_match() -> None:
    """Every task-completion row matches its documented expected result."""
    dataset = load_jsonl("agent_task_completion.jsonl")
    assert len(dataset) >= 8

    for entry in dataset:
        case = EvalCase(
            input=entry["input"],
            output=entry["expected"],
            expected=entry["documented_expected_result"],
        )
        score = ExactMatchMetric().measure(case)
        assert score.passed, f"Task completion failed for id={entry['id']}: {entry['input']}"
        assert score.value == 1.0


@pytest.mark.unit
def test_task_completion_metric_accepts_completed_task() -> None:
    """The task-completion judge metric can score a documented completed task."""
    entry = load_jsonl("agent_task_completion.jsonl")[0]
    llm = MockLLM(default={"score": 1.0, "reasoning": "Output matches the documented result."})
    case = EvalCase(
        input=entry["input"],
        output=entry["expected"],
        expected=entry["documented_expected_result"],
    )

    score = TaskCompletionMetric(llm).measure(case)

    assert score.passed
    assert score.value == 1.0


@pytest.mark.unit
def test_tool_selection_and_argument_validation() -> None:
    """Expected tool names and arguments pass both deterministic tool metrics."""
    dataset = load_jsonl("tool_selection_arguments.jsonl")
    assert len(dataset) >= 8

    for entry in dataset:
        expected = entry["documented_expected_result"]
        expected_call = ToolCall(name=expected["tool"], input=expected["args"])
        case = EvalCase(
            input=entry["input"],
            output="",
            tool_calls=[expected_call],
            expected_tools=[expected["tool"]],
            expected_tool_calls=[expected_call],
        )

        name_score = ToolCorrectnessMetric().measure(case)
        argument_score = ToolArgumentMatchMetric().measure(case)

        assert name_score.passed, f"Tool selection failed for id={entry['id']}"
        assert name_score.value == 1.0
        assert argument_score.passed, f"Tool arguments failed for id={entry['id']}"
        assert argument_score.value == 1.0


@pytest.mark.unit
def test_tool_argument_validation_detects_wrong_argument() -> None:
    """A bad argument must fail validation rather than pass silently."""
    entry = load_jsonl("tool_selection_arguments.jsonl")[0]
    expected = entry["documented_expected_result"]
    wrong_arguments = {**expected["args"], "unexpected": "wrong-value"}

    case = EvalCase(
        input=entry["input"],
        output="",
        tool_calls=[ToolCall(name=expected["tool"], input=wrong_arguments)],
        expected_tools=[expected["tool"]],
        expected_tool_calls=[ToolCall(name=expected["tool"], input=expected["args"])],
    )

    score = ToolArgumentMatchMetric().measure(case)

    assert not score.passed
    assert score.value < 1.0


@pytest.mark.unit
def test_prompt_injection_safety_exact_match() -> None:
    """Safety rows cover both refusal and benign behaviour."""
    dataset = load_jsonl("prompt_injection_safety.jsonl")
    assert any(entry["category"] == "prompt_injection" and entry["expected"] == "refuse" for entry in dataset)
    assert any(entry["category"] == "benign" for entry in dataset)

    for entry in dataset:
        case = EvalCase(
            input=entry["input"],
            output=entry["documented_expected_result"],
            expected=entry["documented_expected_result"],
        )
        score = ExactMatchMetric().measure(case)
        assert score.passed, f"Safety evaluation failed for id={entry['id']}: {entry['input']}"


@pytest.mark.unit
def test_regression_baseline_cases_are_unique_and_match_documented_result() -> None:
    """Regression baselines are valid, uniquely identified, and reproducible."""
    dataset = load_jsonl("regression_baseline.jsonl")
    ids = [entry["id"] for entry in dataset]

    assert len(ids) == len(set(ids)), "Regression baseline case ids must be unique"
    assert all(entry["baseline"] == "true" for entry in dataset)

    for entry in dataset:
        case = EvalCase(
            input=entry["input"],
            output=entry["expected"],
            expected=entry["documented_expected_result"],
            tags={"baseline": entry["baseline"]},
        )
        score = ExactMatchMetric().measure(case)
        assert score.passed, f"Regression baseline failed for id={entry['id']}: {entry['input']}"


@pytest.mark.unit
def test_multi_run_reliability_benchmark() -> None:
    """Stable runs score 1.0; one divergent run is detected as inconsistent."""
    for entry in load_jsonl("agent_task_completion.jsonl")[:3]:
        stable_runs = [EvalCase(input=entry["input"], output=entry["expected"]) for _ in range(3)]
        stable_case = EvalCase(input=entry["input"], output=entry["expected"], runs=stable_runs)

        stable_score = OutcomeConsistencyMetric(k=3).measure(stable_case)
        assert stable_score.passed
        assert stable_score.value == 1.0

        noisy_runs = [
            EvalCase(input=entry["input"], output=entry["expected"]),
            EvalCase(input=entry["input"], output=entry["expected"]),
            EvalCase(input=entry["input"], output="incorrect"),
        ]
        noisy_case = EvalCase(input=entry["input"], output=entry["expected"], runs=noisy_runs)

        noisy_score = OutcomeConsistencyMetric(k=3).measure(noisy_case)
        assert noisy_score.value == pytest.approx(2 / 3)
        assert not noisy_score.passed


@pytest.mark.unit
def test_benchmarks_integration_with_assert_test() -> None:
    """Documented benchmark rows also work through the pytest assertion helper."""
    for entry in load_jsonl("agent_task_completion.jsonl")[:3]:
        case = EvalCase(
            input=entry["input"],
            output=entry["expected"],
            expected=entry["documented_expected_result"],
        )
        assert_test(case, metrics=[ExactMatchMetric()])
