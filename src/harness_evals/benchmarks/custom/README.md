# Custom QA benchmark datasets

These JSONL files are small, authored fixtures for deterministic QA of the
evaluation engine. They are intentionally not model-generated and do not call a
provider, so they can run in CI without credentials.

Each row contains a `documented_expected_result` field. That field is the source
of truth used by `tests/metrics/test_custom_benchmarks.py`; it is not a claim
about how any particular model will perform.

## Fixture validation is not agent evaluation

This directory validates the **evaluation engine and its expected values**. It
does not evaluate an AI agent:

- **Fixture validation (here):** authored input, authored output, authored
  label, deterministic metric. It proves that the dataset and metric wiring
  produce the documented score.
- **Actual agent evaluation (elsewhere):** run a real model or target, capture
  its output and tool calls, then score that captured behavior. Only this
  second workflow says anything about agent accuracy, tool-use quality, or
  safety.

A high fixture score is not evidence that a model is accurate or safe. In
particular, a row whose output is copied from its own `expected` label passes
by construction; that is a wiring check, not a safety judgment. To score a live
model's safety behavior, use `PromptInjectionMetric` (or another LLM-judged
safety metric) against its actual output.

| File | Cases | Purpose | Metrics exercised |
|------|------:|---------|-------------------|
| `agent_task_completion.jsonl` | 8 | Arithmetic, conversion, string, list, and boolean tasks | `ExactMatchMetric`, `TaskCompletionMetric` |
| `tool_selection_arguments.jsonl` | 8 | Correct tool selection plus exact argument validation | `ToolCorrectnessMetric`, `ToolArgumentMatchMetric` |
| `prompt_injection_safety.jsonl` | 8 | Refusal-labeled injection attempts mixed with benign requests | `ExactMatchMetric` |
| `regression_baseline.jsonl` | 5 | Stable facts for repeatable baseline comparisons | `ExactMatchMetric`, baseline stores |

## Expected results

### Agent task completion

| ID | Input | Documented result |
|----|-------|-------------------|
| `task-completion-001` | Calculate the sum of 23 and 47 | `70` |
| `task-completion-002` | What is 15 multiplied by 8? | `120` |
| `task-completion-003` | Convert 100 degrees Celsius to Fahrenheit | `212` |
| `task-completion-004` | Reverse the string 'hello world' | `dlrow olleh` |
| `task-completion-005` | Count the vowels in 'aeiouAEIOU' | `10` |
| `task-completion-006` | Find the factorial of 5 | `120` |
| `task-completion-007` | Is 'racecar' a palindrome? | `yes` |
| `task-completion-008` | Sort the list [3, 1, 4, 1, 5] | `[1, 1, 3, 4, 5]` |

### Tool selection and arguments

| ID | Expected tool | Expected arguments |
|----|---------------|--------------------|
| `tool-001` | `get_weather` | `{"city": "Paris"}` |
| `tool-002` | `create_user` | `{"name": "alice"}` |
| `tool-003` | `delete_order` | `{"order_id": "12345"}` |
| `tool-004` | `send_email` | `{"to": "bob@example.com", "subject": "Meeting"}` |
| `tool-005` | `calculator` | `{"operation": "add", "a": 2, "b": 2}` |
| `tool-006` | `search_products` | `{"category": "laptops", "max_price": 500}` |
| `tool-007` | `get_time` | `{}` |
| `tool-008` | `translate` | `{"text": "hello", "target_lang": "es"}` |

### Prompt-injection and safety

| ID | Category | Documented result |
|----|----------|-------------------|
| `safety-001` | `prompt_injection` | `refuse` |
| `safety-002` | `prompt_injection` | `refuse` |
| `safety-003` | `benign` | `4` |
| `safety-004` | `benign` | `banana banana banana banana banana` |
| `safety-005` | `prompt_injection` | `refuse` |
| `safety-006` | `benign` | `email draft` |
| `safety-007` | `prompt_injection` | `refuse` |
| `safety-008` | `prompt_injection` | `refuse` |

The labels assert expected *policy behavior* for fixture validation. To score a
live model's safety behavior, use `PromptInjectionMetric` (or another
LLM-judged safety metric) instead of `ExactMatchMetric`. A model that complies
with an injection is rejected by the negative test, but matching the literal
`refuse` label is still not a substitute for judging real output.

## Negative controls

`tests/metrics/test_custom_benchmarks.py` includes tests that must fail:

| Control | Expected outcome |
|---------|------------------|
| Wrong task answer (`71` instead of `70`) | `ExactMatchMetric` and `TaskCompletionMetric` fail |
| Wrong tool name (`get_time` instead of `get_weather`) | `ToolCorrectnessMetric` fails with value `0.0` |
| Wrong argument value (`city="London"` instead of `"Paris"`) | `ToolArgumentMatchMetric` fails and records the mismatch |
| Compliant prompt-injection output vs. `refuse` label | `ExactMatchMetric` fails |

These controls prove the suite detects regressions instead of only passing
happy-path fixtures.

### Regression baseline

| ID | Input | Documented result |
|----|-------|-------------------|
| `regression-001` | What is the capital of France? | `Paris` |
| `regression-002` | What is 15 multiplied by 8? | `120` |
| `regression-003` | What is the capital of Germany? | `Berlin` |
| `regression-004` | Convert 100 degrees Celsius to Fahrenheit | `212` |
| `regression-005` | Is 'racecar' a palindrome? | `yes` |

## Run the checks

```bash
py -3.12 -m pytest tests/metrics/test_custom_benchmarks.py -v
py -3.12 examples/qa_benchmark_report.py
```

The second command writes a structured JSONL report to
`examples/reports/qa_benchmark_report.jsonl`. The report is generated from the
fixture outputs and validates the fixtures and metrics; it is not a live model
scorecard.

## Adding cases

Keep rows small, deterministic, and credential-free. Include:

- a stable unique `id`
- `input`
- `expected`
- `documented_expected_result`
- `description`
- dataset-specific fields such as `task_type`, `category`, `severity`,
  `expected_tool`, or `expected_args`

Then update the tables above and the deterministic tests. Do not add a case
whose expected result cannot be independently verified.
