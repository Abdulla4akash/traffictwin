"""Read completed SUMO outputs or use the separate controlled synthetic preset."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from traffictwin.integration.sumo_execution import (
    SumoExecutionPreset,
    SumoWorkflowRequest,
    SumoWorkflowStatus,
    execute_and_import_sumo,
    list_imported_sumo_executions,
    preset_definition,
    sumo_runtime_status,
)
from traffictwin.metrics.results import MetricStatus
from traffictwin.resources import EXAMPLES
from traffictwin.ui.components.badges import badge_markdown, badge_row
from traffictwin.ui.components.cards import fingerprint_summary
from traffictwin.ui.components.validation import render_validation_report
from traffictwin.ui.labels import UiPage
from traffictwin.ui.navigation import render_page_header
from traffictwin.ui.services import (
    ServiceError,
    import_sumo_for_ui,
    validate_sumo_for_ui,
)
from traffictwin.ui.state import UiConfig
from traffictwin.ui.tables import table_column_config


def one_click_sumo_ready(output_dir: str, registry_path: str, confirmed: bool) -> bool:
    """Return whether the one-click action may be enabled; runtime gating is separate."""

    return bool(output_dir.strip()) and bool(registry_path.strip()) and confirmed


def _controlled_run_section(registry: Path) -> None:
    st.caption(
        "This optional action runs one built-in synthetic network in the foreground. "
        "It validates and imports the new XML files when the run finishes. "
        "Custom networks and extra command-line flags are unsupported."
    )
    preset_value = st.selectbox(
        "Closed execution preset",
        [item.value for item in SumoExecutionPreset],
        key="sumo_oneclick_preset",
    )
    preset = SumoExecutionPreset(preset_value)
    definition = preset_definition(preset)
    runtime = sumo_runtime_status()
    with st.container(border=True):
        runtime_badge = (
            badge_markdown("available") if runtime.supported else badge_markdown("unavailable")
        )
        st.markdown(
            f"{runtime_badge} **SUMO runtime** — version {runtime.version or 'unavailable'}"
        )
        st.markdown(
            f"**Simulated window:** {definition.begin_s}–{definition.end_s} s · "
            f"**Vehicles (request property):** {definition.vehicle_count} · "
            f"**Seed:** {definition.random_seed}"
        )
    st.caption(definition.description)
    if not runtime.supported:
        st.info(f"Controlled execution is unavailable: {runtime.reason}")
        st.caption("You can still explore or import completed outputs below.")
    output_dir = st.text_input(
        "New output directory (must not exist)",
        key="sumo_oneclick_output_dir",
    )
    confirmed = st.checkbox(
        "I understand this runs the synthetic smoke scenario locally in the foreground "
        "and that results are synthetic evidence only.",
        key="sumo_oneclick_confirm",
    )
    ready = runtime.supported and one_click_sumo_ready(output_dir, str(registry), confirmed)
    if st.button(
        "Validate, Run and Import",
        type="primary",
        disabled=not ready,
        key="sumo_oneclick_execute",
    ):
        try:
            workflow = SumoWorkflowRequest(
                preset=preset,
                output_dir=output_dir,
                registry_path=str(registry),
            )
        except ValueError as exc:
            st.error(str(exc))
            return
        monitor = st.status("Current process: preflight, execution, validation, import")
        receipt = execute_and_import_sumo(workflow)
        st.session_state["sumo_oneclick_receipt"] = receipt
        if receipt.status is SumoWorkflowStatus.COMPLETED_IMPORTED:
            monitor.update(label="Current process: completed and imported", state="complete")
        else:
            monitor.update(label=f"Current process: {receipt.status.value}", state="error")
    receipt = st.session_state.get("sumo_oneclick_receipt")
    if receipt is None:
        return
    st.markdown(f"**Workflow:** {badge_markdown(receipt.status.value)}")
    stage_rows = [
        {"stage": item.stage.value, "state": item.state.value, "detail": item.detail}
        for item in receipt.stages
    ]
    st.dataframe(
        stage_rows,
        hide_index=True,
        width="stretch",
        column_config=table_column_config(stage_rows),
    )
    if receipt.status is SumoWorkflowStatus.COMPLETED_IMPORTED and receipt.import_outcome:
        outcome = receipt.import_outcome
        st.success(
            ("Idempotent re-import of " if outcome.idempotent else "Imported ")
            + f"registry run `{outcome.run_id}`."
        )
        st.markdown(
            f"**Inputs verified unchanged:** "
            f"{'yes' if receipt.inputs_verified_unchanged else 'no'} · "
            f"**Metrics stored:** {'yes' if outcome.metrics_stored else 'no'}"
        )
        st.caption(
            f"Receipt `{fingerprint_summary(receipt.receipt_fingerprint)}` · "
            f"Output `{fingerprint_summary(receipt.output_fingerprint)}` · "
            f"Import record `{fingerprint_summary(receipt.import_record_stable_fingerprint)}`"
        )
        with st.expander("Advanced: full execution receipt identifiers"):
            st.code(
                f"receipt_fingerprint: {receipt.receipt_fingerprint}\n"
                f"output_fingerprint: {receipt.output_fingerprint}\n"
                f"import_record_stable_fingerprint: "
                f"{receipt.import_record_stable_fingerprint}",
                language=None,
            )
        output_rows = [item.model_dump(mode="json") for item in receipt.outputs]
        st.dataframe(
            output_rows,
            hide_index=True,
            width="stretch",
            column_config=table_column_config(output_rows, hide_machine_ids=False),
        )
        st.caption(
            "Synthetic evidence only: not Manchester traffic, not Randy/VEC evidence, and "
            "not real-world validation. Inspect the imported run below or through this "
            "page's import view and Run Overview using the registry run id."
        )
    else:
        for finding in receipt.findings:
            st.error(finding)
        st.caption(
            "Nothing was imported. Failed, timed-out, cancelled, malformed, or "
            "input-mutating executions never create registry records."
        )


def _imported_records_section(registry: Path) -> None:
    with st.expander("Imported controlled SUMO execution records"):
        summaries = list_imported_sumo_executions(registry)
        if not summaries:
            st.caption(
                "No controlled SUMO executions are registered in this registry yet. "
                "Records persist here across Streamlit restarts."
            )
            return
        summary_rows = [item.model_dump(mode="json") for item in summaries]
        st.dataframe(
            summary_rows,
            hide_index=True,
            width="stretch",
            column_config=table_column_config(summary_rows, hide_machine_ids=False),
        )
        st.caption(
            "Each record is a synthetic controlled execution imported through the existing "
            "SUMO adapter; open its result directory in the import view above for the full "
            "typed receipt and import record."
        )


def render(config: UiConfig) -> None:
    """Render SUMO result validation, summary replay, metrics, and import controls."""

    render_page_header(UiPage.SUMO_IMPORT)
    st.caption(
        "Inspect completed SUMO 1.27 tripinfo and summary XML with their checksums. "
        "Reading a results folder requires no SUMO installation."
    )
    fixture = EXAMPLES / "sumo"
    current = str(st.session_state.get("sumo_source_path", fixture))
    with st.expander(
        "Choose a results folder and registry",
        expanded=current != str(fixture),
        icon=":material/folder_open:",
    ):
        raw_source = st.text_input("SUMO result directory", value=current).strip()
        st.caption("Choose a folder with sumo-source.yaml, tripinfo.xml and summary.xml.")
        registry = Path(
            st.text_input(
                "Registry path",
                value=str(st.session_state.get("active_registry_path", config.registry_path)),
            )
        )
    if not raw_source:
        st.info("Choose a SUMO results folder to continue.")
        return
    source = Path(raw_source)
    st.session_state["sumo_source_path"] = str(source)
    st.session_state["active_registry_path"] = str(registry)
    with st.expander("Run the controlled SUMO example", icon=":material/play_circle:"):
        _controlled_run_section(registry)
    with st.expander("Previously imported SUMO runs", icon=":material/history:"):
        _imported_records_section(registry)
    st.subheader("Completed SUMO outputs")
    if source == fixture:
        st.caption(
            "Bundled synthetic example · Eclipse SUMO square, version 1.27.1, seed 42. "
            "The XML retains the original licence notices."
        )
    if not source.is_dir():
        st.error(f"SUMO result directory does not exist: {source}")
        return

    analysis = validate_sumo_for_ui(source, config.metric_engine_config)
    if isinstance(analysis, ServiceError):
        st.error(analysis.message)
        if analysis.detail:
            st.code(analysis.detail)
        return
    result = analysis.validation
    badge_row(
        [
            result.report.status.value.upper().replace("_", " "),
            "SUMO XML",
            "COMPLETED OUTPUTS",
            "SYNTHETIC" if result.manifest and result.manifest.source.synthetic else "IMPORTED",
        ]
    )
    counts = st.columns(4, border=True)
    counts[0].metric("Tripinfo records", len(result.trip_observations))
    counts[1].metric("Canonical trips", len(result.canonical.trips))
    completed_metric = (
        analysis.metrics.by_key()["trip.completed.count"] if analysis.metrics is not None else None
    )
    with counts[2]:
        if completed_metric is not None and completed_metric.status is MetricStatus.AVAILABLE:
            st.metric("Completed trips", completed_metric.value)
        else:
            with st.container(border=True):
                st.caption("Completed trips")
                st.markdown(badge_markdown("unavailable"))
    counts[3].metric("Summary steps", len(result.summary_steps))

    if result.trip_observations:
        st.caption(
            "Canonical trips include vehicles that departed. Completion counts only "
            "trips with a recorded arrival. Check Validation for exclusions and warnings."
        )
    summary, checks, provenance = st.tabs(["Network and trips", "Validation", "Source and files"])
    with checks:
        render_validation_report(result.report)
    with provenance:
        if result.manifest is not None:
            manifest = result.manifest
            with st.container(border=True):
                st.markdown(
                    f"**Scenario:** {manifest.source.scenario_id} · "
                    f"**SUMO version:** {manifest.source.sumo_version} · "
                    f"**Licence:** {manifest.source.licence_spdx}"
                )
                st.markdown(
                    f"**Retrieved:** {manifest.source.retrieval_date.isoformat()} · "
                    f"**Redistribution allowed:** "
                    f"{'yes' if manifest.source.redistribution_allowed else 'no'}"
                )
                st.markdown(
                    f"{badge_markdown('unavailable')} launch arbitrary networks "
                    f"{badge_markdown('unavailable')} FCD mapping"
                )
            with st.expander("Advanced: source contract identifiers"):
                st.code(
                    f"bundle_id: {manifest.bundle.bundle_id}\n"
                    f"run_id: {manifest.run.run_id}\n"
                    f"scenario_url: {manifest.source.scenario_url}",
                    language=None,
                )
        st.subheader("Preserved raw evidence")
        raw_file_rows = [item.model_dump(mode="json") for item in result.raw_files]
        st.dataframe(
            raw_file_rows,
            hide_index=True,
            width="stretch",
            column_config=table_column_config(raw_file_rows, hide_machine_ids=False),
        )
    with summary:
        if not result.report.may_import:
            st.warning("This folder cannot be imported. Review the Validation tab.")
        if not result.summary_steps and analysis.metrics is None:
            st.info("No summary or trip metrics are available.")
        if result.summary_steps:
            st.subheader("SUMO network summary")
            st.caption(
                "These are source-specific simulation snapshots. Running is occupancy, not an "
                "interval traffic count."
            )
            stride = max(1, (len(result.summary_steps) + 999) // 1000)
            samples = list(result.summary_steps[::stride])
            if samples[-1] != result.summary_steps[-1]:
                samples.append(result.summary_steps[-1])
            if stride > 1:
                st.caption(
                    f"Showing {len(samples):,} of {len(result.summary_steps):,} steps. "
                    "The source files and metrics retain the full data."
                )
            chart_rows = [
                {
                    "time_s": step.time_s,
                    "running": step.running,
                    "halting": step.halting,
                    "mean_speed_mps": step.mean_speed_mps,
                }
                for step in samples
            ]
            st.line_chart(chart_rows, x="time_s", y=["running", "halting"])
            st.line_chart(chart_rows, x="time_s", y="mean_speed_mps")

        if analysis.metrics is not None:
            st.subheader("Trip metrics")
            keys = (
                "trip.records.count",
                "trip.completed.count",
                "trip.incomplete.count",
                "trip.completion.rate",
                "trip.duration.mean_s",
                "trip.duration.p95_s",
            )
            by_key = analysis.metrics.by_key()
            metric_table_rows = [
                {
                    "metric_key": key,
                    "status": by_key[key].status.value,
                    "value": (
                        by_key[key].value if by_key[key].status is MetricStatus.AVAILABLE else None
                    ),
                    "unit": by_key[key].unit,
                }
                for key in keys
            ]
            st.dataframe(
                metric_table_rows,
                hide_index=True,
                width="stretch",
                column_config=table_column_config(metric_table_rows),
            )
    if result.report.may_import and st.button("Import SUMO Results", type="primary"):
        imported = import_sumo_for_ui(
            source,
            registry,
            analysis,
            config.metric_engine_config,
        )
        if isinstance(imported, ServiceError):
            st.error(imported.message)
            if imported.detail:
                st.code(imported.detail)
        else:
            st.success(
                f"{imported.message} Registry run `{imported.run_id}` "
                f"({'idempotent re-import' if imported.idempotent else 'newly created'}; "
                f"metrics {'stored' if imported.metrics_stored else 'not stored'})."
            )
