"""Presentation of scalar metrics shared by the workbench and offline reports."""

from __future__ import annotations

from math import isfinite


def format_measurement(value: object, unit: str | None, *, change: bool = False) -> str:
    """Format a recorded value or signed delta. Never derive a missing change."""

    if isinstance(value, bool) or not isinstance(value, int | float):
        return "Unavailable"
    if isinstance(value, float) and not isfinite(value):
        return "Unavailable"
    ratio = unit in {"ratio", "fraction"}
    amount = value * 100 if ratio else value
    digits = 2 if ratio and change else 1
    # Preserve small non-zero changes that would otherwise round to zero.
    if amount == 0:
        number = "0"
    elif abs(amount) < 0.5 * 10**-digits:
        number = f"{amount:.3g}"
    elif isinstance(amount, int):
        number = str(amount)
    else:
        number = f"{amount:.{digits}f}"
        if not ratio:
            number = number.rstrip("0").rstrip(".")
    if change and value > 0:
        number = "+" + number
    if ratio:
        return number + (" pp" if change else "%")
    if unit == "tasks" and abs(value) == 1:
        unit = "task"
    return f"{number} {unit}" if unit and unit != "count" else number
