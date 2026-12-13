"""Publish generated examples without clearing unrelated directories or partial output."""

from __future__ import annotations

import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import yaml

from traffictwin.config.seed_io import load_seed
from traffictwin.domain.enums import ExecutionMode
from traffictwin.ingestion.hashes import sha256_file
from traffictwin.ingestion.manifest import BundleManifest


def _destination(output_dir: str | Path) -> Path:
    if not str(output_dir).strip():
        raise ValueError("synthetic bundle destination must not be empty")
    unresolved = Path(output_dir).expanduser()
    if unresolved.is_symlink():
        raise ValueError(f"synthetic bundle destination must not be a symbolic link: {unresolved}")
    destination = unresolved.resolve(strict=False)
    if any(item.resolve().is_relative_to(destination) for item in (Path.cwd(), Path.home())):
        raise ValueError(
            "synthetic bundle destination must not be the current directory, home directory, "
            "filesystem root, or one of their ancestors"
        )
    return destination


def _check_bundle(path: Path, experiment_id: str | None) -> None:
    """Recognise only complete synthetic bundles containing exactly the declared files."""

    files = list(path.iterdir())
    names = {file.name for file in files}
    error = f"Cannot replace {path}. Choose a fresh output directory."
    if not {"manifest.yaml", "seed.yaml", "tasks.csv"} <= names or any(
        item.is_symlink() or not item.is_file() for item in files
    ):
        raise ValueError(error)
    try:
        manifest = BundleManifest.model_validate(
            yaml.safe_load((path / "manifest.yaml").read_text(encoding="utf-8"))
        )
        seed = load_seed(path / "seed.yaml")
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(error) from exc
    if (
        manifest.bundle.source != "synthetic_fixture"
        or manifest.environment.name != "synthetic"
        or manifest.run.execution_mode is not ExecutionMode.SYNTHETIC
        or manifest.run.seed_id != seed.seed_id
        or (experiment_id is not None and manifest.run.experiment_id != experiment_id)
        or names != {"manifest.yaml", "seed.yaml", *(f"{k}.csv" for k in manifest.files)}
    ):
        raise ValueError(error)
    for kind, entry in manifest.files.items():
        if entry.path != f"{kind}.csv" or entry.checksum_sha256 != sha256_file(path / entry.path):
            raise ValueError(error)


def _check_existing(path: Path, depth: int, experiment_id: str | None) -> None:
    if path.is_symlink() or not path.is_dir():
        raise ValueError(f"Expected a local synthetic output directory: {path}")
    if depth == 0:
        _check_bundle(path, experiment_id)
        return
    children = list(path.iterdir())
    if not children:
        raise ValueError(f"Unexpected empty directory in experiment: {path}")
    for item in children:
        _check_existing(item, depth - 1, experiment_id)


def _check_workspace(path: Path) -> None:
    # A separate registry and saved comparisons refer to the original demo bytes.
    pair = path.parent / "whatif_receipt.json"
    if path.name in {"baseline", "variation"} and (pair.exists() or pair.is_symlink()):
        raise ValueError("This run belongs to a What-If pair. Choose a new directory.")
    for parent in path.parents:
        if parent.name != "bundles":
            continue
        marker = parent.parent / "workspace.yaml"
        if marker.is_symlink():
            raise ValueError("Choose a path outside the linked workspace.")
        if not marker.is_file():
            continue
        try:
            data = yaml.safe_load(marker.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            raise ValueError("Cannot verify the workspace. Choose a fresh directory.") from exc
        if (
            not isinstance(data, dict)
            or data.get("workspace_type") != "traffictwin_standalone_demo"
        ):
            continue
        relative = path.relative_to(parent.parent).as_posix()
        records = data.get("scenarios")
        if not isinstance(records, list):
            raise ValueError("Cannot verify the workspace. Choose a fresh directory.")
        for entry in records:
            bundle = entry.get("bundle") if isinstance(entry, dict) else None
            if isinstance(bundle, str) and (
                bundle == relative or bundle.startswith(relative + "/")
            ):
                raise ValueError("This example belongs to the demo. Choose a new directory.")


@contextmanager
def stage_synthetic_output(
    output_dir: str | Path,
    *,
    overwrite: bool,
    depth: int = 0,
    experiment_id: str | None = None,
) -> Iterator[tuple[Path, Path]]:
    """Build beside the destination and only replace an intact standalone generation."""

    destination = _destination(output_dir)
    if destination.exists() and not overwrite:
        raise FileExistsError(f"bundle destination already exists: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(
        tempfile.mkdtemp(prefix=f".{destination.name}-synthetic-", dir=destination.parent)
    )
    working = temporary / "payload"
    previous = temporary / "previous"
    published = False
    try:
        working.mkdir()
        yield working, destination
        if destination.exists() or destination.is_symlink():
            if not overwrite:
                raise FileExistsError(f"bundle destination already exists: {destination}")
            _check_workspace(destination)
            if destination.is_symlink() or not destination.is_dir() or any(destination.iterdir()):
                _check_existing(destination, depth, experiment_id)
            destination.replace(previous)
        try:
            working.replace(destination)
            published = True
        except OSError:
            if previous.exists() and not destination.exists():
                previous.replace(destination)
            raise
    finally:
        # If the rollback itself failed, never delete the previous generation.
        if published or not previous.exists():
            shutil.rmtree(temporary, ignore_errors=True)
