import pytest
from sqlalchemy import text

from database import connection as db
from schemas.vocabulary import WordInput
from services import vocabulary_service as service


def test_word_lifecycle():
    animal = service.save_category("动物")
    daily = service.save_category("日常")
    service.save_word(WordInput(" 猫 ", "ねこ", 1, "名词", ["猫", " 家猫 "], [animal]))
    service.save_word(WordInput("犬"))
    assert service.count_words() == 2
    row, = service.search_words(" 猫 ", animal)
    assert (row.word, row.kana, row.accent, row.part_of_speech) == ("猫", "ねこ", 1, "名词")
    assert [s.meaning for s in row.senses] == ["猫", "家猫"]
    service.save_word(WordInput("子猫", meanings=["小猫", "猫"], category_ids=[animal, daily]), "猫")
    edited, = service.search_words("猫")
    assert edited.word == "子猫"
    assert edited.created_at == row.created_at and edited.updated_at >= row.updated_at
    assert [s.meaning for s in edited.senses] == ["小猫", "猫"]
    assert {c.id for c in edited.categories} == {animal, daily}
    service.save_word(WordInput("子猫", meanings=["幼猫"], category_ids=[daily]), "子猫")
    assert not service.search_words(category_id=animal)
    assert [s.meaning for s in service.search_words("子猫")[0].senses] == ["幼猫"]
    service.delete_word("子猫")
    assert service.count_words() == 1
    assert len(service.categories()) == 2
    with db.Session() as session:
        for table in ("word_senses", "word_categories"):
            assert session.scalar(text(f"SELECT count(*) FROM {table}")) == 0


def test_category_lifecycle():
    key = service.save_category("天气")
    service.save_word(WordInput("雨", category_ids=[key]))
    service.save_category("气象", key)
    assert service.search_words()[0].categories[0].name == "气象"
    service.delete_category(key)
    assert not service.categories()
    assert service.search_words()[0].categories == []


@pytest.mark.parametrize("accent", [None, 0, 2])
def test_accent(accent):
    service.save_word(WordInput("雨", accent=accent))
    assert service.search_words()[0].accent == accent
    service.save_word(WordInput("雨"), "雨")
    assert service.search_words()[0].accent is None


@pytest.mark.parametrize("accent", [-1, 1.5, True, "0"])
def test_invalid_accent(accent):
    with pytest.raises(ValueError):
        service.save_word(WordInput("雨", accent=accent))


def test_transaction_rollback():
    service.save_word(WordInput("雨", meanings=["雨水"]))
    with pytest.raises(RuntimeError):
        with db.transaction() as session:
            session.delete(session.get(db.Word, "雨"))
            session.flush()
            raise RuntimeError()
    assert service.search_words()[0].senses[0].meaning == "雨水"


def test_page():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=20).run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()
        assert not app.exception

    app.text_input[1].set_value("动物")
    click("创建分类")
    click("＋ 添加单词")
    next(t for t in app.text_input if t.label == "日语单词").set_value("猫")
    app.text_area[0].set_value("猫\n家猫")
    app.multiselect[0].select(1)
    click("保存单词")
    assert "未标注" in [item.value for item in app.text]
    assert service.search_words(category_id=1)[0].word == "猫"
    click("编辑")
    app.number_input[0].set_value(0)
    click("保存单词")
    assert service.search_words()[0].accent == 0
    click("删除")
    click("确认删除单词")
    assert service.count_words() == 0
