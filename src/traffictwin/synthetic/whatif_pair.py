"""Deterministic one-click what-if baseline/variation pair orchestration (V2-S1).

This module is the single pair-orchestration service for V2-S1.  It reuses:

* existing synthetic configuration types (:mod:`traffictwin.synthetic.config`)
* existing preset catalogue (:mod:`traffictwin.synthetic.scenarios`)
* deterministic local generator (:mod:`traffictwin.synthetic.bundles`)
* ordinary bundle validation and import (:mod:`traffictwin.ingestion.bundle`)
* existing registry types (:mod:`traffictwin.storage.registry`)

The page ``What-If Studio`` is a thin Streamlit wrapper over this service.
No network, provider, SUMO or VEC dependency exists.

Guarantees (V2-S1 § Transaction and Rollback, Idempotency):

* Build deterministic baseline and variation configs.
* Stage outside final locations.
* Generate both, validate both through the ordinary validation path.
* Confirm pair compatibility / expected identities.
* Publish both only when all checks pass.
* Register both using existing registry services.
* Set session state only after publication/registration (UI responsibility).
* On any failure: no partial bundle, no partial registry, staging removed,
  unrelated data preserved, typed user-readable failure returned,
  no broad destructive overwrite.

Evidence wording is synthetic/deterministic/local and explicitly not
Manchester, not live, not SUMO/VEC.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing, suppress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from traffictwin.domain.enums import ExecutionMode, TaskClass
from traffictwin.ingestion.bundle import BundleValidationResult
from traffictwin.ingestion.bundle import (
    import_validated_bundle as import_validated_bundle,
)
from traffictwin.ingestion.bundle import (
    validate_bundle as validate_bundle,
)
from traffictwin.storage.registry import Registry
from traffictwin.storage.registry import RegistryConflictError as RegistryConflictError
from traffictwin.synthetic.bundles import write_synthetic_bundle as write_synthetic_bundle
from traffictwin.synthetic.config import (
    IncidentSpec,
    SyntheticPolicyProfile,
    SyntheticScenarioConfig,
)
from traffictwin.synthetic.scenarios import preset_config

# ---------------------------------------------------------------------------
# typed contracts
# ---------------------------------------------------------------------------

_ALLOWED_VARIATION_FIELDS = frozenset(
    {
        "incident_enabled",
        "incident_type",
        "incident_location",
        "incident_start_s",
        "incident_duration_s",
        "incident_severity",
        "lanes_closed",
        "event_demand_multiplier",
        "congestion_multiplier",
        "vehicle_count",
        "task_arrival_rate",
        "task_mix_t1",
        "task_mix_t2",
        "task_mix_t3",
        "rsu_count",
        "rsu_capacity",
        "policy_profile",
        "random_seed",
        "duration_s",
        "trip_count",
    }
)

_PAIR_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class WhatIfChangedParameter(BaseModel):
    """One changed field between baseline and variation."""

    model_config = ConfigDict(extra="forbid")

    field_path: str = Field(min_length=1)
    baseline_value: Any
    variation_value: Any
    unit: str | None = None
    semantic_label: str | None = None


class WhatIfVariationOverrides(BaseModel):
    """Closed intervention set for V2-S1.

    Every field is optional; ``None`` means unchanged from baseline.
    """

    model_config = ConfigDict(extra="forbid")

    incident_enabled: bool | None = None
    incident_type: str | None = None
    incident_location: str | None = None
    incident_start_s: float | None = None
    incident_duration_s: float | None = None
    incident_severity: str | None = None
    lanes_closed: int | None = None
    event_demand_multiplier: float | None = None
    congestion_multiplier: float | None = None
    vehicle_count: int | None = None
    task_arrival_rate: float | None = None
    task_mix_t1: float | None = None
    task_mix_t2: float | None = None
    task_mix_t3: float | None = None
    rsu_count: int | None = None
    rsu_capacity: float | None = None
    policy_profile: str | None = None
    random_seed: int | None = None
    duration_s: float | None = None
    trip_count: int | None = None


class WhatIfPairRequest(BaseModel):
    """Typed request for a baseline/variation pair."""

    model_config = ConfigDict(extra="forbid")

    baseline_preset: str = Field(min_length=1)
    pair_name: str = Field(
        min_length=1, description="sanitised human name, e.g. 'congestion-pulse'"
    )
    experiment_id: str = Field(default="exp-whatif-demo", min_length=1)
    baseline_random_seed: int = Field(default=7, ge=0)
    variation_overrides: WhatIfVariationOverrides = Field(default_factory=WhatIfVariationOverrides)
    # workspace/output target: exactly one should be supplied
    output_root: Path | None = None

    @field_validator("pair_name")
    @classmethod
    def validate_pair_name(cls, value: str) -> str:
        sanitised = sanitise_pair_name(value)
        if not _PAIR_NAME_RE.match(sanitised):
            raise ValueError(
                "pair_name must be lowercase alphanumeric and hyphens, e.g. 'congestion-pulse'"
            )
        return sanitised

    @field_validator("baseline_preset")
    @classmethod
    def validate_preset(cls, value: str) -> str:
        # defer strict preset existence to service; keep minimal
        if not value.strip():
            raise ValueError("baseline_preset must not be empty")
        return value.strip()


class WhatIfPairReceipt(BaseModel):
    """Result returned to UI after attempting pair generation."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "already_exists"]
    pair_id: str
    request_fingerprint: str
    pair_fingerprint: str
    experiment_id: str
    baseline_scenario_id: str
    variation_scenario_id: str
    baseline_bundle_id: str | None = None
    variation_bundle_id: str | None = None
    baseline_bundle_fingerprint: str | None = None
    variation_bundle_fingerprint: str | None = None
    baseline_run_id: str | None = None
    variation_run_id: str | None = None
    baseline_bundle_path: str | None = None
    variation_bundle_path: str | None = None
    changed_parameters: list[WhatIfChangedParameter] = Field(default_factory=list)
    validation_standing: str = "unknown"
    synthetic_label: str = "SYNTHETIC"
    evidence_labels: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    message: str | None = None
    receipt_path: str | None = None


class WhatIfPairError(RuntimeError):
    """Typed failure that maps to a user-readable refusal."""

    def __init__(self, code: str, message: str, detail: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------------------
# helpers: sanitise, fingerprint, pair id, path safety
# ---------------------------------------------------------------------------


def sanitise_pair_name(name: str) -> str:
    """Sanitise a human pair name to lowercase hyphen form."""

    raw = name.strip().lower()
    # replace underscores/spaces with hyphens
    raw = re.sub(r"[\s_]+", "-", raw)
    # keep only alphanumeric and hyphen
    raw = re.sub(r"[^a-z0-9-]", "-", raw)
    raw = re.sub(r"-+", "-", raw).strip("-")
    if not raw:
        return "whatif"
    return raw


def request_fingerprint(request: WhatIfPairRequest) -> str:
    """Deterministic SHA-256 over canonical request JSON (stable ordering)."""

    payload = {
        "baseline_preset": request.baseline_preset,
        "pair_name": sanitise_pair_name(request.pair_name),
        "experiment_id": request.experiment_id,
        "baseline_random_seed": request.baseline_random_seed,
        "variation_overrides": request.variation_overrides.model_dump(
            mode="json", exclude_none=True
        ),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def pair_id_for_request(request: WhatIfPairRequest) -> str:
    """Stable pair identifier: whatif-<sanitised>-<short-digest>."""

    fp = request_fingerprint(request)
    short = fp[:8]
    name = sanitise_pair_name(request.pair_name)
    return f"whatif-{name}-{short}"


def _validated_pair_root(output_root: Path, pair_id: str) -> Path:
    raw = Path(output_root).expanduser()
    if raw.is_symlink():
        raise WhatIfPairError("unsafe_path", f"output root must not be a symlink: {raw}")
    resolved = raw.resolve(strict=False)
    if not str(resolved).strip():
        raise WhatIfPairError("invalid_path", "output root must not be empty")
    protected = (Path.cwd().resolve(), Path.home().resolve())
    for item in protected:
        if resolved == item or item.is_relative_to(resolved):
            raise WhatIfPairError(
                "unsafe_path",
                "output root must not be current, home, root, or ancestor",
            )
    return resolved / pair_id


def _is_safe_containment(candidate: Path, root: Path) -> bool:
    try:
        return candidate.resolve(strict=False).is_relative_to(root.resolve(strict=False))
    except (OSError, ValueError, RuntimeError):
        return False


# ---------------------------------------------------------------------------
# config building
# ---------------------------------------------------------------------------


def build_whatif_configs(
    request: WhatIfPairRequest,
) -> tuple[SyntheticScenarioConfig, SyntheticScenarioConfig]:
    """Build deterministic baseline and variation configs from a request."""

    pair_id = pair_id_for_request(request)
    baseline_scenario_id = f"{pair_id}-baseline"
    variation_scenario_id = f"{pair_id}-variation"

    # baseline from preset — keep original name for clean variation naming
    try:
        preset_baseline = preset_config(
            request.baseline_preset, random_seed=request.baseline_random_seed
        )
    except ValueError as exc:
        raise WhatIfPairError("invalid_preset", str(exc)) from exc

    preset_name = preset_baseline.name
    baseline = preset_baseline.model_copy(
        update={
            "scenario_id": baseline_scenario_id,
            "name": f"{preset_name} — what-if baseline",
            "experiment_id": request.experiment_id,
            "baseline_seed_id": None,
        }
    )

    # variation copies baseline then applies overrides
    overrides = request.variation_overrides
    variation = baseline.model_copy(deep=True)
    variation = variation.model_copy(
        update={
            "scenario_id": variation_scenario_id,
            "name": f"{preset_name} — what-if variation",
            "baseline_seed_id": f"seed-{baseline_scenario_id}",
            "experiment_id": request.experiment_id,
        }
    )

    # scalar overrides
    if overrides.random_seed is not None:
        variation = variation.model_copy(update={"random_seed": overrides.random_seed})
    if overrides.congestion_multiplier is not None:
        variation = variation.model_copy(
            update={"congestion_multiplier": overrides.congestion_multiplier}
        )
    if overrides.vehicle_count is not None:
        variation = variation.model_copy(update={"vehicle_count": overrides.vehicle_count})
    if overrides.task_arrival_rate is not None:
        variation = variation.model_copy(update={"task_arrival_rate": overrides.task_arrival_rate})
    if overrides.rsu_count is not None:
        variation = variation.model_copy(update={"rsu_count": overrides.rsu_count})
    if overrides.rsu_capacity is not None:
        variation = variation.model_copy(update={"rsu_capacity": overrides.rsu_capacity})
    if overrides.duration_s is not None:
        variation = variation.model_copy(update={"duration_s": overrides.duration_s})
    if overrides.trip_count is not None:
        variation = variation.model_copy(update={"trip_count": overrides.trip_count})
    if overrides.policy_profile is not None:
        try:
            profile = SyntheticPolicyProfile(overrides.policy_profile)
        except ValueError as exc:
            raise WhatIfPairError(
                "invalid_policy", f"unknown policy_profile: {overrides.policy_profile}"
            ) from exc
        variation = variation.model_copy(update={"policy_behavior": profile})

    # task mix
    if (
        overrides.task_mix_t1 is not None
        or overrides.task_mix_t2 is not None
        or overrides.task_mix_t3 is not None
    ):
        t1 = (
            overrides.task_mix_t1
            if overrides.task_mix_t1 is not None
            else float(baseline.task_class_mix[TaskClass.T1])
        )
        t2 = (
            overrides.task_mix_t2
            if overrides.task_mix_t2 is not None
            else float(baseline.task_class_mix[TaskClass.T2])
        )
        t3 = (
            overrides.task_mix_t3
            if overrides.task_mix_t3 is not None
            else float(baseline.task_class_mix[TaskClass.T3])
        )
        total = t1 + t2 + t3
        if abs(total - 1.0) > 1e-6:
            raise WhatIfPairError("invalid_task_mix", f"task mix must sum to 1.0; got {total:.6f}")
        variation = variation.model_copy(
            update={"task_class_mix": {TaskClass.T1: t1, TaskClass.T2: t2, TaskClass.T3: t3}}
        )

    # incident handling — single authoritative flow
    if overrides.incident_enabled is not None:
        if overrides.incident_enabled and not variation.incident_schedule:
            variation = variation.model_copy(
                update={
                    "incident_schedule": [
                        IncidentSpec(
                            timestamp_s=overrides.incident_start_s
                            if overrides.incident_start_s is not None
                            else 60.0,
                            incident_type=overrides.incident_type or "synthetic_incident",
                            location=overrides.incident_location or "synthetic-corridor-a",
                            severity=overrides.incident_severity or "moderate",
                            duration_s=overrides.incident_duration_s
                            if overrides.incident_duration_s is not None
                            else 60.0,
                            lanes_closed=overrides.lanes_closed,
                            demand_multiplier=overrides.event_demand_multiplier
                            if overrides.event_demand_multiplier is not None
                            else 1.0,
                        )
                    ]
                }
            )
        elif not overrides.incident_enabled and variation.incident_schedule:
            variation = variation.model_copy(update={"incident_schedule": []})
    # if incident present, apply any field overrides
    if variation.incident_schedule:
        incident = variation.incident_schedule[0]
        patch: dict[str, Any] = {}
        if overrides.incident_type is not None:
            patch["incident_type"] = overrides.incident_type
        if overrides.incident_location is not None:
            patch["location"] = overrides.incident_location
        if overrides.incident_severity is not None:
            patch["severity"] = overrides.incident_severity
        if overrides.incident_start_s is not None:
            patch["timestamp_s"] = overrides.incident_start_s
        if overrides.incident_duration_s is not None:
            patch["duration_s"] = overrides.incident_duration_s
        if overrides.lanes_closed is not None:
            patch["lanes_closed"] = overrides.lanes_closed
        if overrides.event_demand_multiplier is not None:
            patch["demand_multiplier"] = overrides.event_demand_multiplier
        if patch:
            variation = variation.model_copy(
                update={"incident_schedule": [incident.model_copy(update=patch)]}
            )

    return baseline, variation


def compute_changed_ledger(
    baseline: SyntheticScenarioConfig,
    variation: SyntheticScenarioConfig,
) -> list[WhatIfChangedParameter]:
    """Deterministic changed-parameter ledger: canonical field paths, ordered, no unchanged rows."""

    ledger: list[WhatIfChangedParameter] = []

    # helper to add
    def add(
        path: str, b: object, v: object, unit: str | None = None, label: str | None = None
    ) -> None:
        if b != v:
            ledger.append(
                WhatIfChangedParameter(
                    field_path=path,
                    baseline_value=_serialise_value(b),
                    variation_value=_serialise_value(v),
                    unit=unit,
                    semantic_label=label,
                )
            )

    # incident
    b_has = bool(baseline.incident_schedule)
    v_has = bool(variation.incident_schedule)
    if b_has != v_has:
        add("incident_schedule.enabled", b_has, v_has, label="incident enabled")
    if b_has and v_has:
        b_inc = baseline.incident_schedule[0]
        v_inc = variation.incident_schedule[0]
        add("incident_schedule[0].incident_type", b_inc.incident_type, v_inc.incident_type)
        add("incident_schedule[0].location", b_inc.location, v_inc.location)
        add("incident_schedule[0].severity", b_inc.severity, v_inc.severity)
        add("incident_schedule[0].timestamp_s", b_inc.timestamp_s, v_inc.timestamp_s, unit="s")
        add("incident_schedule[0].duration_s", b_inc.duration_s, v_inc.duration_s, unit="s")
        add("incident_schedule[0].lanes_closed", b_inc.lanes_closed, v_inc.lanes_closed)
        add(
            "incident_schedule[0].demand_multiplier",
            b_inc.demand_multiplier,
            v_inc.demand_multiplier,
            label="event demand multiplier",
        )
    elif b_has and not v_has:
        # removal counts as change already captured via enabled, but also show removal details?
        pass
    elif not b_has and v_has:
        v_inc = variation.incident_schedule[0]
        # show added fields as change from None
        add("incident_schedule[0].incident_type", None, v_inc.incident_type)
        add("incident_schedule[0].location", None, v_inc.location)
        add("incident_schedule[0].timestamp_s", None, v_inc.timestamp_s, unit="s")
        add("incident_schedule[0].duration_s", None, v_inc.duration_s, unit="s")
        add("incident_schedule[0].lanes_closed", None, v_inc.lanes_closed)
        add("incident_schedule[0].demand_multiplier", None, v_inc.demand_multiplier)

    add(
        "congestion_multiplier",
        baseline.congestion_multiplier,
        variation.congestion_multiplier,
        label="congestion/demand multiplier",
    )
    add("vehicle_count", baseline.vehicle_count, variation.vehicle_count)
    add(
        "task_arrival_rate",
        baseline.task_arrival_rate,
        variation.task_arrival_rate,
        unit="rate",
        label="task arrival rate",
    )
    add(
        "task_class_mix.T1",
        float(baseline.task_class_mix[TaskClass.T1]),
        float(variation.task_class_mix[TaskClass.T1]),
        label="T1 share",
    )
    add(
        "task_class_mix.T2",
        float(baseline.task_class_mix[TaskClass.T2]),
        float(variation.task_class_mix[TaskClass.T2]),
        label="T2 share",
    )
    add(
        "task_class_mix.T3",
        float(baseline.task_class_mix[TaskClass.T3]),
        float(variation.task_class_mix[TaskClass.T3]),
        label="T3 share",
    )
    add("rsu_count", baseline.rsu_count, variation.rsu_count)
    add("rsu_capacity", baseline.rsu_capacity, variation.rsu_capacity)
    add(
        "policy_behavior",
        baseline.policy_behavior.value,
        variation.policy_behavior.value,
        label="synthetic policy profile",
    )
    add("random_seed", baseline.random_seed, variation.random_seed, label="reproducibility seed")
    add("duration_s", baseline.duration_s, variation.duration_s, unit="s")
    add("trip_count", baseline.trip_count, variation.trip_count)

    # stable lexical ordering by field_path
    ledger.sort(key=lambda x: x.field_path)
    return ledger


def _serialise_value(value: object) -> object:
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


# ---------------------------------------------------------------------------
# receipt helpers
# ---------------------------------------------------------------------------

EVIDENCE_LABELS = [
    "SYNTHETIC",
    "DETERMINISTIC",
    "LOCAL",
    "NOT_MANCHESTER_OBSERVATION",
    "NOT_LIVE_TRAFFIC_FORECAST",
    "NOT_SUMO_EXECUTION",
    "NOT_VEC_EXECUTION",
    "NOT_RESEARCH_ADMISSION",
]

STUDIO_EVIDENCE_SENTENCE = (
    "This studio generates a deterministic synthetic baseline and intervention "
    "through TrafficTwin's local generator. It does not run SUMO, VEC, a provider feed "
    "or an admitted research campaign."
)


def _receipt_relative_paths(
    pair_root: Path, baseline_path: Path, variation_path: Path
) -> tuple[str, str]:
    # Return relative POSIX paths for receipt (no absolute private path)
    try:
        rel_base = baseline_path.relative_to(pair_root.parent).as_posix()
    except ValueError:
        rel_base = baseline_path.name + "/baseline"
    try:
        rel_var = variation_path.relative_to(pair_root.parent).as_posix()
    except ValueError:
        rel_var = variation_path.name + "/variation"
    return rel_base, rel_var


# ---------------------------------------------------------------------------
# main orchestration
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SavedWhatIfPair:
    """A local receipt and its two validated bundles in their published locations."""

    receipt: WhatIfPairReceipt
    baseline: BundleValidationResult
    variation: BundleValidationResult


def load_saved_whatif_pair(pair_root: Path) -> SavedWhatIfPair:
    """Open a local pair without registering anything or following paths from JSON."""

    error = WhatIfPairError(
        "corrupt_existing_pair",
        "Saved comparison is incomplete or differs from its receipt. Keep it for inspection "
        "and choose a new name.",
    )
    receipt_path = pair_root / "whatif_receipt.json"
    try:
        if pair_root.is_symlink() or receipt_path.is_symlink() or not receipt_path.is_file():
            raise error
        raw = json.loads(receipt_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise error
        digest = raw.get("request_fingerprint")
        if (
            not isinstance(digest, str)
            or not re.fullmatch("[a-f0-9]{64}", digest)
            or raw.get("pair_fingerprint") != digest
            or raw.get("pair_id") != pair_root.name
            or not re.fullmatch(r"whatif-[a-z0-9-]+-" + digest[:8], pair_root.name)
            or raw.get("synthetic_label") != "SYNTHETIC"
            or raw.get("validation_standing") != "accepted"
        ):
            raise error
        results: list[BundleValidationResult] = []
        for role in ("baseline", "variation"):
            folder = pair_root / role
            if (
                folder.is_symlink()
                or not folder.is_dir()
                or any(p.is_symlink() or not p.is_file() for p in folder.iterdir())
                or raw.get(f"{role}_bundle_path") != f"{pair_root.name}/{role}"
            ):
                raise error
            result = validate_bundle(folder)
            manifest = result.manifest
            expected = raw.get(f"{role}_bundle_fingerprint")
            if (
                not result.report.may_import
                or not result.fingerprint
                or manifest is None
                or manifest.bundle.source != "synthetic_fixture"
                or manifest.environment.name != "synthetic"
                or manifest.run.execution_mode is not ExecutionMode.SYNTHETIC
                or manifest.run.experiment_id != raw.get("experiment_id")
                or manifest.run.run_id != raw.get(f"{role}_run_id")
                or manifest.bundle.bundle_id != raw.get(f"{role}_bundle_id")
                or raw.get(f"{role}_scenario_id") != f"{pair_root.name}-{role}"
                or manifest.run.seed_id != f"seed-{pair_root.name}-{role}"
                or (expected is not None and result.fingerprint != expected)
            ):
                raise error
            results.append(result)
        baseline, variation = results
        fields = {k: v for k, v in raw.items() if k in WhatIfPairReceipt.model_fields}
        fields.update(
            status="already_exists",
            baseline_bundle_path=str(baseline.source),
            variation_bundle_path=str(variation.source),
            baseline_bundle_fingerprint=baseline.fingerprint,
            variation_bundle_fingerprint=variation.fingerprint,
            receipt_path=receipt_path.relative_to(pair_root.parent).as_posix(),
            message="Saved comparison validated.",
        )
        return SavedWhatIfPair(WhatIfPairReceipt.model_validate(fields), baseline, variation)
    except (OSError, ValueError, RecursionError) as exc:
        raise error from exc


def _repair_old_staging_paths(pair: SavedWhatIfPair, registry_path: Path) -> None:
    """On explicit retry, repair only matching rows from the original staging bug."""

    root = pair.baseline.source.parent
    with closing(sqlite3.connect(registry_path)) as db, db:
        for result in (pair.baseline, pair.variation):
            if result.manifest is None:
                continue
            run_id = result.manifest.run.run_id
            bundle_id = result.manifest.bundle.bundle_id
            row = db.execute(
                "SELECT b.source_reference, r.payload FROM bundle_imports b "
                "JOIN runs r ON b.run_id = r.run_id "
                "WHERE b.bundle_id = ? AND b.run_id = ? AND b.fingerprint = ?",
                (bundle_id, run_id, result.fingerprint),
            ).fetchone()
            if row is None:
                raise WhatIfPairError("registration_failed", "Saved run record is missing.")
            old = Path(row[0])
            if (
                old.name != result.source.name
                or old.parent.parent != root.parent
                or not re.fullmatch(
                    rf"\.{re.escape(root.name)}-staging-[a-z0-9_]{{8}}", old.parent.name
                )
                or old.parent.exists()
                or old.parent.is_symlink()
            ):
                continue
            payload = json.loads(row[1])
            if payload.get("run_id") != run_id or payload.get("source_bundle") != row[0]:
                continue
            payload["source_bundle"] = str(result.source)
            changed = db.execute(
                "UPDATE runs SET payload = ? WHERE run_id = ? AND payload = ?",
                (json.dumps(payload, ensure_ascii=False, separators=(",", ":")), run_id, row[1]),
            )
            bound = db.execute(
                "UPDATE bundle_imports SET source_reference = ? "
                "WHERE bundle_id = ? AND source_reference = ? AND fingerprint = ?",
                (str(result.source), bundle_id, row[0], result.fingerprint),
            )
            if changed.rowcount != 1 or bound.rowcount != 1:
                raise WhatIfPairError("registration_failed", "Saved run changed during repair.")


def _reconcile_saved_pair(pair: SavedWhatIfPair, registry_path: Path) -> WhatIfPairReceipt:
    """Re-register missing records and keep prior records intact on any failure."""

    receipt = pair.receipt
    created = [False, False]
    try:
        reg = Registry(registry_path)
        reg.initialize()
        records = {r.bundle_id: r for r in reg.list_bundle_import_records()}
        for index, result in enumerate((pair.baseline, pair.variation)):
            if result.manifest is None:
                raise WhatIfPairError("corrupt_existing_pair", "A saved manifest is missing.")
            manifest = result.manifest
            record = records.get(manifest.bundle.bundle_id)
            if record is not None:
                if record.fingerprint != result.fingerprint or record.run_id != manifest.run.run_id:
                    raise WhatIfPairError(
                        "registry_collision", "A different run already uses a saved bundle ID."
                    )
                continue
            registration = import_validated_bundle(result, registry_path)
            created[index] = registration.created
            if not (registration.created or registration.idempotent):
                raise WhatIfPairError("registration_failed", registration.message)
        _repair_old_staging_paths(pair, registry_path)
    except Exception as exc:
        _rollback_on_failure(
            pair_root=pair.baseline.source.parent,
            baseline_final=None,
            variation_final=None,
            registry_path=registry_path,
            baseline_created=created[0],
            variation_created=created[1],
            baseline_bundle_id=receipt.baseline_bundle_id,
            variation_bundle_id=receipt.variation_bundle_id,
            baseline_run_id=receipt.baseline_run_id,
            variation_run_id=receipt.variation_run_id,
        )
        if isinstance(exc, WhatIfPairError):
            raise
        raise WhatIfPairError("registration_failed", f"Re-registration failed: {exc}") from exc
    message = (
        "Saved pair verified and registered."
        if any(created)
        else "Pair exists with same fingerprint; verified."
    )
    return receipt.model_copy(update={"message": message})


def generate_whatif_pair(
    request: WhatIfPairRequest,
    *,
    registry_path: Path,
    workspace_path: Path | None = None,
) -> WhatIfPairReceipt:
    """Generate, validate, publish and register a what-if baseline/variation pair atomically.

    Returns a :class:`WhatIfPairReceipt` with status ``ok`` or ``already_exists``
    on success.  On failure raises :class:`WhatIfPairError` with a user-readable
    message.  No partial publication or registry mutation remains on failure.

    Parameters
    ----------
    request:
        Typed request describing baseline preset and variation overrides.
    registry_path:
        Registry file (e.g. ``workspace/registry.sqlite``).
    workspace_path:
        When provided and ``request.output_root`` is ``None``, pair is published
        under ``workspace_path / "bundles" / pair_id``.
    """

    # -------------------------------------------------
    # 1. build deterministic baseline/variation and ledger
    # -------------------------------------------------
    pair_id = pair_id_for_request(request)
    req_fp = request_fingerprint(request)
    # pair fingerprint is same as request fingerprint (deterministic)
    pair_fp = req_fp

    baseline_cfg, variation_cfg = build_whatif_configs(request)
    ledger = compute_changed_ledger(baseline_cfg, variation_cfg)

    if not ledger:
        raise WhatIfPairError(
            "identical_pair",
            "Baseline and variation are identical — no meaningful field changed. "
            "Change at least one intervention parameter before generating.",
            detail="ledger is empty",
        )

    # resolve output root
    if request.output_root is not None:
        pair_root = _validated_pair_root(request.output_root, pair_id)
    elif workspace_path is not None:
        pair_root = _validated_pair_root(workspace_path / "bundles", pair_id)
    else:
        # fallback to cwd-relative bundles (still validated)
        pair_root = _validated_pair_root(Path.cwd() / "bundles", pair_id)

    baseline_final = pair_root / "baseline"
    variation_final = pair_root / "variation"
    receipt_path = pair_root / "whatif_receipt.json"

    # -------------------------------------------------
    # 2. idempotency / collision checks before work
    # -------------------------------------------------
    if pair_root.is_symlink() or receipt_path.is_symlink():
        raise WhatIfPairError("unsafe_path", "A saved comparison cannot be a symbolic link.")
    if pair_root.exists():
        if not pair_root.is_dir():
            raise WhatIfPairError(
                "destination_exists", f"pair destination is not a directory: {pair_root}"
            )
        if receipt_path.is_file():
            saved = load_saved_whatif_pair(pair_root)
            if (
                saved.receipt.request_fingerprint != req_fp
                or saved.receipt.experiment_id != request.experiment_id
                or saved.receipt.changed_parameters != ledger
            ):
                raise WhatIfPairError(
                    "pair_id_collision",
                    "The existing pair has different inputs. Choose another name.",
                )
            return _reconcile_saved_pair(saved, registry_path)
        # no receipt but directory non-empty -> unrelated or partial
        if any(pair_root.iterdir()):
            raise WhatIfPairError(
                "destination_exists",
                f"Pair destination exists and is not empty: {pair_root}. Choose another name.",
            )

    # ensure parent is safe to write under
    pair_root.parent.mkdir(parents=True, exist_ok=True)

    # -------------------------------------------------
    # 3. stage outside final location
    # -------------------------------------------------
    staging_root: Path | None = None
    baseline_staging: Path | None = None
    variation_staging: Path | None = None
    published = False
    receipt_created = False
    b_bundle_id = v_bundle_id = b_run_id = v_run_id = None
    baseline_created = False
    variation_created = False
    baseline_import_result = None
    variation_import_result = None

    try:
        staging_parent = pair_root.parent
        staging_root = Path(
            tempfile.mkdtemp(prefix=f".{pair_id}-staging-", dir=str(staging_parent))
        )
        baseline_staging = staging_root / "baseline"
        variation_staging = staging_root / "variation"

        # 3a. generate both (uses transactional bundle writer internally)
        try:
            write_synthetic_bundle(baseline_cfg, baseline_staging, overwrite=False)
        except Exception as exc:
            raise WhatIfPairError(
                "baseline_generation_failed", f"Baseline generation failed: {exc}"
            ) from exc

        try:
            write_synthetic_bundle(variation_cfg, variation_staging, overwrite=False)
        except Exception as exc:
            raise WhatIfPairError(
                "variation_generation_failed", f"Variation generation failed: {exc}"
            ) from exc

        # 3b. validate both through ordinary path
        baseline_validation = validate_bundle(baseline_staging)
        if baseline_validation.manifest is None or not baseline_validation.report.may_import:
            detail = "; ".join(f.message for f in baseline_validation.report.findings) or "unknown"
            raise WhatIfPairError(
                "baseline_validation_failed", f"Baseline bundle is not valid: {detail}"
            )

        variation_validation = validate_bundle(variation_staging)
        if variation_validation.manifest is None or not variation_validation.report.may_import:
            detail = "; ".join(f.message for f in variation_validation.report.findings) or "unknown"
            raise WhatIfPairError(
                "variation_validation_failed", f"Variation bundle is not valid: {detail}"
            )

        # 3c. pair compatibility
        # experiment_id must match (already enforced via config)
        if (
            baseline_validation.manifest.run.experiment_id
            != variation_validation.manifest.run.experiment_id
        ):
            raise WhatIfPairError(
                "incompatible_pair",
                "Baseline and variation must belong to the same experiment identity",
            )
        # scenario ids must be distinct and match expected
        if baseline_cfg.scenario_id == variation_cfg.scenario_id:
            raise WhatIfPairError(
                "incompatible_pair", "Baseline and variation scenario IDs must be distinct"
            )
        if variation_cfg.baseline_seed_id != f"seed-{baseline_cfg.scenario_id}":
            raise WhatIfPairError(
                "incompatible_pair", "Variation must link to baseline via baseline_seed_id"
            )
        # provenance synthetic check
        if (
            baseline_validation.manifest.environment.name != "synthetic"
            or variation_validation.manifest.environment.name != "synthetic"
        ):
            raise WhatIfPairError("invalid_provenance", "Both bundles must be synthetic")

        # 4. Both bundles move together. A competing publication or a late file
        # must never become part of this operation's rollback.
        if (
            pair_root.is_symlink()
            or pair_root.exists()
            and (not pair_root.is_dir() or any(pair_root.iterdir()))
        ):
            raise WhatIfPairError("destination_exists", "The pair destination is now occupied.")
        try:
            if pair_root.exists():
                pair_root.rmdir()  # os.replace requires an absent target on Windows.
            staging_root.replace(pair_root)
            staging_root = None
            published = True
        except OSError as exc:
            raise WhatIfPairError("publish_failed", f"Could not publish both runs: {exc}") from exc

        # 5. register both using existing registry services
        # -------------------------------------------------
        registry_path.parent.mkdir(parents=True, exist_ok=True)
        Registry(registry_path).initialize()

        # check existing bundle_id collision before importing
        reg = Registry(registry_path)
        existing_records = {r.bundle_id: r for r in reg.list_bundle_import_records()}
        b_bundle_id = baseline_validation.manifest.bundle.bundle_id
        v_bundle_id = variation_validation.manifest.bundle.bundle_id
        b_run_id = baseline_validation.manifest.run.run_id
        v_run_id = variation_validation.manifest.run.run_id

        # pre-check collisions
        for bid, fp, run_id in (
            (b_bundle_id, baseline_validation.fingerprint, b_run_id),
            (v_bundle_id, variation_validation.fingerprint, v_run_id),
        ):
            if bid in existing_records and existing_records[bid].fingerprint != fp:
                raise WhatIfPairError(
                    "registry_collision",
                    f"Registry already contains bundle_id {bid!r} with different content.",
                )
            # also check run_id collision
            from traffictwin.storage.registry import RegistryNotFoundError

            try:
                reg.get_run(run_id)
                if bid not in existing_records:
                    raise WhatIfPairError(
                        "registry_collision",
                        f"Registry already contains run_id {run_id!r} for a different bundle",
                    )
            except RegistryNotFoundError:
                pass

        # The registry stores this path both on the run and on the import.
        # The bytes were validated in staging and moved by same-filesystem rename.
        baseline_validation = replace(baseline_validation, source=baseline_final)
        variation_validation = replace(variation_validation, source=variation_final)

        # import baseline
        try:
            baseline_import_result = import_validated_bundle(baseline_validation, registry_path)
            if not (baseline_import_result.created or baseline_import_result.idempotent):
                raise WhatIfPairError(
                    "registration_failed",
                    f"Baseline registration failed: {baseline_import_result.message}",
                )
            baseline_created = baseline_import_result.created
        except RegistryConflictError as exc:
            raise WhatIfPairError(
                "registration_failed", f"Baseline registration conflict: {exc}"
            ) from exc
        except WhatIfPairError:
            raise
        except Exception as exc:
            raise WhatIfPairError(
                "registration_failed", f"Baseline registration failed: {exc}"
            ) from exc

        # import variation
        try:
            variation_import_result = import_validated_bundle(variation_validation, registry_path)
            if not (variation_import_result.created or variation_import_result.idempotent):
                raise WhatIfPairError(
                    "registration_failed",
                    f"Variation registration failed: {variation_import_result.message}",
                )
            variation_created = variation_import_result.created
        except RegistryConflictError as exc:
            raise WhatIfPairError(
                "registration_failed", f"Variation registration conflict: {exc}"
            ) from exc
        except WhatIfPairError:
            raise
        except Exception as exc:
            raise WhatIfPairError(
                "registration_failed", f"Variation registration failed: {exc}"
            ) from exc

        # -------------------------------------------------
        # 6. write receipt (no absolute private path)
        # -------------------------------------------------
        rel_baseline, rel_variation = _receipt_relative_paths(
            pair_root, baseline_final, variation_final
        )
        receipt_payload = {
            "pair_id": pair_id,
            "request_fingerprint": req_fp,
            "pair_fingerprint": pair_fp,
            "experiment_id": request.experiment_id,
            "baseline_scenario_id": baseline_cfg.scenario_id,
            "variation_scenario_id": variation_cfg.scenario_id,
            "baseline_bundle_id": b_bundle_id,
            "variation_bundle_id": v_bundle_id,
            "baseline_bundle_fingerprint": baseline_validation.fingerprint,
            "variation_bundle_fingerprint": variation_validation.fingerprint,
            "baseline_run_id": b_run_id,
            "variation_run_id": v_run_id,
            "baseline_bundle_path": rel_baseline,
            "variation_bundle_path": rel_variation,
            "changed_parameters": [p.model_dump(mode="json") for p in ledger],
            "validation_standing": "accepted",
            "synthetic_label": "SYNTHETIC",
            "evidence_labels": EVIDENCE_LABELS,
            "warnings": [],
            "pair_name": sanitise_pair_name(request.pair_name),
            "baseline_preset": request.baseline_preset,
        }
        with receipt_path.open("x", encoding="utf-8") as stream:
            receipt_created = True
            stream.write(json.dumps(receipt_payload, indent=2, sort_keys=True) + "\n")

        return WhatIfPairReceipt(
            status="ok",
            pair_id=pair_id,
            request_fingerprint=req_fp,
            pair_fingerprint=pair_fp,
            experiment_id=request.experiment_id,
            baseline_scenario_id=baseline_cfg.scenario_id,
            variation_scenario_id=variation_cfg.scenario_id,
            baseline_bundle_id=b_bundle_id,
            variation_bundle_id=v_bundle_id,
            baseline_bundle_fingerprint=baseline_validation.fingerprint,
            variation_bundle_fingerprint=variation_validation.fingerprint,
            baseline_run_id=b_run_id,
            variation_run_id=v_run_id,
            baseline_bundle_path=str(baseline_final),
            variation_bundle_path=str(variation_final),
            changed_parameters=ledger,
            validation_standing="accepted",
            synthetic_label="SYNTHETIC",
            evidence_labels=EVIDENCE_LABELS,
            warnings=[],
            message="Pair generated, validated, published and registered.",
            receipt_path=str(
                receipt_path.relative_to(pair_root.parent)
                if _is_safe_containment(receipt_path, pair_root.parent)
                else receipt_path.name
            ),
        )

    except (Exception, KeyboardInterrupt) as exc:
        if receipt_created:
            with suppress(OSError):
                receipt_path.unlink()
        _rollback_on_failure(
            pair_root=pair_root,
            baseline_final=baseline_final if published else None,
            variation_final=variation_final if published else None,
            registry_path=registry_path,
            baseline_created=baseline_created,
            variation_created=variation_created,
            baseline_bundle_id=b_bundle_id,
            variation_bundle_id=v_bundle_id,
            baseline_run_id=b_run_id,
            variation_run_id=v_run_id,
        )
        if isinstance(exc, (WhatIfPairError, KeyboardInterrupt)):
            raise
        raise WhatIfPairError("unexpected_error", f"Pair generation failed: {exc}") from exc
    finally:
        # always remove staging root
        if staging_root is not None and staging_root.exists():
            shutil.rmtree(staging_root, ignore_errors=True)


def _rollback_on_failure(
    *,
    pair_root: Path,
    baseline_final: Path | None,
    variation_final: Path | None,
    registry_path: Path,
    baseline_created: bool,
    variation_created: bool,
    baseline_bundle_id: str | None,
    variation_bundle_id: str | None,
    baseline_run_id: str | None,
    variation_run_id: str | None,
) -> None:
    # remove published directories if this failure was after publish
    for p in (baseline_final, variation_final):
        if p is not None and p.exists():
            shutil.rmtree(p, ignore_errors=True)
    if baseline_final is not None or variation_final is not None:
        with suppress(OSError):
            pair_root.rmdir()  # Never remove unrelated files.
    # registry rollback: delete only rows we created (F-4: idempotent rows preserved)
    try:
        if not registry_path.exists():
            return
        conn = sqlite3.connect(str(registry_path))
        try:
            if baseline_created and baseline_bundle_id:
                conn.execute(
                    "DELETE FROM bundle_imports WHERE bundle_id = ?", (baseline_bundle_id,)
                )
                if baseline_run_id:
                    conn.execute("DELETE FROM runs WHERE run_id = ?", (baseline_run_id,))
                conn.commit()
            if variation_created and variation_bundle_id:
                conn.execute(
                    "DELETE FROM bundle_imports WHERE bundle_id = ?", (variation_bundle_id,)
                )
                if variation_run_id:
                    conn.execute("DELETE FROM runs WHERE run_id = ?", (variation_run_id,))
                conn.commit()
        finally:
            conn.close()
    except Exception:  # noqa: S110
        pass


# ---------------------------------------------------------------------------
# yaml download helper for UI
# ---------------------------------------------------------------------------


def whatif_ledger_to_yaml(ledger: list[WhatIfChangedParameter]) -> str:
    """Return deterministic YAML for a changed-parameter ledger."""

    return yaml.safe_dump(
        [item.model_dump(mode="json") for item in ledger],
        sort_keys=False,
        allow_unicode=False,
    )


def receipt_to_portable_dict(
    receipt: WhatIfPairReceipt, workspace_path: Path | None = None
) -> dict[str, Any]:
    """Return a publication-safe dict for the receipt without absolute local paths.

    Internal runtime receipts keep absolute ``baseline_bundle_path`` /
    ``variation_bundle_path`` for safe filesystem operations and Compare wiring.
    This helper produces the serialised form for download and for the on-disk
    ``whatif_receipt.json`` — only workspace-relative or bundle-relative
    references, plus stable IDs, are retained.
    """

    data = receipt.model_dump(mode="json")
    # Replace absolute bundle paths with portable workspace-relative or pair-relative forms.
    for key in ("baseline_bundle_path", "variation_bundle_path"):
        value = data.get(key)
        if isinstance(value, str) and value:
            p = Path(value)
            # Prefer workspace-relative if workspace is known and containment holds
            portable: str | None = None
            if workspace_path is not None:
                try:
                    ws = Path(workspace_path).resolve(strict=False)
                    # bundle is expected under workspace/bundles/<pair_id>/...
                    # Use relative_to workspace/bundles for portability (matches on-disk)
                    bundles_root = ws / "bundles"
                    try:
                        portable = p.resolve(strict=False).relative_to(bundles_root).as_posix()
                    except (ValueError, OSError, RuntimeError):
                        portable = p.resolve(strict=False).relative_to(ws).as_posix()
                        # strip leading bundles/ to match on-disk pair-relative form
                        if portable.startswith("bundles/"):
                            portable = portable[len("bundles/") :]
                except (ValueError, OSError, RuntimeError):
                    portable = None
            if portable is None:
                # Fallback: pair-relative (<pair_id>/baseline) or just bundle id
                # The on-disk receipt already uses this form; keep it for download
                try:
                    # pair_id is stable; construct pair-relative
                    if receipt.pair_id and receipt.pair_id in value:
                        # Extract suffix after pair_id
                        idx = value.find(receipt.pair_id)
                        portable = value[idx:].replace("\\", "/")
                    else:
                        portable = Path(value).name
                except Exception:
                    portable = Path(value).name
                # Ensure it is not absolute
                if portable.startswith("/"):
                    portable = portable.lstrip("/")
                # Prefer <pair_id>/... form if we can derive it (matches on-disk)
                if "/" not in portable:
                    suffix = "baseline" if "baseline" in key else "variation"
                    portable = f"{receipt.pair_id}/{suffix}"
            data[key] = portable
    # Ensure receipt_path itself is already relative (keep as is)
    # Remove any accidental absolute workspace exposure
    for k, v in list(data.items()):
        if isinstance(v, str) and (v.startswith("/Users/") or v.startswith("/tmp/")):  # noqa: S108
            # Replace with portable fallback — keep ID, not path
            if "bundle_path" in k:
                continue  # already handled
            data[k] = Path(v).name
    return data
