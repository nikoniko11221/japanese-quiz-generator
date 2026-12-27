import streamlit as st

from ui.category_filter import category_filter

from schemas.vocabulary import WordInput
from ui import scroll_loader
from database.libraries import activate
from services import vocabulary_service as service


def submit(action, message, *args):
    try:
        # 弹窗单独重跑时也需显式绑定当前词库。
        with activate(st.session_state.active_library):
            action(*args)
    except ValueError as error:
        st.error(str(error))
        return
    st.session_state["notice"] = message
    st.rerun()


@st.dialog("添加或编辑单词")
def word_editor(categories, row=None):
    original = row.word if row else None
    with st.form(f"word-{original!r}"):
        word = st.text_input("日语单词", value=original or "")
        left, right = st.columns(2)
        kana = left.text_input("假名", value=row.kana if row else "")
        pos = right.text_input("词性", value=row.part_of_speech if row else "")
        accent = st.number_input(
            "音调", min_value=0, step=1, value=row.accent if row else None,
            placeholder="未标注", help="未知时留空。0 表示平板型，仅作发音参考。",
        )
        meanings = st.text_area(
            "中文释义", value="\n".join(s.meaning for s in row.senses) if row else "",
            help="每行一条，按行保存。删除对应行即可移除释义。",
            placeholder="每行填写一条释义",
        )
        selected = st.multiselect(
            "所属分类", list(categories), format_func=categories.get,
            default=[c.id for c in row.categories] if row else [],
            placeholder="可多选，也可留空",
        )
        if st.form_submit_button("保存单词", type="primary"):
            data = WordInput(word, kana, accent, pos, meanings.splitlines(), selected)
            submit(service.save_word, "单词已保存", data, original)


@st.dialog("确认删除")
def confirm_delete(name, category_id=None):
    if category_id is None:
        st.text(f"删除「{name}」及其全部释义和分类关联？此操作无法撤销。")
        if st.button("确认删除单词", type="primary"):
            submit(service.delete_word, "单词已删除", name)
    else:
        st.text(f"删除分类「{name}」？分类中的单词会保留。")
        if st.button("确认删除分类", type="primary"):
            submit(service.delete_category, "分类已删除", category_id)


def manage_categories(categories):
    with st.form("new-category", clear_on_submit=True):
        name = st.text_input("新分类名称")
        if st.form_submit_button("创建分类"):
            submit(service.save_category, "分类已创建", name)
    for key, name in categories.items():
        with st.form(f"category-{key}"):
            field, edit, remove = st.columns([5, 2, 2], vertical_alignment="bottom")
            new_name = field.text_input("分类名称", name, key=f"name-{key}-{name}")
            if edit.form_submit_button("重命名"):
                submit(service.save_category, "分类已更新", new_name, key)
            if remove.form_submit_button("删除分类"):
                confirm_delete(name, key)


def render():
    categories = {c.id: c.name for c in service.categories()}
    title, add = st.columns([5, 1], vertical_alignment="center")
    title.title("词库管理")
    if add.button("＋ 添加单词", type="primary"):
        word_editor(categories)
    if message := st.session_state.pop("notice", None):
        st.success(message)

    library, settings = st.tabs(["单词列表", "分类管理"])
    with settings:
        manage_categories(categories)
    with library:
        search, category = st.columns([2, 1])
        query = search.text_input("搜索日语单词", placeholder="输入完整单词或其中一部分", key="word_query")
        selected = category_filter(category, "按分类筛选", categories, "word_category")
        limit = scroll_loader.limit_for(query, selected)
        rows = service.search_words(query, selected, limit)
        size = service.count_words()
        total = service.count_words(query, selected) if query.strip() or selected is not None else size
        st.caption(f"词库共 {size} 个单词 · 符合条件 {total} 个 · 已加载 {len(rows)} 个")
        if not rows:
            st.info("没有匹配的单词。" if query or selected else "点击「＋ 添加单词」录入第一个单词。")
            return
        widths = [2, 2, 1.4, 1.5, 3, 2, 1.2, 1.2]
        for col, label in zip(st.columns(widths), ["单词", "假名", "音调", "词性", "中文释义", "分类"]):
            col.markdown(f"**{label}**")
        for row in rows:
            cols = st.columns(widths, vertical_alignment="center")
            values = [
                row.word, row.kana, "未标注" if row.accent is None else str(row.accent),
                row.part_of_speech, "\n".join(s.meaning for s in row.senses),
                "、".join(c.name for c in row.categories),
            ]
            for col, value in zip(cols, values):
                col.text(value or "—")
            if cols[6].button("编辑", key=f"edit-{row.word}"):
                word_editor(categories, row)
            if cols[7].button("删除", key=f"delete-{row.word}"):
                confirm_delete(row.word)
        scroll_loader.footer(len(rows), total)
