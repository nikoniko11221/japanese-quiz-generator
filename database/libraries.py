from contextlib import contextmanager
from uuid import uuid4

from sqlalchemy import Boolean, Column, MetaData, String, Table, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import IntegrityError

from config import DB_PATH
from database import connection as db
from database.models import Base

ROOT = DB_PATH.parent / "libraries"
DEFAULT = "default"
catalog = Table(
    "libraries", MetaData(),
    Column("id", String, primary_key=True),
    Column("name", String, unique=True, nullable=False),
    Column("source", String, nullable=False),
    Column("archived", Boolean, default=False, nullable=False),
)


@contextmanager
def _index():
    ROOT.mkdir(parents=True, exist_ok=True)
    engine = db.make_engine(ROOT / "index.db")
    try:
        with engine.begin() as conn:
            catalog.metadata.create_all(conn)
            yield conn
    except IntegrityError as exc:
        raise ValueError("词库名称已存在，请换一个名称。") from exc
    finally:
        engine.dispose()


def all_libraries():
    with _index() as conn:
        entries = conn.execute(select(catalog)).all()
        if any(row.id == DEFAULT for row in entries):
            return entries
        existing = db.total_words() > 0
        conn.execute(insert(catalog).values(
            id=DEFAULT, name="原有词库" if existing else "默认词库", source=""
        ).on_conflict_do_nothing(index_elements=["id"]))
        return conn.execute(select(catalog)).all()


def update_library(key, **values):
    with _index() as conn:
        if values.get("archived"):
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            other = select(catalog.c.id).where(catalog.c.id != key, ~catalog.c.archived)
            if not conn.scalar(other):
                raise ValueError("请至少保留一个可用词库。")
        result = conn.execute(update(catalog).where(catalog.c.id == key).values(**values))
        if not result.rowcount:
            raise ValueError("未找到词库。")


@contextmanager
def activate(key):
    with _index() as conn:
        active = conn.scalar(select(catalog.c.id).where(catalog.c.id == key, ~catalog.c.archived))
    if not active:
        raise ValueError("该词库已归档，请切换词库。")
    with db.using_database(None if key == DEFAULT else ROOT / f"{active}.db"):
        yield


@contextmanager
def new_library(name, source):
    # 先在独立文件内完成导入，成功后再登记，失败不会留下半成品。
    key = uuid4().hex
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / f"{key}.db"
    path.touch(exist_ok=False)
    try:
        with db.using_database(path) as engine:
            Base.metadata.create_all(engine)
            yield key
        with _index() as conn:
            conn.execute(insert(catalog).values(id=key, name=name, source=source))
    except BaseException:
        path.unlink(missing_ok=True)
        raise
