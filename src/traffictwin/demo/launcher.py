"""One-command standalone Streamlit launcher."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from traffictwin.demo.workspace import initialise_workspace, workspace_status
from traffictwin.ui.workbench import ENTRYPOINT


@dataclass(frozen=True)
class LaunchPlan:
    """Preview of the Streamlit launch command."""

    command: list[str]
    workspace: Path
    registry: Path
    environment: dict[str, str]


MIN_LAUNCH_PORT = 1024
MAX_LAUNCH_PORT = 65535
GROUPED_NAVIGATION_LOCK_ENV = "TRAFFICTWIN_GROUPED_NAVIGATION_LOCK"


def launch_workspace(
    path: str | Path,
    *,
    dry_run: bool = False,
    port: int | None = None,
    starter: bool = False,
    headless: bool = False,
) -> LaunchPlan:
    """Initialise if needed and launch Streamlit against the demo workspace.

    An explicit ``port`` supports side-by-side operation: one process can serve
    this synthetic demo workspace while a differently configured process serves
    another workspace on another port. The launcher never shares or mutates the
    other process's workspace.
    """

    workspace = Path(path)
    if port is not None and not (MIN_LAUNCH_PORT <= port <= MAX_LAUNCH_PORT):
        msg = f"port must be between {MIN_LAUNCH_PORT} and {MAX_LAUNCH_PORT}: {port}"
        raise ValueError(msg)
    if not workspace.exists() or not (workspace / "workspace.yaml").exists():
        initialise_workspace(workspace, starter=starter)
    status = workspace_status(workspace)
    if not status.valid_workspace or not status.registry_path.is_file():
        reason = ", ".join(status.messages) or "invalid demo"
        raise ValueError(f"Cannot open {workspace} ({reason}). Choose a new directory.")
    app_path = ENTRYPOINT
    # The demo runs locally. Suppress automatic discovery of internal modules in
    # ui/pages while the explicit router loads, including outside a source checkout.
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_path),
        "--server.address",
        "127.0.0.1",
        "--browser.gatherUsageStats",
        "false",
        "--client.showSidebarNavigation",
        "false",
        "--client.toolbarMode",
        "minimal",
    ]
    if headless:
        command.extend(["--server.headless", "true"])
    if port is not None:
        command.extend(["--server.port", str(port)])
    plan = LaunchPlan(
        command=command,
        workspace=workspace,
        registry=workspace / "registry.sqlite",
        environment={
            "TRAFFICTWIN_WORKSPACE_PATH": str(workspace),
            "TRAFFICTWIN_REGISTRY_PATH": str(workspace / "registry.sqlite"),
            "TRAFFICTWIN_FIXTURE_PATH": str(workspace / "bundles"),
            GROUPED_NAVIGATION_LOCK_ENV: "1",
        },
    )
    if not dry_run:
        run_launch_plan(plan)
    return plan


def run_launch_plan(plan: LaunchPlan) -> None:
    """Start Streamlit after the CLI has printed its instructions."""

    env = {**os.environ, **plan.environment}
    # An example must never activate a source configured in the parent shell.
    for key in ("BODS_API_KEY", "NATIONAL_HIGHWAYS_API_KEY", "TRAFFICTWIN_TOS_DATA_PATH"):
        env.pop(key, None)
    result = subprocess.run(plan.command, env=env, check=False)  # noqa: S603 - fixed argv, no shell
    if result.returncode:
        raise RuntimeError(
            f"Streamlit exited with status {result.returncode}. "
            "If the port is in use, try --port 8502."
        )
