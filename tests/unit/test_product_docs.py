"""The maintained first-visit guides must work in a fresh checkout."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDES = [
    "README.md",
    "CONTRIBUTING.md",
    "docs/index.md",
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
