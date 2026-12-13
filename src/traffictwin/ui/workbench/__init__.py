"""Paths shared by the installed front end and the two workspace launchers."""

from pathlib import Path

ENTRYPOINT = Path(__file__).resolve().with_name("app.py")
_UI_DIR = ENTRYPOINT.parent.parent


def page_path(script: str) -> str:
    """Resolve a registered page relative to the package, independent of launch location."""

    return str(_UI_DIR / script)
