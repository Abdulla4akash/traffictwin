"""Validated, local examples for the first comparison. No implicit import or execution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from traffictwin.demo.preview import EXAMPLE_TITLES, is_demo_scenario
from traffictwin.metrics.comparison import ComparisonReport
from traffictwin.ui.services.bundles import validate_bundle_for_ui
from traffictwin.ui.services.models import BundleAnalysis, ServiceError
from traffictwin.ui.services.provenance import compare_runs_for_ui


@dataclass(frozen=True)
class ExamplePair:
    baseline: BundleAnalysis
    variation: BundleAnalysis
    comparison: ComparisonReport


def example_paths(workspace: Path | None, fixtures: Path) -> tuple[Path, Path]:
    """A source checkout and a generated workspace use different bundle names."""

    if workspace is not None:
        return workspace / "bundles/baseline", workspace / "bundles/stressed_demand"
    return fixtures / "baseline_valid", fixtures / "variation_valid"


def example_pair(workspace: Path, name: str) -> ExamplePair | ServiceError:
    """Validate both current source bundles before giving either a synthetic label."""

    if name not in EXAMPLE_TITLES:
        return ServiceError("Choose a built-in example.")
    runs: list[BundleAnalysis] = []
    for preset in ("baseline", name):
        path = workspace / "bundles" / preset
        if not (path / "manifest.yaml").is_file():
            return ServiceError(f"The {preset} example is missing. Choose another workspace.")
        try:
            run = validate_bundle_for_ui(path)
        except (OSError, ValueError):
            return ServiceError(f"Could not read {preset}. Check the bundle in Import runs.")
        if not run.analysis_ready or not is_demo_scenario(run.validation, preset):
            return ServiceError(
                f"Cannot verify {preset} as a synthetic example. Check Import runs."
            )
        runs.append(run)
    comparison = compare_runs_for_ui(*runs)
    if isinstance(comparison, ServiceError):
        return comparison
    return ExamplePair(runs[0], runs[1], comparison)
