
"""
Performance benchmarking engine.

Measures end-to-end voice-call auditing performance,
including ingestion and deterministic policy evaluation.
"""

import argparse
import json
import platform
import statistics
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.voice_safety.auditor import VoiceSafetyAuditor
from src.voice_safety.data_generator import SyntheticCallGenerator


# --------------------------------------------------
# BENCHMARK CONFIGURATION
# --------------------------------------------------

DEFAULT_SIZES = [1000, 10000, 100000]
DEFAULT_WARMUP = 100


# --------------------------------------------------
# PERCENTILE CALCULATION
# --------------------------------------------------

def calculate_percentile(
    values: list[float],
    percentile: float,
) -> float:

    if not values:
        return 0.0

    ordered = sorted(values)

    index = max(
        0,
        int((percentile / 100) * len(ordered) + 0.999999) - 1,
    )

    return ordered[min(index, len(ordered) - 1)]


# --------------------------------------------------
# BENCHMARK ENGINE
# --------------------------------------------------

class PerformanceBenchmark:
    """Measures the performance of the voice safety auditor."""

    def __init__(self, seed: int = 42):
        self.generator = SyntheticCallGenerator(seed=seed)
        self.auditor = VoiceSafetyAuditor()

    def run_benchmark(
        self,
        count: int,
        warmup: int = DEFAULT_WARMUP,
    ) -> dict[str, Any]:

        if count <= 0:
            raise ValueError("Benchmark count must be positive")

        if warmup < 0:
            raise ValueError("Warmup count cannot be negative")

        # Generate data before measuring audit memory.
        records = self.generator.generate_dataset(count)

        # Warm up the Python execution path.
        warmup_count = min(warmup, count)

        for record in records[:warmup_count]:
            self.auditor.audit_call(record)

        # Prepare benchmark counters.
        latencies_ms = []

        audited = 0
        failed = 0

        compliant = 0
        violations = 0
        needs_review = 0

        # Start Python memory tracking.
        tracemalloc.start()

        start_time = time.perf_counter()

        try:
            for record in records:

                call_start = time.perf_counter()

                result = self.auditor.audit_call(record)

                call_end = time.perf_counter()

                latencies_ms.append(
                    (call_end - call_start) * 1000
                )

                audited += result.audited_count
                failed += result.failed_count

                compliant += result.compliant_count
                violations += result.violations_count
                needs_review += result.review_count

            end_time = time.perf_counter()

            current_memory, peak_memory = (
                tracemalloc.get_traced_memory()
            )

        finally:
            tracemalloc.stop()

        # Calculate performance metrics.
        duration = end_time - start_time

        throughput = (
            audited / duration if duration > 0 else 0.0
        )

        error_rate = (
            (failed / count) * 100
            if count > 0 else 0.0
        )

        return {
            "benchmark": {
                "requested_calls": count,
                "audited_calls": audited,
                "failed_calls": failed,
                "warmup_calls": warmup_count,
            },

            "audit_statistics": {
                "compliant": compliant,
                "violations_found": violations,
                "needs_review": needs_review,
            },

            "performance": {
                "duration_seconds": round(duration, 6),
                "throughput_calls_per_second": round(
                    throughput, 2
                ),
                "average_latency_ms": round(
                    statistics.mean(latencies_ms), 4
                ),
                "p50_latency_ms": round(
                    calculate_percentile(latencies_ms, 50), 4
                ),
                "p95_latency_ms": round(
                    calculate_percentile(latencies_ms, 95), 4
                ),
                "p99_latency_ms": round(
                    calculate_percentile(latencies_ms, 99), 4
                ),
                "min_latency_ms": round(
                    min(latencies_ms), 4
                ),
                "max_latency_ms": round(
                    max(latencies_ms), 4
                ),
            },

            "memory": {
                "current_traced_memory_mb": round(
                    current_memory / (1024 * 1024), 4
                ),
                "peak_traced_memory_mb": round(
                    peak_memory / (1024 * 1024), 4
                ),
                "measurement": "Python tracemalloc",
                "dataset_memory_included": False,
            },

            "error_rate_percent": round(error_rate, 4),
        }


# --------------------------------------------------
# MULTI-SCALE BENCHMARK
# --------------------------------------------------

def run_benchmark_suite(
    sizes: list[int] = None,
    seed: int = 42,
) -> dict[str, Any]:

    if sizes is None:
        sizes = DEFAULT_SIZES

    if not sizes or any(size <= 0 for size in sizes):
        raise ValueError("All benchmark sizes must be positive")

    benchmark = PerformanceBenchmark(seed=seed)

    results = []

    print("\nYUBI VOICE SAFETY PERFORMANCE BENCHMARK")
    print("=" * 65)

    for size in sizes:

        print("\nRunning benchmark:", f"{size:,}", "calls")

        result = benchmark.run_benchmark(size)

        results.append(result)

        performance = result["performance"]

        print("Completed:", result["benchmark"]["audited_calls"])
        print(
            "Throughput:",
            performance["throughput_calls_per_second"],
            "calls/sec",
        )
        print(
            "P95 latency:",
            performance["p95_latency_ms"],
            "ms",
        )
        print(
            "P99 latency:",
            performance["p99_latency_ms"],
            "ms",
        )
        print(
            "Peak traced memory:",
            result["memory"]["peak_traced_memory_mb"],
            "MB",
        )

    return {
        "metadata": {
            "benchmark_name": "Yubi Voice Safety",
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor(),
            "cpu_count": __import__("os").cpu_count(),
            "seed": seed,
        },
        "results": results,
    }


# --------------------------------------------------
# SAVE REPORT
# --------------------------------------------------

def save_benchmark_report(
    report: dict[str, Any],
    output_path: str = "benchmark_results.json",
) -> None:

    path = Path(output_path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open("w", encoding="utf-8") as file:

        json.dump(
            report,
            file,
            indent=4,
        )

    print("\nBenchmark report saved to:", path)


# --------------------------------------------------
# COMMAND LINE ENTRY POINT
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Yubi Voice Safety Performance Benchmark"
    )

    parser.add_argument(
        "--sizes",
        nargs="+",
        type=int,
        default=DEFAULT_SIZES,
        help="Dataset sizes to benchmark",
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    parser.add_argument(
        "--output",
        default="benchmark_results.json",
    )

    args = parser.parse_args()

    report = run_benchmark_suite(
        sizes=args.sizes,
        seed=args.seed,
    )

    save_benchmark_report(
        report,
        args.output,
    )

    print("\nBenchmark completed successfully.")


if __name__ == "__main__":
    main()
