import random
from dataclasses import replace
from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from reportlab.pdfgen.canvas import Canvas
from streamlit.testing.v1 import AppTest

from schemas.vocabulary import WordInput
from services import quiz, vocabulary_service as vocab
from services.pdf_export import export_pdf, FONT
from services.pdf_import import parse_pdf
from services.library_service import create_from_pdf
from database import libraries


def source():
    export_pdf(quiz.Quiz("fixture", []))
    data = BytesIO()
    pdf = Canvas(data, pagesize=(595, 841))
    pdf.setFont(FONT, 10)
    pdf.drawString(50, 760, "一、动词（必考）")
    pdf.drawString(50, 740, "1.食べる（たべる）②他 2 吃；食用")
    pdf.drawString(50, 720, "2.申し込む（もうしこむ）④")
    pdf.drawString(50, 700, "他 1 申请、报名")
    pdf.drawString(315, 760, "二．名词（高频）")
    pdf.drawString(315, 740, "１．雨（あめ）①②雨水")
    pdf.drawString(315, 720, "２．雨（あめ）①雨")
    pdf.drawString(315, 700, "３．家（いえ）家")
    pdf.drawString(315, 680, "４．家（うち）家")
    pdf.save()
    return data.getvalue()


def test_import():
    preview = parse_pdf(source())
    assert preview.count == 6 and len(preview.warnings) == 1
    assert preview.words["食べる"].meanings == ["吃", "食用"]
    assert preview.words["申し込む"].meanings == ["申请、报名"]
    assert preview.words["雨"].meanings == ["雨水", "雨"]
    assert preview.words["雨"].accent == 1
    assert preview.words["家"].accent is None
    vocab.save_word(WordInput("雨", accent=0))
    key, count = create_from_pdf(preview, "试卷.pdf", "试卷")
    assert count == 4
    assert vocab.search_words("雨")[0].accent == 0
    with libraries.activate(key):
        assert vocab.search_words("食べる")[0].categories[0].name == "动词（必考）"
        assert vocab.search_words("雨")[0].accent == 1


@pytest.mark.parametrize("content", [b"", b"bad pdf"])
def test_bad_pdf(content):
    with pytest.raises(ValueError):
        parse_pdf(content)


def test_quiz():
    vocab.save_word(WordInput("食べる", "たべる", 0, meanings=["吃，食用", "吃饭"]))
    rows = vocab.search_words()
    for mode in quiz.MODES:
        paper = quiz.generate(rows, 1, mode)
        q = paper.questions[0]
        fields = {quiz.WORD: "食べる", quiz.KANA: "たべる", quiz.MEANING: "吃饭"}
        assert q.given in fields and (mode == quiz.MODES[0] or q.given == quiz.GIVEN[mode])
        assert q.senses == ("吃，食用", "吃饭")
        with pymupdf.open(stream=export_pdf(paper), filetype="pdf") as doc:
            text = doc[0].get_text()
            assert [key for key, value in fields.items() if value in text] == [q.given]
    with pytest.raises(ValueError):
        quiz.generate(rows, 2)
    first = quiz.generate(rows, 1, rng=random.Random(1))
    rows[0].accent = None
    second = quiz.generate(rows, 1, rng=random.Random(1))
    assert first.questions[0].accent == 0 and second.questions[0].accent is None
    assert first.questions[0].given == second.questions[0].given
    assert replace(first.questions[0], accent=None) == second.questions[0]


def test_kana_only_and_missing_readings():
    vocab.save_word(WordInput("きれい", "きれい", 1, meanings=["漂亮"]))
    vocab.save_word(WordInput("アイスクリーム", meanings=["冰激凌"]))
    vocab.save_word(WordInput("猫", meanings=["猫"]))
    rows = vocab.search_words()
    assert quiz.unsupported(rows, quiz.MODES[0]) == ["猫"]
    for q in quiz.generate(rows, 2).questions:
        assert not q.kana and q.given in (quiz.WORD, quiz.MEANING)
    with pytest.raises(ValueError):
        quiz.generate(rows, 1, "给假名")


def test_pdf_pair():
    for n in range(32):
        vocab.save_word(WordInput(f"単語{n}", "たんご", meanings=[f"答案{n}"]))
    paper = quiz.generate(vocab.search_words(), 32, "给日语单词")
    assert len({q.word for q in paper.questions}) == 32
    for answers in (False, True):
        with pymupdf.open(stream=export_pdf(paper, answers), filetype="pdf") as doc:
            assert len(doc) == 4
            text = "".join(page.get_text() for page in doc)
            assert ("答案0" in text) == answers
            assert all(q.word in text for q in paper.questions)


def test_study_ui(test_db):
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.button(key="nav-PDF 导入").click().run()
    app.file_uploader[0].upload("词表.pdf", source(), "application/pdf").run()
    app.button[0].click().run()
    assert vocab.count_words() == 0
    with libraries.activate(app.session_state.active_library):
        assert vocab.count_words() == 4
    app.button(key="nav-随机组卷").click().run()
    app.number_input[0].set_value(2)
    app.button[0].click().run()
    assert not app.exception
    assert not app.text_input and not app.number_input[1:]
    assert len(app.get("download_button")) == 2
    assert len(app.get("image")) == 2
    from sqlalchemy import inspect
    assert set(inspect(test_db).get_table_names()) == {
        "words", "categories", "word_categories", "word_senses"
    }


def test_manual_paper(monkeypatch):
    for n in range(27):
        vocab.save_word(WordInput(f"単語{n:02}", "たんご", meanings=[f"词{n}"]))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    assert not app.checkbox and not app.number_input
    assert not {"自选组卷", "全选已加载", "生成试卷"} & {b.label for b in app.main.button}
    assert sum(b.label == "编辑" for b in app.button) == 25
    from ui import scroll_loader

    def simulate_scroll(*, key, on_more_change):
        on_more_change()
        on_more_change()

    with monkeypatch.context() as patch:
        patch.setattr(scroll_loader, "_marker", simulate_scroll)
        app.run()
    assert app.session_state.word_limit == 50
    app.run()
    assert sum(b.label == "编辑" for b in app.button) == 27
    app.button(key="nav-自选组卷").click().run()
    for word in ("単語00", "単語25", "単語26"):
        app.text_input(key="paper_search").set_value(word).run()
        app.button(key=f"card-{word}").click().run()
    app.text_input(key="paper_search").set_value("").run()
    assert app.session_state.selected_words == ["単語00", "単語25", "単語26"]
    app.toggle[0].set_value(True).run()
    app.button(key="card-単語25").click().run()
    assert app.selectbox(key="manual_mode").options == ["随机挖空", "给日语单词", "给假名", "给中文释义"]
    app.selectbox(key="manual_mode").select("给日语单词").run()
    click("生成试卷")
    assert not app.text_input and len(app.get("image")) == 2
    paper = app.session_state.manual_paper
    assert sorted(q.word for q in paper.questions) == ["単語00", "単語26"]
    for solutions in (True, False):
        with pymupdf.open(stream=export_pdf(paper, solutions), filetype="pdf") as doc:
            text = doc[0].get_text()
            assert "単語00" in text and "単語26" in text and "単語25" not in text
    click("← 返回选词")
    assert app.session_state.selected_words == ["単語00", "単語26"]
    app.button(key="nav-词库管理").click().run()
    assert not app.checkbox
    app.button(key="nav-自选组卷").click().run()
    assert app.session_state.selected_words == ["単語00", "単語26"]
    app.button(key="card-単語00").click().run()
    assert app.session_state.selected_words == ["単語26"]


def test_search_and_add():
    vocab.save_word(WordInput("雨", "あめ", 1, meanings=["雨水"]))
    vocab.save_word(WordInput("大雨", "おおあめ", meanings=["暴雨"]))
    vocab.save_word(WordInput("学ぶ", "まなぶ", 0, meanings=["学习"]))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.button(key="nav-自选组卷").click().run()
    app.text_input(key="paper_search").set_value(" あめ ").run()
    assert [b.key for b in app.button if b.key and b.key.startswith("card-")] == ["card-雨", "card-大雨"]
    app.button(key="card-雨").click().run()
    assert "✓" in app.button(key="card-雨").label
    app.text_input(key="paper_search").set_value("学习").run()
    app.button(key="card-学ぶ").click().run()
    app.text_input(key="paper_search").set_value("不存在").run()
    assert app.session_state.selected_words == ["雨", "学ぶ"]
    next(b for b in app.button if b.label == "生成试卷").click().run()
    assert {q.word for q in app.session_state.manual_paper.questions} == {"雨", "学ぶ"}
    next(b for b in app.button if b.label == "← 返回选词").click().run()
    app.text_input(key="paper_search").set_value("雨").run()
    app.button(key="card-雨").click().run()
    assert app.session_state.selected_words == ["学ぶ"]


def test_card_scroll(monkeypatch):
    key = vocab.save_category("重点")
    for n in range(14):
        vocab.save_word(WordInput(f"単語{n:02}", "たんご", meanings=["词"], category_ids=[key] if n == 0 else []))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.button(key="nav-自选组卷").click().run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    from ui import scroll_loader

    def cards():
        return [b for b in app.button if b.key and b.key.startswith("card-")]

    assert len(cards()) == 12 and not app.number_input
    click("全选已加载")
    assert len(app.session_state.selected_words) == 12
    with monkeypatch.context() as patch:
        patch.setattr(scroll_loader, "_marker", lambda **kw: kw["on_more_change"]())
        app.run()
    app.run()
    assert len(cards()) == 14
    assert app.session_state.card_limit == 24
    assert not app.get("bidi_component")
    assert "✓" in app.button(key="card-単語00").label
    app.button(key="card-単語13").click().run()
    app.selectbox(key="card_category").select("重点").run()
    assert len(cards()) == 1 and app.session_state.card_limit == 12
    assert len(app.session_state.selected_words) == 13
    assert "✓" in app.button(key="card-単語00").label
    click("清空已选")
    assert not app.session_state.selected_words


def test_plain_sheet():
    paper = quiz.Quiz("sample-id", [
        quiz.Question("彼", "かれ", ("他",), quiz.WORD, 1),
        quiz.Question("カード", "", ("卡片",), quiz.MEANING),
        quiz.Question("学校", "がっこう", ("学校",), quiz.KANA, 0),
        quiz.Question("迎える", "むかえる", ("欢迎",), quiz.MEANING, 2),
    ])
    with pymupdf.open(stream=export_pdf(paper), filetype="pdf") as doc:
        page = doc[0]
        words = page.get_text().split()
        assert all(s in words for s in ("彼", "卡片", "がっこう", "欢迎", "0", "1", "2"))
        assert all(s not in words for s in ("他", "かれ", "カード", "学校", "迎える", "むかえる"))
        strokes = page.get_drawings()
        assert not any(d["rect"].height == 0 for d in strokes)
        assert sum(d["rect"].height > 0 for d in strokes) == 3
    with pymupdf.open(stream=export_pdf(paper, True), filetype="pdf") as doc:
        page = doc[0]
        assert page.search_for("かれ")[0].y1 < page.search_for("彼")[0].y0
        assert page.search_for("他")[0].x0 > page.search_for("彼")[0].x1
        assert not any(d["rect"].height == 0 for d in page.get_drawings())


def test_preview_pages():
    for n in range(15):
        vocab.save_word(WordInput(f"単語{n}", "たんご", meanings=[f"词{n}"]))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.button(key="nav-随机组卷").click().run()
    app.number_input[0].set_value(15)
    app.button[0].click().run()
    first = [image.proto.imgs[0].url for image in app.get("image")]
    files = [button.proto.url for button in app.get("download_button")]
    assert len(set(first)) == len(set(files)) == 2
    app.number_input[1].set_value(2).run()
    second = [image.proto.imgs[0].url for image in app.get("image")]
    assert not app.exception and len(set(first + second)) == 4
    assert [button.proto.url for button in app.get("download_button")] == files


def test_failed_generation_clears_previous_downloads():
    vocab.save_word(WordInput("雨", "あめ", meanings=["雨水"]))
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()
    app.button(key="nav-随机组卷").click().run()
    app.number_input(key="random_count").set_value(1)
    app.button[0].click().run()
    assert len(app.get("download_button")) == 2
    app.number_input(key="random_count").set_value(2)
    app.button[0].click().run()
    assert app.error and not app.exception
    assert not app.get("download_button") and not app.get("image")
    app.run()
    assert not app.get("download_button") and not app.exception
