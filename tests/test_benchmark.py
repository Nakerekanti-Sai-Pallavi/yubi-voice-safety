
import pytest

from src.voice_safety.benchmark import (
    PerformanceBenchmark,
    calculate_percentile,
    run_benchmark_suite,
    save_benchmark_report,
)


def test_percentile_calculation():
    values = [1, 2, 3, 4, 5]

    assert calculate_percentile(values, 50) == 3
    assert calculate_percentile(values, 95) == 5


def test_empty_percentile():
    assert calculate_percentile([], 95) == 0.0


def test_small_benchmark():
    benchmark = PerformanceBenchmark()

    result = benchmark.run_benchmark(
        count=10,
        warmup=2,
    )

    assert result["benchmark"]["audited_calls"] == 10
    assert result["benchmark"]["failed_calls"] == 0


def test_benchmark_statistics():
    benchmark = PerformanceBenchmark()

    result = benchmark.run_benchmark(
        count=20,
        warmup=0,
    )

    performance = result["performance"]

    assert performance["throughput_calls_per_second"] > 0
    assert performance["p50_latency_ms"] > 0
    assert performance["p95_latency_ms"] >= performance["p50_latency_ms"]
    assert performance["p99_latency_ms"] >= performance["p95_latency_ms"]


def test_audit_statistics():
    benchmark = PerformanceBenchmark()

    result = benchmark.run_benchmark(
        count=30,
        warmup=0,
    )

    stats = result["audit_statistics"]

    assert (
        stats["compliant"]
        + stats["violations_found"]
        + stats["needs_review"]
        == 30
    )


def test_benchmark_suite():
    report = run_benchmark_suite(
        sizes=[10, 20],
    )

    assert len(report["results"]) == 2
    assert report["metadata"]["seed"] == 42


def test_report_saving(tmp_path):
    report = {
        "metadata": {"test": True},
        "results": [],
    }

    output = tmp_path / "benchmark.json"

    save_benchmark_report(
        report,
        str(output),
    )

    assert output.exists()


def test_invalid_benchmark_size():
    benchmark = PerformanceBenchmark()

    with pytest.raises(ValueError):
        benchmark.run_benchmark(0)


def test_invalid_warmup():
    benchmark = PerformanceBenchmark()

    with pytest.raises(ValueError):
        benchmark.run_benchmark(10, warmup=-1)


def test_invalid_suite_sizes():
    with pytest.raises(ValueError):
        run_benchmark_suite(sizes=[10, 0])
