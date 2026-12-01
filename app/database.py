from sqlmodel import SQLModel, Session, create_engine

from app import models  # noqa: F401  (makes sure the tables are known)

DATABASE_URL = "sqlite:///funda.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def create_db_and_tables():
    """Make the database file and the empty tables if they don't exist yet."""
    SQLModel.metadata.create_all(engine)


def get_session():
    """Give a request a connection to the database, then close it."""
    with Session(engine) as session:
        yield session
        