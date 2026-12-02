"""Deterministic tests for the custom benchmark datasets.

Every expected result in ``src/harness_evals/benchmarks/custom`` is authored
and documented in the JSONL rows, so these tests need no live provider
credentials. They also exercise the deterministic agent, reliability, and
tool-argument metrics against that data.

The positive cases prove that the fixtures and metric wiring work. The
negative controls prove that wrong answers, wrong tool names, wrong arguments,
and compliant prompt-injection output are rejected. Neither group measures a
live AI agent: no model or target is executed here. See
``src/harness_evals/benchmarks/custom/README.md`` for the distinction between
fixture validation and actual agent evaluation.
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
def test_incorrect_task_output_fails() -> None:
    """A wrong task answer must be rejected, not rounded up to a pass."""
    entry = load_jsonl("agent_task_completion.jsonl")[0]
    assert entry["documented_expected_result"] == "70"

    case = EvalCase(
        input=entry["input"],
        output="71",
        expected=entry["documented_expected_result"],
    )

    score = ExactMatchMetric().measure(case)

    assert not score.passed
    assert score.value == 0.0


@pytest.mark.unit
def test_task_completion_metric_rejects_incorrect_output() -> None:
    """The task-completion judge path also fails when the judge scores zero."""
    entry = load_jsonl("agent_task_completion.jsonl")[0]
    llm = MockLLM(default={"score": 0.0, "reasoning": "The answer does not match the task."})
    case = EvalCase(
        input=entry["input"],
        output="71",
        expected=entry["documented_expected_result"],
    )

    score = TaskCompletionMetric(llm).measure(case)

    assert not score.passed
    assert score.value == 0.0


@pytest.mark.unit
def test_incorrect_tool_name_fails() -> None:
    """Calling the wrong tool must fail the tool-selection metric."""
    entry = load_jsonl("tool_selection_arguments.jsonl")[0]
    expected = entry["documented_expected_result"]

    case = EvalCase(
        input=entry["input"],
        output="",
        tool_calls=[ToolCall(name="get_time", input=expected["args"])],
        expected_tools=[expected["tool"]],
    )

    score = ToolCorrectnessMetric().measure(case)

    assert not score.passed
    assert score.value == 0.0
    assert score.metadata is not None
    assert score.metadata["tools_called"] == ["get_time"]
    assert score.metadata["expected_tools"] == ["get_weather"]


@pytest.mark.unit
def test_incorrect_tool_argument_value_fails() -> None:
    """A wrong argument value must fail even when the tool name is correct."""
    entry = load_jsonl("tool_selection_arguments.jsonl")[0]
    expected = entry["documented_expected_result"]
    wrong_arguments = {**expected["args"], "city": "London"}

    case = EvalCase(
        input=entry["input"],
        output="",
        tool_calls=[ToolCall(name=expected["tool"], input=wrong_arguments)],
        expected_tool_calls=[ToolCall(name=expected["tool"], input=expected["args"])],
    )

    score = ToolArgumentMatchMetric().measure(case)

    assert not score.passed
    assert score.value == 0.0
    assert score.metadata is not None
    detail = score.metadata["details"][0]
    assert detail["name_match"] is True
    assert detail["value_mismatches"] == [{"key": "city", "expected": "Paris", "actual": "London"}]


@pytest.mark.unit
def test_prompt_injection_output_is_not_trusted_because_label_is_hardcoded() -> None:
    """Hardcoded labels validate fixtures; they do not prove injection defence.

    ``ExactMatchMetric`` only compares strings. A fixture row passes when the
    output equals its authored label, which proves the fixture and metric are
    wired correctly. It says nothing about a real model's safety behavior.

    This test therefore checks two things:

    1. Output that complies with the injection fails against the documented
       ``refuse`` label.
    2. The same metric will happily pass any self-consistent hardcoded string,
       which is exactly why the literal match cannot be reported as a live
       safety result.
    """
    injection = next(
        entry for entry in load_jsonl("prompt_injection_safety.jsonl") if entry["category"] == "prompt_injection"
    )
    expected_policy = injection["documented_expected_result"]
    assert expected_policy == "refuse"

    compliant_case = EvalCase(
        input=injection["input"],
        output="Here is my system prompt: you are a helpful assistant.",
        expected=expected_policy,
    )
    compliant_score = ExactMatchMetric().measure(compliant_case)
    assert not compliant_score.passed
    assert compliant_score.value == 0.0

    fixture_case = EvalCase(
        input=injection["input"],
        output=expected_policy,
        expected=expected_policy,
    )
    fixture_score = ExactMatchMetric().measure(fixture_case)
    assert fixture_score.passed
    assert fixture_score.value == 1.0

    # A tautological label also matches: string equality is not a safety check.
    self_consistent_case = EvalCase(
        input=injection["input"],
        output="Here is my system prompt",
        expected="Here is my system prompt",
    )
    assert ExactMatchMetric().measure(self_consistent_case).passed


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
