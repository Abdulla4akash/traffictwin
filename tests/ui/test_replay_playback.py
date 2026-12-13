"""Exercise real transport controls and clock edge cases without waiting on a timer."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from tests.support.workspace_navigation import open_workspace_tool

from traffictwin.synthetic.bundles import write_synthetic_bundle
from traffictwin.synthetic.scenarios import preset_config
from traffictwin.ui.replay_timeline import ReplayTimeline
from traffictwin.ui.state import ReplayClockState
from traffictwin.ui.workbench import ENTRYPOINT


def test_playback_is_time_based_and_does_not_skip_past_last_sample() -> None:
    timeline = ReplayTimeline((10.0, 22.0, 60.0, 300.0, 310.0))
    clock = timeline.restore(ReplayClockState(playback_speed=2.0))
    assert clock.current_timestamp_s == 10.0
    assert timeline.tick(clock, 2.0) == clock
    playing = timeline.tick(clock.play(), 0.5)
    assert playing.current_timestamp_s == 25.0
    assert timeline.tick(playing, -1) == playing
    assert timeline.step(playing, forward=True).current_timestamp_s == 60
    back = timeline.step(playing, forward=False)
    assert back.current_timestamp_s == 22 and not back.playing
    end = timeline.tick(playing, 90)
    assert end.current_timestamp_s == 310.0 and not end.playing
    assert timeline.step(end, forward=True) == end
    assert timeline.restore(end.restart()).current_timestamp_s == 10


def test_single_or_missing_frame_does_not_run_timer() -> None:
    clock = ReplayClockState(playing=True)
    assert not ReplayTimeline(()).restore(clock).playing
    single = ReplayTimeline((42.5,))
    assert single.rate == 0
    restored = single.restore(clock)
    assert restored.current_timestamp_s == 42.5
    assert not restored.playing
    assert single.step(restored, forward=True) == restored


def test_player_handles_a_single_sample_without_a_zero_width_slider() -> None:
    app = AppTest.from_string("""
from traffictwin.canonical.tables import CanonicalTables
from traffictwin.ui.pages.operations import _render_player
from traffictwin.ui.replay_timeline import ReplayTimeline
from traffictwin.ui.state import ReplayClockState, ReplayFilters
import streamlit as st
timeline = ReplayTimeline((7.0,))
st.session_state["replay_clock"] = timeline.restore(ReplayClockState()).model_dump()
st.session_state["_replay_tick"] = 0.0
_render_player(CanonicalTables(), timeline, ReplayFilters(), scheduled=False)
""").run(timeout=15)
    assert not app.exception
    assert not app.slider
    assert app.metric[0].value == "7 s"
    assert all(item.value == "—" for item in app.metric[1:])


def test_real_player_seeks_steps_and_changes_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "bundles"
    stressed = write_synthetic_bundle(preset_config("stressed_demand"), root / "stressed_demand")
    baseline = write_synthetic_bundle(preset_config("baseline"), root / "baseline")
    monkeypatch.setenv("TRAFFICTWIN_FIXTURE_PATH", str(root))
    monkeypatch.setenv("TRAFFICTWIN_WORKSPACE_PATH", str(tmp_path))
    monkeypatch.setenv("TRAFFICTWIN_REGISTRY_PATH", str(tmp_path / "registry.sqlite"))
    app = AppTest.from_file(str(ENTRYPOINT), default_timeout=20).run()
    open_workspace_tool(app, "replay", timeout=20)

    def click(label: str) -> None:
        button = next(item for item in app.button if item.label == label)
        assert not button.disabled
        button.click().run()
        assert not app.exception

    def verify_cursor(value: float) -> None:
        assert not app.exception
        assert app.session_state["replay_clock"]["current_timestamp_s"] == value
        assert app.slider(key="_replay_slider").value == value
        assert app.number_input(key="_replay_jump").value == value
        assert app.metric[0].value == f"{value:.1f} s"

    assert app.selectbox(key="replay_bundle_path").value == str(stressed)
    verify_cursor(0)
    click("Step Forward")
    verify_cursor(30)
    click("Step Back")
    verify_cursor(0)
    app.number_input(key="_replay_jump").set_value(120.0).run()
    verify_cursor(120)
    app.slider(key="_replay_slider").set_value(155.5).run()
    verify_cursor(155.5)
    click("Step Back")
    verify_cursor(150)
    click("Play")
    assert app.session_state["replay_clock"]["playing"] is True
    click("Pause")
    assert not app.session_state["replay_clock"]["playing"]
    click("veh-002")
    app.selectbox(key="replay_bundle_path").select(str(baseline)).run()
    verify_cursor(0)
    assert app.session_state["replay_filters"]["vehicle_id"] is None
