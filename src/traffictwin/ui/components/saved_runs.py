"""Open a saved run or comparison after a fresh browser session."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from traffictwin.ui.labels import UiPage, recorded_samples
from traffictwin.ui.navigation import open_run, open_run_pair
from traffictwin.ui.services.models import ServiceError
from traffictwin.ui.services.saved_runs import inspect_saved_item, saved_items


def render_saved_runs(workspace: Path) -> None:
    items = saved_items(workspace)
    if not items:
        return
    choices = {item.folder.relative_to(workspace).as_posix(): item for item in items}
    with st.container(border=True, key="tt_library"):
        heading, menu = st.columns([1, 2], vertical_alignment="center")
        heading.markdown(f"**Saved runs** · {len(items)}")
        selected = menu.selectbox(
            "Saved run or comparison",
            list(choices),
            format_func=lambda value: choices[value].label,
            index=None,
            placeholder="Open a run or comparison…",
            label_visibility="collapsed",
            key="tt_saved",
        )
        if selected is None:
            return
        run = inspect_saved_item(choices[selected])
        if isinstance(run, ServiceError):
            st.warning(run.message)
            return
        info = [
            "Synthetic variation" if run.baseline else "Synthetic run",
            recorded_samples(run.vehicles, run.incidents),
        ]
        if run.change_count is not None:
            info.append(
                f"{run.change_count} changed input" + ("" if run.change_count == 1 else "s")
            )
        st.caption(" · ".join(info))
        with st.container(horizontal=True):
            if run.baseline is not None:
                st.button(
                    "Compare saved pair",
                    icon=":material/compare_arrows:",
                    key="tt_saved_compare",
                    on_click=open_run_pair,
                    args=(run.baseline, run.path, UiPage.COMPARE),
                    width="stretch",
                )
            for destination, label, icon in (
                (UiPage.OPERATIONS, "Replay saved run", "play_circle"),
                (UiPage.RUN_OVERVIEW, "Inspect saved run", "data_usage"),
            ):
                st.button(
                    label,
                    icon=f":material/{icon}:",
                    key=f"tt_saved_{destination.name}",
                    on_click=open_run_pair if run.baseline is not None else open_run,
                    args=(run.baseline, run.path, destination)
                    if run.baseline is not None
                    else (run.path, destination),
                    width="stretch",
                )
