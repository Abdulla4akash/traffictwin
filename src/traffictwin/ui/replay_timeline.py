"""Time bounds and deterministic transport controls for recorded samples."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from traffictwin.canonical.tables import CanonicalTables
from traffictwin.ui.state import ReplayClockState, canonical_timestamps


@dataclass(frozen=True)
class ReplayTimeline:
    """Distinct source times. The cursor can move between recorded frames."""

    timestamps: tuple[float, ...]

    @classmethod
    def from_tables(cls, tables: CanonicalTables, *, positions_only: bool) -> ReplayTimeline:
        if positions_only:
            times = {
                row.timestamp_s
                for row in tables.vehicles
                if row.x is not None and row.y is not None
            }
        else:
            times = set(canonical_timestamps(tables))
        return cls(tuple(sorted(times)))

    @property
    def rate(self) -> float:
        """Recorded seconds per wall second at 1x, targeting a 20-second preview."""

        if len(self.timestamps) < 2:
            return 0.0
        return min(30.0, (self.timestamps[-1] - self.timestamps[0]) / 20)

    def restore(self, saved: ReplayClockState) -> ReplayClockState:
        """Reset on a range change. A single point never starts a timer."""

        if not self.timestamps:
            return ReplayClockState()
        first, last = self.timestamps[0], self.timestamps[-1]
        if (saved.min_timestamp_s, saved.max_timestamp_s) != (first, last) or first == last:
            return ReplayClockState(
                min_timestamp_s=first,
                max_timestamp_s=last,
                current_timestamp_s=min(last, max(first, saved.current_timestamp_s))
                if saved.min_timestamp_s != saved.max_timestamp_s
                else first,
                playback_speed=saved.playback_speed,
            )
        return saved.scrub(saved.current_timestamp_s)

    def tick(self, clock: ReplayClockState, elapsed_s: float) -> ReplayClockState:
        """Advance at the requested speed, without inventing any sample rows."""

        if not clock.playing:
            return clock
        updated = clock.step(max(0.0, elapsed_s) * self.rate)
        if not self.rate or updated.current_timestamp_s >= updated.max_timestamp_s:
            return updated.pause()
        return updated

    def step(self, clock: ReplayClockState, *, forward: bool) -> ReplayClockState:
        """Jump to an adjacent recorded time regardless of playback speed."""

        if not self.timestamps:
            return clock.pause()
        cursor = clock.current_timestamp_s
        if forward:
            index = min(len(self.timestamps) - 1, bisect_right(self.timestamps, cursor))
        else:
            index = max(0, bisect_left(self.timestamps, cursor) - 1)
        return clock.scrub(self.timestamps[index]).pause()
