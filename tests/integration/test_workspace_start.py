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

from traffictwin import __version__
from traffictwin.cli import app
from traffictwin.demo.launcher import launch_workspace, run_launch_plan
from traffictwin.demo.preview import EXAMPLE_TITLES, trace_samples
from traffictwin.demo.workspace import initialise_workspace, workspace_status
from traffictwin.synthetic.validation import verify_synthetic_path
from traffictwin.ui.components.scenario_preview import comparison_table
from traffictwin.ui.guided_tour import SYNTHETIC_TOUR_STAGES
from traffictwin.ui.services.examples import ExamplePair, example_pair
from traffictwin.ui.services.models import ServiceError
from traffictwin.ui.state import replay_window_counts
from traffictwin.ui.tables import changed_input_rows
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
            assert "458.8 ms" in html and "4 tasks" in html
            window = replay_window_counts(pair.variation.validation.canonical, 150.0)
            assert window["task_arrivals"] == 11
            assert window["task_completions"] == 3
            assert window["incidents"] == 1
        if name == "infrastructure_bottleneck":
            assert "25 tasks" in html
            assert dict(trace_samples(pair.baseline.validation.canonical, "Queue"))[210.0] == 3
            assert dict(trace_samples(pair.variation.validation.canonical, "Queue"))[210.0] == 19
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


def test_mixed_input_types_are_legible_and_precise() -> None:
    rows = changed_input_rows(
        [
            {"path": "a", "baseline": None, "variation": "standard"},
            {"path": "b", "baseline": 0, "variation": 1.7999999999999998},
            {"path": "c", "baseline": 1.00000000000001, "variation": 1.00000000000002},
        ]
    )
    assert rows[0] == {"path": "a", "baseline": "Not set", "variation": "standard"}
    assert rows[1] == {"path": "b", "baseline": "0", "variation": "1.8"}
    assert rows[2]["baseline"] != rows[2]["variation"]


@pytest.mark.parametrize(
    ("destination", "title"), [("COMPARE", "What-if Compare"), ("OPERATIONS", "Traffic replay")]
)
def test_tour_opens_the_same_pair_with_the_documented_change(
    starter: Path, monkeypatch: pytest.MonkeyPatch, destination: str, title: str
) -> None:
    for key, value in launch_workspace(starter, dry_run=True).environment.items():
        monkeypatch.setenv(key, value)
    at = vars(import_module("streamlit.testing.v1"))["AppTest"]
    ui = at.from_file("src/traffictwin/ui/workbench/app.py").run(timeout=40)
    open_workspace_tool(ui, "guided-workflow", timeout=25)
    ui.button(key="guided_demo_mode_synthetic").click().run(timeout=25)
    for stage in SYNTHETIC_TOUR_STAGES[1:]:
        ui.button(key="guided_tour_next").click().run(timeout=25)
        assert not ui.exception
        if stage.key == "variation":
            inputs = ui.dataframe[0].value
            assert "standard" in set(inputs["baseline"])
            assert "1.8" in set(inputs["variation"])
    takeaway = " ".join(item.value for item in ui.markdown)
    assert "93.9% → 22.2% (-71.72 pp)" in takeaway
    assert "settings changed" in takeaway
    ui.button(key=f"guided_tour_open_{destination}").click().run(timeout=25)
    assert not ui.exception
    assert ui.title[0].value == title
    expected = str(starter / "bundles/stressed_demand")
    assert ui.session_state["selected_baseline_run"] == str(starter / "bundles/baseline")
    assert ui.session_state["selected_variation_run"] == expected
    if destination == "OPERATIONS":
        assert ui.selectbox(key="replay_bundle_path").value == expected


def test_short_help_and_version_do_not_create_a_workspace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    cli = CliRunner()
    version = cli.invoke(app, ["--version"])
    assert version.exit_code == 0
    assert version.stdout.strip() == f"TrafficTwin {__version__}"
    for args in (["-h"], ["start", "-h"], ["integration", "sumo", "-h"]):
        help_result = cli.invoke(app, args)
        assert help_result.exit_code == 0 and "Usage" in help_result.stdout
    assert not list(tmp_path.iterdir())


def test_builder_keeps_the_active_demo_and_generates_edited_values(
    starter: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in launch_workspace(starter, dry_run=True).environment.items():
        monkeypatch.setenv(key, value)
    original = (starter / "bundles/baseline/tasks.csv").read_bytes()
    at = vars(import_module("streamlit.testing.v1"))["AppTest"]
    ui = at.from_file("src/traffictwin/ui/workbench/app.py").run(timeout=40)
    open_workspace_tool(ui, "scenario-builder", timeout=25)
    assert not ui.exception
    assert not any("incidents.csv" in item.value for item in ui.caption)
    scenario = next(item for item in ui.text_input if item.label == "Scenario ID")
    assert scenario.value == "my-baseline"
    scenario.set_value("../outside").run(timeout=25)
    assert ui.error and not any(b.label == "Generate And Validate Bundle" for b in ui.button)
    next(item for item in ui.text_input if item.label == "Scenario ID").set_value("daily").run()
    next(item for item in ui.number_input if item.label == "Vehicle count").set_value(13).run()
    next(b for b in ui.button if b.label == "Generate And Validate Bundle").click().run(timeout=40)
    assert not ui.exception and not ui.error
    target = starter / "generated/daily"
    assert Path(ui.session_state["selected_bundle_path"]).resolve() == target.resolve()
    assert (starter / "bundles/baseline/tasks.csv").read_bytes() == original
    assert not (target / "incidents.csv").exists()
    next(b for b in ui.button if b.label == "Replay generated run").click().run(timeout=25)
    assert not ui.exception and ui.title[0].value == "Traffic replay"
    selector = ui.selectbox(key="replay_bundle_path")
    assert Path(selector.value).resolve() == target.resolve()
    assert "13 vehicles" in selector.options[0]

    open_workspace_tool(ui, "event-aligned-analysis", timeout=25)
    assert not ui.exception
    choices = ui.multiselect(key="event_aligned_bundles")
    assert choices.value == [
        str(starter / "bundles/baseline"),
        str(starter / "bundles/stressed_demand"),
    ]
    assert str(target) in choices.options
    assert all("tests/fixtures" not in path for path in choices.options)


def test_saved_work_reopens_after_restart_without_mutating_the_active_pair(
    starter: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from traffictwin.synthetic.bundles import write_synthetic_bundle
    from traffictwin.synthetic.scenarios import preset_config
    from traffictwin.synthetic.whatif_pair import (
        WhatIfPairRequest,
        WhatIfVariationOverrides,
        generate_whatif_pair,
    )

    for key, value in launch_workspace(starter, dry_run=True).environment.items():
        monkeypatch.setenv(key, value)
    app_test = vars(import_module("streamlit.testing.v1"))["AppTest"]
    script = "src/traffictwin/ui/workbench/app.py"
    clean = app_test.from_file(script).run(timeout=40)
    assert not any(w.label == "Saved run or comparison" for w in clean.selectbox)
    single = write_synthetic_bundle(preset_config("baseline"), starter / "generated/saved")
    pair = generate_whatif_pair(
        WhatIfPairRequest(
            baseline_preset="baseline",
            pair_name="saved-pair",
            experiment_id="saved-work",
            variation_overrides=WhatIfVariationOverrides(vehicle_count=12),
        ),
        registry_path=starter / "registry.sqlite",
        workspace_path=starter,
    )

    first = app_test.from_file(script).run(timeout=40)
    assert not first.exception
    menu = first.selectbox(key="tt_saved")
    assert len(menu.options) == 2
    assert any("saved-pair" in option for option in menu.options)
    menu.set_value(f"bundles/{pair.pair_id}").run(timeout=20)
    assert not first.exception
    assert first.session_state["selected_variation_run"] == str(starter / "bundles/stressed_demand")
    assert any("12 vehicles" in x.value for x in first.caption)
    first.button(key="tt_saved_compare").click().run(timeout=25)
    assert not first.exception and first.title[0].value == "What-if Compare"
    assert first.session_state["selected_baseline_run"] == pair.baseline_bundle_path
    assert first.session_state["selected_variation_run"] == pair.variation_bundle_path

    second = app_test.from_file(script).run(timeout=40)
    second.selectbox(key="tt_saved").set_value("generated/saved").run(timeout=20)
    assert not second.exception
    assert not any(b.label == "Compare saved pair" for b in second.button)
    next(b for b in second.button if b.label == "Replay saved run").click().run(timeout=25)
    assert not second.exception and second.title[0].value == "Traffic replay"
    assert Path(second.selectbox(key="replay_bundle_path").value) == single
    assert second.session_state["selected_variation_run"] == str(
        starter / "bundles/stressed_demand"
    )
