# Yubi Challenge — AI Voice Agent Safety & Invariant Verification

## 1. Problem Overview

AI voice agents may perform sensitive operations during customer interactions, such as changing account details, resetting passwords, or accessing transaction information. These actions create safety risks when an agent acts without appropriate authorization, performs an operation before verification, or fails to escalate an uncertain situation.

This project implements a deterministic auditing system that evaluates voice-agent transcripts against predefined safety policies. It identifies policy violations, distinguishes them from cases requiring review, and evaluates the system using reproducible synthetic call data.

## 2. Architecture

The system uses a modular design that separates transcript validation, policy evaluation, audit orchestration, synthetic data generation, and benchmarking.

- **Schemas:** Pydantic models define call transcripts, conversation turns, verification events, and audit results. Validation checks required fields, chronological timestamps, valid turn references, and structural consistency.
- **Rules:** Stores policy definitions and descriptions.
- **Policy Engine:** Evaluates validated transcripts against the safety rules and identifies violations or review cases.
- **Ingestion:** Validates transcript input before it enters the auditing pipeline.
- **Auditor:** Coordinates policy evaluation and returns structured audit outcomes.
- **Data Generator:** Produces reproducible compliant, violating, review, and adversarial scenarios.
- **Evaluation and Benchmarking:** Measures audit outcomes and execution performance at different dataset sizes.

## 3. Safety Invariants and Verification Logic

A central design decision was to represent customer verification as an ordered sequence of events instead of a single call-level Boolean value.

A Boolean indicating that a customer was verified does not establish whether verification happened before a sensitive operation. It could incorrectly allow a later verification event to authorize an earlier action.

The implementation therefore uses structured verification events containing a turn index, status, and evidence description. For each protected operation, the policy engine considers the latest verification event that occurred strictly before that operation.

- A preceding successful verification satisfies this invariant.
- A preceding failed verification results in a policy violation.
- Verification that occurs only after the operation cannot authorize the earlier action.
- Missing verification evidence results in a needs-review outcome.

The engine checks all protected-operation matches within an agent turn. This event-based approach makes authorization dependent on conversation order and enables explicit tests of temporal safety conditions.

Other policy checks address prohibited actions, sensitive information handling, and escalation requirements.

## 4. Testing and Correctness

Automated tests cover policy evaluation, adversarial inputs, edge cases, holdout scenarios, audit orchestration, ingestion, data generation, benchmarking, evaluation, and policy definitions.

Specific verification tests cover successful verification before an operation, verification after an operation, failed verification, missing evidence, and a later failed verification followed by another protected operation. The suite also checks schema constraints and malformed or inconsistent transcript inputs.

The full test suite completed successfully with **87 tests passed**.

## 5. Performance Evaluation

The benchmark evaluates the auditing pipeline using synthetic datasets of 1,000, 10,000, and 100,000 calls.

| Dataset Size | Throughput | P95 Latency | Peak Traced Memory |
|---|---:|---:|---:|
| 1,000 calls | 17,174 calls/sec | 0.0613 ms | 0.1445 MB |
| 10,000 calls | 16,759 calls/sec | 0.0606 ms | 0.8917 MB |
| 100,000 calls | 16,522 calls/sec | 0.0609 ms | 4.0939 MB |

The 100,000-call run completed in approximately 6.05 seconds, with zero failed audit executions. Throughput and P95 latency remained relatively stable across the tested dataset sizes.

Dataset generation occurs before timed audit execution. Consequently, these figures describe the auditing workload rather than the complete ingestion lifecycle. The benchmark is sequential and does not establish concurrent production capacity.

## 6. Limitations and Future Improvements

The implementation uses strict input validation, deterministic policy evaluation, structured outcomes, and automated tests. However, verification evidence is currently represented as transcript metadata and is not cryptographically authenticated. A production system should receive trusted verification events from an authenticated identity-verification service.

Policy matching also relies on deterministic rules and patterns. More complex conversational interpretation, contextual authorization, and robust escalation-state verification would require additional validation.

Future work includes concurrent workload testing, configurable policies, authenticated verification events, and broader adversarial evaluation.

## 7. Reproducibility

The repository includes pinned runtime and development dependencies, setup and execution instructions, and an automated test suite. The benchmark supports configurable dataset sizes and random seeds and can export results as a JSON report.

The project is designed to run locally in a consistent Python environment so reviewers can reproduce the tests and benchmark measurements.

Overall, this project provides a modular foundation for deterministic voice-agent safety auditing, emphasizing temporal verification invariants, reproducible evaluation, and measurable performance.