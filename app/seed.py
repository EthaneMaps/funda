import json
from datetime import date
from pathlib import Path

from sqlmodel import Session, select

from app.database import engine, create_db_and_tables
from app.models import Bursary

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "bursaries.json"


def load_bursaries():
    create_db_and_tables()
    items = json.loads(DATA_FILE.read_text(encoding="utf-8"))

    with Session(engine) as session:
        # Clear old rows so running this twice doesn't create duplicates
        for old in session.exec(select(Bursary)).all():
            session.delete(old)

        for item in items:
            deadline = item.get("deadline")
            item["deadline"] = date.fromisoformat(deadline) if deadline else None
            session.add(Bursary(**item))

        session.commit()

    print(f"Loaded {len(items)} bursaries")


if __name__ == "__main__":
    load_bursaries()
    