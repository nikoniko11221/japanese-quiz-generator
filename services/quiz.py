import random
import unicodedata
from dataclasses import dataclass
from uuid import uuid4

WORD, KANA, MEANING = "日语单词", "假名", "中文释义"
MODES = ["随机挖空", "给日语单词", "给假名", "给中文释义"]
GIVEN = dict(zip(MODES[1:], (WORD, KANA, MEANING)))


@dataclass(frozen=True)
class Question:
    word: str
    kana: str
    senses: tuple[str, ...]
    given: str
    accent: int | None = None


@dataclass
class Quiz:
    id: str
    questions: list[Question]


def _candidate(row, mode):
    if not row.senses:
        return None
    # 纯假名词不重复考读音，含汉字的词必须有独立的假名读音。
    has_kanji = any("CJK UNIFIED IDEOGRAPH" in unicodedata.name(c, "") for c in row.word)
    kana = row.kana.strip() if has_kanji else ""
    if has_kanji and (not kana or kana == row.word):
        return None
    fields = (WORD, KANA, MEANING) if kana else (WORD, MEANING)
    if mode != MODES[0]:
        given = GIVEN.get(mode)
        if given not in fields:
            return None
        fields = (given,)
    return row, kana, fields


def unsupported(rows, mode):
    return [row.word for row in rows if not _candidate(row, mode)]


def generate(rows, count, mode=MODES[0], rng=None):
    rng = rng or random
    pool = [choices for row in rows if (choices := _candidate(row, mode))]
    if not 1 <= count <= len(pool):
        raise ValueError(f"当前范围与题型可出 {len(pool)} 题，请调整题量或分类。")
    questions = [
        Question(row.word, kana, tuple(s.meaning for s in row.senses), rng.choice(fields), row.accent)
        for row, kana, fields in rng.sample(pool, count)
    ]
    return Quiz(uuid4().hex, questions)
