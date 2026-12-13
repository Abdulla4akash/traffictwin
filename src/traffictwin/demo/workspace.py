"""Reproducible standalone demo workspace management."""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
from contextlib import closing, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import yaml

from traffictwin.config.seed_io import dump_seed
from traffictwin.diagnostics.report import DiagnosticReport
from traffictwin.domain.enums import ExperimentStatus
from traffictwin.domain.experiment import Experiment
from traffictwin.evidence.builder import build_evidence_pack
from traffictwin.evidence.pack import EvidencePack
from traffictwin.experiments.equivalence_testing import (
    EquivalenceMarginBasis,
    EquivalenceStudyConfig,
    equivalence_study_to_csv,
    equivalence_study_to_markdown,
    evaluate_equivalence_study,
)
from traffictwin.experiments.n_way_ranking import (
    NWayRankingConfig,
    evaluate_n_way_ranking,
    n_way_ranking_to_csv,
    n_way_ranking_to_markdown,
)
from traffictwin.experiments.portfolio import (
    default_synthetic_portfolio_rules,
    evaluate_portfolio,
    evaluate_portfolio_study,
)
from traffictwin.experiments.power_analysis import (
    PairedVarianceBasis,
    PowerAnalysisConfig,
    TargetEffectBasis,
    evaluate_power_analysis,
    power_analysis_to_csv,
    power_analysis_to_markdown,
)
from traffictwin.experiments.regression_gate import (
    GoldenApprovalStatus,
    RegressionToleranceSpec,
    build_regression_golden_contract,
    evaluate_regression_gate,
    regression_gate_to_csv,
    regression_gate_to_markdown,
)
from traffictwin.experiments.winner_map import build_winner_map
from traffictwin.ingestion.bundle import import_bundle, validate_bundle
from traffictwin.metrics.comparison import compare_metric_collections
from traffictwin.metrics.engine import compute_metrics_for_bundle
from traffictwin.metrics.results import MetricCollection, MetricStatus, MetricValue
from traffictwin.provenance.completeness import provenance_completeness_report_to_csv
from traffictwin.provenance.differences import (
    build_difference_contribution_report,
    difference_contribution_report_to_csv,
)
from traffictwin.provenance.graph_export import (
    build_provenance_graph_view,
    provenance_graph_to_dot,
    provenance_graph_to_graphml,
)
from traffictwin.provenance.query import (
    build_provenance_context,
    get_comparison_provenance_completeness,
    get_metric_provenance,
    get_report_provenance_completeness,
    get_rule_provenance,
)
from traffictwin.provenance.serialization import trace_to_json
from traffictwin.reporting.builder import (
    build_comparison_report,
    build_diagnostics_report,
    build_full_report,
    build_run_report,
)
from traffictwin.reporting.html import report_to_html
from traffictwin.reporting.markdown import report_to_markdown
from traffictwin.rules.engine import evaluate_rules
from traffictwin.storage.registry import DuplicateIdentifierError, Registry, RegistryConflictError
from traffictwin.synthetic.bundles import DETERMINISTIC_CREATED_AT, write_synthetic_bundle
from traffictwin.synthetic.experiments import (
    PORTFOLIO_DEVELOPMENT_PRESETS,
    PORTFOLIO_HELD_OUT_PRESETS,
    PORTFOLIO_STUDY_EXPERIMENT_ID,
    build_r3_evidence_pack_from_bundles,
    generate_synthetic_portfolio_study,
    generate_trivial_multi_algorithm_experiment,
)
from traffictwin.synthetic.generator import generate_run_data
from traffictwin.synthetic.scenarios import default_workspace_configs, preset_config

DEFAULT_DEMO_WORKSPACE_PATH = Path(".traffictwin-demo")
WORKSPACE_SCHEMA_VERSION = "1.0"
WORKSPACE_KIND = "traffictwin_standalone_demo"


@dataclass(frozen=True)
class WorkspaceInitialiseResult:
    """Result from creating a standalone demo workspace."""

    path: Path
    registry_path: Path
    bundle_count: int
    imported_run_count: int
    report_count: int
    manifest_path: Path


@dataclass(frozen=True)
class WorkspaceStatus:
    """Summary of a standalone demo workspace."""

    path: Path
    exists: bool
    valid_workspace: bool
    registry_path: Path
    scenario_count: int
    imported_run_count: int
    report_count: int
    diagnostics_status: str
    comparison_count: int
    messages: list[str]


def initialise_workspace(
    path: str | Path, *, force: bool = False, starter: bool = False
) -> WorkspaceInitialiseResult:
    """Create a deterministic demo. The starter omits the multi-policy studies."""

    workspace = Path(path)
    _ensure_safe_workspace_path(workspace)
    previous: Path | None = None
    if workspace.exists() and any(workspace.iterdir()):
        if not force:
            raise FileExistsError(f"workspace already exists and is not empty: {workspace}")
        if not (workspace / "workspace.yaml").is_file():
            raise PermissionError(
                "Refusing to replace an unmarked directory. Choose an empty directory."
            )
        _read_workspace_manifest(workspace)
        previous = _backup_folder(workspace) / "previous"
        try:
            workspace.rename(previous)
        except OSError:
            previous.parent.rmdir()
            raise

    # Registry records and evidence files bind the actual paths. Create these at
    # the final location and keep the original directory intact until success.
    owned = False
    recovery: Path | None = None
    try:
        if previous is not None or not workspace.exists():
            workspace.mkdir(mode=0o700, parents=True)
            owned = True
        result = _populate_workspace(workspace, starter=starter)
    except (Exception, KeyboardInterrupt) as exc:
        if owned:
            # Quarantine incomplete output, including any files another program
            # might have added. A second start can safely use the original name.
            recovery = previous.parent if previous is not None else _backup_folder(workspace)
            try:
                workspace.rename(recovery / "incomplete")
            except OSError as failure:
                location = f" Previous workspace: {previous}." if previous else ""
                raise OSError(
                    f"Could not move incomplete output at {workspace}.{location}"
                ) from failure
        if previous is not None:
            try:
                previous.rename(workspace)
            except OSError as failure:
                raise OSError(f"Previous workspace preserved at {previous}") from failure
        if recovery is not None and not isinstance(exc, KeyboardInterrupt):
            raise ValueError(
                f"{exc} Incomplete output is in {recovery / 'incomplete'}. "
                + ("The previous workspace was restored." if previous else "You can retry.")
            ) from exc
        raise
    if previous is not None:
        shutil.rmtree(previous)
        previous.parent.rmdir()
    return result


def _backup_folder(workspace: Path) -> Path:
    return Path(tempfile.mkdtemp(prefix=f".{workspace.name}-tt-recovery-", dir=workspace.parent))


def _populate_workspace(workspace: Path, *, starter: bool) -> WorkspaceInitialiseResult:
    _create_workspace_dirs(workspace)

    registry_path = workspace / "registry.sqlite"
    registry = Registry(registry_path)
    registry.initialize()
    _register_experiments(registry, starter=starter)

    bundle_paths: list[Path] = []
    for config in default_workspace_configs():
        bundle_path = write_synthetic_bundle(
            config,
            workspace / "bundles" / config.scenario_id,
            overwrite=True,
        )
        bundle_paths.append(bundle_path)
        (workspace / "seeds" / f"{config.scenario_id}.yaml").write_text(
            (bundle_path / "seed.yaml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

    if starter:
        imported_count = _import_demo_bundles(workspace, registry, bundle_paths)
    else:
        imported_count = _prepare_full_demo(workspace, registry, bundle_paths)
    if imported_count != len(bundle_paths):
        raise ValueError("Some synthetic runs could not be registered.")
    _write_comparison_outputs(workspace)
    report_count = _write_report_outputs(workspace)
    manifest_path = _write_workspace_manifest(workspace, bundle_paths, starter=starter)
    return WorkspaceInitialiseResult(
        path=workspace,
        registry_path=registry_path,
        bundle_count=len(bundle_paths),
        imported_run_count=imported_count,
        report_count=report_count,
        manifest_path=manifest_path,
    )


def _import_demo_bundles(workspace: Path, registry: Registry, bundle_paths: list[Path]) -> int:
    """Use the same validation, metric and provenance pipeline for both demo sizes."""

    registry_path = workspace / "registry.sqlite"
    imported_count = 0
    for bundle_path in bundle_paths:
        result = validate_bundle(bundle_path)
        if result.seed is not None:
            with suppress(DuplicateIdentifierError):
                registry.add_seed(result.seed)
        if result.report.may_import:
            try:
                import_result = import_bundle(bundle_path, registry_path)
            except RegistryConflictError:
                import_result = None
            if import_result is not None and (import_result.created or import_result.idempotent):
                imported_count += 1
            metrics = compute_metrics_for_bundle(result, clock=_fixed_clock)
            evidence = build_evidence_pack(result, metrics, clock=_fixed_clock)
            diagnostics = evaluate_rules(evidence, clock=_fixed_clock)
            _store_pipeline_outputs(
                workspace,
                bundle_path,
                metrics,
                evidence,
                diagnostics,
                registry,
            )

    return imported_count


def _prepare_full_demo(workspace: Path, registry: Registry, bundle_paths: list[Path]) -> int:
    """Add the historical multi-policy fixtures and their study outputs."""

    r3_paths = generate_trivial_multi_algorithm_experiment(
        workspace / "bundles" / "trivial_multi_algorithm",
        overwrite=True,
    )
    bundle_paths.extend(r3_paths)
    r3_base_seed = generate_run_data(preset_config("trivial_multi_algorithm")).seed
    with suppress(DuplicateIdentifierError):
        registry.add_seed(r3_base_seed)
    (workspace / "seeds" / "trivial_multi_algorithm.yaml").write_text(
        dump_seed(r3_base_seed),
        encoding="utf-8",
    )

    portfolio_fixture = generate_synthetic_portfolio_study(
        workspace / "bundles" / "portfolio_study",
        overwrite=True,
    )
    bundle_paths.extend(portfolio_fixture.bundle_paths)
    for seed in portfolio_fixture.base_seeds.values():
        with suppress(DuplicateIdentifierError):
            registry.add_seed(seed)
        (workspace / "seeds" / f"{seed.seed_id}.yaml").write_text(
            dump_seed(seed),
            encoding="utf-8",
        )

    imported_count = _import_demo_bundles(workspace, registry, bundle_paths)
    r3_pack = build_r3_evidence_pack_from_bundles(r3_paths, clock=_fixed_clock)
    r3_report = evaluate_rules(r3_pack, clock=_fixed_clock)
    registry.store_experiment_evidence_pack(
        pack_id=r3_pack.pack_id,
        experiment_id="exp-standalone-trivial",
        source_fingerprint=r3_pack.source_bundle_fingerprint,
        payload_json=r3_pack.to_json(),
    )
    (workspace / "exports" / "trivial_multi_algorithm_evidence.json").write_text(
        r3_pack.to_json(),
        encoding="utf-8",
    )
    (workspace / "exports" / "trivial_multi_algorithm_diagnostics.json").write_text(
        r3_report.to_json(),
        encoding="utf-8",
    )
    trivial_collections = [
        collection
        for payload in registry.list_metric_collection_json()
        if (collection := MetricCollection.model_validate_json(payload)).results
        and collection.results[0].experiment_id == "exp-standalone-trivial"
    ]
    trivial_seeds = registry.list_seeds()
    aliases = {seed.seed_id: seed.parent_seed_id or seed.seed_id for seed in trivial_seeds}
    winner_map = build_winner_map(
        trivial_collections,
        seed_aliases=aliases,
        clock=_fixed_clock,
    )
    portfolio = evaluate_portfolio(
        winner_map,
        {r3_base_seed.seed_id: r3_base_seed},
        default_synthetic_portfolio_rules(),
        clock=_fixed_clock,
    )
    (workspace / "exports" / "trivial_multi_algorithm_winner_map.json").write_text(
        winner_map.to_json(),
        encoding="utf-8",
    )
    n_way_ranking = evaluate_n_way_ranking(
        trivial_collections,
        NWayRankingConfig(
            experiment_id="exp-standalone-trivial",
            seed_ids=[r3_base_seed.seed_id],
            algorithms=[
                "synthetic-always-local",
                "synthetic-selective",
                "synthetic-balanced",
            ],
            metric_key="task.completion.rate",
            expected_random_seeds=[1, 2, 3],
        ),
        seed_aliases=aliases,
        clock=_fixed_clock,
    )
    (workspace / "exports" / "trivial_n_way_ranking.json").write_text(
        n_way_ranking.to_json(),
        encoding="utf-8",
    )
    (workspace / "exports" / "trivial_n_way_ranking.md").write_text(
        n_way_ranking_to_markdown(n_way_ranking),
        encoding="utf-8",
    )
    (workspace / "exports" / "trivial_n_way_ranking_audit.csv").write_text(
        n_way_ranking_to_csv(n_way_ranking),
        encoding="utf-8",
    )
    _write_synthetic_equivalence_demo(workspace)
    _write_synthetic_regression_demo(workspace, trivial_collections[0])
    _write_synthetic_power_demo(workspace)
    (workspace / "exports" / "synthetic_portfolio_evaluation.json").write_text(
        portfolio.to_json(),
        encoding="utf-8",
    )
    portfolio_collections = [
        collection
        for payload in registry.list_metric_collection_json()
        if (collection := MetricCollection.model_validate_json(payload)).results
        and collection.results[0].experiment_id == PORTFOLIO_STUDY_EXPERIMENT_ID
    ]
    portfolio_seeds = registry.list_seeds()
    portfolio_aliases = {
        seed.seed_id: seed.parent_seed_id or seed.seed_id for seed in portfolio_seeds
    }
    portfolio_winner_map = build_winner_map(
        portfolio_collections,
        seed_aliases=portfolio_aliases,
        clock=_fixed_clock,
    )
    portfolio_study = evaluate_portfolio_study(
        portfolio_winner_map,
        portfolio_fixture.base_seeds,
        default_synthetic_portfolio_rules(),
        development_seed_ids=portfolio_fixture.development_seed_ids,
        held_out_seed_ids=portfolio_fixture.held_out_seed_ids,
        clock=_fixed_clock,
    )
    (workspace / "exports" / "synthetic_portfolio_study_winner_map.json").write_text(
        portfolio_winner_map.to_json(),
        encoding="utf-8",
    )
    (workspace / "exports" / "synthetic_portfolio_held_out_study.json").write_text(
        portfolio_study.to_json(),
        encoding="utf-8",
    )

    return imported_count


def reset_workspace(path: str | Path, *, yes: bool = False) -> WorkspaceInitialiseResult:
    """Reset a marked standalone demo workspace."""

    workspace = Path(path)
    if not yes:
        msg = "reset requires explicit confirmation"
        raise PermissionError(msg)
    _ensure_safe_workspace_path(workspace)
    manifest = _read_workspace_manifest(workspace)
    return initialise_workspace(workspace, force=True, starter=manifest.get("profile") == "starter")


def workspace_status(path: str | Path) -> WorkspaceStatus:
    """Inspect a standalone demo workspace."""

    workspace = Path(path)
    registry_path = workspace / "registry.sqlite"
    messages: list[str] = []
    valid = False
    scenario_count = 0
    comparison_count = 0
    report_count = 0
    diagnostics_status = "missing"
    imported_run_count = 0
    if not workspace.exists():
        messages.append("workspace does not exist")
    else:
        try:
            manifest = _read_workspace_manifest(workspace)
            scenarios = manifest["scenarios"]
            comparisons = manifest.get("comparisons", [])
            scenario_count = len(scenarios) if isinstance(scenarios, list) else 0
            comparison_count = len(comparisons) if isinstance(comparisons, list) else 0
            diagnostics_status = "prepared" if (workspace / "exports").is_dir() else "missing"
            reports = workspace / "reports"
            if reports.is_dir() and not reports.is_symlink():
                report_count = sum(
                    1
                    for entry in reports.iterdir()
                    if entry.is_file()
                    and not entry.is_symlink()
                    and entry.suffix.lower() in {".md", ".html", ".pdf", ".json", ".tex", ".svg"}
                )
            if registry_path.is_symlink():
                messages.append("registry.sqlite must be a local file")
            elif not registry_path.is_file():
                messages.append("registry.sqlite is missing")
            else:
                # Registry.inspect() also initializes/migrates the file. A status
                # probe must leave both demo and unrelated databases untouched.
                uri = registry_path.resolve().as_uri() + "?mode=ro"
                with closing(sqlite3.connect(uri, uri=True)) as connection:
                    imported_run_count = int(
                        connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
                    )
                if imported_run_count < scenario_count:
                    messages.append("Some demo runs are missing from registry.sqlite")
            for relative in _demo_bundle_paths(scenarios):
                if issue := _check_example_files(workspace, relative):
                    messages.append(issue)
            valid = not messages
        except (OSError, ValueError) as exc:
            messages.append(str(exc))
        except sqlite3.Error:
            messages.append("Cannot read the demo registry.sqlite")
    return WorkspaceStatus(
        path=workspace,
        exists=workspace.exists(),
        valid_workspace=valid,
        registry_path=registry_path,
        scenario_count=scenario_count,
        imported_run_count=imported_run_count,
        report_count=report_count,
        diagnostics_status=diagnostics_status,
        comparison_count=comparison_count,
        messages=messages,
    )


def _create_workspace_dirs(workspace: Path) -> None:
    for name in ("seeds", "bundles", "reports", "exports", "logs"):
        (workspace / name).mkdir(parents=True, exist_ok=True)


def _write_synthetic_equivalence_demo(workspace: Path) -> None:
    """Write an explicitly synthetic STA-03 method fixture and its reconciled exports."""

    differences = [-0.01, 0.0, 0.01, 0.005, -0.005]
    collections: list[MetricCollection] = []
    for random_seed, difference in enumerate(differences, start=1):
        for seed_id, value in (
            ("seed-equivalence-baseline", 0.8),
            ("seed-equivalence-variation", 0.8 + difference),
        ):
            run_id = f"run-equivalence-{seed_id}-{random_seed}"
            metric = MetricValue(
                metric_key="task.completion.rate",
                status=MetricStatus.AVAILABLE,
                value=value,
                unit="fraction",
                scope="run",
                implementation_version="1.0",
                run_id=run_id,
                experiment_id="exp-synthetic-equivalence-method-demo",
                seed_id=seed_id,
                algorithm="synthetic-equivalence-fixture",
                checkpoint=None,
                random_seed=random_seed,
                synthetic=True,
                environment="traffictwin-synthetic-equivalence-fixture",
                environment_version="1.0",
                computed_at=_fixed_clock(),
            )
            collections.append(
                MetricCollection(
                    run_id=run_id,
                    metric_version="1.0",
                    results=[metric],
                    unavailable_count=0,
                    partial_count=0,
                    generated_at=_fixed_clock(),
                    input_fingerprint=f"synthetic-equivalence-input-{seed_id}-{random_seed}",
                )
            )
    study = evaluate_equivalence_study(
        collections,
        EquivalenceStudyConfig(
            experiment_id="exp-synthetic-equivalence-method-demo",
            baseline_seed_id="seed-equivalence-baseline",
            variation_seed_id="seed-equivalence-variation",
            algorithm="synthetic-equivalence-fixture",
            metric_key="task.completion.rate",
            equivalence_margin=0.05,
            margin_basis=EquivalenceMarginBasis.PROVISIONAL_DESIGN,
            margin_justification="Explicit synthetic method-demo margin; not externally validated",
            expected_random_seeds=[1, 2, 3, 4, 5],
        ),
        clock=_fixed_clock,
    )
    export_dir = workspace / "exports"
    (export_dir / "synthetic_equivalence_study.json").write_text(
        study.to_json(),
        encoding="utf-8",
    )
    (export_dir / "synthetic_equivalence_study.md").write_text(
        equivalence_study_to_markdown(study),
        encoding="utf-8",
    )
    (export_dir / "synthetic_equivalence_study_audit.csv").write_text(
        equivalence_study_to_csv(study),
        encoding="utf-8",
    )


def _write_synthetic_regression_demo(
    workspace: Path,
    subject: MetricCollection,
) -> None:
    """Write an explicitly synthetic approved golden and passing STA-04 gate."""

    golden = build_regression_golden_contract(
        subject,
        contract_id="synthetic-demo-completion-regression",
        contract_version="1.0.0",
        description="Approved exact-source synthetic demo completion regression",
        tolerances=[
            RegressionToleranceSpec(
                selector="task.completion.rate",
                absolute_tolerance=0.0,
                relative_tolerance=0.0,
            )
        ],
        approval_status=GoldenApprovalStatus.APPROVED,
        approved_by="traffictwin-synthetic-demo-owner",
        approval_note="Approved only for the labelled deterministic synthetic demo fixture",
    )
    report = evaluate_regression_gate(subject, golden, clock=_fixed_clock)
    export_dir = workspace / "exports"
    (export_dir / "synthetic_regression_golden.json").write_text(
        golden.to_json(),
        encoding="utf-8",
    )
    (export_dir / "synthetic_regression_gate.json").write_text(
        report.to_json(),
        encoding="utf-8",
    )
    (export_dir / "synthetic_regression_gate.md").write_text(
        regression_gate_to_markdown(report),
        encoding="utf-8",
    )
    (export_dir / "synthetic_regression_gate.csv").write_text(
        regression_gate_to_csv(report),
        encoding="utf-8",
    )


def _write_synthetic_power_demo(workspace: Path) -> None:
    """Write an explicitly synthetic prospective STA-05 planning artifact."""

    analysis = evaluate_power_analysis(
        PowerAnalysisConfig(
            metric_key="task.completion.rate",
            unit="ratio",
            target_effect=0.05,
            paired_difference_variance=0.0025,
            target_effect_basis=TargetEffectBasis.SYNTHETIC,
            target_effect_justification=(
                "Explicit synthetic target for prospective method demonstration"
            ),
            variance_basis=PairedVarianceBasis.SYNTHETIC,
            variance_justification=(
                "Explicit synthetic variance for prospective method demonstration"
            ),
            synthetic=True,
        ),
        clock=_fixed_clock,
    )
    export_dir = workspace / "exports"
    (export_dir / "synthetic_power_analysis.json").write_text(
        analysis.to_json(),
        encoding="utf-8",
    )
    (export_dir / "synthetic_power_analysis.md").write_text(
        power_analysis_to_markdown(analysis),
        encoding="utf-8",
    )
    (export_dir / "synthetic_power_analysis.csv").write_text(
        power_analysis_to_csv(analysis),
        encoding="utf-8",
    )


def _register_experiments(registry: Registry, *, starter: bool = False) -> None:
    for experiment in (
        Experiment(
            experiment_id="exp-standalone-demo",
            research_question="How does the standalone synthetic baseline change under stress?",
            hypothesis=(
                "Synthetic stressed scenarios should expose lower completion or longer trips."
            ),
            baseline_seed_id="seed-baseline",
            variation_seed_ids=[
                "seed-stressed_demand",
                "seed-under_offloading",
                "seed-infrastructure_bottleneck",
                "seed-mixed_fault",
                "seed-partial_evidence",
                "seed-s5_stadium_event_siting",
                "seed-s6_road_clearing_corridor",
            ],
            algorithms=[
                "synthetic-balanced",
                "synthetic-low-offload",
                "synthetic-selective",
            ],
            common_random_seed_set=[7],
            planned_replicates=1,
            status=ExperimentStatus.COMPLETED,
            created_at=_fixed_clock(),
            updated_at=_fixed_clock(),
        ),
        Experiment(
            experiment_id="exp-standalone-trivial",
            research_question="Can low-pressure synthetic cases exercise R3 readiness?",
            hypothesis=None,
            baseline_seed_id="seed-trivial_multi_algorithm",
            variation_seed_ids=[],
            algorithms=[
                "synthetic-always-local",
                "synthetic-selective",
                "synthetic-balanced",
            ],
            common_random_seed_set=[1, 2, 3],
            planned_replicates=3,
            status=ExperimentStatus.COMPLETED,
            created_at=_fixed_clock(),
            updated_at=_fixed_clock(),
        ),
        Experiment(
            experiment_id=PORTFOLIO_STUDY_EXPERIMENT_ID,
            research_question=(
                "How does a fixed transparent synthetic selector compare on held-out seed families?"
            ),
            hypothesis=(
                "The fixed selector may reduce descriptive regret relative to at least one "
                "fixed constituent."
            ),
            baseline_seed_id=f"seed-{PORTFOLIO_DEVELOPMENT_PRESETS[0]}",
            variation_seed_ids=[
                f"seed-{name}"
                for name in [
                    *PORTFOLIO_DEVELOPMENT_PRESETS[1:],
                    *PORTFOLIO_HELD_OUT_PRESETS,
                ]
            ],
            algorithms=[
                "synthetic-always-local",
                "synthetic-selective",
                "synthetic-balanced",
            ],
            common_random_seed_set=[1],
            planned_replicates=1,
            status=ExperimentStatus.COMPLETED,
            created_at=_fixed_clock(),
            updated_at=_fixed_clock(),
        ),
    ):
        with suppress(DuplicateIdentifierError):
            registry.add_experiment(experiment)
        if starter:
            # Only the single-run demo experiment has been prepared in this workspace.
            return


def _store_pipeline_outputs(
    workspace: Path,
    bundle_path: Path,
    metrics: MetricCollection,
    evidence: EvidencePack,
    diagnostics: DiagnosticReport,
    registry: Registry,
) -> None:
    stem = bundle_path.name
    (workspace / "exports" / f"{stem}_metrics.json").write_text(
        metrics.model_dump_json(indent=2),
        encoding="utf-8",
    )
    evidence_json = evidence.to_json()
    (workspace / "exports" / f"{stem}_evidence.json").write_text(evidence_json, encoding="utf-8")
    (workspace / "exports" / f"{stem}_diagnostics.json").write_text(
        diagnostics.to_json(),
        encoding="utf-8",
    )
    registry.store_metric_collection(
        run_id=metrics.run_id,
        metric_version=metrics.metric_version,
        source_fingerprint=metrics.input_fingerprint,
        payload_json=metrics.model_dump_json(),
    )
    registry.store_evidence_pack(
        pack_id=evidence.pack_id,
        run_id=metrics.run_id,
        source_fingerprint=metrics.input_fingerprint,
        payload_json=evidence_json,
    )
    if stem in {"baseline", "under_offloading", "infrastructure_bottleneck"}:
        context = build_provenance_context(bundle_path, clock=_fixed_clock)
        metric_trace = get_metric_provenance(
            context,
            "task.completion.rate",
            clock=_fixed_clock,
        )
        (workspace / "exports" / f"{stem}_completion_provenance.json").write_text(
            trace_to_json(metric_trace),
            encoding="utf-8",
        )
        graph_view = build_provenance_graph_view(metric_trace)
        (workspace / "exports" / f"{stem}_completion_provenance.dot").write_text(
            provenance_graph_to_dot(graph_view),
            encoding="utf-8",
        )
        (workspace / "exports" / f"{stem}_completion_provenance.graphml").write_text(
            provenance_graph_to_graphml(graph_view),
            encoding="utf-8",
        )
        completeness = get_report_provenance_completeness(context, clock=_fixed_clock)
        (workspace / "exports" / f"{stem}_provenance_completeness.json").write_text(
            completeness.to_json(),
            encoding="utf-8",
        )
        (workspace / "exports" / f"{stem}_provenance_completeness.csv").write_text(
            provenance_completeness_report_to_csv(completeness),
            encoding="utf-8",
        )
    if stem in {"under_offloading", "infrastructure_bottleneck"}:
        context = build_provenance_context(bundle_path, clock=_fixed_clock)
        rule_id = "R1" if stem == "under_offloading" else "R2"
        rule_trace = get_rule_provenance(context, rule_id, clock=_fixed_clock)
        (workspace / "exports" / f"{stem}_{rule_id}_provenance.json").write_text(
            trace_to_json(rule_trace),
            encoding="utf-8",
        )


def _write_comparison_outputs(workspace: Path) -> None:
    pairs = [
        ("baseline", "stressed_demand"),
        ("baseline", "under_offloading"),
        ("baseline", "infrastructure_bottleneck"),
    ]
    comparisons: list[dict[str, str]] = []
    for baseline, variation in pairs:
        base_result = validate_bundle(workspace / "bundles" / baseline)
        variation_result = validate_bundle(workspace / "bundles" / variation)
        if not base_result.report.may_import or not variation_result.report.may_import:
            continue
        baseline_metrics = compute_metrics_for_bundle(base_result, clock=_fixed_clock)
        variation_metrics = compute_metrics_for_bundle(variation_result, clock=_fixed_clock)
        report = compare_metric_collections(
            baseline_metrics,
            variation_metrics,
            baseline_seed=base_result.seed,
            variation_seed=variation_result.seed,
            clock=_fixed_clock,
        )
        filename = f"compare_{baseline}_vs_{variation}.json"
        (workspace / "exports" / filename).write_text(report.to_json(), encoding="utf-8")
        entry = {"baseline": baseline, "variation": variation, "file": filename}
        if baseline == "baseline" and variation == "stressed_demand":
            difference = build_difference_contribution_report(
                base_result,
                baseline_metrics,
                variation_result,
                variation_metrics,
                "task.completion.rate",
            )
            difference_json = "compare_baseline_vs_stressed_demand_difference_provenance.json"
            difference_csv = "compare_baseline_vs_stressed_demand_difference_provenance.csv"
            (workspace / "exports" / difference_json).write_text(
                difference.to_json(),
                encoding="utf-8",
            )
            (workspace / "exports" / difference_csv).write_text(
                difference_contribution_report_to_csv(difference),
                encoding="utf-8",
            )
            entry["difference_provenance_json"] = difference_json
            entry["difference_provenance_csv"] = difference_csv
            completeness = get_comparison_provenance_completeness(
                build_provenance_context(workspace / "bundles" / baseline, clock=_fixed_clock),
                build_provenance_context(workspace / "bundles" / variation, clock=_fixed_clock),
                clock=_fixed_clock,
            )
            completeness_json = "compare_baseline_vs_stressed_demand_provenance_completeness.json"
            completeness_csv = "compare_baseline_vs_stressed_demand_provenance_completeness.csv"
            (workspace / "exports" / completeness_json).write_text(
                completeness.to_json(),
                encoding="utf-8",
            )
            (workspace / "exports" / completeness_csv).write_text(
                provenance_completeness_report_to_csv(completeness),
                encoding="utf-8",
            )
            entry["provenance_completeness_json"] = completeness_json
            entry["provenance_completeness_csv"] = completeness_csv
        comparisons.append(entry)
    (workspace / "exports" / "comparisons.yaml").write_text(
        yaml.safe_dump({"comparisons": comparisons}, sort_keys=False),
        encoding="utf-8",
    )


def _write_report_outputs(workspace: Path) -> int:
    reports = {
        "baseline_run.md": report_to_markdown(
            build_run_report(workspace / "bundles" / "baseline", clock=_fixed_clock)
        ),
        "baseline_vs_stressed.md": report_to_markdown(
            build_comparison_report(
                workspace / "bundles" / "baseline",
                workspace / "bundles" / "stressed_demand",
                clock=_fixed_clock,
            )
        ),
        "under_offloading_diagnostics.md": report_to_markdown(
            build_diagnostics_report(
                workspace / "bundles" / "under_offloading",
                clock=_fixed_clock,
            )
        ),
        "stressed_full.html": report_to_html(
            build_full_report(
                workspace / "bundles" / "stressed_demand",
                comparison_baseline=workspace / "bundles" / "baseline",
                clock=_fixed_clock,
            )
        ),
    }
    for filename, payload in reports.items():
        (workspace / "reports" / filename).write_text(payload, encoding="utf-8")
    return len(reports)


def _write_workspace_manifest(workspace: Path, bundle_paths: list[Path], *, starter: bool) -> Path:
    manifest = {
        "schema_version": WORKSPACE_SCHEMA_VERSION,
        "workspace_type": WORKSPACE_KIND,
        "created_at": DETERMINISTIC_CREATED_AT,
        "synthetic": True,
        "generator": "TrafficTwin standalone synthetic generator",
        "registry": "registry.sqlite",
        "scenarios": [
            {
                "name": path.name,
                "bundle": _workspace_relative(workspace, path),
                "expected_behavior": _expected_behavior(path.name),
            }
            for path in bundle_paths
        ],
        "comparisons": [
            "baseline_vs_stressed_demand",
            "baseline_vs_under_offloading",
            "baseline_vs_infrastructure_bottleneck",
        ],
        "disclaimer": (
            "Synthetic data supports software demonstration only; it is not real Manchester, "
            "Randy/VEC, or SUMO output."
        ),
    }
    if starter:
        manifest["profile"] = "starter"
    manifest_path = workspace / "workspace.yaml"
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
    return manifest_path


def _read_workspace_manifest(workspace: Path) -> dict[str, object]:
    manifest_path = workspace / "workspace.yaml"
    if manifest_path.is_symlink() or (workspace / "workspace-v0.7.json").exists():
        raise ValueError(f"Expected a separate local demo workspace: {workspace}")
    try:
        raw = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid demo manifest: {manifest_path}") from exc
    if (
        not isinstance(raw, dict)
        or raw.get("workspace_type") != WORKSPACE_KIND
        or raw.get("schema_version") != WORKSPACE_SCHEMA_VERSION
        or raw.get("synthetic") is not True
        or raw.get("registry") != "registry.sqlite"
        or not isinstance(raw.get("scenarios"), list)
        or not raw["scenarios"]
        or raw.get("profile", "full") not in ("starter", "full")
    ):
        msg = f"not a TrafficTwin standalone demo workspace: {workspace}"
        raise ValueError(msg)
    _demo_bundle_paths(raw["scenarios"])
    return raw


def _demo_bundle_paths(scenarios: object) -> list[str]:
    """Restrict the marker to unique, workspace-relative paths in the bundle tree."""

    if not isinstance(scenarios, list):
        raise ValueError("Missing demo scenario list.")
    paths: list[str] = []
    for row in scenarios:
        relative = row.get("bundle") if isinstance(row, dict) else None
        if not isinstance(relative, str) or "\\" in relative or ":" in relative or "\0" in relative:
            raise ValueError("Invalid demo bundle path.")
        path = PurePosixPath(relative)
        if (
            len(path.parts) < 2
            or path.parts[0] != "bundles"
            or ".." in path.parts
            or path.as_posix() != relative
            or row.get("name") != path.name
            or relative in paths
        ):
            raise ValueError("Invalid demo bundle path.")
        paths.append(relative)
    if not {"bundles/baseline", "bundles/stressed_demand"} <= set(paths):
        raise ValueError("Demo marker is missing its first comparison.")
    return paths


def _check_example_files(workspace: Path, relative: str) -> str | None:
    folder = workspace
    for part in PurePosixPath(relative).parts:
        folder /= part
        if folder.is_symlink():
            return f"Linked directory in demo example {relative}"
    for name in ("manifest.yaml", "seed.yaml", "tasks.csv"):
        file = folder / name
        if file.is_symlink() or not file.is_file():
            return f"Missing or linked demo file: {relative}/{name}"
    return None


def _ensure_safe_workspace_path(workspace: Path) -> None:
    resolved = workspace.resolve()
    protected = (Path.home().resolve(), Path.cwd().resolve())
    if (
        workspace.is_symlink()
        or resolved.parent == resolved
        or any(path.is_relative_to(resolved) for path in protected)
    ):
        msg = f"unsafe workspace path: {workspace}"
        raise ValueError(msg)


def _workspace_relative(workspace: Path, path: Path) -> str:
    # Resolve both operands before comparing them. macOS exposes its temporary
    # directory through both ``/var`` and ``/private/var``; generated bundle
    # paths may therefore be canonical while the caller's workspace path is
    # not, even though they refer to the same directory.
    return path.resolve().relative_to(workspace.resolve()).as_posix()


def _expected_behavior(name: str) -> str:
    if name == "baseline":
        return "high completion, moderate utilisation, no strong hypothesis"
    if name == "stressed_demand":
        return "lower completion, longer queues, longer trips"
    if name == "under_offloading":
        return "R1 under-offloading candidate"
    if name == "infrastructure_bottleneck":
        return "R2 infrastructure-bottleneck candidate"
    if name == "mixed_fault":
        return "R1 and R2 may both be plausible"
    if name == "partial_evidence":
        return "R0 and insufficient-evidence statuses"
    if "trivial_multi_algorithm" in name:
        return "low-pressure policy-profile replicate for R3 evidence"
    return "synthetic standalone run"


def _fixed_clock() -> datetime:
    return datetime(2026, 7, 18, tzinfo=UTC)
