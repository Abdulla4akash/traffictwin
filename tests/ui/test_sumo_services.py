from __future__ import annotations

from copy import deepcopy
from importlib import import_module
from pathlib import Path

from traffictwin.integration.sumo import SumoAnalysis, SumoSummaryStep
from traffictwin.ui.components.sumo_inspector import chart_indices, first_peak, network_figure
from traffictwin.ui.labels import UiPage
from traffictwin.ui.navigation import page_options
from traffictwin.ui.navigation_v07 import page_script_for
from traffictwin.ui.services import ServiceError, import_sumo_for_ui, validate_sumo_for_ui
from traffictwin.ui.state import default_session_state, load_ui_config

FIXTURE = Path("tests/fixtures/sumo/square_public")


def test_sumo_page_and_services_expose_validated_import_only_analysis(tmp_path: Path) -> None:
    analysis = validate_sumo_for_ui(FIXTURE)

    assert not isinstance(analysis, ServiceError)
    assert isinstance(analysis, SumoAnalysis)
    assert analysis.validation.report.may_import
    assert analysis.metrics is not None
    assert UiPage.SUMO_IMPORT.value in page_options()
    imported = import_sumo_for_ui(FIXTURE, tmp_path / "registry.sqlite", analysis)
    assert not isinstance(imported, ServiceError)
    assert imported.created


def test_sumo_output_page_renders_public_fixture() -> None:
    app_test = vars(import_module("streamlit.testing.v1"))["AppTest"]
    app = app_test.from_file(f"src/traffictwin/ui/{page_script_for(UiPage.SUMO_IMPORT)}")
    for key, value in deepcopy(default_session_state(load_ui_config())).items():
        app.session_state[key] = value
    app.session_state["_v07_navigation_active"] = True
    app.run(timeout=15)

    assert not app.exception
    assert any(title.value == UiPage.SUMO_IMPORT.value for title in app.title)
    assert any(button.label == "Import SUMO Results" for button in app.button)

    app.button(key="sumo_peak").click().run(timeout=20)
    assert not app.exception
    assert app.slider[0].value == 1743
    readings = {item.label: item.value for item in app.metric}
    assert readings["Simulation time"] == "174.2 s"
    assert readings["Running"] == "86"
    assert readings["Halting"] == "76"
    assert readings["Mean speed"] == "1.7 m/s"
    app.button(key="sumo_last").click().run(timeout=20)
    assert app.slider[0].value == 1800
    app.button(key="sumo_first").click().run(timeout=20)
    assert app.slider[0].value == 1

    for status, expected in (("Never departed", 15), ("Incomplete", 86), ("Completed", 41)):
        next(s for s in app.selectbox if s.label == "Trip status").select(status).run(timeout=20)
        assert not app.exception
        rows = next(d.value for d in app.dataframe if "Vehicle" in d.value)
        assert len(rows) == expected
        assert set(rows["Status"]) == {status}
    search = next(s for s in app.text_input if s.label == "Find a vehicle")
    search.set_value("VERTIC.0").run(timeout=20)
    assert not app.exception
    matching = next(d.value for d in app.dataframe if "Vehicle" in d.value)
    assert list(matching["Vehicle"]) == ["vertic.0"]
    assert any(item.label == "Canonical trips" and item.value == "127" for item in app.metric)


def test_summary_uses_recorded_zero_and_leaves_unavailable_fields_out() -> None:
    def step(i: int, halting: int | None) -> SumoSummaryStep:
        return SumoSummaryStep(
            source_file="summary.xml",
            source_record=i + 1,
            time_s=float(i),
            running=2,
            halting=halting,
        )

    steps = [step(0, None), step(1, 0), step(2, 0)]
    assert first_peak(steps) == 1
    assert first_peak(steps[:1]) is None
    chart = network_figure(steps, 2.0, sampled=False)
    assert [trace.name for trace in chart.data] == ["Running", "Halting"]
    assert list(chart.data[1].y) == [None, 0, 0]
    assert not chart.data[1].connectgaps
    indices = chart_indices(400_000, 19, 137)
    assert {0, 19, 137, 399_999}.issubset(indices)
    assert len(indices) <= 4003
