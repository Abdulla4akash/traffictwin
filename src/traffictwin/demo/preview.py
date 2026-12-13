"""Synthetic comparison presets and named traces shared by the two demo views."""

from __future__ import annotations

from traffictwin.canonical.tables import CanonicalTables
from traffictwin.ingestion.bundle import BundleValidationResult

EXAMPLE_TITLES = {
    "stressed_demand": "Stressed demand",
    "infrastructure_bottleneck": "Infrastructure bottleneck",
    "under_offloading": "Under-offloading",
    "mixed_fault": "Mixed fault",
    "partial_evidence": "Partial evidence",
    "s5_stadium_event_siting": "Stadium event",
    "s6_road_clearing_corridor": "Road clearing",
}


SIGNALS = {
    "RSU load": "Utilisation · rsu-1 (%)",
    "Traffic speed": "Speed · sensor-corridor-a (m/s)",
    "Queue": "Waiting tasks · rsu-1",
}


def is_demo_scenario(bundle: BundleValidationResult, scenario: str) -> bool:
    """Require the standalone experiment, synthetic source, and matching seed identity."""

    manifest = bundle.manifest
    seed = bundle.seed
    return bool(
        bundle.report.may_import
        and manifest is not None
        and manifest.environment.name == "synthetic"
        and manifest.run.experiment_id == "exp-standalone-demo"
        and manifest.run.seed_id == f"seed-{scenario}"
        and seed is not None
        and seed.seed_id == manifest.run.seed_id
    )


def trace_samples(tables: CanonicalTables, signal: str) -> list[tuple[float, float | None]]:
    """Plot raw samples of a single named source. Never pool different sensors or RSUs."""

    if signal == "Traffic speed":
        return [
            (row.timestamp_s, row.average_speed_mps)
            for row in tables.traffic
            if row.sensor_id == "sensor-corridor-a"
        ]
    result: list[tuple[float, float | None]] = []
    for sample in tables.infrastructure:
        if sample.rsu_id != "rsu-1":
            continue
        fraction = sample.utilisation_fraction
        value = (
            (None if fraction is None else 100 * fraction)
            if signal == "RSU load"
            else sample.queue_length
        )
        result.append((sample.timestamp_s, value))
    return result
