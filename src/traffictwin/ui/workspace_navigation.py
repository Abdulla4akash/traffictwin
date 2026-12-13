"""A short task list and a keyboard-searchable directory over every registered page."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, cast

import streamlit as st

from traffictwin import __version__
from traffictwin.ui.labels import PAGE_DESCRIPTIONS, UiPage

# Use the existing routes as the single source of truth for icons, titles and scripts.
# The hidden default root and /home are intentionally aliases.
SHORTCUTS = {
    "Workspace": ("home", "whatif-studio", "scenario-builder", "bundle-import", "sumo"),
    "Analysis": ("run-overview", "compare", "replay", "provenance", "reports"),
    "Explore": ("guided-workflow", "manchester", "experimental-results"),
}
SHORT_LABELS = {
    "bundle-import": "Import runs",
    "sumo": "Import SUMO",
    "manchester": "Manchester",
    "provenance": "Provenance",
}
_DESCRIPTIONS = {page.value: description for page, description in PAGE_DESCRIPTIONS.items()}


class _Page(Protocol):
    title: str
    icon: str
    url_path: str


@dataclass(frozen=True)
class Tool:
    group: str
    page: _Page

    @property
    def label(self) -> str:
        return f"{self.page.title} · {self.group}"

    @property
    def help(self) -> str:
        return _DESCRIPTIONS.get(self.page.title, self.label)


def tool_directory(pages: dict[str, list[object]]) -> dict[str, Tool]:
    """Return visible routes, preserving the router's order and group membership."""

    return {
        page.url_path: Tool(group, page)
        for group, routes in pages.items()
        if group
        for page in cast(list[_Page], routes)
    }


def _queue_jump() -> None:
    st.session_state["_tt_jump_to"] = st.session_state["_tt_tool"]
    st.session_state["_tt_tool"] = None


def _show_directory(tools: dict[str, Tool]) -> None:
    """Browse whole groups without rendering dozens of links on every page."""

    groups = list(dict.fromkeys(tool.group for tool in tools.values()))
    match, section = st.columns([3, 2])
    query = match.text_input("Filter tools", placeholder="Try queue, replay or SUMO")
    selected = section.selectbox("Category", ["All categories", *groups])
    terms = query.casefold().split()
    found = False
    for group in groups:
        if selected not in ("All categories", group):
            continue
        rows = [
            tool
            for tool in tools.values()
            if tool.group == group
            and all(term in f"{tool.label} {tool.help}".casefold() for term in terms)
        ]
        if rows:
            found = True
            st.markdown(f"**{group}**")
            columns = st.columns(2)
            for index, tool in enumerate(rows):
                columns[index % 2].page_link(
                    tool.page, label=tool.page.title, icon=tool.page.icon, help=tool.help
                )
    if not found:
        st.info("No tools match. Try a shorter search or choose All categories.")


def render_workspace_navigation(pages: dict[str, list[object]], current: _Page) -> None:
    """Render pinned links and direct access to every tool, including specialist routes."""

    tools = tool_directory(pages)
    destination = st.session_state.pop("_tt_jump_to", None)
    if destination in tools and destination != current.url_path:
        st.switch_page(tools[destination].page)
    with st.sidebar, st.container(key="tt_nav", gap="xsmall"):
        with st.container(key="tt_brand", horizontal=True, vertical_alignment="center"):
            st.image(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36">'
                '<rect width="36" height="36" rx="9" fill="#12685f"/>'
                '<path d="M5 10H17Q23 10 23 16V30M31 10H28Q14 10 14 23V30" '
                'fill="none" stroke="#aaf4df" stroke-width="3.5"/>'
                '<circle cx="23" cy="10" r="4" fill="#ffcd74" stroke="#12685f" stroke-width="2"/>'
                "</svg>",
                width=36,
            )
            st.markdown("**TrafficTwin**")
        st.selectbox(
            "Find a tool",
            sorted(tools, key=lambda path: tools[path].label.casefold()),
            format_func=lambda path: tools[path].label,
            index=None,
            placeholder=f"Find a tool ({len(tools)})",
            label_visibility="collapsed",
            key="_tt_tool",
            on_change=_queue_jump,
        )
        pinned = {path for group in SHORTCUTS.values() for path in group}
        for group, paths in SHORTCUTS.items():
            st.caption(group.upper())
            for path in paths:
                tool = tools[path]
                target = pages[""][0] if path == "home" and not current.url_path else tool.page
                st.page_link(
                    target,
                    label=SHORT_LABELS.get(path, tool.page.title),
                    icon=tool.page.icon,
                    help=tool.help,
                    width="stretch",
                )
        if current.url_path in tools and current.url_path not in pinned:
            st.caption("CURRENT TOOL")
            st.page_link(current, label=current.title, icon=current.icon, width="stretch")
        if st.button("All tools", icon=":material/apps:", key="tt_tools", width="stretch"):
            st.dialog("All tools", width="large")(_show_directory)(tools)
        with st.container(horizontal=True, gap="small", vertical_alignment="center"):
            st.page_link(
                tools["settings"].page, label=UiPage.SETTINGS.value, icon=":material/settings:"
            )
            st.page_link(tools["about"].page, label=f"v{__version__}", icon=":material/info:")
