from config import DB_PATH
from database.connection import engine
from database.models import Base


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)


if __name__ == "__main__":
    init_db()
    print(f"数据库已就绪 {DB_PATH}")
