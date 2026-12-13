"""Read-only examples that ship in wheels and source distributions."""

from pathlib import Path

EXAMPLES = Path(__file__).parent / "examples"

__all__ = ["EXAMPLES"]
