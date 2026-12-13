"""Deployment-safe artifacts for the standalone synthetic TrafficTwin product."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import BaseModel, ConfigDict, Field

from traffictwin.canonical.tables import CanonicalTables
from traffictwin.demo.preview import EXAMPLE_TITLES, SIGNALS, is_demo_scenario, trace_samples
from traffictwin.demo.workspace import workspace_status
from traffictwin.diagnostics.report import DiagnosticReport
from traffictwin.evidence.builder import build_evidence_pack
from traffictwin.ingestion.bundle import BundleValidationResult, validate_bundle
from traffictwin.metrics.comparison import ComparisonStatus, compare_metric_collections
from traffictwin.metrics.engine import compute_metrics_for_bundle
from traffictwin.metrics.results import MetricCollection, MetricStatus
from traffictwin.release.metadata import current_release_metadata
from traffictwin.reporting.builder import (
    build_comparison_report,
    build_diagnostics_report,
    build_full_report,
    build_run_report,
)
from traffictwin.reporting.html import report_to_html
from traffictwin.rules.engine import evaluate_rules
from traffictwin.synthetic.bundles import DETERMINISTIC_CREATED_AT, write_synthetic_bundle
from traffictwin.synthetic.scenarios import preset_config
from traffictwin.ui.state import active_incident_labels, replay_window_counts

Clock = Callable[[], datetime]
SITE_MARKER = "traffictwin_synthetic_static_site"


class StaticSiteArtifact(BaseModel):
    """One checksummed public synthetic-site artifact."""

    model_config = ConfigDict(extra="forbid")

    path: str
    sha256: str


class SyntheticStaticSiteManifest(BaseModel):
    """Manifest proving that a staged site contains synthetic outputs only."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    site_type: str = SITE_MARKER
    generated_at: datetime
    package_version: str
    synthetic: bool = True
    live_data: bool = False
    external_integration: bool = False
    licence_status: str
    scenarios: list[str]
    artifacts: list[StaticSiteArtifact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    def to_json(self) -> str:
        """Return finite, deterministic JSON."""

        return self.model_dump_json(indent=2)


def stage_synthetic_demo_site(
    workspace: str | Path,
    output: str | Path,
    *,
    overwrite: bool = False,
    clock: Clock | None = None,
) -> SyntheticStaticSiteManifest:
    """Stage an offline static site from existing standalone pipeline outputs."""

    workspace_path = Path(workspace)
    status = workspace_status(workspace_path)
    if not status.valid_workspace:
        raise ValueError(f"not a valid TrafficTwin demo workspace: {workspace_path}")
    target = Path(output)
    now = (clock or _fixed_clock)()
    scenario_ids = [
        "baseline",
        "stressed_demand",
        "under_offloading",
        "infrastructure_bottleneck",
        "mixed_fault",
        "partial_evidence",
    ]
    # Build only from known synthetic bytes. A workspace may also hold imports, notes
    # and user-created reports. None of those are eligible for the public demo.
    with TemporaryDirectory(prefix="tt-verified-") as tmp:
        verified = Path(tmp)
        baseline, base_bundle, base_metrics = _scenario_payload(
            workspace_path, verified, "baseline"
        )
        scenarios = [baseline]
        for scenario_id in scenario_ids[1:]:
            view, bundle, metrics = _scenario_payload(workspace_path, verified, scenario_id)
            pair = compare_metric_collections(
                base_metrics,
                metrics,
                baseline_seed=base_bundle.seed,
                variation_seed=bundle.seed,
                clock=_fixed_clock,
            )
            view["changes"] = pair.changed_seed_parameters
            view["warnings"] = pair.warnings
            view["deltas"] = {
                metric.metric_key: metric.absolute_delta
                for metric in pair.comparable_metrics
                if metric.status in {ComparisonStatus.AVAILABLE, ComparisonStatus.PARTIAL}
            }
            scenarios.append(view)
        reports = _reports(verified, now)
    pages = {"index.html": _site_document(scenarios).encode("utf-8")}
    pages.update({name: reports[name].encode("utf-8") for name in sorted(reports)})
    metadata = current_release_metadata()
    manifest = SyntheticStaticSiteManifest(
        generated_at=now,
        package_version=metadata.version,
        licence_status=metadata.licence_status,
        scenarios=scenario_ids,
        artifacts=[
            StaticSiteArtifact(path=name, sha256=hashlib.sha256(content).hexdigest())
            for name, content in pages.items()
        ],
        warnings=[
            "This site contains deterministic synthetic fixtures only.",
            "It is not live Manchester data or external VEC/SUMO validation.",
            "The repository licence has not yet been specified.",
        ],
    )
    pages["site-manifest.json"] = (manifest.to_json() + "\n").encode("utf-8")
    _publish(target, pages, overwrite=overwrite)
    return manifest


def _reports(workspace_path: Path, now: datetime) -> dict[str, str]:
    return {
        "baseline-report.html": report_to_html(
            build_run_report(workspace_path / "bundles" / "baseline", clock=lambda: now)
        ),
        "stressed-report.html": report_to_html(
            build_full_report(
                workspace_path / "bundles" / "stressed_demand",
                comparison_baseline=workspace_path / "bundles" / "baseline",
                clock=lambda: now,
            )
        ),
        "comparison.html": report_to_html(
            build_comparison_report(
                workspace_path / "bundles" / "baseline",
                workspace_path / "bundles" / "stressed_demand",
                clock=lambda: now,
            )
        ),
        "under-offloading-diagnostics.html": report_to_html(
            build_diagnostics_report(
                workspace_path / "bundles" / "under_offloading", clock=lambda: now
            )
        ),
        "infrastructure-bottleneck-diagnostics.html": report_to_html(
            build_diagnostics_report(
                workspace_path / "bundles" / "infrastructure_bottleneck",
                clock=lambda: now,
            )
        ),
    }


def _scenario_payload(
    workspace: Path, verified: Path, scenario_id: str
) -> tuple[dict[str, object], BundleValidationResult, MetricCollection]:
    expected = write_synthetic_bundle(
        preset_config(scenario_id), verified / "bundles" / scenario_id
    )
    source = workspace / "bundles" / scenario_id
    for item in expected.iterdir():
        original = source / item.name
        if not original.is_file() or original.is_symlink() or _sha256(original) != _sha256(item):
            raise ValueError(f"Expected the built-in synthetic example: {scenario_id}/{item.name}")
    bundle = validate_bundle(expected)
    if bundle.manifest is None or not is_demo_scenario(bundle, scenario_id):
        raise ValueError(f"Public demo requires a valid synthetic bundle: {scenario_id}")
    metrics = compute_metrics_for_bundle(bundle, clock=_fixed_clock)
    evidence = build_evidence_pack(bundle, metrics, clock=_fixed_clock)
    diagnostics = evaluate_rules(evidence, clock=_fixed_clock)
    exports = workspace / "exports"
    metric_export = exports / f"{scenario_id}_metrics.json"
    if json.loads(metric_export.read_bytes()) != metrics.model_dump(mode="json"):
        raise ValueError(f"Stale or modified {metric_export.name}. Prepare a fresh demo workspace.")
    diagnostic_export = exports / f"{scenario_id}_diagnostics.json"
    saved = DiagnosticReport.model_validate_json(diagnostic_export.read_bytes())
    # Evidence fingerprints include the original local path. Compare the bundle hash and
    # the displayed diagnostic fields so moving a workspace does not invalidate the demo.
    if (
        not saved.synthetic
        or saved.provenance.get("source_bundle_fingerprint") != bundle.fingerprint
        or saved.triggered_rule_ids != diagnostics.triggered_rule_ids
        or saved.insufficient_rule_ids != diagnostics.insufficient_rule_ids
    ):
        raise ValueError(f"Stale or modified {diagnostic_export.name}. Prepare a fresh demo.")
    selected_keys = [
        "task.generated.count",
        "task.completed.count",
        "task.latency.p95_ms",
        "task.completion.rate",
        "task.incomplete.rate",
        "task.offload.rate",
        "infra.utilisation.p95",
        "infra.queue_length.max",
        "trip.duration.p95_s",
        "traffic.speed.mean_mps",
    ]
    by_key = metrics.by_key()
    selected: list[dict[str, object]] = []
    for key in selected_keys:
        metric = by_key.get(key)
        if metric is None:
            continue
        value = metric.value if metric.status is MetricStatus.AVAILABLE else None
        if not isinstance(value, (int, float, str, bool, type(None))):
            value = None
        selected.append(
            {
                "key": key,
                "status": metric.status.value,
                "value": value,
                "unit": metric.unit,
                "reasons": [reason.value for reason in metric.reason_codes],
            }
        )
    payload: dict[str, object] = {
        "scenario_id": scenario_id,
        "name": EXAMPLE_TITLES.get(scenario_id, "Baseline"),
        "traces": {key: trace_samples(bundle.canonical, key) for key in SIGNALS},
        "frames": _vehicle_frames(bundle.canonical),
        "run_id": bundle.manifest.run.run_id,
        "algorithm": bundle.manifest.run.algorithm,
        "random_seed": bundle.manifest.run.random_seed,
        "fingerprint": bundle.fingerprint,
        "validation": bundle.report.status.value,
        "metrics": selected,
        "triggered_rules": diagnostics.triggered_rule_ids,
        "insufficient_rules": diagnostics.insufficient_rule_ids,
    }
    return payload, bundle, metrics


def _vehicle_frames(tables: CanonicalTables) -> list[dict[str, object]]:
    """Use only measured positions and the workbench's inclusive task windows."""

    by_time: dict[float, list[dict[str, object]]] = {}
    for row in tables.vehicles:
        if row.x is not None and row.y is not None:
            by_time.setdefault(row.timestamp_s, []).append(
                {
                    "id": row.vehicle_id,
                    "x": row.x,
                    "y": row.y,
                    "speed": row.speed_mps,
                    "lane": row.lane,
                }
            )
    frames: list[dict[str, object]] = []
    for time, vehicles in sorted(by_time.items()):
        counts = replay_window_counts(tables, time) if tables.tasks else None
        frames.append(
            {
                "time": time,
                "vehicles": vehicles,
                "incidents": active_incident_labels(tables, time),
                "arrivals": counts["task_arrivals"] if counts else None,
                "completions": counts["task_completions"] if counts else None,
            }
        )
    return frames


def _site_document(scenarios: list[dict[str, object]]) -> str:
    payload = (
        json.dumps(
            {"scenarios": scenarios, "signals": SIGNALS},
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
    )
    template = Path(__file__).with_name("demo.html").read_text(encoding="utf-8")
    return (
        template.replace(
            "__TRAFFICTWIN_STYLES__", Path(__file__).with_name("demo.css").read_text("utf-8")
        )
        .replace("__TRAFFICTWIN_SCRIPT__", Path(__file__).with_name("demo.js").read_text("utf-8"))
        .replace("__TRAFFICTWIN_DATA__", payload)
    )


def _publish(path: Path, pages: dict[str, bytes], *, overwrite: bool) -> None:
    """Validate the site before writing. Never clear or follow unrelated files."""

    if path.is_symlink():
        raise PermissionError("refusing to replace a symbolic link")
    if path.exists() and any(path.iterdir()):
        if not overwrite:
            raise FileExistsError(f"static-site directory is not empty: {path}")
        marker = path / "site-manifest.json"
        if not marker.is_file() or marker.is_symlink():
            raise PermissionError("refusing to replace an unmarked directory")
        raw = json.loads(marker.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or raw.get("site_type") != SITE_MARKER:
            raise PermissionError("refusing to replace a non-TrafficTwin static site")
        for child in path.iterdir():
            if child.name not in pages or child.is_symlink() or not child.is_file():
                raise PermissionError(f"unexpected file in static-site directory: {child.name}")
    path.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path) as tmp:
        for name, content in pages.items():
            (Path(tmp) / name).write_bytes(content)
        # Each file is replaced atomically. The new manifest is published last.
        for name in pages:
            (Path(tmp) / name).replace(path / name)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fixed_clock() -> datetime:
    return datetime.fromisoformat(DETERMINISTIC_CREATED_AT.replace("Z", "+00:00")).astimezone(UTC)
