"""A published comparison must stay usable without its temporary staging directory."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from traffictwin.ingestion.bundle import BundleValidationResult
from traffictwin.storage.registry import Registry
from traffictwin.synthetic.whatif_pair import (
    WhatIfPairError,
    WhatIfPairRequest,
    WhatIfVariationOverrides,
    generate_whatif_pair,
    load_saved_whatif_pair,
)
from traffictwin.ui.services.models import ServiceError
from traffictwin.ui.services.saved_runs import inspect_saved_item, saved_items


def _request() -> WhatIfPairRequest:
    return WhatIfPairRequest(
        baseline_preset="baseline",
        pair_name="school-run",
        experiment_id="exp-saved",
        variation_overrides=WhatIfVariationOverrides(vehicle_count=25),
    )


def _create(workspace: Path) -> tuple[Path, Path]:
    db = workspace / "registry.sqlite"
    first = generate_whatif_pair(_request(), registry_path=db, workspace_path=workspace)
    return workspace / "bundles" / first.pair_id, db


def _assert_publication(root: Path, db: Path) -> None:
    pair = load_saved_whatif_pair(root)
    registry = Registry(db)
    records = {r.bundle_id: r for r in registry.list_bundle_import_records()}
    assert len(records) == 2
    for role, result in (("baseline", pair.baseline), ("variation", pair.variation)):
        assert result.manifest is not None
        record = records[result.manifest.bundle.bundle_id]
        assert Path(record.source_reference) == root / role == result.source
        assert registry.get_run(record.run_id).source_bundle == str(result.source)
        assert record.fingerprint == result.fingerprint
        assert getattr(pair.receipt, f"{role}_bundle_fingerprint") == result.fingerprint


def test_registry_points_to_final_paths_in_both_tables(tmp_path: Path) -> None:
    root, db = _create(tmp_path)
    _assert_publication(root, db)
    raw = (root / "whatif_receipt.json").read_text()
    assert str(tmp_path) not in raw and "staging-" not in raw
    assert "variation_bundle_fingerprint" in raw
    other = tmp_path / "another-registry.sqlite"
    generate_whatif_pair(_request(), registry_path=other, workspace_path=tmp_path)
    _assert_publication(root, other)


def _set_path(db: Path, role: str, path: Path) -> None:
    registry = Registry(db)
    record = next(
        r for r in registry.list_bundle_import_records() if r.run_id.endswith(f"-{role}-7")
    )
    original = registry.get_run(record.run_id)
    payload = original.model_copy(update={"source_bundle": str(path)}).model_dump_json()
    with closing(sqlite3.connect(db)) as connection, connection:
        connection.execute("UPDATE runs SET payload=? WHERE run_id=?", (payload, record.run_id))
        connection.execute(
            "UPDATE bundle_imports SET source_reference=? WHERE run_id=?",
            (str(path), record.run_id),
        )


def test_only_explicit_retry_repairs_the_old_temporary_paths(tmp_path: Path) -> None:
    root, db = _create(tmp_path)
    staging = root.parent / f".{root.name}-staging-a0123_wz"
    receipt = root / "whatif_receipt.json"
    data = json.loads(receipt.read_text())
    for role in ("baseline", "variation"):
        _set_path(db, role, staging / role)
        del data[f"{role}_bundle_fingerprint"]
    receipt.write_text(json.dumps(data))
    before = db.read_bytes()
    saved = load_saved_whatif_pair(root)
    assert saved.baseline.source == root / "baseline" and db.read_bytes() == before
    retry = generate_whatif_pair(_request(), registry_path=db, workspace_path=tmp_path)
    assert retry.status == "already_exists"
    assert json.loads(receipt.read_text()) == data
    _assert_publication(root, db)

    # Never relocate another copy or an unrelated import on an idempotent retry.
    independent = tmp_path / "other" / staging.name / "baseline"
    _set_path(db, "baseline", independent)
    generate_whatif_pair(_request(), registry_path=db, workspace_path=tmp_path)
    assert retry.baseline_run_id is not None
    assert Registry(db).get_run(retry.baseline_run_id).source_bundle == str(independent)


@pytest.mark.parametrize("change", ["receipt", "run", "content", "path", "symlink", "root_link"])
def test_mismatched_pairs_are_never_reconciled(tmp_path: Path, change: str) -> None:
    root, db = _create(tmp_path)
    raw = db.read_bytes()
    receipt = root / "whatif_receipt.json"
    data = json.loads(receipt.read_text())
    if change == "receipt":
        data["variation_bundle_fingerprint"] = "a" * 64
    if change == "run":
        data["baseline_run_id"] = data["variation_run_id"]
    if change == "content":
        # This still parses and validates, but is a different saved bundle.
        path = root / "variation" / "manifest.yaml"
        path.write_text(path.read_text() + "\n")
    if change == "path":
        data["baseline_bundle_path"] = str(tmp_path)
    receipt.write_text(json.dumps(data))
    if change == "symlink":
        moved = root / "baseline"
        moved.rename(tmp_path / "elsewhere")
        moved.symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    if change == "root_link":
        root.rename(tmp_path / "elsewhere")
        root.symlink_to(tmp_path / "elsewhere", target_is_directory=True)

    with pytest.raises(WhatIfPairError):
        load_saved_whatif_pair(root)
    fresh_db = tmp_path / "fresh.sqlite"
    with pytest.raises(WhatIfPairError):
        generate_whatif_pair(_request(), registry_path=fresh_db, workspace_path=tmp_path)
    assert not fresh_db.exists() and db.read_bytes() == raw
    assert receipt.is_file()


def test_workbench_discovers_saved_work_without_following_links(tmp_path: Path) -> None:
    root, db = _create(tmp_path)
    before = db.read_bytes()
    link = root.parent / "whatif-alias"
    link.symlink_to(root, target_is_directory=True)
    (tmp_path / "generated").symlink_to(root, target_is_directory=True)
    (root.parent / ".working").mkdir()
    choices = saved_items(tmp_path)
    assert len(choices) == 1
    item = choices[0]
    assert item.folder == root and item.is_pair
    current = inspect_saved_item(item)
    assert not isinstance(current, ServiceError)
    assert current.path == root / "variation" and current.baseline == root / "baseline"
    assert current.vehicles == 25 and current.change_count
    assert db.read_bytes() == before
    (root / "variation" / "manifest.yaml").unlink()
    assert isinstance(inspect_saved_item(item), ServiceError)
    assert db.read_bytes() == before


def test_late_publication_does_not_lose_its_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from traffictwin.synthetic import whatif_pair as pairs

    dest = tmp_path / "bundles" / pairs.pair_id_for_request(_request())
    rival_receipt = dest / "whatif_receipt.json"
    real_validate = pairs.validate_bundle

    def publish_during_validation(path: Path) -> BundleValidationResult:
        if path.name == "variation":
            dest.mkdir()
            rival_receipt.write_text("other writer")
        return real_validate(path)

    monkeypatch.setattr(pairs, "validate_bundle", publish_during_validation)
    with pytest.raises(WhatIfPairError):
        _create(tmp_path)
    assert rival_receipt.read_text() == "other writer"
    assert list(dest.iterdir()) == [rival_receipt]
    assert not (tmp_path / "registry.sqlite").exists()


def test_mismatched_ledger_does_not_change_the_registry(tmp_path: Path) -> None:
    root, db = _create(tmp_path)
    before = db.read_bytes()
    receipt = root / "whatif_receipt.json"
    data = json.loads(receipt.read_text())
    data["changed_parameters"] = []
    receipt.write_text(json.dumps(data))
    with pytest.raises(WhatIfPairError, match="different inputs"):
        generate_whatif_pair(_request(), registry_path=db, workspace_path=tmp_path)
    assert db.read_bytes() == before


def test_replay_switches_between_saved_baseline_and_variation(tmp_path: Path) -> None:
    from traffictwin.ui.pages.operations import _preferred_replay_path, _replay_bundle_label
    from traffictwin.ui.services import list_replay_bundles_for_ui

    root, _ = _create(tmp_path)
    inputs = list_replay_bundles_for_ui(root.parent, current_path=root / "variation")
    assert {item.path for item in inputs} == {root / "baseline", root / "variation"}
    assert _preferred_replay_path(inputs, str(root / "baseline")) == str(root / "baseline")
    labels = [_replay_bundle_label(item) for item in inputs]
    assert labels == [
        "Baseline · school-run — 20 vehicles, no incident records",
        "Variation · school-run — 25 vehicles, no incident records",
    ]
    (root / "whatif_receipt.json").unlink()
    inputs = list_replay_bundles_for_ui(root.parent, current_path=root / "variation")
    assert [item.path for item in inputs] == [root / "variation"]


def test_tasks_only_replay_never_implies_zero_vehicles(tmp_path: Path) -> None:
    from traffictwin.synthetic.bundles import write_synthetic_bundle
    from traffictwin.synthetic.scenarios import preset_config
    from traffictwin.ui.pages.operations import _replay_bundle_label
    from traffictwin.ui.services import list_replay_bundles_for_ui

    write_synthetic_bundle(preset_config("partial_evidence"), tmp_path / "partial_evidence")
    (choice,) = list_replay_bundles_for_ui(tmp_path)
    assert _replay_bundle_label(choice) == (
        "Partial Evidence — no vehicle samples, no incident records"
    )
