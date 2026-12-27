from functools import partial

import streamlit as st

BATCH = 25

SCRIPT = """
export default function({parentElement, setTriggerValue}) {
    const marker = parentElement.querySelector("button");
    let requested = false;
    const load = () => {
        if (requested) return;
        requested = true;
        observer.disconnect();
        marker.textContent = "正在加载更多单词…";
        setTriggerValue("more", true);
    };
    const observer = new IntersectionObserver(entries => {
        if (entries.some(entry => entry.isIntersecting)) load();
    }, {rootMargin: "0px 0px 240px 0px"});
    marker.onclick = load;
    observer.observe(marker);
    return () => {
        observer.disconnect();
        marker.onclick = null;
    };
}
"""

_marker = st.components.v2.component(
    "vocabulary_scroll",
    html='<button type="button">继续下滑加载更多</button>',
    css="""button {width:100%; padding:12px; background:transparent;
           color:var(--st-text-color); opacity:.7; border:0; cursor:pointer;}""",
    js=SCRIPT,
)


def limit_for(query, category, *, scope="word", batch=BATCH):
    state = st.session_state
    filters = (query.strip(), category, batch)
    if state.get(f"{scope}_filters") != filters:
        state[f"{scope}_filters"] = filters
        state[f"{scope}_limit"] = batch
    return state[f"{scope}_limit"]


def load_more(scope, filters, limit):
    state = st.session_state
    if state.get(f"{scope}_filters") == filters and state[f"{scope}_limit"] == limit:
        state[f"{scope}_limit"] += filters[-1]


def footer(shown, total, *, scope="word"):
    if shown < total:
        filters = st.session_state[f"{scope}_filters"]
        _marker(key=f"more-{scope}-{filters!r}-{shown}",
                on_more_change=partial(load_more, scope, filters, shown))
    elif total:
        st.caption(f"已显示全部 {total} 个单词")
