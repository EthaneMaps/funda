from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI
from sqlmodel import Session, select

from app.database import create_db_and_tables, get_session
from app.matching import MatchResult, StudentInput, match_student
from app.models import Bursary


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Funda", lifespan=lifespan)


@app.get("/")
def home():
    return {"message": "Funda is alive"}


@app.get("/bursaries", response_model=List[Bursary])
def list_bursaries(session: Session = Depends(get_session)):
    return session.exec(select(Bursary)).all()


@app.post("/match", response_model=List[MatchResult])
def match(student: StudentInput, session: Session = Depends(get_session)):
    bursaries = session.exec(select(Bursary)).all()
    return match_student(student, bursaries)