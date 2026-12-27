from dataclasses import dataclass, field


@dataclass
class WordInput:
    word: str
    kana: str = ""
    accent: int | None = None
    part_of_speech: str = ""
    meanings: list[str] = field(default_factory=list)
    category_ids: list[int] = field(default_factory=list)
