
# Yubi Voice Agent Safety Auditor

A deterministic, rule-based auditing system for evaluating voice-agent conversations against safety and compliance invariants.

## Overview

The system ingests voice-call transcripts, validates their structure, evaluates policy rules, and produces evidence-backed audit results.

The implementation focuses on:
- Deterministic policy evaluation.
- Chronological verification-event validation.
- Prevention of retroactive authorization.
- Isolation of individual call-processing failures.
- Reproducible synthetic evaluation and benchmarking.

## Architecture

```text
Raw Call Records
      |
      v
Call Ingestion Engine
      |
      v
Pydantic Schema Validation
      |
      v
Policy Evaluation Engine
      |
      v
Voice Safety Auditor
      |
      v
Audit Results and Evidence
```

### Main modules

| Module | Responsibility |
|---|---|
| `schemas.py` | Data models and structural validation |
| `ingestion.py` | Input validation and duplicate handling |
| `rules.py` | Policy definitions |
| `policy_engine.py` | Deterministic policy evaluation |
| `auditor.py` | Audit orchestration and error isolation |
| `data_generator.py` | Reproducible synthetic data |
| `evaluation.py` | Classification metrics |
| `benchmark.py` | Performance measurement |

## Verification Invariant

Protected account operations must be preceded by successful customer verification.

Verification is represented through ordered events rather than a call-wide Boolean.

For an operation at turn index `i`, the policy engine considers the latest verification event with an index strictly less than `i`.

- Latest preceding event is VERIFIED: operation is permitted by this invariant.
- Latest preceding event is FAILED: violation.
- Verification occurs only after the operation: violation.
- No verification evidence exists: requires review.

Verification evidence is treated as trusted upstream metadata. Free-text evidence alone does not cryptographically establish customer identity.

## Requirements

- Python 3.11+
- Pydantic 2.9.2

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

## Run tests

```bash
python -m pytest -v
```

## Run benchmark

```bash
python -m src.voice_safety.benchmark
```

Run selected dataset sizes:

```bash
python -m src.voice_safety.benchmark --sizes 1000 10000 100000
```

Specify an output file:

```bash
python -m src.voice_safety.benchmark --sizes 100000 --output benchmark_results.json
```

## Benchmark methodology

The benchmark generates synthetic records before timing the audit loop. It measures sequential audit throughput, per-call latency percentiles, and Python memory allocations using `tracemalloc`.

Dataset-generation time and dataset memory are excluded from the reported audit measurements.

Results are hardware- and environment-dependent. Synthetic sequential throughput does not establish concurrent production capacity.

## Testing

The automated test suite covers:
- Policy detection.
- Verification ordering.
- Missing and failed verification.
- Adversarial and edge-case inputs.
- Ingestion and validation.
- Audit aggregation.
- Evaluation metrics.
- Benchmark calculations and report generation.

## Limitations

- Policy evaluation is deterministic and rule-based.
- Verification evidence assumes a trusted upstream source.
- Regex-based policy detection may require refinement for new language patterns.
- Synthetic benchmark performance is not equivalent to production performance.
