from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Swap this for a PostgreSQL URL when moving off local dev, e.g.:
# postgresql://user:password@host:5432/pyc_school
DATABASE_URL = "sqlite:///./pyc_school.db"

engine = create_engine(
    DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
