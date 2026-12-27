import streamlit as st


def category_filter(column, label, groups, key):
    # None 会使 Streamlit 显示空选项。用独立的选项值表示不过滤。
    options = {0: "全部分类", **groups}
    if key in st.session_state and st.session_state[key] not in options:
        st.session_state[key] = 0
    value = column.selectbox(label, list(options), key=key, index=0,
                             format_func=options.get, placeholder="全部分类")
    return value or None
