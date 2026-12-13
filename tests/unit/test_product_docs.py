"""The maintained first-visit guides must work in a fresh checkout."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from typer.main import get_command

from traffictwin.cli import app

ROOT = Path(__file__).resolve().parents[2]
GUIDES = [
    "README.md",
    "CONTRIBUTING.md",
    "docs/index.md",
    "docs/reference-index.md",
    "docs/reference/generated/command_index.md",
    "docs/cli_reference.md",
    "docs/api_reference.md",
    "docs/metrics_catalogue.md",
    "docs/developer_guide.md",
    "docs/release_guide.md",
    "docs/report_export.md",
    "docs/doctor.md",
    "docs/data_contract.md",
    "docs/security_and_privacy.md",
    "docs/limitations_and_future_work.md",
    "docs/demo_quickstart.md",
    "docs/demo_script.md",
    "docs/demo_checklist.md",
    "deploy/README.md",
    "docs/history/handoffs/README.md",
    "docs/standalone_demo.md",
    "docs/deployment.md",
    "docs/user_guide.md",
    "docs/integration/sumo_output_adapter.md",
    "docs/integration/sumo_controlled_execution.md",
    "docs/v07_usage.md",
    "docs/v07_navigation.md",
    "examples/README.md",
    "examples/standalone/README.md",
    "examples/demo/README.md",
]


def _headings(path: Path) -> set[str]:
    # GitHub removes punctuation but keeps the spaces around an ampersand.
    titles = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-") for title in titles}


@pytest.mark.parametrize("guide", GUIDES)
def test_guide_references_exist(guide: str) -> None:
    path = ROOT / guide
    links = re.findall(r"\]\(([^()\s]+)\)", path.read_text(encoding="utf-8"))
    assert links
    for link in links:
        parts = urlsplit(link)
        if parts.scheme or parts.netloc:
            continue
        target = (path.parent / unquote(parts.path)).resolve() if parts.path else path
        assert target.is_relative_to(ROOT) and target.exists(), link
        if parts.fragment and target.suffix.lower() == ".md":
            assert unquote(parts.fragment) in _headings(target), link


def test_public_command_tree_is_fully_documented() -> None:
    directory = ROOT / "docs/reference/generated"
    entries = json.loads((directory / "cli_help.json").read_text(encoding="utf-8"))["commands"]
    index = (directory / "command_index.md").read_text(encoding="utf-8")
    names = set()
    pending: list[tuple[str, object]] = [("traffictwin", get_command(app))]
    while pending:
        name, node = pending.pop()
        names.add(name)
        for key, child in getattr(node, "commands", {}).items():
            if not child.hidden:
                pending.append((f"{name} {key}", child))
    assert {entry["command"] for entry in entries} == names
    assert len(entries) == len(names)
    assert all(f"`{name}`" in index for name in names if name != "traffictwin")


def test_generated_help_matches_console_with_long_usage_line() -> None:
    reference = ROOT / "docs/reference/generated/cli_help.json"
    entries = json.loads(reference.read_text(encoding="utf-8"))["commands"]
    entry = next(e for e in entries if e["args"] == ["provenance", "difference-contributors"])
    env = dict(
        os.environ,
        COLUMNS="100",
        NO_COLOR="1",
        TERM="dumb",
        TERMINAL_WIDTH="100",
        _TYPER_FORCE_DISABLE_TERMINAL="1",
    )
    result = subprocess.run(  # noqa: S603 - fixed module and read-only help
        [sys.executable, "-m", "traffictwin", "provenance", "difference-contributors", "--help"],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.stdout == entry["stdout"]
    assert result.stderr == entry["stderr"] == ""
