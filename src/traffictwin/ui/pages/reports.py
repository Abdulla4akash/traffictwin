"""Report Dashboard page."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, cast

import streamlit as st

from traffictwin.annotations import (
    AnalystAnnotationTargetKind,
    AnalystDecisionLabel,
)
from traffictwin.ui.components.cards import section_header
from traffictwin.ui.demo_workspace_service import resolve_effective_demo_paths
from traffictwin.ui.guided_runtime import complete_guided_action
from traffictwin.ui.labels import UiPage
from traffictwin.ui.navigation import render_page_header
from traffictwin.ui.services import (
    ReportEntry,
    ServiceError,
    append_analyst_annotation_for_ui,
    build_executive_summary_for_ui,
    compare_structured_reports_for_ui,
    generate_research_export_for_ui,
    list_analyst_annotations_for_ui,
    list_workspace_reports,
    regenerate_report_for_ui,
)
from traffictwin.ui.state import UiConfig


def render(config: UiConfig) -> None:
    """Render report inventory and deliberate report generation as peer views."""

    render_page_header(st.session_state.get("_active_ui_page", UiPage.REPORTS))
    st.info("Reports are deterministic exports. They are never regenerated automatically.")
    workspace, effective_registry = resolve_effective_demo_paths(config)
    reports = list_workspace_reports(workspace)
    default_bundle = (
        workspace / "bundles" / "baseline"
        if workspace is not None
        else Path("tests/fixtures/bundles/baseline_valid")
    )
    report_root = workspace / "reports" if workspace is not None else Path("reports")

    tab_inventory, tab_regenerate, tab_compare, tab_exports, tab_annotations = st.tabs(
        ["Inventory", "Regenerate", "Compare", "Exports", "Annotations"]
    )

    with tab_inventory:
        _render_inventory(reports)
    with tab_regenerate:
        _render_regenerate(workspace, default_bundle, effective_registry)
    with tab_compare:
        _render_structured_diff(report_root)
    with tab_exports:
        _render_executive_summary(report_root)
        st.divider()
        _render_latex_export(workspace, default_bundle)
    with tab_annotations:
        _render_annotations(config, effective_registry)


_REPORT_FORMATS = {"HTML": ".html", "PDF": ".pdf", "Markdown": ".md", "JSON": ".json"}


def _download_report(path: Path, *, key: str) -> None:
    try:
        if path.is_symlink() or path.parent.is_symlink():
            st.warning("Choose a local report file to download.")
            return
        data = path.read_bytes()
    except OSError:
        st.warning("This file is no longer readable. Refresh the report list.")
        return
    st.download_button(
        f"Download {path.name}",
        data=data,
        file_name=path.name,
        icon=":material/download:",
        key=key,
        on_click="ignore",
    )


def _render_inventory(reports: list[ReportEntry]) -> None:
    section_header("Available reports", "Choose a file to download the saved version.")
    if not reports:
        st.info("No reports here yet. Use Regenerate to create one from a run or comparison.")
        return
    search, formats = st.columns([2, 1])
    query = search.text_input("Search reports", placeholder="Filter by name, type or scenario")
    kind = formats.selectbox(
        "Filter by format", ["All formats", *sorted({r.format_label for r in reports})]
    )
    filtered = [
        report
        for report in reports
        if (kind == "All formats" or report.format_label == kind)
        and query.strip().casefold()
        in " ".join(
            [report.name, report.report_type, report.format_label, report.scenario_hint or ""]
        ).casefold()
    ]
    if not filtered:
        st.info("No matching reports. Clear the search or choose All formats.")
        return
    filtered.sort(key=lambda item: item.modified_at, reverse=True)
    st.dataframe(
        [
            {
                "File": report.name,
                "Type": report.report_type.capitalize(),
                "Format": report.format_label,
                "Size": f"{report.size_bytes:,} bytes",
                "Saved (UTC)": report.modified_at[:19].replace("T", " "),
            }
            for report in filtered
        ],
        hide_index=True,
        width="stretch",
    )
    names = {report.name: report for report in filtered}
    selected = st.selectbox("Report to download", list(names))
    _download_report(names[selected].path, key="report_download_saved")


def _render_regenerate(
    workspace: Path | None, default_bundle: Path, effective_registry: Path
) -> None:
    section_header("Regenerate report", "Choose a report and review the source files.")
    saved = st.session_state.pop("_tt_saved_report", None)
    if isinstance(saved, Path):
        st.success(f"Saved {saved.name}")
        _download_report(saved, key="report_download_generated")
    types, formats = st.columns(2)
    type_labels = {
        "run": "Single run",
        "compare": "Comparison",
        "diagnostics": "Diagnostics",
        "full": "Full report",
    }
    report_type = types.selectbox(
        "Report type", list(type_labels), format_func=type_labels.__getitem__
    )
    format_label = formats.selectbox("File format", list(_REPORT_FORMATS))
    suffix = _REPORT_FORMATS[format_label]
    if format_label == "JSON":
        st.caption("Use this structured file in Compare or Exports to inspect saved reports.")
    baseline = str(st.session_state.get("selected_baseline_run") or default_bundle)
    variation = str(
        st.session_state.get("selected_variation_run")
        or (
            workspace / "bundles" / "stressed_demand"
            if workspace
            else Path("tests/fixtures/bundles/variation_valid")
        )
    )
    default_primary = str(st.session_state.get("selected_bundle_path") or default_bundle)
    if report_type == "compare":
        default_primary = baseline
    elif report_type == "full":
        default_primary = variation
    primary = Path(st.text_input("Primary bundle path", value=default_primary))
    secondary_value = ""
    if report_type in {"compare", "full"}:
        st.caption(
            "The primary run is the baseline. Choose the variation below."
            if report_type == "compare"
            else "The primary run is the variation. Choose the baseline below."
        )
        secondary_value = st.text_input(
            "Secondary/baseline bundle path",
            value=variation if report_type == "compare" else baseline,
        )
    folder = workspace / "reports" if workspace is not None else Path("reports")
    default_output = folder / f"manual_{report_type}{suffix}"
    output = Path(st.text_input("Output report path", value=str(default_output)).strip())
    confirmed = False
    ready = bool(output.name and output.suffix.lower() == suffix)
    if not ready:
        st.warning(f"Use a {suffix} filename for this format.")
    elif output.is_symlink() or output.parent.is_symlink() or output.is_dir():
        st.warning("Choose a local file path instead of a directory or symbolic link.")
        ready = False
    elif output.exists():
        confirmed = st.checkbox(
            f"Replace the existing report {output.name}",
            key=f"report_replace_{output}_{output.stat().st_mtime_ns}",
        )
        ready = confirmed
    include_annotations = st.checkbox(
        "Include matching append-only analyst annotations",
        value=False,
        disabled=not effective_registry.is_file(),
        help=(
            "Annotations render in a separate non-computed section and never change report "
            "claims or findings."
        ),
    )
    if st.button("Regenerate Selected Report", disabled=not ready, type="primary"):
        generated = regenerate_report_for_ui(
            report_type,
            primary,
            output,
            secondary_path=Path(secondary_value) if secondary_value else None,
            annotation_registry_path=effective_registry if include_annotations else None,
            overwrite=confirmed,
        )
        if isinstance(generated, ServiceError):
            st.error(generated.message)
            st.code(generated.detail or "")
        elif not complete_guided_action(UiPage.REPORTS, "regenerate_report"):
            st.session_state["_tt_saved_report"] = generated
            st.rerun()


def _render_executive_summary(report_root: Path) -> None:
    section_header(
        "One-page executive summary (REP-04)",
        "Render a supervisor-facing A4 summary from one saved typed report JSON.",
    )
    st.info(
        "The summary selects existing typed claims by a published deterministic policy. Source "
        "mode, complete availability counts, every warning and limitation, and provenance links "
        "remain visible. PDF overflow is refused instead of deleting caveats."
    )
    executive_source = Path(
        st.text_input(
            "Executive summary source report JSON",
            value=str(report_root / "baseline_report.json"),
            key="reports_executive_source",
        )
    )
    if st.button("Generate One-page Executive Summary", key="reports_executive_generate"):
        executive_view = build_executive_summary_for_ui(executive_source)
        if isinstance(executive_view, ServiceError):
            st.error(executive_view.message)
            st.code(executive_view.detail or "")
        else:
            summary = executive_view.summary
            st.success(
                f"Executive summary ready · {summary.source_mode.value} · "
                f"fingerprint {summary.fingerprint()[:12]}"
            )
            availability = summary.availability
            availability_columns = st.columns(4)
            availability_columns[0].metric("Typed claims", availability.total_claims)
            availability_columns[1].metric("Available", availability.available_claims)
            availability_columns[2].metric("Unavailable", availability.unavailable_claims)
            availability_columns[3].metric("Beyond highlights", summary.omitted_claims)
            st.dataframe(
                [
                    {
                        "rank": item.rank,
                        "claim": item.label,
                        "status": item.status,
                        "availability": item.availability.value,
                        "value": item.display_value,
                        "provenance": item.provenance_reference_id,
                    }
                    for item in summary.highlights
                ],
                width="stretch",
                hide_index=True,
            )
            st.warning("\n\n".join(summary.warnings))
            with st.expander("Limitations and provenance links", expanded=True):
                for limitation in summary.limitations:
                    st.write(f"- {limitation}")
                for link in summary.provenance_links:
                    st.markdown(
                        f"- **{link.reference_id}** [{link.label}]({link.href}) "
                        f"`{link.fingerprint[:12]}`"
                    )
            download_columns = st.columns(4)
            download_columns[0].download_button(
                "Download Summary PDF",
                data=executive_view.pdf_payload,
                file_name="executive_summary.pdf",
                mime="application/pdf",
            )
            download_columns[1].download_button(
                "Download Summary HTML",
                data=executive_view.html_payload,
                file_name="executive_summary.html",
                mime="text/html",
            )
            download_columns[2].download_button(
                "Download Summary Markdown",
                data=executive_view.markdown_payload,
                file_name="executive_summary.md",
                mime="text/markdown",
            )
            download_columns[3].download_button(
                "Download Summary JSON",
                data=executive_view.json_payload,
                file_name="executive_summary.json",
                mime="application/json",
            )


def _render_structured_diff(report_root: Path) -> None:
    section_header(
        "Structured report diff (REP-03)",
        "Compare saved typed report JSON payloads before rendering; prose is never evidence.",
    )
    st.info(
        "The diff uses typed metric, rule, and comparison claim snapshots only. Narrative text, "
        "layout, timestamps, analyst annotations, and reproduction commands are excluded."
    )
    diff_baseline = Path(
        st.text_input(
            "Baseline structured report JSON",
            value=str(report_root / "baseline_report.json"),
            key="reports_diff_baseline",
        )
    )
    diff_variation = Path(
        st.text_input(
            "Variation structured report JSON",
            value=str(report_root / "variation_report.json"),
            key="reports_diff_variation",
        )
    )
    if st.button("Compare Structured Reports", key="reports_diff_compare"):
        diff_view = compare_structured_reports_for_ui(diff_baseline, diff_variation)
        if isinstance(diff_view, ServiceError):
            st.error(diff_view.message)
            st.code(diff_view.detail or "")
        else:
            diff_report = diff_view.report
            st.success(
                f"Structured diff status: {diff_report.status.value} · "
                f"fingerprint {diff_report.fingerprint()[:12]}"
            )
            st.dataframe(
                [
                    {
                        "section": section.section,
                        "classification": section.classification.value,
                        "typed_claims": len(section.claims),
                        "unavailable_reasons": ", ".join(
                            item.value for item in section.unavailable_reasons
                        ),
                    }
                    for section in diff_report.sections
                ],
                width="stretch",
                hide_index=True,
            )
            st.download_button(
                "Download Structured Diff JSON",
                data=diff_view.json_payload,
                file_name="structured_report_diff.json",
                mime="application/json",
            )
            st.download_button(
                "Download Structured Diff Markdown",
                data=diff_view.markdown_payload,
                file_name="structured_report_diff.md",
                mime="text/markdown",
            )


def _render_annotations(config: UiConfig, effective_registry: Path | None = None) -> None:
    section_header(
        "Analyst annotations (REP-02)",
        "Append notes or decisions to typed artifact references without rewriting evidence.",
    )
    st.info(
        "Analyst-authored history is structurally separate from computed findings. Entries are "
        "append-only: they cannot edit metrics, rules, provenance, fingerprints, or earlier notes."
    )
    annotation_kind = st.selectbox(
        "Annotation target type",
        [item.value for item in AnalystAnnotationTargetKind],
        index=1,
        key="reports_annotation_kind",
    )
    selected_run = st.session_state.get("selected_run_id")
    annotation_target_id = st.text_input(
        "Annotation target ID",
        value=str(selected_run or "run-baseline-001"),
        key="reports_annotation_target_id",
    )
    annotation_fingerprint = st.text_input(
        "Exact target fingerprint (optional)",
        value="",
        key="reports_annotation_fingerprint",
    )
    annotation_author = st.text_input(
        "Analyst author label",
        value="",
        key="reports_annotation_author",
    )
    annotation_decision = st.selectbox(
        "Analyst decision label",
        [item.value for item in AnalystDecisionLabel],
        key="reports_annotation_decision",
    )
    annotation_note = st.text_area(
        "Analyst note",
        value="",
        max_chars=4_000,
        key="reports_annotation_note",
    )
    if st.button("Append Analyst Annotation", key="reports_annotation_append"):
        registry_for_write = (
            effective_registry if effective_registry is not None else config.registry_path
        )
        appended = append_analyst_annotation_for_ui(
            registry_for_write,
            target_kind=annotation_kind,
            target_id=annotation_target_id,
            target_fingerprint=annotation_fingerprint or None,
            author_label=annotation_author,
            note=annotation_note,
            decision_label=annotation_decision,
        )
        if isinstance(appended, ServiceError):
            st.error(appended.message)
            st.code(appended.detail or "")
        else:
            st.success(f"Annotation #{appended.sequence} appended: {appended.annotation_id}")
    registry_for_read = (
        effective_registry if effective_registry is not None else config.registry_path
    )
    if registry_for_read.is_file() and annotation_target_id:
        history = list_analyst_annotations_for_ui(
            registry_for_read,
            target_kind=annotation_kind,
            target_id=annotation_target_id,
            target_fingerprint=annotation_fingerprint or None,
        )
        if isinstance(history, ServiceError):
            st.warning(history.message)
        elif history.annotations:
            st.caption(
                f"Append-only history · {len(history.annotations)} entries · "
                f"fingerprint {history.fingerprint()[:12]}"
            )
            st.dataframe(
                [
                    {
                        "sequence": item.sequence,
                        "created_at": item.created_at.isoformat(),
                        "author": item.author_label,
                        "decision_label": item.decision_label.value,
                        "note": item.note,
                        "target": item.target.key,
                        "annotation_id": item.annotation_id,
                    }
                    for item in history.annotations
                ],
                width="stretch",
                hide_index=True,
            )
        else:
            st.caption("No analyst-authored history for this exact target scope.")
    else:
        st.caption("The active registry will be created only when an annotation is appended.")


def _render_latex_export(workspace: Path | None, default_bundle: Path) -> None:
    section_header(
        "LaTeX research export (REP-01)",
        "Render escaped tables and deterministic SVG/PDF figures from existing typed results.",
    )
    st.caption(
        "This renderer does not calculate metrics, statistics, or diagnoses. Source mode and "
        "limitations remain visible in every artifact."
    )
    export_kind = cast(
        Literal["metrics", "comparison", "statistical_study", "rules"],
        st.selectbox(
            "Research artifact",
            ["metrics", "comparison", "statistical_study", "rules"],
            key="reports_latex_kind",
        ),
    )
    research_primary_default = default_bundle
    if export_kind == "statistical_study":
        research_primary_default = (
            workspace / "exports" / "statistical_study.json"
            if workspace is not None
            else Path("statistical_study.json")
        )
    research_output_root = workspace / "reports" if workspace is not None else Path("reports")
    if st.session_state.get("_reports_latex_defaults_kind") != export_kind:
        st.session_state["reports_latex_primary"] = str(research_primary_default)
        st.session_state["reports_latex_output"] = str(
            research_output_root / f"research_{export_kind}.tex"
        )
        st.session_state["_reports_latex_defaults_kind"] = export_kind
    research_primary = Path(
        st.text_input(
            "Research source path",
            key="reports_latex_primary",
        )
    )
    research_secondary: Path | None = None
    if export_kind == "comparison":
        comparison_default = (
            workspace / "bundles" / "stressed_demand"
            if workspace is not None
            else Path("tests/fixtures/bundles/variation_valid")
        )
        research_secondary = Path(
            st.text_input(
                "Comparison variation bundle",
                value=str(comparison_default),
                key="reports_latex_secondary",
            )
        )
    table_output = Path(
        st.text_input(
            "LaTeX table output",
            key="reports_latex_output",
        )
    )
    figure_format = st.selectbox(
        "Static figure",
        ["svg", "pdf", "none"],
        key="reports_latex_figure_format",
    )
    figure_output: Path | None = None
    if figure_format != "none":
        figure_signature = f"{export_kind}:{figure_format}"
        if st.session_state.get("_reports_latex_figure_signature") != figure_signature:
            st.session_state["reports_latex_figure_output"] = str(
                research_output_root / f"research_{export_kind}.{figure_format}"
            )
            st.session_state["_reports_latex_figure_signature"] = figure_signature
        figure_output = Path(
            st.text_input(
                "Figure output",
                key="reports_latex_figure_output",
            )
        )
    research_overwrite = st.checkbox(
        "Overwrite exact existing research-export files",
        value=False,
        key="reports_latex_overwrite",
    )
    if st.button("Generate LaTeX Research Export", key="reports_latex_generate"):
        receipt = generate_research_export_for_ui(
            export_kind,
            research_primary,
            table_output,
            secondary_path=research_secondary,
            figure_output_path=figure_output,
            overwrite=research_overwrite,
        )
        if isinstance(receipt, ServiceError):
            st.error(receipt.message)
            st.code(receipt.detail or "")
        else:
            st.success(f"Research export generated: {receipt.projection_fingerprint[:12]}")
            st.dataframe(
                [item.model_dump(mode="json") for item in receipt.files],
                width="stretch",
                hide_index=True,
            )
