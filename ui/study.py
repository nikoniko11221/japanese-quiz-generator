import pymupdf
import streamlit as st

from ui.category_filter import category_filter

from services import pdf_import, quiz, vocabulary_service as vocab
from services.pdf_export import export_pdf
from ui import selection, libraries
from services import library_service


@st.cache_data(max_entries=3, show_spinner="正在解析词条…")
def preview_pdf(content):
    return pdf_import.parse_pdf(content)


def importer():
    st.title("PDF 导入")
    st.caption("每次导入都会创建独立词库，同名词不会影响其他库。适用于《素材》版式的文字 PDF。按章节建分类，多音调取第一个，缺失时留空。")
    file = st.file_uploader("选择词汇表", type="pdf")
    if not file:
        return
    try:
        preview = preview_pdf(file.getvalue())
    except ValueError as error:
        st.error(str(error))
        return
    name = st.text_input("新词库名称", value=library_service.suggest_name(file.name),
                         key=f"new-library-{file.file_id}")
    st.write(f"识别 {preview.count} 条 · 文件内去重后 {len(preview.words)} 个单词")
    if preview.warnings:
        with st.expander(f"需核对 {len(preview.warnings)} 条，以下内容不会写入", expanded=True):
            for warning in preview.warnings:
                st.text(warning)
    st.dataframe([{
        "单词": w.word, "假名": w.kana,
        "音调": str(w.accent) if w.accent is not None else "未标注",
        "词性": w.part_of_speech, "释义": "；".join(w.meanings),
        "分类": "、".join(preview.groups[w.word]),
    } for w in preview.words.values()], hide_index=True)
    if st.button("创建词库并导入", type="primary"):
        try:
            key, added = library_service.create_from_pdf(preview, file.name, name)
        except ValueError as error:
            st.error(str(error))
        else:
            libraries.open_library(key, f"已创建「{name.strip()}」并导入 {added} 个单词。")


def random_paper():
    st.title("随机组卷")
    groups = {c.id: c.name for c in vocab.categories()}
    a, b, c = st.columns([2, 2, 1])
    category = category_filter(a, "出题范围", groups, "random_category")
    mode = b.selectbox("题型", quiz.MODES, key="random_mode")
    count = c.number_input("题量", 1, 100, 10, key="random_count")
    state = st.session_state
    if st.button("生成试卷", type="primary"):
        try:
            paper = quiz.generate(vocab.search_words(category_id=category), count, mode)
        except ValueError as error:
            state.pop("paper", None)
            st.error(str(error))
        else:
            state.paper = paper
    if "paper" not in state:
        return
    show_paper(state.paper)


def manual():
    st.title("自选组卷")
    state = st.session_state
    # 预览时选词控件不在页面上，保留筛选和题型供返回时使用。
    if state.get("manual_mode", quiz.MODES[0]) not in quiz.MODES:
        state.pop("manual_mode")
    for key in ("paper_search", "card_category", "only_selected", "manual_mode"):
        if key in state:
            state[key] = state[key]
    if state.get("view_manual_paper") and state.manual_words == tuple(selection.selected_words()):
        if st.button("← 返回选词"):
            state.view_manual_paper = False
            st.rerun()
        show_paper(state.manual_paper)
        return
    state.view_manual_paper = False
    st.caption("点卡片加入试卷，再点取消。下滑加载更多，切换分类后仍保留已选单词。")
    controls = st.container()
    rows = selection.picker(vocab.search_words())
    with controls:
        mode_col, create = st.columns([2, 1], vertical_alignment="bottom")
        mode = mode_col.selectbox("题型", quiz.MODES, key="manual_mode")
        blocked = quiz.unsupported(rows, mode)
        if blocked:
            st.warning("以下词缺少释义、汉字读音或不适用「给假名」。请补录、切换题型或移除：" + "、".join(blocked))
        if create.button("生成试卷", type="primary", use_container_width=True,
                         disabled=not rows or bool(blocked)):
            state.manual_paper = quiz.generate(rows, len(rows), mode)
            state.manual_words = tuple(selection.selected_words())
            state.view_manual_paper = True
            st.rerun()


@st.cache_data(max_entries=4, show_spinner=False)
def paper_files(paper):
    student = export_pdf(paper)
    teacher = export_pdf(paper, solutions=True)
    with pymupdf.open(stream=student, filetype="pdf") as doc:
        return student, teacher, len(doc)


def thumbnail(pdf, page):
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return doc[page - 1].get_pixmap(dpi=120, alpha=False).tobytes("png")


def show_paper(paper):
    try:
        student, teacher, pages = paper_files(paper)
    except ValueError as error:
        st.error(str(error))
        return

    summary, pager = st.columns([3, 1], vertical_alignment="center")
    summary.caption(f"共 {len(paper.questions)} 题 · {pages} 页 · A4")
    page = 1
    if pages > 1:
        page = pager.number_input("预览页码", 1, pages, 1, key=f"preview-{paper.id}")
    for col, title, pdf in zip(st.columns(2), ("试卷", "答案卷"), (student, teacher)):
        with col.container(border=True):
            st.download_button(f"下载{title} PDF", pdf, f"{title}-{paper.id[:8]}.pdf",
                               "application/pdf", on_click="ignore", width="stretch")
            with st.container(horizontal_alignment="center"):
                st.image(thumbnail(pdf, page), width=375, output_format="PNG")
