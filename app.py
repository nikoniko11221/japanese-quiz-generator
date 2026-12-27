from pathlib import Path

import streamlit as st

from database.init_db import init_db
from database.libraries import activate
from ui import libraries, sidebar, study, vocabulary_page

st.set_page_config(page_title="日语教师组卷工具", page_icon="📖", layout="wide")
st.html(Path(__file__).parent / "ui" / "search.css")
init_db()
library, page = sidebar.render()
pages = {
    "词库管理": vocabulary_page.render,
    "自选组卷": study.manual,
    "PDF 导入": study.importer,
    "随机组卷": study.random_paper,
    "词库设置": libraries.settings,
}
if page in ("PDF 导入", "词库设置"):
    pages[page]()
else:
    try:
        with activate(library.id):
            pages[page]()
    except ValueError as error:
        st.error(str(error))
