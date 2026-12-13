"""Keep AppTest on the page reached through TrafficTwin's real sidebar."""

from __future__ import annotations

from streamlit.testing.v1 import AppTest
from streamlit.util import calc_hash


def open_workspace_tool(app: AppTest, route: str, *, timeout: int = 10) -> None:
    """Navigate via the widget and preserve the destination for subsequent actions.

    AppTest keeps the initial URL on its next run after st.switch_page. Its public
    switch_page helper hashes the script filename, which differs from our explicit
    URL paths (e.g. bundle_import.py is /bundle-import). A browser sends the hash
    of the registered URL on each interaction. Only the test client needs this.
    """

    assert app.session_state["_v07_navigation_active"] is True
    app.selectbox(key="_tt_tool").select(route).run(timeout=timeout)
    assert not app.exception
    app._page_hash = calc_hash(route)
