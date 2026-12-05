from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Literal

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from app.agent.loop import run_agent
from app.database import get_session
from app.matching import MatchResult, StudentInput, match_student
from app.models import Bursary
from app.ratelimit import enforce_chat_limit
from app.seed import load_bursaries

STATIC_DIR = Path(__file__).resolve().parent / "static"


class ChatTurn(BaseModel):
    # Only user and assistant turns are accepted, so a visitor cannot inject a "system" message
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    history: List[ChatTurn] = Field(default_factory=list, max_length=10)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Creates the tables and loads data/bursaries.json, so a fresh server (empty disk) works
    load_bursaries()
    yield


app = FastAPI(title="Funda", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/bursaries", response_model=List[Bursary])
def list_bursaries(session: Session = Depends(get_session)):
    return session.exec(select(Bursary)).all()


@app.post("/match", response_model=List[MatchResult])
def match(student: StudentInput, session: Session = Depends(get_session)):
    bursaries = session.exec(select(Bursary)).all()
    return match_student(student, bursaries)


@app.post("/chat", dependencies=[Depends(enforce_chat_limit)])
def chat(request: ChatRequest, session: Session = Depends(get_session)) -> Dict[str, Any]:
    history = [turn.model_dump() for turn in request.history]
    result = run_agent(request.message, session, history)
    # Return only what the page needs. Provider error details stay on the server.
    return {
        "answer": result["answer"],
        "tools_used": [t["tool"] for t in result["tool_calls"]],
        "error": result.get("error"),
    }