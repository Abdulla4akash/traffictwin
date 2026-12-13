"""Check zero baselines and changes smaller than the standard display precision."""

from __future__ import annotations

from datetime import UTC, datetime

from traffictwin.metrics.comparison import (
    ComparisonDirection,
    ComparisonReport,
    ComparisonStatus,
    MetricComparison,
)
from traffictwin.ui.components.scenario_preview import comparison_table


def test_summary_distinguishes_small_changes_and_absolute_deltas_from_zero() -> None:
    report = ComparisonReport(
        baseline_context={},
        variation_context={},
        generated_at=datetime(2026, 1, 1, tzinfo=UTC),
        comparable_metrics=[
            MetricComparison(
                metric_key="task.completion.rate",
                baseline=0.75,
                variation=0.75001,
                absolute_delta=0.00001,
                status=ComparisonStatus.AVAILABLE,
                direction=ComparisonDirection.INCREASED,
                unit="ratio",
            ),
            MetricComparison(
                metric_key="infra.queue_length.max",
                baseline=0,
                variation=1,
                absolute_delta=1,
                relative_delta=None,
                status=ComparisonStatus.PARTIAL,
                direction=ComparisonDirection.INCREASED,
                unit="tasks",
            ),
            MetricComparison(
                metric_key="task.latency.p95_ms",
                baseline=0.04,
                variation=0.01,
                absolute_delta=-0.03,
                status=ComparisonStatus.AVAILABLE,
                direction=ComparisonDirection.DECREASED,
                unit="ms",
            ),
        ],
    )
    html = comparison_table(report, show_change=True)
    assert "+0.001 pp" in html
    assert "0 tasks" in html and "+1 task" in html
    assert "0.04 ms" in html and "0.01 ms" in html and "-0.03 ms" in html
    assert "Unavailable" in html
