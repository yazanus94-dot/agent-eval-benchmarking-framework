# Upstream source and provenance

This repository is a **portfolio adaptation**, not an independently created
evaluation framework.

| Item | Value |
|------|-------|
| Upstream project | [`harness/harness-evals`](https://github.com/harness/harness-evals) |
| Upstream authors | Harness AI and the upstream `harness-evals` contributors |
| Upstream license | Apache License 2.0 ([LICENSE](LICENSE)) |
| Relationship | Adapted/sanitized copy plus repository-specific QA additions |
| Local maintainer | Yazan Aljabari (`yazanus94-dot`) |

The core package, metric implementations, CLI, plugins, documentation and
general architecture originate from the upstream project. The upstream Apache
2.0 license and attribution are preserved in this repository. No claim is made
that the upstream framework was written by this repository's maintainer.

## Independently implemented in this repository

The following work was added or changed here and is not presented as upstream
work:

- Deterministic, credential-free QA benchmark fixtures in
  [`src/harness_evals/benchmarks/custom/`](src/harness_evals/benchmarks/custom/README.md)
  and their fixture-validation tests in
  `tests/metrics/test_custom_benchmarks.py`. These validate the evaluation
  engine's wiring against authored expected values; they are **not** model or
  agent results.
- The credential-free report generator `examples/qa_benchmark_report.py` and
  its generated JSONL report under `examples/reports/`.
- Sanitization of local-environment and personal references, and repair of
  broken documentation references.
- Portfolio documentation: this file, `PORTFOLIO_NOTES.md`, and repository
  metadata corrections in `pyproject.toml`.

## Package and CLI naming

The distribution name `harness-evals`, the import package `harness_evals` and
the `harness-evals` console command are deliberately retained so that existing
public imports and examples continue to work. They identify the upstream
project lineage and are **not** evidence of local authorship.

To avoid suggesting that this repository publishes that distribution, an
additional local command alias, `agent-eval-benchmarking`, points to the same
CLI entry point. **This repository does not publish to PyPI.** Install it from
this Git repository (see [README.md](README.md#install)) or use the upstream
PyPI package if you want the unmodified upstream release.

## Third-party references

The "References" section of `README.md` names external projects and papers that
informed the upstream design. Those citations are retained as upstream
attribution, not as claims of local contribution.
