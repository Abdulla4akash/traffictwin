"""Smoke test a non-editable install in a fresh directory, with no browser or live services."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash

import traffictwin
from traffictwin.demo.launcher import launch_workspace
from traffictwin.resources import EXAMPLES
from traffictwin.ui.navigation_v07 import v07_navigation_pages
from traffictwin.ui.workspace_navigation import tool_directory


def check_routes(script: str, count: int) -> None:
    """Open every explicit route in its own fresh session with no preceding Home visit."""

    # Outside a Streamlit session, Page objects do not expose their URL. Read
    # the declared metadata first. Each app invocation below uses real pages.
    with patch("streamlit.Page", side_effect=lambda _file, **kw: SimpleNamespace(**kw)):
        routes = tool_directory(v07_navigation_pages())
    assert len(routes) == count
    for route in routes:
        page = AppTest.from_file(script, default_timeout=90)
        page._page_hash = calc_hash(route)
        page.run()
        assert not page.exception, (route, page.exception)
        assert not page.error, (route, [error.value for error in page.error])
        assert page.session_state["_v07_navigation_active"] is True, route
        assert page.title and page.title[0].value, route
        assert len(page.selectbox(key="_tt_tool").options) == count, route
    print(f"Verified {count} installed tools by direct URL.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all-pages", action="store_true", help="Also check every tool URL.")
    args = parser.parse_args()
    package = Path(traffictwin.__file__).resolve().parent
    if not package.is_relative_to(Path(sys.prefix).resolve()):
        raise SystemExit("Install the wheel in a clean virtual environment before this check.")
    for asset in (
        package / "ui/workbench/.streamlit/config.toml",
        package / "ui/workspace.css",
        package / "reporting/report.css",
        package / "release/demo.html",
        package / "release/demo.js",
        package / "release/demo.css",
        EXAMPLES / "sumo/tripinfo.xml",
        EXAMPLES / "csv/external_tasks.csv",
        EXAMPLES / "synthetic_study_v1.json",
    ):
        if not asset.is_file():
            raise SystemExit(f"Missing installed file: {asset.name}")

    executable = Path(sys.executable).parent / (
        "traffictwin.exe" if os.name == "nt" else "traffictwin"
    )
    with TemporaryDirectory(prefix="TrafficTwin example ") as directory, chdir(directory):
        for name in list(os.environ):
            if name.startswith("TRAFFICTWIN_") or name in {
                "BODS_API_KEY",
                "NATIONAL_HIGHWAYS_API_KEY",
            }:
                del os.environ[name]
        version = subprocess.check_output(  # noqa: S603 - installed module entry point
            [sys.executable, "-m", "traffictwin", "--version"], text=True
        )
        assert version.strip() == f"TrafficTwin {traffictwin.__version__}"
        for command in (
            ["start", "--prepare-only"],
            ["synthetic", "verify", ".traffictwin-demo"],
            ["release", "stage-demo-site", ".traffictwin-demo", "--output", "site"],
        ):
            subprocess.run([executable, *command], check=True)  # noqa: S603 - fixed arguments
        plan = launch_workspace(".traffictwin-demo", dry_run=True)
        os.environ.update(plan.environment)
        ui = AppTest.from_file(str(package / "ui/workbench/app.py")).run(timeout=90)
        assert not ui.exception and ui.title[0].value == "Scenario workbench", ui.exception
        assert len(ui.selectbox(key="tt_example").options) == 7
        tool_count = len(ui.selectbox(key="_tt_tool").options)
        # Each visit starts with the same URL. AppTest versions differ in how
        # they persist st.switch_page across multiple widget reruns.
        for page, heading in {
            "compare": "What-if Compare",
            "replay": "Traffic replay",
            "sumo": "SUMO Output Import",
            "bundle-import": "Bundle Import & Validation",
            "whatif-studio": "What-If Studio",
        }.items():
            ui = AppTest.from_file(str(package / "ui/workbench/app.py")).run(timeout=90)
            ui.selectbox(key="_tt_tool").select(page).run(timeout=60)
            assert not ui.exception, (page, ui.exception)
            assert ui.title[0].value == heading, (page, ui.title[0].value)
            assert not ui.error, (page, [error.value for error in ui.error])
            if page == "replay":
                ui._page_hash = calc_hash("replay")
                ui.number_input(key="_replay_jump").set_value(150.0).run(timeout=60)
                assert not ui.exception and ui.slider(key="_replay_slider").value == 150.0
                assert any("synthetic_congestion_pulse" in block.value for block in ui.text)
            if page == "sumo":
                assert any(item.label == "Import SUMO Results" for item in ui.button)
                ui._page_hash = calc_hash("sumo")
                ui.button(key="sumo_peak").click().run(timeout=60)
                assert not ui.exception and ui.slider[0].value == 1743
                assert any(item.label == "Halting" and item.value == "76" for item in ui.metric)
            if page == "compare":
                # Streamlit 1.58 exposes downloads only through AppTest.get.
                assert any(
                    item.label == "Download HTML report" for item in ui.get("download_button")
                )
        # A fresh browser can begin on a deep link, before the root renders.
        # The explicit route overlaps the internal renderer filename.
        energy = AppTest.from_file(plan.command[4], default_timeout=60)
        energy._page_hash = calc_hash("energy")
        energy.run()
        assert not energy.exception and energy.title[0].value == "Energy Evidence"
        threshold = next(
            item for item in energy.number_input if item.label.startswith("Minimum energy per")
        )
        threshold.set_value(0.9).run()
        assert not energy.exception and energy.title[0].value == "Energy Evidence"
        assert any("badge[triggered]" in str(item.value) for item in energy.markdown)
        print("Installed starter, offline export, seven app pages and a deep link verified.")
        if args.all_pages:
            check_routes(plan.command[4], tool_count)


if __name__ == "__main__":
    main()
