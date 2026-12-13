"""Point-in-time example traces plus an accessible view of the library comparison."""

from __future__ import annotations

from html import escape
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

from traffictwin.demo.preview import EXAMPLE_TITLES, SIGNALS, trace_samples
from traffictwin.metrics.comparison import ComparisonReport, ComparisonStatus, MetricComparison
from traffictwin.metrics.results import MetricCollection, MetricStatus, MetricValue
from traffictwin.reporting.readout import format_measurement
from traffictwin.ui.labels import UiPage
from traffictwin.ui.navigation import activate_page
from traffictwin.ui.services.examples import ExamplePair, example_pair
from traffictwin.ui.services.models import ServiceError

_INDICATORS = {
    "task.completion.rate": "Task completion",
    "task.latency.p95_ms": "P95 task latency",
    "trip.duration.p95_s": "P95 trip time",
    "infra.queue_length.max": "Peak queue",
}


def _value(item: MetricComparison | None, side: str, source: MetricValue | None = None) -> str:
    if item is not None and item.status in {ComparisonStatus.AVAILABLE, ComparisonStatus.PARTIAL}:
        value = item.baseline if side == "baseline" else item.variation
        unit = item.unit
    elif source is not None and source.status is MetricStatus.AVAILABLE:
        # The other run can lack a measurement. Keep the observed side and its own unit.
        value, unit = source.value, source.unit
    else:
        return "Unavailable"
    return format_measurement(value, unit)


def comparison_table(
    report: ComparisonReport,
    *,
    show_change: bool = False,
    baseline: MetricCollection | None = None,
    variation: MetricCollection | None = None,
) -> str:
    """Show measurements independently. Only comparison outputs can supply a change."""

    metrics = {item.metric_key: item for item in report.comparable_metrics}
    sources = {
        "baseline": baseline.by_key() if baseline else {},
        "variation": variation.by_key() if variation else {},
    }
    rows: list[str] = []
    for key, label in _INDICATORS.items():
        cells: list[str] = []
        for side, source in sources.items():
            value = _value(metrics.get(key), side, source.get(key))
            detail = ""
            if key == "task.completion.rate" and value != "Unavailable":
                completed = _value(
                    metrics.get("task.completed.count"), side, source.get("task.completed.count")
                )
                generated = _value(
                    metrics.get("task.generated.count"), side, source.get("task.generated.count")
                )
                if "Unavailable" not in (completed, generated):
                    detail = f"<small>{escape(completed)} of {escape(generated)}</small>"
            cells.append(f"<td>{escape(value)}{detail}</td>")
        if show_change:
            metric = metrics.get(key)
            change = (
                format_measurement(metric.absolute_delta, metric.unit, change=True)
                if metric is not None
                else "Unavailable"
            )
            cells.append(f"<td>{escape(change)}</td>")
        rows.append(f'<tr><th scope="row">{label}</th>{"".join(cells)}</tr>')
    extra = '<th scope="col">Change</th>' if show_change else ""
    return (
        '<table class="tt-pair" aria-label="Comparison of available metrics">'
        '<thead><tr><th scope="col">Metric</th><th scope="col">Baseline</th>'
        f'<th scope="col">Variation</th>{extra}</tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _render_chart(pair: ExamplePair, signal: str, label: str) -> None:
    runs = [
        ("Baseline", pair.baseline, "#7388AD", "dot", "square"),
        (label, pair.variation, "#0A9280", "solid", "circle"),
    ]
    chart = go.Figure()
    for name, run, colour, dash, symbol in runs:
        points = trace_samples(run.validation.canonical, signal)
        if not any(value is not None for _, value in points):
            st.info(f"{signal} is unavailable for {name}. This view needs both runs.")
            return
        chart.add_trace(
            go.Scatter(
                name=name,
                mode="lines+markers",
                x=[t for t, _ in points],
                y=[value for _, value in points],
                line={"color": colour, "width": 2.8, "dash": dash},
                marker={"size": 6, "symbol": symbol},
                connectgaps=False,
                hovertemplate="%{y:.2f}<extra>%{fullData.name}</extra>",
            )
        )
    chart.update_layout(
        height=253,
        hovermode="x unified",
        margin={"t": 8, "r": 14, "b": 10, "l": 8},
        legend={"orientation": "h", "y": 1.14, "x": 0, "font": {"size": 12}},
        xaxis={"title": "Elapsed time (s)", "showgrid": False, "fixedrange": True},
        yaxis={"title": SIGNALS[signal], "fixedrange": True, "rangemode": "tozero"},
    )
    st.plotly_chart(chart, width="stretch", config={"displayModeBar": False}, key="tt_signal")


def _open_pair(pair: ExamplePair, destination: UiPage) -> None:
    """Change the working selection only when the user explicitly leaves the preview."""

    st.session_state["selected_baseline_run"] = str(pair.baseline.source_path)
    st.session_state["selected_variation_run"] = str(pair.variation.source_path)
    st.session_state["selected_bundle_path"] = str(pair.variation.source_path)
    if destination is UiPage.OPERATIONS:
        # An explicit handoff takes precedence over the last dataset used in Replay.
        st.session_state["replay_selected_bundle_path"] = str(pair.variation.source_path)
        st.session_state["replay_bundle_path"] = str(pair.variation.source_path)
    activate_page(destination)


def render_scenario_preview(workspace: Path) -> None:
    """Let a new user explore the sample pair before changing any workspace inputs."""

    with st.container(key="tt_preview", border=True):
        left, right = st.columns([1.35, 1], vertical_alignment="center")
        with left:
            st.markdown("**Baseline vs. variation**")
            st.caption("Synthetic examples · Select a scenario to compare with the baseline.")
        name = right.selectbox(
            "Example variation",
            list(EXAMPLE_TITLES),
            format_func=EXAMPLE_TITLES.__getitem__,
            label_visibility="collapsed",
            key="tt_example",
        )
        pair = example_pair(workspace, name)
        if isinstance(pair, ServiceError):
            st.warning(pair.message)
            return
        if pair.comparison.warnings:
            st.warning("\n".join(pair.comparison.warnings))
        plot, table = st.columns([1.14, 1], gap="medium")
        with plot:
            signal = st.segmented_control(
                "Trace",
                list(SIGNALS),
                default="RSU load",
                key="tt_trace",
                label_visibility="collapsed",
                width="stretch",
            )
            if signal is not None:
                _render_chart(pair, signal, EXAMPLE_TITLES[name])
            else:
                st.caption("Choose a trace to show samples for both runs.")
        with table:
            st.html(
                comparison_table(
                    pair.comparison,
                    baseline=pair.baseline.metrics,
                    variation=pair.variation.metrics,
                )
            )
            st.caption("P95 is the 95th percentile. Several inputs can change together.")
        with st.container(horizontal=True):
            for page, label, icon in (
                (UiPage.COMPARE, "Open comparison", "compare_arrows"),
                (UiPage.OPERATIONS, "Replay variation", "play_circle"),
                (UiPage.RUN_OVERVIEW, "Inspect variation", "data_usage"),
            ):
                st.button(
                    label,
                    key=f"tt_preview_{page.name}",
                    icon=f":material/{icon}:",
                    on_click=_open_pair,
                    args=(pair, page),
                    width="stretch",
                )
