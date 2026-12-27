from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, ForeignKey, Table, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


word_categories = Table(
    "word_categories", Base.metadata,
    Column("word", ForeignKey("words.word", ondelete="CASCADE", onupdate="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)


class WordSense(Base):
    __tablename__ = "word_senses"
    __table_args__ = (UniqueConstraint("word", "meaning"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    word: Mapped[str] = mapped_column(
        ForeignKey("words.word", ondelete="CASCADE", onupdate="CASCADE")
    )
    meaning: Mapped[str]
    sort_order: Mapped[int]


class Word(Base):
    __tablename__ = "words"
    __table_args__ = (
        CheckConstraint("length(trim(word)) > 0"),
        CheckConstraint("accent IS NULL OR (typeof(accent) = 'integer' AND accent >= 0)"),
    )

    word: Mapped[str] = mapped_column(primary_key=True)
    kana: Mapped[str] = mapped_column(default="")
    accent: Mapped[int | None]
    part_of_speech: Mapped[str] = mapped_column(default="")
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)
    senses: Mapped[list[WordSense]] = relationship(
        order_by=WordSense.sort_order, cascade="all, delete-orphan", passive_deletes=True
    )
    categories: Mapped[list[Category]] = relationship(
        secondary=word_categories, order_by=Category.name, passive_deletes=True
    )
