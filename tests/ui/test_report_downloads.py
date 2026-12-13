"""Saved work is only replaced on an explicit request."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from tests.support.workspace_navigation import open_workspace_tool

from traffictwin.demo.launcher import launch_workspace
from traffictwin.ui.services import (
    ServiceError,
    list_workspace_reports,
    regenerate_report_for_ui,
)

BASELINE = Path("tests/fixtures/bundles/baseline_valid")


@pytest.mark.parametrize(
    ("suffix", "expected"),
    [("pdf", b"%PDF"), ("md", b"# "), ("html", b"<!doctype html>"), ("json", b"{")],
)
def test_report_write_and_replacement(tmp_path: Path, suffix: str, expected: bytes) -> None:
    output = tmp_path / "reports" / f"run.{suffix}"
    output.parent.mkdir()
    output.write_bytes(b"preserve me")
    assert isinstance(regenerate_report_for_ui("run", BASELINE, output), ServiceError)
    assert output.read_bytes() == b"preserve me"
    assert regenerate_report_for_ui("run", BASELINE, output, overwrite=True) == output
    assert output.read_bytes().lower().startswith(expected.lower())
    assert [entry.path for entry in list_workspace_reports(tmp_path)] == [output]


def test_report_inventory_and_generation_do_not_follow_links(tmp_path: Path) -> None:
    original = tmp_path / "outside.json"
    original.write_bytes(b"private")
    folder = tmp_path / "reports"
    folder.mkdir()
    linked = folder / "report.json"
    linked.symlink_to(original)
    assert not list_workspace_reports(tmp_path)
    result = regenerate_report_for_ui("run", BASELINE, linked, overwrite=True)
    assert isinstance(result, ServiceError)
    linked.unlink()
    folder.rmdir()
    folder.symlink_to(tmp_path, target_is_directory=True)
    assert not list_workspace_reports(tmp_path)
    assert isinstance(regenerate_report_for_ui("run", BASELINE, linked), ServiceError)
    assert original.read_bytes() == b"private"


def test_report_form_creates_selected_format_and_requires_confirmation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = launch_workspace(tmp_path / "demo", starter=True, dry_run=True)
    for key, value in plan.environment.items():
        monkeypatch.setenv(key, value)
    ui = AppTest.from_file(plan.command[4], default_timeout=45).run()
    open_workspace_tool(ui, "reports", timeout=30)
    assert not ui.exception
    selected = next(item for item in ui.selectbox if item.label == "File format")
    selected.select("JSON").run()
    output = plan.workspace / "reports" / "manual_run.json"
    assert not output.exists()
    next(item for item in ui.button if item.label == "Regenerate Selected Report").click().run()
    assert not ui.exception
    assert output.read_bytes().startswith(b"{")
    assert any(btn.label == "Download manual_run.json" for btn in ui.download_button)
    ui.run()
    assert next(item for item in ui.button if item.label == "Regenerate Selected Report").disabled
    next(
        item for item in ui.checkbox if item.label.startswith("Replace the existing")
    ).check().run()
    assert not next(
        item for item in ui.button if item.label == "Regenerate Selected Report"
    ).disabled
