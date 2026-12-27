import streamlit as st

from database import libraries
from services import library_service

# 按词库保留本次会话中的选词和试卷。筛选控件在切换时重置。
DRAFT_KEYS = ("selected_words", "paper", "manual_paper", "manual_words", "view_manual_paper")


def switch_draft(key):
    state = st.session_state
    previous = state.get("active_library")
    if previous == key:
        return
    drafts = state.setdefault("library_drafts", {})
    if previous:
        drafts[previous] = {k: state.pop(k) for k in DRAFT_KEYS if k in state}
    for field in ("paper_search", "only_selected", "card_category", "card_filters",
                  "word_filters", "word_query", "word_category", "random_category",
                  "notice", "manual_mode", "random_mode", "random_count"):
        state.pop(field, None)
    state.update(drafts.pop(key, {}))
    state.active_library = key


def sidebar():
    state = st.session_state
    active = {r.id: r for r in libraries.all_libraries() if not r.archived}
    if "open_library" in state:
        state.library_choice = state.pop("open_library")
        state.navigation = "词库管理"
    if state.get("library_choice") not in active:
        state.library_choice = next(iter(active))
    key = st.selectbox("当前词库", list(active), key="library_choice",
                               format_func=lambda i: active[i].name)
    switch_draft(key)
    if message := state.pop("library_message", None):
        st.toast(message)
    return active[key]


def open_library(key, message):
    st.session_state.open_library = key
    st.session_state.library_message = message
    st.rerun()


def settings():
    st.title("词库设置")
    entries = libraries.all_libraries()
    current = next(r for r in entries if r.id == st.session_state.active_library)
    st.text(f"来源文件　{current.source or '初始本地词库'}")
    with st.form(f"rename-{current.id}-{current.name}"):
        name = st.text_input("词库名称", value=current.name)
        if st.form_submit_button("保存名称", type="primary"):
            try:
                library_service.rename(current.id, name)
            except ValueError as error:
                st.error(str(error))
            else:
                st.rerun()
    st.caption("归档后词库将从切换菜单隐藏，原文件保留，可在下方恢复。")
    if st.button("归档当前词库", disabled=sum(not r.archived for r in entries) < 2):
        try:
            library_service.archive(current.id)
        except ValueError as error:
            st.error(str(error))
        else:
            st.rerun()
    archived = [r for r in entries if r.archived]
    if archived:
        st.subheader("已归档")
        for row in archived:
            label, action = st.columns([4, 1])
            label.text(row.name)
            if action.button("恢复", key=f"restore-{row.id}"):
                library_service.archive(row.id, False)
                st.rerun()
