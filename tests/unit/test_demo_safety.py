"""Opening a demo is read-only. Replacement requires an actual standalone demo."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from traffictwin.cli import app
from traffictwin.demo.launcher import launch_workspace
from traffictwin.demo.workspace import initialise_workspace, reset_workspace, workspace_status
from traffictwin.ui.demo_workspace_service import ensure_demo_workspace, inspect_demo_workspace


def test_status_never_opens_an_unrelated_registry_for_migration(tmp_path: Path) -> None:
    registry = tmp_path / "registry.sqlite"
    with closing(sqlite3.connect(registry)) as db:
        db.execute("CREATE TABLE notes (value TEXT)")
        db.commit()
    before = registry.read_bytes()
    result = CliRunner().invoke(app, ["demo", "status", str(tmp_path)])
    assert result.exit_code == 1
    assert "synthetic: true" not in result.output
    assert not inspect_demo_workspace(tmp_path).workspace_valid
    assert ensure_demo_workspace(tmp_path).status == "failed"
    assert registry.read_bytes() == before


def test_malformed_registry_is_not_reinitialised(tmp_path: Path) -> None:
    folder = tmp_path / "demo"
    initialise_workspace(folder, starter=True)
    registry = folder / "registry.sqlite"
    registry.write_bytes(b"my other data")
    assert not workspace_status(folder).valid_workspace
    with pytest.raises(ValueError, match="Cannot read"):
        launch_workspace(folder, dry_run=True)
    assert registry.read_bytes() == b"my other data"
    registry.unlink()
    assert not inspect_demo_workspace(folder).workspace_valid
    assert not registry.exists()


def test_starter_counts_and_reset_preserve_size(tmp_path: Path) -> None:
    folder = tmp_path / "first #1%"
    result = initialise_workspace(folder, starter=True)
    status = workspace_status(folder)
    assert status.valid_workspace and status.imported_run_count == result.bundle_count == 8
    assert result.report_count == status.report_count == 4
    registry = result.registry_path
    before = (registry.stat().st_mtime_ns, registry.read_bytes())
    launch_workspace(folder, dry_run=True)
    assert (registry.stat().st_mtime_ns, registry.read_bytes()) == before
    (folder / "reports" / "notes.txt").write_text("notes", encoding="utf-8")
    assert workspace_status(folder).report_count == 4
    assert reset_workspace(folder, yes=True).bundle_count == 8


def test_reset_rejects_ambiguous_markers_and_current_ancestors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "demo"
    initialise_workspace(folder, starter=True)
    note = folder / "keep.txt"
    note.write_text("outside a demo", encoding="utf-8")
    with monkeypatch.context() as context:
        context.chdir(folder / "bundles")
        with pytest.raises(ValueError, match="unsafe"):
            reset_workspace(folder, yes=True)
    real_marker = folder / "workspace-v0.7.json"
    real_marker.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="separate"):
        initialise_workspace(folder, force=True)
    real_marker.unlink()
    marker = folder / "workspace.yaml"
    manifest = yaml.safe_load(marker.read_text(encoding="utf-8"))
    manifest["synthetic"] = False
    marker.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="not a TrafficTwin"):
        reset_workspace(folder, yes=True)
    assert note.read_text(encoding="utf-8") == "outside a demo"


def test_symlink_cannot_authorize_replacement(tmp_path: Path) -> None:
    folder = tmp_path / "demo"
    initialise_workspace(folder, starter=True)
    alias = tmp_path / "alias"
    alias.symlink_to(folder, target_is_directory=True)
    with pytest.raises(ValueError, match="unsafe"):
        initialise_workspace(alias, force=True)
    unrelated = tmp_path / "unrelated"
    unrelated.mkdir()
    (unrelated / "workspace.yaml").symlink_to(folder / "workspace.yaml")
    note = unrelated / "private.txt"
    note.write_text("private", encoding="utf-8")
    with pytest.raises(ValueError, match="separate"):
        reset_workspace(unrelated, yes=True)
    assert note.read_text(encoding="utf-8") == "private"
    assert workspace_status(folder).valid_workspace
