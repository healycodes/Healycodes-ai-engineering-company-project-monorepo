"""Questions about Nexova's services, answered from the company's documents.

The work is in data/pipelines/rag.py. This file only checks the request and shapes the answer.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from auth.dependencies import get_current_user

DATA = Path(__file__).resolve().parents[3] / "data"
if str(DATA) not in sys.path:
    sys.path.append(str(DATA))  # `pipelines` and `process`

from pipelines import rag  # noqa: E402

router = APIRouter(prefix="/knowledge", tags=["knowledge"], dependencies=[Depends(get_current_user)])


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class Answer(BaseModel):
    answer: str


@router.post("/query", response_model=Answer, summary="Ask the knowledge base")
def ask(body: Question) -> Answer:
    """The answer is written by a model from Nexova's documents. If they don't cover the question, it says so."""
    try:
        return Answer(answer=rag.query(body.question))
    except rag.Unavailable as error:
        raise HTTPException(503, detail=str(error)) from error
