"""FastAPI mock agent server — fully instrumented with Langfuse @observe."""

import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from langfuse import Langfuse, observe, get_client
from pydantic import BaseModel

from agent.retrieval import RetrievalError, retrieve_facts
from agent.generator import generate_answer

_langfuse: Langfuse | None = None


def get_langfuse() -> Langfuse:
    global _langfuse
    if _langfuse is None:
        _langfuse = Langfuse(
            public_key=os.environ.get("LANGFUSE_PUBLIC_KEY", "pk-lf-local"),
            secret_key=os.environ.get("LANGFUSE_SECRET_KEY", "sk-lf-local"),
            host=os.environ.get("LANGFUSE_BASE_URL", "http://localhost:3000"),
        )
    return _langfuse


class InteractRequest(BaseModel):
    client_id: str
    question: str
    industry: str = "general"
    question_category: str = "general"


class AgentResponse(BaseModel):
    answer: str
    sources: list[dict]
    trace_id: str = ""
    latency_ms: float = 0.0


@observe(name="retrieve_facts_span")
def _instrumented_retrieve(client_id: str, question: str) -> tuple[list[dict], float]:
    start = time.time()
    facts = retrieve_facts(client_id, question)
    latency = (time.time() - start) * 1000

    lf = get_client()
    lf.update_current_span(
        metadata={
            "source_types": list({f.get("source_type", "unknown") for f in facts}),
            "fact_count": len(facts),
            "top_score": max((f.get("score", 0.0) for f in facts), default=0.0),
        }
    )
    return facts, latency


@observe(name="generate_answer_span")
def _instrumented_generate(
    question: str, facts: list[dict], model: str = "gemini-2.5-flash"
) -> tuple[str, float]:
    start = time.time()
    answer = generate_answer(question, facts)
    latency = (time.time() - start) * 1000

    lf = get_client()
    lf.update_current_span(
        metadata={
            "model": model,
            "fact_count_used": len(facts),
        }
    )
    return answer, latency


@observe(name="agent_interaction")
def run_interaction(
    client_id: str,
    question: str,
    industry: str,
    question_category: str,
) -> AgentResponse:
    lf = get_client()
    lf.update_current_trace(
        tags=[industry, question_category],
        metadata={
            "client_id": client_id,
            "industry": industry,
            "question_category": question_category,
        },
    )

    t_start = time.time()
    facts, retrieval_ms = _instrumented_retrieve(client_id, question)
    answer, generation_ms = _instrumented_generate(question, facts)
    total_ms = (time.time() - t_start) * 1000

    trace_id = lf.get_current_trace_id() or str(uuid.uuid4())

    return AgentResponse(
        answer=answer,
        sources=facts,
        trace_id=trace_id,
        latency_ms=total_ms,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    lf = get_langfuse()
    lf.flush()


app = FastAPI(title="Mock Agent Server", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/interact", response_model=AgentResponse)
def interact(req: InteractRequest):
    try:
        return run_interaction(
            client_id=req.client_id,
            question=req.question,
            industry=req.industry,
            question_category=req.question_category,
        )
    except RetrievalError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("MOCK_AGENT_PORT", 8002)))
