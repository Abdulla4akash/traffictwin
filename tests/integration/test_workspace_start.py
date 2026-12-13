"""End-to-end acceptance for the shorter installed and source checkout paths."""

from __future__ import annotations

import subprocess
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from tests.support.workspace_navigation import open_workspace_tool
from typer.testing import CliRunner

from traffictwin.cli import app
from traffictwin.demo.launcher import launch_workspace, run_launch_plan
from traffictwin.demo.preview import EXAMPLE_TITLES
from traffictwin.demo.workspace import initialise_workspace, workspace_status
from traffictwin.synthetic.validation import verify_synthetic_path
from traffictwin.ui.components.scenario_preview import comparison_table
from traffictwin.ui.services.examples import ExamplePair, example_pair
from traffictwin.ui.services.models import ServiceError
from traffictwin.ui.workspace_navigation import SHORTCUTS, tool_directory


@pytest.fixture()
def starter(tmp_path: Path) -> Path:
    workspace = tmp_path / "first comparison"
    result = CliRunner().invoke(app, ["start", str(workspace), "--prepare-only"])
    assert result.exit_code == 0, result.output
    return workspace


def test_first_start_is_complete_reopenable_and_preserves_files(starter: Path) -> None:
    status = workspace_status(starter)
    assert status.valid_workspace and status.scenario_count == status.imported_run_count == 8
    assert status.report_count == 4 and status.comparison_count == 3
    assert verify_synthetic_path(starter).ok
    note = starter / "my notes.txt"
    note.write_text("keep me", encoding="utf-8")
    before = (starter / "workspace.yaml").stat().st_mtime_ns
    result = CliRunner().invoke(app, ["start", str(starter), "--prepare-only"])
    assert result.exit_code == 0 and "Preparing" not in result.output
    assert (starter / "workspace.yaml").stat().st_mtime_ns == before
    assert note.read_text(encoding="utf-8") == "keep me"
    assert not (starter / "exports/trivial_n_way_ranking.json").exists()


def test_refuses_unrelated_directories_even_with_force(tmp_path: Path) -> None:
    user_file = tmp_path / "do not overwrite.txt"
    user_file.write_text("untouched", encoding="utf-8")
    result = CliRunner().invoke(app, ["start", str(tmp_path), "--prepare-only"])
    assert result.exit_code == 1 and "not empty" in result.output
    with pytest.raises(PermissionError, match="unmarked"):
        initialise_workspace(tmp_path, force=True)
    assert user_file.read_text(encoding="utf-8") == "untouched"


def test_incomplete_or_malformed_demo_is_not_silently_rebuilt(starter: Path) -> None:
    (starter / "registry.sqlite").unlink()
    result = CliRunner().invoke(app, ["start", str(starter), "--prepare-only"])
    assert result.exit_code == 1 and "registry.sqlite is missing" in result.output
    assert not (starter / "registry.sqlite").exists()
    (starter / "workspace.yaml").write_text("[", encoding="utf-8")
    result = CliRunner().invoke(app, ["start", str(starter), "--prepare-only"])
    assert result.exit_code == 1 and "Invalid demo manifest" in result.output


def test_demo_server_failure_and_no_inherited_providers(
    starter: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plan = launch_workspace(starter, dry_run=True, port=8667, headless=True)
    assert plan.command[-2:] == ["--server.port", "8667"]
    assert "127.0.0.1" in plan.command and "--server.headless" in plan.command
    for key in ("BODS_API_KEY", "NATIONAL_HIGHWAYS_API_KEY", "TRAFFICTWIN_TOS_DATA_PATH"):
        monkeypatch.setenv(key, "unused-local-test")
    with patch(
        "traffictwin.demo.launcher.subprocess.run",
        return_value=subprocess.CompletedProcess(plan.command, 1),
    ) as server:
        with pytest.raises(RuntimeError, match="status 1"):
            run_launch_plan(plan)
        env = server.call_args.kwargs["env"]
        assert not {"BODS_API_KEY", "NATIONAL_HIGHWAYS_API_KEY", "TRAFFICTWIN_TOS_DATA_PATH"} & set(
            env
        )


def test_preview_uses_verified_comparisons_and_handles_missingness(starter: Path) -> None:
    for name in EXAMPLE_TITLES:
        pair = example_pair(starter, name)
        assert isinstance(pair, ExamplePair), (name, pair)
        html = comparison_table(
            pair.comparison, baseline=pair.baseline.metrics, variation=pair.variation.metrics
        )
        if name == "stressed_demand":
            assert "31 of 33" in html and "12 of 54" in html and "22.2%" in html
        if name == "partial_evidence":
            assert "Unavailable" in html and "3 tasks" in html
    assert isinstance(example_pair(starter, "../../unknown"), ServiceError)
    (starter / "bundles/baseline/tasks.csv").write_text("invalid", encoding="utf-8")
    assert isinstance(example_pair(starter, "stressed_demand"), ServiceError)


def test_directory_contains_every_registered_route_once() -> None:
    from traffictwin.ui.navigation_v07 import v07_navigation_pages

    # Streamlit leaves bare st.Page objects uninitialised outside a script context.
    with patch("streamlit.Page", side_effect=lambda _script, **kw: SimpleNamespace(**kw)):
        pages = v07_navigation_pages()
    tools = tool_directory(pages)
    assert len(tools) == sum(len(routes) for group, routes in pages.items() if group)
    assert len(tools) >= 79
    assert all(path in tools for paths in SHORTCUTS.values() for path in paths)
    assert "research-registry" in tools and "manchester-twin" in tools
    assert "" not in tools


def test_workspace_router_opens_preview_and_import_examples(
    starter: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in launch_workspace(starter, dry_run=True).environment.items():
        monkeypatch.setenv(key, value)
    at = vars(import_module("streamlit.testing.v1"))["AppTest"]
    ui = at.from_file("src/traffictwin/ui/workbench/app.py").run(timeout=40)
    assert not ui.exception
    assert ui.title[0].value == "Scenario workbench"
    ui.selectbox(key="tt_example").select("infrastructure_bottleneck").run(timeout=25)
    assert not ui.exception
    assert str(ui.session_state["selected_variation_run"]).endswith("stressed_demand")
    ui.button(key="tt_preview_COMPARE").click().run(timeout=25)
    assert not ui.exception
    assert ui.title[0].value == "What-if Compare"
    assert str(ui.session_state["selected_variation_run"]).endswith("infrastructure_bottleneck")
    open_workspace_tool(ui, "bundle-import", timeout=25)
    assert not ui.exception
    assert ui.title[0].value == "Bundle Import & Validation"
    ui.button(key="bundle_import_example_variation").click().run(timeout=25)
    assert not ui.exception
    chosen = str(starter / "bundles/stressed_demand")
    assert ui.session_state["selected_bundle_path"] == chosen
    assert ui.text_input(key="_tt_import_path").value == chosen
    assert ui.session_state["selected_variation_run"] == chosen
