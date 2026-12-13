"""Inspect the exact SUMO summary steps and tripinfo observations of a saved run."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from traffictwin.integration.sumo import SumoSummaryStep, SumoTripObservation, SumoTripStatus

_STATUS = {
    SumoTripStatus.COMPLETED: "Completed",
    SumoTripStatus.INCOMPLETE: "Incomplete",
    SumoTripStatus.UNDEPARTED: "Never departed",
}


def first_peak(steps: Sequence[SumoSummaryStep]) -> int | None:
    """Index of the first highest *reported* halting count, including a true zero."""

    return max(
        (i for i, step in enumerate(steps) if step.halting is not None),
        key=lambda i: steps[i].halting or 0,
        default=None,
    )


def chart_indices(size: int, selected: int, peak: int | None) -> list[int]:
    """Keep the selected and peak steps visible even for a long summary."""

    stride = max(1, (size + 3999) // 4000)
    indices = set(range(0, size, stride))
    indices.update((selected, size - 1))
    if peak is not None:
        indices.add(peak)
    return sorted(indices)


def network_figure(
    samples: Sequence[SumoSummaryStep], selected_time: float, *, sampled: bool
) -> go.Figure:
    """Align vehicle counts and mean speed without mixing scales or filling gaps."""

    speed = any(step.mean_speed_mps is not None for step in samples)
    chart = make_subplots(rows=2 if speed else 1, cols=1, shared_xaxes=True, vertical_spacing=0.12)
    for field, label, row, colour, dash in (
        ("running", "Running", 1, "#0A9985", "solid"),
        ("halting", "Halting", 1, "#DF8A36", "dash"),
        ("mean_speed_mps", "Mean speed", 2, "#7A82D5", "solid"),
    ):
        values = [getattr(step, field) for step in samples]
        if all(value is None for value in values):
            continue
        unit = " m/s" if row == 2 else ""
        # On a reduced overview, don't join points across omitted steps.
        chart.add_trace(
            go.Scatter(
                x=[step.time_s for step in samples],
                y=values,
                mode="markers" if sampled else "lines+markers" if len(samples) < 50 else "lines",
                marker={"size": 3 if len(samples) > 50 else 6, "color": colour},
                line={"color": colour, "width": 2, "dash": dash},
                name=label,
                connectgaps=False,
                hovertemplate=f"{label} %{{y}}{unit}<extra></extra>",
            ),
            row=row,
            col=1,
        )
    chart.add_vline(x=selected_time, line_color="#8B98AA", line_width=2, line_dash="dot")
    chart.update_yaxes(title_text="Vehicles", row=1, col=1, rangemode="tozero")
    if speed:
        chart.update_yaxes(title_text="Speed (m/s)", row=2, col=1, rangemode="tozero")
    chart.update_xaxes(title_text="Simulation time (s)", row=2 if speed else 1, col=1)
    chart.update_layout(
        height=360 if speed else 240,
        hovermode="x unified",
        legend={"orientation": "h", "y": 1.04, "yanchor": "bottom", "x": 0},
        margin={"l": 45, "r": 12, "t": 40, "b": 38},
    )
    return chart


def _select_step(key: str, step: int) -> None:
    st.session_state[key] = step


def render_network(steps: Sequence[SumoSummaryStep], source_id: str) -> None:
    """Keep the exact step picker independent of chart sampling and import controls."""

    if not steps:
        st.info("This run has no network summary steps.")
        return
    peak = first_peak(steps)
    selected = 0
    if len(steps) > 1:
        key = f"sumo_step_{source_id}"
        cursor, jumps = st.columns([3, 2], vertical_alignment="center")
        selected = cursor.slider("Summary step", 1, len(steps), key=key) - 1
        with jumps.container(horizontal=True, gap="small"):
            st.button("First", key="sumo_first", on_click=_select_step, args=(key, 1))
            if peak is not None:
                st.button(
                    "Peak halting",
                    key="sumo_peak",
                    help="First step with the highest recorded number of halting vehicles.",
                    on_click=_select_step,
                    args=(key, peak + 1),
                )
            st.button("Last", key="sumo_last", on_click=_select_step, args=(key, len(steps)))
    step = steps[selected]
    with st.container(key="tt_sumo_readout"):
        time, running, halting, speed = st.columns(4)
        time.metric("Simulation time", f"{step.time_s} s")
        running.metric("Running", step.running)
        halting.metric("Halting", step.halting if step.halting is not None else "Unavailable")
        speed.metric(
            "Mean speed",
            f"{step.mean_speed_mps} m/s" if step.mean_speed_mps is not None else "Unavailable",
        )
    if len(steps) > 1:
        indices = chart_indices(len(steps), selected, peak)
        sampled = len(indices) < len(steps)
        st.plotly_chart(
            network_figure([steps[i] for i in indices], step.time_s, sampled=sampled),
            key="sumo_network",
            width="stretch",
            config={"displayModeBar": False, "scrollZoom": False},
        )
        if sampled:
            st.caption(
                f"Overview of {len(indices):,} out of {len(steps):,} steps. "
                "The slider includes every original step."
            )
    st.caption(
        f"Summary record {step.source_record:,} · Running counts vehicles on the network at "
        "this moment. It does not measure traffic passing a point over time."
    )


def render_trips(trips: Sequence[SumoTripObservation], source_id: str) -> None:
    """Filter source records only. Summary metrics continue to describe the entire run."""

    if not trips:
        st.info("No tripinfo records are available for this run.")
        return
    counts = Counter(trip.status for trip in trips)
    choices: dict[str, SumoTripStatus | None] = {"All records": None}
    choices.update({label: status for status, label in _STATUS.items()})

    def with_count(name: str) -> str:
        status = choices[name]
        count = len(trips) if status is None else counts[status]
        return f"{name} ({count:,})"

    group, search = st.columns(2)
    label = group.selectbox(
        "Trip status",
        list(choices),
        format_func=with_count,
        key=f"sumo_status_{source_id}",
    )
    query = search.text_input("Find a vehicle", key=f"sumo_vehicle_{source_id}").strip().casefold()
    status = choices[label]
    matching = [
        trip
        for trip in trips
        if (status is None or trip.status is status) and query in trip.vehicle_id.casefold()
    ]
    if not matching:
        st.info("No trips match this selection. Change the status or clear the vehicle search.")
        return
    st.caption(
        f"{len(matching):,} of {len(trips):,} tripinfo records · Reported duration for an "
        "unfinished trip is elapsed time only. A dash marks a missing field."
    )
    # Limit browser traffic without hiding access to the rest of a large result set.
    page_size = 500
    if len(matching) > page_size:
        pages = (len(matching) + page_size - 1) // page_size
        page = st.number_input(f"Page of matching trips (1–{pages:,})", 1, pages, step=1)
        start = (page - 1) * page_size
        matching = matching[start : start + page_size]
    st.dataframe(
        [
            {
                "Record": trip.source_record,
                "Vehicle": trip.vehicle_id,
                "Status": _STATUS[trip.status],
                "Departure (s)": trip.departure_time_s,
                "Reported arrival (s)": trip.reported_arrival_time_s,
                "Reported duration (s)": trip.reported_duration_s,
                "Removal reason": trip.vaporized_reason,
            }
            for trip in matching
        ],
        hide_index=True,
        placeholder="—",
        width="stretch",
    )
