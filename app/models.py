from datetime import date
from typing import Optional

from sqlmodel import SQLModel, Field


class Bursary(SQLModel, table=True):
    """One bursary that a student could apply for."""
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str                    # e.g. "Funza Lushaka"
    provider: str                # who offers it
    description: str
    fields_of_study: str         # e.g. "Education,Engineering" or "Any"
    min_average: float = 0       # minimum marks needed
    provinces: str = "All"       # which provinces can apply
    eligible_years: str = "All"  # which years of study, e.g. "1" or "1,2" or "All"
    requires_financial_need: bool = False
    deadline: Optional[date] = None
    apply_url: str               # link to the real application page
    