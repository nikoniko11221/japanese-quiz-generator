import re

import streamlit as st

from ui.category_filter import category_filter

from services.vocabulary_service import search_candidates
from ui import scroll_loader


def selected_words():
    return st.session_state.setdefault("selected_words", [])


def toggle(word):
    words = selected_words()
    if word in words:
        words.remove(word)
    else:
        words.append(word)


def select_page(words):
    selected = selected_words()
    selected.extend(word for word in words if word not in selected)


CARD_BATCH = 12

CARD_STYLE = """
<style>
.st-key-word_grid button {
    min-height: 8rem; height: 100%; align-items: flex-start; justify-content: flex-start;
    padding: .9rem 1rem; border-radius: 15px; text-align: left;
    border: 1px solid #cbd8d6; color: #223c42; background: #fff;
}
.st-key-word_grid button:hover {border-color: #008575; background: #f3fbf8;}
.st-key-word_grid button[kind="primary"] {
    color: #075d52; background: #e4f7ef; border: 1px solid #008575;
    box-shadow: inset 0 0 0 1px #008575;
}
.st-key-word_grid button p {text-align:left; line-height:1.5; overflow-wrap:anywhere;}
.st-key-word_grid button strong {display:block; font-size:1.28rem; font-weight:650;}
.st-key-word_grid button em {
    display:block; font-style:normal; color:#45706e; font-size:.85rem;
    margin:.15rem 0 .45rem;
}
.st-key-word_grid button:focus-visible {outline:3px solid #269e91; outline-offset:2px;}
@media(max-width: 700px) {
    .st-key-word_grid button {min-height: 6rem;}
}
</style>
"""


def clear_selection():
    selected_words().clear()
    st.session_state.only_selected = False


def card_label(row, checked):
    def plain(value):
        return re.sub(r"([\\*_`\[\]<>~$])", r"\\\1", value.replace("\n", " "))

    tone = "未标注" if row.accent is None else f"{row.accent} 调"
    meaning = "；".join(s.meaning for s in row.senses) or "暂无释义"
    mark = "✓" if checked else "＋"
    return f"**{mark}　{plain(row.word)}** *{plain(row.kana or '—')} · {tone}* {plain(meaning)}"


def picker(rows):
    selected = selected_words()
    words = {row.word: row for row in rows}
    missing = [word for word in selected if word not in words]
    if missing:
        st.warning("以下单词已改名或删除，请重新选择：" + "、".join(missing))
        selected[:] = [word for word in selected if word in words]

    st.html(CARD_STYLE)
    query_col, group_col, view_col = st.columns([3, 2, 1.6], vertical_alignment="bottom")
    query = query_col.text_input("搜索单词", placeholder="日语、假名或中文释义",
                                 key="paper_search")
    groups = sorted({c.name for row in rows for c in row.categories})
    category = category_filter(group_col, "分类", {name: name for name in groups}, "card_category")
    only = view_col.toggle("只看已选", key="only_selected")
    matches = [words[word] for word in selected] if only else rows
    if category:
        matches = [row for row in matches if any(c.name == category for c in row.categories)]
    if query.strip():
        matches = search_candidates(matches, query)
    limit = scroll_loader.limit_for(query, (category, only), scope="card", batch=CARD_BATCH)
    visible = matches[:limit]
    info, add, clear = st.columns([3, 1.2, 1.2], vertical_alignment="center")
    info.write(f"已选 **{len(selected)}** 词　·　已加载 {len(visible)} / {len(matches)} 词")
    add.button("全选已加载", on_click=select_page, args=([r.word for r in visible],),
               disabled=not visible or all(r.word in selected for r in visible), use_container_width=True)
    clear.button("清空已选", on_click=clear_selection, disabled=not selected, use_container_width=True)
    if not visible:
        st.info("还没有选词，请关闭「只看已选」开始选择。" if only and not selected
                else "没有匹配的词，请更换关键词或分类。")
    with st.container(key="word_grid"):
        for i in range(0, len(visible), 3):
            for col, row in zip(st.columns(3), visible[i:i+3]):
                checked = row.word in selected
                col.button(card_label(row, checked), key=f"card-{row.word}",
                           type="primary" if checked else "secondary",
                           use_container_width=True, on_click=toggle, args=(row.word,))
    scroll_loader.footer(len(visible), len(matches), scope="card")
    return [words[word] for word in selected]
