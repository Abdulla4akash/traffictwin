"""Regression tests for examples that travel with the installed product."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from traffictwin.demo.workspace import initialise_workspace
from traffictwin.release.deployment import _site_document, stage_synthetic_demo_site
from traffictwin.resources import EXAMPLES


def test_packaged_examples_preserve_original_sources() -> None:
    fixtures = Path(__file__).parents[1] / "fixtures"
    for source, packaged in [
        ("sumo/square_public", "sumo"),
        ("manifest_inference/value_patterns", "csv"),
        ("resource_strategy/synthetic_study_v1.json", "synthetic_study_v1.json"),
    ]:
        original = fixtures / source
        copy = EXAMPLES / packaged
        if original.is_file():
            assert original.read_bytes() == copy.read_bytes()
        else:
            assert {p.name: p.read_bytes() for p in original.iterdir() if p.is_file()} == {
                p.name: p.read_bytes() for p in copy.iterdir() if p.is_file()
            }


def test_offline_view_stays_local_and_cannot_close_the_data_tag() -> None:
    html = _site_document([{"name": "</script><script>alert(1)</script>"}])
    assert "<script>alert" not in html
    assert "src=" not in html and "fetch(" not in html and "innerHTML" not in html
    assert "__TRAFFICTWIN_" not in html
    assert "\\u003c/script\\u003e" in html


def test_static_demo_uses_exact_inputs_and_keeps_previous_site_on_failure(tmp_path: Path) -> None:
    workspace = tmp_path / "private project"
    initialise_workspace(workspace, starter=True)
    target = tmp_path / "demo"
    original = stage_synthetic_demo_site(workspace, target)
    before = {p.name: p.read_bytes() for p in target.iterdir()}
    index = before["index.html"].decode()
    payload = json.loads(index.split('id="payload">', 1)[1].split("</script>", 1)[0])
    baseline, stress, *_, partial = payload["scenarios"]
    assert stress["deltas"]["task.completion.rate"] == pytest.approx(12 / 54 - 31 / 33)
    assert baseline["traces"]["RSU load"][0] == [0.0, 45.6]
    assert [frame["time"] for frame in stress["frames"]] == list(range(0, 301, 30))
    incident = stress["frames"][5]
    assert incident["arrivals"] == 11 and incident["completions"] == 3
    assert incident["incidents"] == ["synthetic_congestion_pulse (synthetic-corridor-a)"]
    assert not stress["frames"][3]["incidents"] and not stress["frames"][7]["incidents"]
    assert len(incident["vehicles"]) == 20
    assert incident["vehicles"][0] == {
        "id": "veh-001",
        "x": 132.5,
        "y": 3.5,
        "lane": "lane-2",
        "speed": 7.879,
    }
    assert baseline["frames"][5]["arrivals"] == baseline["frames"][5]["completions"] == 7
    assert not partial["frames"]
    assert partial["traces"]["RSU load"] == []
    assert "infra.queue_length.max" not in partial["deltas"]
    assert "private project" not in index
    for artifact in original.artifacts:
        assert hashlib.sha256(before[artifact.path]).hexdigest() == artifact.sha256
        assert str(tmp_path).encode() not in before[artifact.path]
        if artifact.path != "index.html":
            assert f'href="{artifact.path}"' in index

    metrics = workspace / "exports" / "baseline_metrics.json"
    saved = metrics.read_bytes()
    metrics.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Stale or modified"):
        stage_synthetic_demo_site(workspace, target, overwrite=True)
    metrics.write_bytes(saved)
    assert before == {p.name: p.read_bytes() for p in target.iterdir()}

    unrelated = target / "note.txt"
    unrelated.write_text("keep this", encoding="utf-8")
    with pytest.raises(PermissionError, match="unexpected file"):
        stage_synthetic_demo_site(workspace, target, overwrite=True)
    assert unrelated.read_text(encoding="utf-8") == "keep this"
    source = workspace / "bundles" / "stressed_demand" / "seed.yaml"
    source.write_text("private", encoding="utf-8")
    with pytest.raises(ValueError, match="built-in synthetic example"):
        stage_synthetic_demo_site(workspace, target, overwrite=True)
    assert before["index.html"] == (target / "index.html").read_bytes()
