from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy import URL, create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload, sessionmaker

from config import DB_PATH
from database.models import Category, Word, WordSense, utc_now


def make_engine(path):
    engine = create_engine(URL.create("sqlite", database=str(path)))

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


engine = make_engine(DB_PATH)
Session = sessionmaker(engine, expire_on_commit=False)


# 每次页面运行或弹窗回调独立绑定，避免不同浏览器会话切换彼此的数据库。
_active = ContextVar("library_session", default=None)


def open_session():
    factory = _active.get() or Session
    return factory()


@contextmanager
def using_database(path):
    if path is None:
        factory = Session
    else:
        if not path.is_file():
            raise ValueError("找不到词库文件，请检查本地备份。")
        bound_engine = make_engine(path)
        factory = sessionmaker(bound_engine, expire_on_commit=False)
    token = _active.set(factory)
    try:
        yield engine if path is None else bound_engine
    finally:
        _active.reset(token)
        if path is not None:
            bound_engine.dispose()


@contextmanager
def transaction():
    try:
        with open_session() as session, session.begin():
            yield session
    except IntegrityError as exc:
        raise ValueError("保存失败，请检查单词或分类是否重复，或刷新后重试。") from exc


def _word_query(search, category_id):
    query = select(Word)
    if search:
        query = query.where(Word.word.contains(search, autoescape=True))
    if category_id is not None:
        query = query.where(Word.categories.any(Category.id == category_id))
    return query


def find_words(search="", category_id=None, limit=None):
    query = _word_query(search, category_id).options(
        selectinload(Word.senses), selectinload(Word.categories)
    )
    with open_session() as session:
        return session.scalars(query.order_by(Word.word).limit(limit)).all()


def total_words(search="", category_id=None):
    with open_session() as session:
        return session.scalar(_word_query(search, category_id).with_only_columns(func.count(Word.word)))


def list_categories():
    with open_session() as session:
        return session.scalars(select(Category).order_by(Category.name)).all()


def category_by_name(session, name):
    return session.scalar(select(Category).where(Category.name == name))


def save_word(session, row, data, categories):
    # 先移除旧释义，防止重新排序时触发同一单词下的释义唯一约束。
    if row is None:
        row = Word()
        session.add(row)
    else:
        row.senses.clear()
        session.flush()
    row.word = data.word
    row.kana = data.kana
    row.accent = data.accent
    row.part_of_speech = data.part_of_speech
    row.updated_at = utc_now()
    row.categories = categories
    row.senses = [WordSense(meaning=m, sort_order=i) for i, m in enumerate(data.meanings, 1)]
    return row


def get_word(session, word):
    return session.get(Word, word)


def get_category(session, key):
    return session.get(Category, key)


def save_category(session, item, name):
    if item is None:
        item = Category()
        session.add(item)
    item.name = name
    session.flush()
    return item


def delete(session, item):
    session.delete(item)
