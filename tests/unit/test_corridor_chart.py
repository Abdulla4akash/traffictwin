from __future__ import annotations

from traffictwin.canonical.records import IncidentRecord, VehicleStateRecord
from traffictwin.canonical.tables import CanonicalTables
from traffictwin.ui.charts import corridor_figure, corridor_snapshot_rows


def test_corridor_figure_uses_only_coordinate_history_up_to_replay_time() -> None:
    tables = CanonicalTables(
        vehicles=[
            VehicleStateRecord(
                source_file="vehicle_state.csv",
                source_row=2,
                timestamp_s=0,
                vehicle_id="v1",
                x=0,
                y=1,
            ),
            VehicleStateRecord(
                source_file="vehicle_state.csv",
                source_row=3,
                timestamp_s=10,
                vehicle_id="v1",
                x=5,
                y=1,
            ),
            VehicleStateRecord(
                source_file="vehicle_state.csv",
                source_row=4,
                timestamp_s=20,
                vehicle_id="v1",
                x=10,
                y=1,
            ),
        ],
        incidents=[
            IncidentRecord(
                source_file="incidents.csv",
                source_row=2,
                incident_id="i1",
                timestamp_s=5,
                incident_type="synthetic_closure",
                location="corridor-a",
                duration_s=20,
            )
        ],
    )

    rows = corridor_snapshot_rows(tables, 10)
    figure = corridor_figure(tables, 10)

    assert len(rows) == 2
    assert figure is not None
    assert len(figure.data) == 2
    assert list(figure.data[0].x) == [0, 5]
    assert figure.layout.annotations[0].text.startswith("Active incident metadata")


def test_corridor_figure_is_unavailable_without_complete_coordinates() -> None:
    tables = CanonicalTables(
        vehicles=[
            VehicleStateRecord(
                source_file="vehicle_state.csv",
                source_row=2,
                timestamp_s=0,
                vehicle_id="v1",
            )
        ]
    )

    assert corridor_figure(tables, 0) is None


def test_fleet_has_bounded_trace_count_no_future_values_and_no_link_between_vehicles() -> None:
    tables = CanonicalTables(
        vehicles=[
            VehicleStateRecord(
                source_file="vehicle_state.csv",
                source_row=i + 2,
                timestamp_s=t,
                vehicle_id=f"veh-{i}",
                x=float(10 * i + t),
                y=i,
            )
            for i in range(100)
            for t in [0, 1, 2, 3]
        ]
    )
    figure = corridor_figure(tables, 2)
    assert figure is not None
    assert len(figure.data) == 2
    trails, points = figure.data
    assert list(trails.x)[:5] == [1.0, 2.0, None, 11.0, 12.0]
    assert not trails.connectgaps
    assert points.mode == "markers"
    assert len(points.x) == 100
    assert {record[0] for record in points.customdata} == {2.0}
    assert list(points.x) == [float(str(label).split("-")[-1]) * 10 + 2 for label in points.text]


def test_source_series_does_not_join_separate_sensors_or_fill_missing_values() -> None:
    from traffictwin.ui.charts import source_series_figure

    rows: list[dict[str, object]] = [
        {"id": "b", "timestamp_s": 1.0, "count": 0, "speed": None},
        {"id": "a", "timestamp_s": 2.0, "count": None, "speed": None},
        {"id": "a", "timestamp_s": 1.0, "count": 4, "speed": None},
    ]
    figure = source_series_figure(
        rows, group="id", measure="count", title="Traffic", unit="Vehicles"
    )
    assert figure is not None
    assert [trace.name for trace in figure.data] == ["a", "b"]
    assert list(figure.data[0].y) == [4, None]
    assert list(figure.data[1].y) == [0]
    assert (
        source_series_figure(rows, group="id", measure="speed", title="Speed", unit="m/s") is None
    )
