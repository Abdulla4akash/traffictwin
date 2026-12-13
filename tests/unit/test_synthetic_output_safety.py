"""Overwriting an example must never discard other files or the previous working run."""

from __future__ import annotations

from pathlib import Path

import pytest

from traffictwin.ingestion.bundle import validate_bundle
from traffictwin.synthetic import experiments
from traffictwin.synthetic.bundles import write_synthetic_bundle
from traffictwin.synthetic.output import stage_synthetic_output
from traffictwin.synthetic.scenarios import preset_config


def _snapshot(path: Path) -> dict[Path, bytes]:
    return {p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()}


@pytest.mark.parametrize("change", ["unrelated", "extra", "edited", "linked", "import"])
def test_bundle_overwrite_requires_only_verified_synthetic_files(
    tmp_path: Path, change: str
) -> None:
    path = tmp_path / "run"
    if change == "unrelated":
        path.mkdir()
        (path / "note.txt").write_text("my notes", encoding="utf-8")
    else:
        write_synthetic_bundle(preset_config("baseline"), path)
        if change == "extra":
            (path / "note.txt").write_text("my notes", encoding="utf-8")
        if change == "edited":
            (path / "tasks.csv").write_text("edited", encoding="utf-8")
        if change == "linked":
            (path / "seed.yaml").rename(tmp_path / "seed.yaml")
            (path / "seed.yaml").symlink_to(tmp_path / "seed.yaml")
        if change == "import":
            manifest = path / "manifest.yaml"
            manifest.write_text(
                manifest.read_text().replace("source: synthetic_fixture", "source: external")
            )
    before = _snapshot(path)
    with pytest.raises(ValueError, match="Cannot replace"):
        write_synthetic_bundle(preset_config("stressed_demand"), path, overwrite=True)
    assert _snapshot(path) == before
    assert not list(tmp_path.glob(".run-synthetic-*"))


def test_intentional_regeneration_and_late_create(tmp_path: Path) -> None:
    path = write_synthetic_bundle(preset_config("baseline"), tmp_path / "single")
    write_synthetic_bundle(preset_config("stressed_demand"), path, overwrite=True)
    result = validate_bundle(path)
    assert result.report.may_import and result.manifest is not None
    assert result.manifest.run.seed_id == "seed-stressed_demand"

    target = tmp_path / "late"
    with pytest.raises(FileExistsError), stage_synthetic_output(target, overwrite=False):
        target.mkdir()
        (target / "unrelated").write_text("kept")
    assert (target / "unrelated").read_text() == "kept"


def test_demo_runs_and_enclosing_groups_are_preserved(tmp_path: Path) -> None:
    path = tmp_path / "bundles" / "trivial_multi_algorithm"
    (tmp_path / "workspace.yaml").write_text(
        "workspace_type: traffictwin_standalone_demo\n"
        "scenarios:\n- bundle: bundles/trivial_multi_algorithm/balanced-7\n"
    )
    experiments.generate_trivial_multi_algorithm_experiment(path, random_seeds=[7])
    before = _snapshot(path)
    with pytest.raises(ValueError, match="belongs to the demo"):
        experiments.generate_trivial_multi_algorithm_experiment(
            path, random_seeds=[7], overwrite=True
        )
    with pytest.raises(ValueError, match="belongs to the demo"):
        write_synthetic_bundle(preset_config("baseline"), path / "balanced-7", overwrite=True)
    assert _snapshot(path) == before


def test_overwrite_does_not_break_a_saved_pair(tmp_path: Path) -> None:
    target = tmp_path / "bundles" / "whatif-pair"
    b = write_synthetic_bundle(preset_config("baseline"), target / "baseline")
    v = write_synthetic_bundle(preset_config("stressed_demand"), target / "variation")
    (target / "whatif_receipt.json").write_text("{}")
    before = _snapshot(target)
    for bundle in (b, v):
        with pytest.raises(ValueError, match="What-If pair"):
            write_synthetic_bundle(preset_config("baseline"), bundle, overwrite=True)
    assert _snapshot(target) == before


def test_experiment_generation_is_transactional(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "experiment"
    build = experiments.generate_trivial_multi_algorithm_experiment
    paths = build(target, random_seeds=[1])
    assert len(paths) == 3 and all((p / "manifest.yaml").is_file() for p in paths)
    build(target, random_seeds=[2], overwrite=True)
    assert all(not p.exists() for p in paths)
    before = _snapshot(target)
    with monkeypatch.context() as context:

        def failure(*args: object, **kwargs: object) -> None:
            raise RuntimeError("generation stopped")

        context.setattr(experiments, "write_synthetic_bundle", failure)
        with pytest.raises(RuntimeError, match="generation stopped"):
            build(target, random_seeds=[3], overwrite=True)
    assert _snapshot(target) == before
    (target / "notes.md").write_text("do not replace")
    with pytest.raises(ValueError):
        build(target, random_seeds=[3], overwrite=True)
    assert (target / "notes.md").read_text() == "do not replace"


def test_portfolio_only_replaces_a_matching_study(tmp_path: Path) -> None:
    target = tmp_path / "portfolio"
    build = experiments.generate_synthetic_portfolio_study
    fixture = build(target, random_seeds=[1])
    assert len(fixture.bundle_paths) == 15
    assert all((p / "manifest.yaml").is_file() for p in fixture.bundle_paths)
    build(target, random_seeds=[2], overwrite=True)
    (target / "notes").mkdir()
    (target / "notes" / "other").write_text("keep")
    before = _snapshot(target)
    with pytest.raises(ValueError):
        build(target, random_seeds=[3], overwrite=True)
    assert _snapshot(target) == before
