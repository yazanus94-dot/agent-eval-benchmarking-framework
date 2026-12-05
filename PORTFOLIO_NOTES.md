# Autonomous AI Agent Evaluation & Benchmarking Framework

**Provenance:** This repository is a portfolio adaptation of
[`harness/harness-evals`](https://github.com/harness/harness-evals), licensed
under Apache 2.0. The core framework and its authors are upstream work; see
[UPSTREAM.md](UPSTREAM.md) for the full attribution and for the list of work
added locally.

## Quality-engineering highlights

- **Regression & stability testing:** The upstream engine supports baseline
  comparisons, multi-run consistency checks, and tool-call accuracy assertions.
- **Deterministic QA fixtures:** Locally added JSONL fixtures exercise the
  metric wiring without model calls or credentials. They validate the
  evaluation engine, not an AI agent; see
  `src/harness_evals/benchmarks/custom/README.md`.
- **CI/CD readiness:** Automated evaluation suites can run in GitHub Actions
  and gate on score thresholds or baseline regressions.

## Repository hygiene

- No `.env` files, API keys, tokens, or local environment files are committed.
- Examples use environment-variable placeholders (for example `${TARGET_KEY}`)
  rather than embedded credentials.
- The upstream Apache 2.0 license and attribution are retained.
- The distribution/package/CLI names remain those of the upstream project for
  import compatibility; an additional `agent-eval-benchmarking` CLI alias is
  provided. This repository does not publish to PyPI.
