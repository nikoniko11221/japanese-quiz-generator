from dataclasses import replace

from database import connection as db
from schemas.vocabulary import WordInput
from utils.text_normalizer import normalize


def _required(text, label):
    value = normalize(text)
    if not value:
        raise ValueError(f"{label}不能为空。")
    return value


def _existing(item):
    if item is None:
        raise ValueError("单词或分类已不存在，请刷新后重试。")
    return item


def _clean(data):
    if data.accent is not None and (type(data.accent) is not int or data.accent < 0):
        raise ValueError("音调请填写非负整数，未知时留空。")
    meanings = [text for m in data.meanings if (text := normalize(m))]
    if len(set(meanings)) != len(meanings):
        raise ValueError("同一单词的中文释义不能重复。")
    return replace(data, word=_required(data.word, "日语单词"),
                   kana=normalize(data.kana), part_of_speech=normalize(data.part_of_speech),
                   meanings=meanings)


def save_word(data: WordInput, original_word: str | None = None):
    data = _clean(data)
    with db.transaction() as session:
        row = None
        if original_word is not None:
            row = _existing(db.get_word(session, normalize(original_word)))
        if (row is None or row.word != data.word) and db.get_word(session, data.word):
            raise ValueError(f"「{data.word}」已存在，请编辑已有单词。")
        categories = [_existing(db.get_category(session, key)) for key in dict.fromkeys(data.category_ids)]
        return db.save_word(session, row, data, categories)


def delete_word(word):
    with db.transaction() as session:
        db.delete(session, _existing(db.get_word(session, normalize(word))))


def search_words(search="", category_id=None, limit=None):
    return db.find_words(normalize(search), category_id, limit)


def count_words(search="", category_id=None):
    return db.total_words(normalize(search), category_id)


def categories():
    return db.list_categories()


def save_category(name, category_id=None):
    name = _required(name, "分类名称")
    with db.transaction() as session:
        item = None if category_id is None else _existing(db.get_category(session, category_id))
        match = db.category_by_name(session, name)
        if match is not None and match is not item:
            raise ValueError("分类名称已存在。")
        return db.save_category(session, item, name).id


def delete_category(category_id):
    with db.transaction() as session:
        db.delete(session, _existing(db.get_category(session, category_id)))


def search_candidates(rows, query):
    """在组卷已载入的词条中检索，完整匹配优先，其次是前缀和部分匹配。"""
    from unicodedata import normalize as unicode_normalize

    def fold(text):
        return unicode_normalize("NFKC", text).strip().casefold()

    key = fold(query)
    if not key:
        return []
    matches = []
    for row in rows:
        fields = [fold(row.word), fold(row.kana), *(fold(s.meaning) for s in row.senses)]
        if any(key in field for field in fields):
            rank = min((0 if field == key else 1 if field.startswith(key) else 2, i)
                       for i, field in enumerate(fields) if key in field)
            matches.append((rank, row))
    return [row for _, row in sorted(matches, key=lambda item: item[0])]
