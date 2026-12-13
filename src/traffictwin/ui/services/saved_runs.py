"""Read-only discovery of local outputs in the two standard synthetic directories."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from traffictwin.domain.enums import ExecutionMode
from traffictwin.ingestion.bundle import validate_bundle
from traffictwin.synthetic.whatif_pair import WhatIfPairError, load_saved_whatif_pair
from traffictwin.ui.services.models import ServiceError


@dataclass(frozen=True)
class SavedItem:
    folder: Path
    is_pair: bool

    @property
    def label(self) -> str:
        if self.is_pair:
            name, _, digest = self.folder.name.removeprefix("whatif-").rpartition("-")
            return f"Comparison · {name} · {digest}"
        return f"Run · {self.folder.name}"


@dataclass(frozen=True)
class SavedRun:
    path: Path
    vehicles: int
    incidents: int
    baseline: Path | None = None
    change_count: int | None = None


def saved_items(workspace: Path) -> list[SavedItem]:
    """List candidates in the current workspace without opening all their CSVs."""

    choices: list[tuple[int, SavedItem]] = []
    for root, paired in ((workspace / "generated", False), (workspace / "bundles", True)):
        try:
            if root.is_symlink() or not root.is_dir():
                continue
            folders = list(root.iterdir())
        except OSError:
            continue
        for path in folders:
            if path.name.startswith(".") or (paired and not path.name.startswith("whatif-")):
                continue
            try:
                if path.is_symlink() or not path.is_dir():
                    continue
                marker = path / ("whatif_receipt.json" if paired else "manifest.yaml")
                if marker.is_symlink() or not marker.is_file():
                    continue
                choices.append((marker.stat().st_mtime_ns, SavedItem(path, paired)))
            except OSError:
                continue
    return [item for _, item in sorted(choices, key=lambda x: (-x[0], x[1].label))]


def inspect_saved_item(item: SavedItem) -> SavedRun | ServiceError:
    """Check current files only after a choice. Never follow paths stored in receipts."""

    error = ServiceError(
        "This saved item could not be verified. Check the original files in Import runs."
    )
    path = item.folder
    baseline = None
    changes = None
    try:
        if path.is_symlink() or path.parent.is_symlink():
            return error
        if item.is_pair:
            pair = load_saved_whatif_pair(path)
            result = pair.variation
            baseline = pair.baseline.source
            changes = len(pair.receipt.changed_parameters)
        else:
            if any(p.is_symlink() or not p.is_file() for p in path.iterdir()):
                return error
            result = validate_bundle(path)
        manifest = result.manifest
        if (
            not result.report.may_import
            or manifest is None
            or manifest.bundle.source != "synthetic_fixture"
            or manifest.environment.name != "synthetic"
            or manifest.run.execution_mode is not ExecutionMode.SYNTHETIC
        ):
            return error
        return SavedRun(
            path=result.source,
            vehicles=len({v.vehicle_id for v in result.canonical.vehicles}),
            incidents=len(result.canonical.incidents),
            baseline=baseline,
            change_count=changes,
        )
    except (OSError, ValueError, WhatIfPairError, RecursionError):
        return error
