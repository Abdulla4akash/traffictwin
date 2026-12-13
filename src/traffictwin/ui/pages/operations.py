"""Operations View in historical replay mode."""

from __future__ import annotations

from pathlib import Path
from time import monotonic
from typing import cast

import streamlit as st

from traffictwin.canonical.tables import CanonicalTables
from traffictwin.ui.charts import (
    active_incident_labels,
    corridor_figure,
    infrastructure_series,
    line_figure,
    source_series_figure,
    task_event_series,
    traffic_series,
)
from traffictwin.ui.components.badges import badge_markdown, badge_row
from traffictwin.ui.components.unavailable import render_unavailable_panel
from traffictwin.ui.labels import DataMode, recorded_samples
from traffictwin.ui.pages.helpers import (
    load_selected_analysis,
    render_source_caption,
    selected_bundle_path,
)
from traffictwin.ui.replay_timeline import ReplayTimeline
from traffictwin.ui.services import ReplayBundleChoice, list_replay_bundles_for_ui
from traffictwin.ui.state import (
    ReplayClockState,
    ReplayFilters,
    UiConfig,
    replay_filter_options,
    replay_window_counts,
)
from traffictwin.ui.tables import table_column_config

PLAYBACK_SPEEDS = [0.25, 0.5, 1.0, 2.0, 5.0]
FILTER_WIDGET_KEYS = (
    "replay_filter_vehicle",
    "replay_filter_rsu",
    "replay_filter_task_class",
    "replay_filter_incident",
)


def render(config: UiConfig | None = None) -> None:
    """Render a transport bar over recorded samples with optional scoped filters."""

    current_path = selected_bundle_path()
    replay_root = _replay_root(config, current_path)
    choices = list_replay_bundles_for_ui(replay_root, current_path=current_path)
    title, source = st.columns([1, 1], vertical_alignment="center")
    title.title("Traffic replay")
    if choices:
        with source:
            selected_path = _render_replay_bundle_selector(choices, current_path)
            _activate_replay_bundle(selected_path)
    analysis = load_selected_analysis()
    if analysis is None:
        return
    manifest = analysis.validation.manifest
    mode = (
        DataMode.SYNTHETIC
        if manifest and manifest.environment.name == "synthetic"
        else DataMode.IMPORTED
    )
    tables = analysis.validation.canonical
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        badge_row([DataMode.HISTORICAL_REPLAY.value, mode.value])
        st.caption("Recorded samples only · not live monitoring")
    with st.expander("Replay filters", icon=":material/tune:"):
        filters = _render_filters(tables)

    positions = ReplayTimeline.from_tables(tables, positions_only=True)
    events = ReplayTimeline.from_tables(tables, positions_only=False)
    if not events.timestamps:
        st.info("This run has no recorded timestamps to replay.")
        render_source_caption(analysis)
        return

    timeline = events
    if len(positions.timestamps) > 1 and positions.timestamps != events.timestamps:
        scope = st.segmented_control(
            "Time range",
            ["Vehicle samples", "All events"],
            default="Vehicle samples",
            help="All events includes trip arrivals and tasks outside the vehicle recording.",
            label_visibility="collapsed",
        )
        if scope == "Vehicle samples":
            timeline = positions
    stored = st.session_state.get("replay_clock", {})
    clock = timeline.restore(ReplayClockState.model_validate(stored))
    st.session_state["replay_clock"] = clock.model_dump(mode="json")
    # Navigation or an expensive filter change must not advance the cursor.
    st.session_state["_replay_tick"] = monotonic()

    def player() -> None:
        # Only the transport, figure and window need periodic updates. Validation,
        # the bundle catalogue and the full-run charts remain outside the timer.
        with st.container(key="tt_player", gap="small", border=True):
            _render_player(tables, timeline, filters, scheduled=clock.playing)

    st.fragment(player, run_every=0.6 if clock.playing else None)()
    _render_series(tables, filters)
    render_source_caption(analysis)


def _seek(key: str) -> None:
    clock = ReplayClockState.model_validate(st.session_state["replay_clock"])
    updated = clock.scrub(float(st.session_state[key])).pause()
    st.session_state["replay_clock"] = updated.model_dump(mode="json")


def _step_frame(timeline: ReplayTimeline, forward: bool) -> None:
    clock = ReplayClockState.model_validate(st.session_state["replay_clock"])
    updated = timeline.step(clock, forward=forward)
    st.session_state["replay_clock"] = updated.model_dump(mode="json")


def _render_player(
    tables: CanonicalTables, timeline: ReplayTimeline, filters: ReplayFilters, *, scheduled: bool
) -> None:
    clock = ReplayClockState.model_validate(st.session_state["replay_clock"])
    now = monotonic()
    clock = timeline.tick(clock, now - st.session_state["_replay_tick"])
    st.session_state["_replay_tick"] = now
    if timeline.rate:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            if clock.playing:
                if st.button("Pause", icon=":material/pause:", type="primary"):
                    clock = clock.pause()
            elif st.button("Play", icon=":material/play_arrow:", type="primary"):
                clock = (
                    clock.restart()
                    if clock.current_timestamp_s >= clock.max_timestamp_s
                    else clock.play()
                )
            st.button(
                "Step Back",
                on_click=_step_frame,
                args=(timeline, False),
                icon=":material/skip_previous:",
                disabled=clock.current_timestamp_s <= clock.min_timestamp_s,
            )
            st.button(
                "Step Forward",
                on_click=_step_frame,
                args=(timeline, True),
                icon=":material/skip_next:",
                disabled=clock.current_timestamp_s >= clock.max_timestamp_s,
            )
            if st.button("Restart", icon=":material/replay:"):
                clock = clock.restart()
            speed = st.selectbox(
                "Playback speed",
                PLAYBACK_SPEEDS,
                index=_speed_index(clock.playback_speed),
                format_func=lambda value: f"{value:g}×",
                width=96,
                label_visibility="collapsed",
            )
            clock = clock.model_copy(update={"playback_speed": speed})
            st.caption(f"1× = {timeline.rate:.3g} recorded seconds per second")
    st.session_state["replay_clock"] = clock.model_dump(mode="json")
    if scheduled != clock.playing:
        # Register or cancel the fragment's timer. It never runs while paused.
        st.rerun()

    if timeline.rate:
        cursor, track, jump = st.columns([1.3, 4, 1.25], vertical_alignment="center")
        cursor.metric("Current timestamp", f"{clock.current_timestamp_s:,.1f} s")
        for key in ("_replay_slider", "_replay_jump"):
            st.session_state[key] = clock.current_timestamp_s
        track.slider(
            "Timeline scrubber",
            min_value=clock.min_timestamp_s,
            max_value=clock.max_timestamp_s,
            step=min(0.001, timeline.rate),
            format="%.3f",
            key="_replay_slider",
            on_change=_seek,
            args=("_replay_slider",),
            label_visibility="collapsed",
        )
        jump.number_input(
            "Timestamp jump (s)",
            min_value=clock.min_timestamp_s,
            max_value=clock.max_timestamp_s,
            step=min(0.001, timeline.rate),
            format="%.3f",
            key="_replay_jump",
            on_change=_seek,
            args=("_replay_jump",),
        )
    else:
        st.metric("Current timestamp", f"{clock.current_timestamp_s:g} s")
        st.caption("Only one timestamp is available. You can inspect this frame and its records.")

    positions = [
        row.timestamp_s
        for row in tables.vehicles
        if row.x is not None
        and row.y is not None
        and (filters.vehicle_id is None or row.vehicle_id == filters.vehicle_id)
    ]
    active = active_incident_labels(tables, clock.current_timestamp_s, filters.incident_type)
    if active:
        # Native text wraps on a narrow screen and is available even if this
        # source has incident records but no corresponding spatial coordinates.
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.badge(
                "Active incident" if len(active) == 1 else "Active incidents",
                icon=":material/warning:",
                color="orange",
            )
            st.text(" · ".join(active))
    corridor = corridor_figure(
        tables,
        clock.current_timestamp_s,
        vehicle_id=filters.vehicle_id,
        incident_type=filters.incident_type,
        annotate_incidents=False,
    )
    if corridor is not None:
        latest = max(t for t in positions if t <= clock.current_timestamp_s)
        st.markdown(
            f"**Vehicle positions**  ·  Latest sample at {latest:g} s"
            + (
                "  ·  End of position recording"
                if clock.current_timestamp_s > max(positions)
                else ""
            )
        )
        st.plotly_chart(
            corridor,
            width="stretch",
            key="replay_positions",
            config={"displayModeBar": False, "scrollZoom": False},
        )
        st.caption(
            "Each dot shows the last recorded position. Hover for its time, speed and lane. "
            "The source axes scale independently. Locations are not geographic."
        )
    elif positions:
        st.info(f"The first position for this selection is recorded at {min(positions):g} s.")
    else:
        render_unavailable_panel(
            "Coordinate-plane replay unavailable",
            ["vehicle_state.csv with x and y fields"],
            ["EVIDENCE_VEHICLE_COORDINATES_UNAVAILABLE"],
        )

    counts = replay_window_counts(tables, clock.current_timestamp_s, filters=filters)
    st.markdown(f"**Current 60-second window**  ·  ending at {clock.current_timestamp_s:,.1f} s")
    metrics = [
        ("Task arrivals", "task_arrivals", bool(tables.tasks)),
        ("Task completions", "task_completions", bool(tables.tasks)),
        ("Traffic rows", "traffic_observations", bool(tables.traffic)),
        ("RSU rows", "infrastructure_observations", bool(tables.infrastructure)),
        ("Vehicle rows", "vehicle_observations", bool(tables.vehicles)),
        ("Incidents", "incidents", bool(tables.incidents)),
    ]
    columns = st.container(key="tt_counts").columns(len(metrics))
    for column, (label, name, available) in zip(columns, metrics, strict=True):
        column.metric(label, counts[name] if available else "—", border=True)
    if not all(available for _, _, available in metrics):
        st.caption("A dash means the source has no records for that stream.")


def _render_filters(tables: CanonicalTables) -> ReplayFilters:
    options = replay_filter_options(tables)
    stored_filters = st.session_state.get("replay_filters")
    filters = (
        ReplayFilters.model_validate(stored_filters)
        if isinstance(stored_filters, dict)
        else ReplayFilters()
    )
    vehicle_options = ["All", *options["vehicles"]]
    rsu_options = ["All", *options["rsus"]]
    task_class_options = ["All", *options["task_classes"]]
    incident_options = ["All", *options["incident_types"]]
    _initialise_filter_widget("replay_filter_vehicle", vehicle_options, filters.vehicle_id)
    _initialise_filter_widget("replay_filter_rsu", rsu_options, filters.rsu_id)
    _initialise_filter_widget("replay_filter_task_class", task_class_options, filters.task_class)
    _initialise_filter_widget("replay_filter_incident", incident_options, filters.incident_type)
    available = [
        f"{len(options[key])} {singular if len(options[key]) == 1 else plural}"
        for key, singular, plural in (
            ("vehicles", "vehicle", "vehicles"),
            ("rsus", "RSU", "RSUs"),
            ("task_classes", "task class", "task classes"),
            ("incident_types", "incident type", "incident types"),
        )
        if options[key]
    ]
    if available:
        st.caption(
            "Available filters · " + " · ".join(available) + ". "
            "Choose a value to filter the current-window counts and matching views below."
        )
    else:
        st.caption("No recorded fields are available for these filters.")
    st.button(
        "Reset filters",
        key="replay_filter_reset",
        on_click=_reset_filter_widgets,
    )
    vehicle = cast(str, st.session_state["replay_filter_vehicle"])
    st.markdown("**Vehicle**")
    vehicle_cols = st.columns([1, 3, 1, 1])
    vehicle_cols[0].button(
        "Previous",
        key="replay_filter_vehicle_previous",
        on_click=_step_vehicle_filter,
        args=(options["vehicles"], -1),
        disabled=not options["vehicles"],
        width="stretch",
    )
    vehicle_cols[1].selectbox(
        "Vehicle",
        vehicle_options,
        key="replay_filter_vehicle",
        label_visibility="collapsed",
        disabled=not options["vehicles"],
    )
    vehicle_cols[2].button(
        "Next",
        key="replay_filter_vehicle_next",
        on_click=_step_vehicle_filter,
        args=(options["vehicles"], 1),
        disabled=not options["vehicles"],
        width="stretch",
    )
    vehicle_cols[3].button(
        "Clear",
        key="replay_filter_vehicle_clear",
        on_click=_clear_vehicle_filter,
        disabled=vehicle == "All",
        width="stretch",
    )
    with st.expander("Choose a vehicle directly"):
        if options["vehicles"]:
            # Keep large imports searchable without creating a widget per vehicle.
            vehicle_grid = st.columns(5)
            for index, vehicle_id in enumerate(options["vehicles"][:20]):
                vehicle_grid[index % len(vehicle_grid)].button(
                    vehicle_id,
                    key=f"replay_filter_vehicle_choice_{index}",
                    on_click=_set_vehicle_filter,
                    args=(vehicle_id,),
                    type="primary" if vehicle_id == vehicle else "secondary",
                    width="stretch",
                )
        else:
            st.caption("No vehicle-state records are available in this bundle.")
    st.caption(
        "The selected vehicle filters vehicle rows, the corridor plane, task events, and replay "
        "counts. Search the full list or use the first 20 shortcuts. Clear restores all vehicles."
    )

    filter_cols = st.columns(3)
    rsu = filter_cols[0].selectbox(
        "RSU",
        rsu_options,
        key="replay_filter_rsu",
        help=(
            "Filter infrastructure counts and the RSU queue/utilisation chart."
            if options["rsus"]
            else "No infrastructure records are available in this bundle."
        ),
        disabled=not options["rsus"],
    )
    task_class = filter_cols[1].selectbox(
        "Task class",
        task_class_options,
        key="replay_filter_task_class",
        help=(
            "Filter task arrival/completion counts and the task-event chart."
            if options["task_classes"]
            else "No task records are available in this bundle."
        ),
        disabled=not options["task_classes"],
    )
    incident = filter_cols[2].selectbox(
        "Incident",
        incident_options,
        key="replay_filter_incident",
        help=(
            "Filter incident counts and active incident annotations."
            if options["incident_types"]
            else "This bundle contains no incident records, so All is the only valid value."
        ),
        disabled=not options["incident_types"],
    )
    filters = ReplayFilters(
        vehicle_id=None if vehicle == "All" else vehicle,
        rsu_id=None if rsu == "All" else rsu,
        task_class=None if task_class == "All" else task_class,
        incident_type=None if incident == "All" else incident,
    )
    st.session_state["replay_filters"] = filters.model_dump(mode="json")

    def _filter_badge(value: str | None) -> str:
        return badge_markdown(value) if value is not None else ":gray-badge[all]"

    st.markdown(
        f"**Active filters** — vehicle {_filter_badge(filters.vehicle_id)} · "
        f"RSU {_filter_badge(filters.rsu_id)} · "
        f"task class {_filter_badge(filters.task_class)} · "
        f"incident {_filter_badge(filters.incident_type)}"
    )

    return filters


def _render_series(tables: CanonicalTables, filters: ReplayFilters) -> None:
    st.subheader("Full run")
    traffic, infrastructure, tasks = st.tabs(["Traffic", "Infrastructure", "Tasks"])
    with traffic:
        _render_source_panels(
            traffic_series(tables),
            group="sensor_id",
            panels=[
                ("count", "Traffic count", "Vehicles"),
                ("average_speed_mps", "Average speed", "Metres per second"),
            ],
            missing=(
                "Traffic panel unavailable",
                "traffic_obs.csv",
                "EVIDENCE_TRAFFIC_UNAVAILABLE",
            ),
        )
    with infrastructure:
        _render_source_panels(
            infrastructure_series(tables, rsu_id=filters.rsu_id),
            group="rsu_id",
            panels=[
                ("queue_length", "Queue length", "Tasks"),
                ("utilisation_fraction", "Utilisation", "Fraction"),
            ],
            missing=("RSU panel unavailable", "infra_state.csv", "EVIDENCE_INFRA_UNAVAILABLE"),
        )
    with tasks:
        task_rows = task_event_series(
            tables, vehicle_id=filters.vehicle_id, task_class=filters.task_class
        )
        if task_rows:
            st.plotly_chart(
                line_figure(
                    task_rows,
                    x_key="timestamp_s",
                    y_keys=["arrivals", "completions"],
                    title=_task_chart_title(filters),
                    y_title="Tasks",
                ),
                width="stretch",
            )
        elif tables.tasks:
            st.caption("No task events match these filters.")
        else:
            render_unavailable_panel(
                "Task panel unavailable", ["tasks.csv"], ["EVIDENCE_TASKS_UNAVAILABLE"]
            )

    if tables.vehicles:
        with st.expander("Canonical vehicle-state rows", expanded=False):
            vehicle_records = [
                record
                for record in tables.vehicles
                if filters.vehicle_id is None or record.vehicle_id == filters.vehicle_id
            ]
            vehicle_rows = [record.model_dump(mode="json") for record in vehicle_records]
            st.caption(
                "Source vehicle-state rows for the selected vehicle filter. These are recorded "
                "replay coordinates, not live positions."
            )
            st.dataframe(
                vehicle_rows,
                width="stretch",
                hide_index=True,
                column_config=table_column_config(vehicle_rows, hide_machine_ids=False),
            )


def _render_source_panels(
    rows: list[dict[str, object]],
    *,
    group: str,
    panels: list[tuple[str, str, str]],
    missing: tuple[str, str, str],
) -> None:
    if not rows:
        render_unavailable_panel(missing[0], [missing[1]], [missing[2]])
        return
    for column, (measure, title, unit) in zip(st.columns(len(panels)), panels, strict=True):
        figure = source_series_figure(rows, group=group, measure=measure, title=title, unit=unit)
        if figure is None:
            column.caption(f"{title} is unavailable for this selection.")
        else:
            column.plotly_chart(figure, width="stretch")


def _speed_index(speed: float) -> int:
    if speed in PLAYBACK_SPEEDS:
        return PLAYBACK_SPEEDS.index(speed)
    return PLAYBACK_SPEEDS.index(1.0)


def _replay_root(config: UiConfig | None, current_path: Path) -> Path:
    """Choose the configured bundle catalogue when it contains the active bundle."""

    if config is None:
        return current_path.parent
    configured = config.default_fixture_path
    try:
        current_path.resolve().relative_to(configured.resolve())
    except ValueError:
        return current_path.parent
    return configured


def _render_replay_bundle_selector(
    choices: list[ReplayBundleChoice],
    current_path: Path,
) -> str:
    """Render an explicit bundle selector and prefer incident evidence in the demo."""

    options = [str(choice.path) for choice in choices]
    choice_by_path = {str(choice.path): choice for choice in choices}
    current = str(current_path)
    widget_value = st.session_state.get("replay_bundle_path")
    stored_value = st.session_state.get("replay_selected_bundle_path")
    if widget_value not in options:
        st.session_state["replay_bundle_path"] = (
            stored_value if stored_value in options else _preferred_replay_path(choices, current)
        )
    selected = st.selectbox(
        "Replay dataset",
        options,
        key="replay_bundle_path",
        format_func=lambda value: _replay_bundle_label(choice_by_path[value]),
        help=(
            "Choose which validated run bundle supplies the vehicle, RSU, task, and incident "
            "filter options. The synthetic stressed-demand demo includes incident evidence."
        ),
    )
    return cast(str, selected)


def _preferred_replay_path(
    choices: list[ReplayBundleChoice],
    current: str,
) -> str:
    """Prefer an incident-capable demo when the application opens on its baseline."""

    current_choice = next((choice for choice in choices if str(choice.path) == current), None)
    if (
        current_choice is not None
        and current_choice.path.name == "baseline"
        and not current_choice.path.parent.name.startswith("whatif-")
        and current_choice.incident_count == 0
    ):
        incident_choice = min(
            (choice for choice in choices if choice.incident_count > 0),
            key=lambda choice: choice.path.name != "stressed_demand",
            default=None,
        )
        if incident_choice is not None:
            return str(incident_choice.path)
    if current_choice is not None:
        return current
    incident_choice = next((choice for choice in choices if choice.incident_count > 0), None)
    return str((incident_choice or choices[0]).path)


def _replay_bundle_label(choice: ReplayBundleChoice) -> str:
    """Return a compact evidence summary for one replay bundle."""

    name = choice.path.name.replace("_", " ").title()
    if choice.path.name in {"baseline", "variation"} and choice.path.parent.name.startswith(
        "whatif-"
    ):
        pair_name = choice.path.parent.name.removeprefix("whatif-").rpartition("-")[0]
        if pair_name:
            name = f"{name} · {pair_name}"
    return f"{name} — {recorded_samples(choice.vehicle_count, choice.incident_count)}"


def _activate_replay_bundle(selected_path: str) -> None:
    """Switch replay evidence and reset state that belongs to the previous bundle."""

    previous = st.session_state.get("replay_active_bundle_path")
    st.session_state["selected_bundle_path"] = selected_path
    st.session_state["replay_selected_bundle_path"] = selected_path
    if previous == selected_path:
        return
    st.session_state["replay_active_bundle_path"] = selected_path
    st.session_state["replay_clock"] = ReplayClockState().model_dump(mode="json")
    _reset_filter_widgets()


def _initialise_filter_widget(
    key: str,
    options: list[str],
    selected: str | None,
) -> None:
    """Initialise or repair one stable replay-filter widget value."""

    current = st.session_state.get(key)
    if current in options:
        return
    st.session_state[key] = selected if selected in options else "All"


def _reset_filter_widgets() -> None:
    """Reset all replay-filter widgets before Streamlit reruns the page."""

    for key in FILTER_WIDGET_KEYS:
        st.session_state[key] = "All"
    st.session_state["replay_filters"] = ReplayFilters().model_dump(mode="json")


def _step_vehicle_filter(vehicle_ids: list[str], direction: int) -> None:
    """Move to an adjacent available vehicle using deterministic wraparound."""

    if not vehicle_ids:
        return
    current = st.session_state.get("replay_filter_vehicle", "All")
    if current not in vehicle_ids:
        next_index = 0 if direction >= 0 else len(vehicle_ids) - 1
    else:
        next_index = (vehicle_ids.index(current) + direction) % len(vehicle_ids)
    st.session_state["replay_filter_vehicle"] = vehicle_ids[next_index]


def _clear_vehicle_filter() -> None:
    """Return the dedicated vehicle control to its unfiltered state."""

    st.session_state["replay_filter_vehicle"] = "All"


def _set_vehicle_filter(vehicle_id: str) -> None:
    """Select one available vehicle from the direct button grid."""

    st.session_state["replay_filter_vehicle"] = vehicle_id


def _task_chart_title(filters: ReplayFilters) -> str:
    qualifiers = [value for value in (filters.vehicle_id, filters.task_class) if value]
    if not qualifiers:
        return "Task arrivals and completions over time"
    return f"Task arrivals and completions over time · {' · '.join(qualifiers)}"
