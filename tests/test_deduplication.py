import pytest

from schemas.vocabulary import WordInput
from services import vocabulary_service as service


def test_normalized_duplicates():
    service.save_word(WordInput("　橋 "))
    with pytest.raises(ValueError, match="已存在"):
        service.save_word(WordInput(" 橋　"))
    assert service.count_words() == 1


def test_rename_collision():
    service.save_word(WordInput("雨"))
    service.save_word(WordInput("飴", meanings=["糖果"]))
    with pytest.raises(ValueError):
        service.save_word(WordInput("雨"), "飴")
    assert service.search_words("飴")[0].senses[0].meaning == "糖果"


def test_duplicate_senses_and_categories():
    service.save_category("食物")
    with pytest.raises(ValueError):
        service.save_category(" 食物　")
    with pytest.raises(ValueError):
        service.save_word(WordInput("飴", meanings=["糖果", " 糖果"]))
    assert service.count_words() == 0


def test_blank_names():
    with pytest.raises(ValueError):
        service.save_word(WordInput(" 　"))
    with pytest.raises(ValueError):
        service.save_category(" ")
