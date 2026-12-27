from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database import libraries
from schemas.vocabulary import WordInput
from services import library_service, pdf_import, vocabulary_service as vocab
from tests.test_study import source


def test_independent_files_and_lifecycle():
    vocab.save_word(WordInput("雨", "あめ", meanings=["校对过的释义"]))
    preview = pdf_import.parse_pdf(source())
    first, count = library_service.create_from_pdf(preview, "试题.pdf", library_service.suggest_name("试题.pdf"))
    assert count == 4
    name = library_service.suggest_name("试题.pdf")
    assert name == "试题（2）"
    second, _ = library_service.create_from_pdf(preview, "试题.pdf", name)
    with libraries.activate(first):
        vocab.save_word(WordInput("雨", "あめ", meanings=["第一库"]), "雨")
        vocab.delete_word("家")
        vocab.delete_category(vocab.categories()[0].id)
        with libraries.activate(second):
            assert vocab.count_words() == 4
            assert len(vocab.categories()) == 2
            assert vocab.search_words("雨")[0].senses[0].meaning == "雨水"
        assert vocab.count_words() == 3
    assert vocab.search_words("雨")[0].senses[0].meaning == "校对过的释义"
    library_service.rename(first, "第一课")
    with pytest.raises(ValueError):
        library_service.rename(second, "第一课")
    library_service.archive(first)
    with pytest.raises(ValueError):
        with libraries.activate(first):
            pass
    library_service.archive(first, False)
    with libraries.activate(first):
        assert vocab.search_words("雨")[0].senses[0].meaning == "第一库"
    assert vocab.count_words() == 1


def test_failed_import_is_not_published():
    libraries.all_libraries()
    preview = pdf_import.parse_pdf(source())
    preview.words["雨"].meanings = ["重复", "重复"]
    with pytest.raises(ValueError):
        library_service.create_from_pdf(preview, "test.pdf", "试题")
    assert len(libraries.all_libraries()) == 1
    assert list(libraries.ROOT.glob("*.db")) == [libraries.ROOT / "index.db"]
    with pytest.raises(ValueError):
        library_service.archive(libraries.DEFAULT)


def test_library_switch_ui():
    libraries.all_libraries()
    vocab.save_word(WordInput("原词", "げんし", meanings=["旧"]))
    key, _ = library_service.create_from_pdf(pdf_import.parse_pdf(source()), "课本.pdf", "课本")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    def switch(target):
        app.selectbox(key="library_choice").set_value(target).run()
        assert not app.exception and app.session_state.active_library == target

    app.button(key="nav-自选组卷").click().run()
    app.button(key="card-原词").click().run()
    next(b for b in app.button if b.label == "生成试卷").click().run()
    assert len(app.get("image")) == 2
    switch(key)
    assert not app.get("image") and not app.session_state.selected_words
    app.button(key="card-雨").click().run()
    switch(libraries.DEFAULT)
    assert len(app.get("image")) == 2 and app.session_state.selected_words == ["原词"]
    switch(key)
    assert app.session_state.selected_words == ["雨"]
    app.button(key="nav-词库管理").click().run()
    app.button(key="delete-雨").click().run()
    next(b for b in app.button if b.label == "确认删除单词").click().run()
    with libraries.activate(key):
        assert not vocab.search_words("雨")
    assert vocab.count_words() == 1
    app.button(key="nav-词库设置").click().run()
    app.text_input[0].set_value("第二课")
    app.button[0].click().run()
    assert "第二课" in app.selectbox(key="library_choice").options
    next(b for b in app.button if b.label == "归档当前词库").click().run()
    assert app.session_state.active_library == libraries.DEFAULT
    next(b for b in app.button if b.label == "恢复").click().run()
    switch(key)


def test_category_defaults():
    libraries.all_libraries()
    key, _ = library_service.create_from_pdf(pdf_import.parse_pdf(source()), "词表.pdf", "词表")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py")).run()
    for page, widget in [("词库管理", "word_category"), ("随机组卷", "random_category"),
                         ("自选组卷", "card_category")]:
        app.button(key=f"nav-{page}").click().run()
        box = app.selectbox(key=widget)
        assert box.value == 0 and box.options[0] == box.proto.placeholder == "全部分类"
    app.selectbox(key="library_choice").set_value(key).run()
    app.selectbox(key="card_category").select("名词（高频）").run()
    app.selectbox(key="library_choice").set_value(libraries.DEFAULT).run()
    assert not app.exception and app.selectbox(key="card_category").value == 0


def test_sidebar_navigation():
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py")).run()
    assert not app.sidebar.radio
    assert app.sidebar.selectbox[0].label == "当前词库"
    for page in ("词库管理", "PDF 导入", "自选组卷", "随机组卷", "词库设置"):
        app.button(key=f"nav-{page}").click().run()
        assert not app.exception and app.title[0].value == page
        assert [b.label for b in app.sidebar.button if b.proto.type == "primary"] == [page]
