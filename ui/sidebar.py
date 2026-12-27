from pathlib import Path

import streamlit as st

from ui import libraries


def navigate(page):
    st.session_state.navigation = page


def item(label, icon, active):
    st.button(label, icon=f":material/{icon}:", key=f"nav-{label}",
              type="primary" if active == label else "secondary",
              width="stretch", on_click=navigate, args=(label,))


def render():
    st.html(Path(__file__).with_name("sidebar.css"))
    with st.sidebar:
        st.html("""
        <div class="quiz-brand">
          <span aria-hidden="true">あ</span>日语组卷
        </div>
        """)
        library = libraries.sidebar()
        active = st.session_state.setdefault("navigation", "词库管理")
        with st.container(key="teacher_nav", gap=None):
            st.html('<div class="nav-section">词库</div>')
            item("词库管理", "dictionary", active)
            item("PDF 导入", "upload_file", active)
            st.html('<div class="nav-section">组卷</div>')
            item("自选组卷", "checklist", active)
            item("随机组卷", "shuffle", active)
            st.html('<div class="nav-separator"></div>')
            item("词库设置", "settings", active)
    return library, active
