import pytest
from sqlalchemy.orm import sessionmaker

from database import connection as db
from database.models import Base
from database import libraries


@pytest.fixture(autouse=True)
def test_db(tmp_path, monkeypatch):
    monkeypatch.setattr(libraries, "ROOT", tmp_path / "libraries")
    monkeypatch.setattr("database.init_db.DB_PATH", tmp_path / "test.db")
    engine = db.make_engine(tmp_path / "test.db")
    monkeypatch.setattr("database.init_db.engine", engine)
    Base.metadata.create_all(engine)
    monkeypatch.setattr(db, "Session", sessionmaker(engine, expire_on_commit=False))
    yield engine
    engine.dispose()
