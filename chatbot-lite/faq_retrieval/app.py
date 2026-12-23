"""HTTP API: `POST /retrieve` -> the most relevant FAQ answers with scores; `POST /ask` -> LLM-vetted FAQ answer.

Both require `hotel_id` (a hotel id from `hotel_source/`); an unknown hotel is a 404."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from faq_retrieval.llm import ask_with_source
from faq_retrieval.retrieval import UnknownHotel, retrieve
from faq_retrieval.embeddings import embed_message

app = FastAPI(title="chatbot-lite")


class RetrieveRequest(BaseModel):
    hotel_id: int
    message: str
    max_answers: int = Field(gt=0)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


class AskRequest(BaseModel):
    hotel_id: int
    message: str


class AskResponse(BaseModel):
    answer: str
    matched_question: str | None = None  # question of the FAQ the reply came from; None for an apology


@app.post("/ask")
def ask_faq(request: AskRequest) -> AskResponse:
    """Verbatim FAQ answer chosen by the local LLM, or a canned apology if no FAQ answers the message."""
    try:
        answer, matched_question = ask_with_source(request.hotel_id, request.message)
        return AskResponse(answer=answer, matched_question=matched_question)
    except UnknownHotel as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # Ollama down / model missing
        raise HTTPException(status_code=503, detail=f"LLM unavailable: {exc}") from exc


@app.post("/retrieve")
def retrieve_faqs(request: RetrieveRequest) -> list[tuple[str, float]]:
    try:
        return retrieve(request.hotel_id, embed_message(request.message), request.max_answers)
    except UnknownHotel as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
