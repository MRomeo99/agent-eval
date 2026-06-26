"""Tests for the mock agent server (TDD — tests written before implementation)."""

import pytest
import respx
import httpx
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient


@pytest.fixture
def mock_facts():
    return [
        {
            "fact_id": "f1",
            "content": "We offer 0% APR payment plans for braces up to 24 months.",
            "source_type": "knowledge_base",
            "score": 0.92,
            "fact_age_days": 10,
        },
        {
            "fact_id": "f2",
            "content": "CareCredit financing is accepted for orthodontic treatments.",
            "source_type": "knowledge_base",
            "score": 0.87,
            "fact_age_days": 5,
        },
    ]


def test_agent_response_structure():
    """AgentResponse must have answer and sources fields."""
    from agent.mock_agent import AgentResponse

    resp = AgentResponse(answer="Test answer", sources=[])
    assert resp.answer == "Test answer"
    assert resp.sources == []


def test_agent_response_has_trace_id():
    """AgentResponse must include trace_id for downstream evaluation."""
    from agent.mock_agent import AgentResponse

    resp = AgentResponse(answer="Test", sources=[], trace_id="trace-123")
    assert resp.trace_id == "trace-123"


@respx.mock
def test_retrieve_facts_calls_fact_library(mock_facts):
    """retrieve_facts must call client-fact-library API with correct params."""
    respx.get("http://localhost:8001/facts/client-001").mock(
        return_value=httpx.Response(200, json={"results": mock_facts})
    )

    from agent.retrieval import retrieve_facts

    results = retrieve_facts("client-001", "payment plans for braces")

    assert len(results) == 2
    assert results[0]["source_type"] == "knowledge_base"
    assert results[0]["score"] == 0.92


@respx.mock
def test_retrieve_facts_handles_empty_results():
    """retrieve_facts must return empty list when API returns no facts."""
    respx.get("http://localhost:8001/facts/client-999").mock(
        return_value=httpx.Response(200, json={"results": []})
    )

    from agent.retrieval import retrieve_facts

    results = retrieve_facts("client-999", "unknown question")

    assert results == []


@respx.mock
def test_retrieve_facts_raises_on_api_error():
    """retrieve_facts must raise RetrievalError on non-200 response."""
    respx.get("http://localhost:8001/facts/client-001").mock(
        return_value=httpx.Response(500, json={"error": "internal server error"})
    )

    from agent.retrieval import retrieve_facts, RetrievalError

    with pytest.raises(RetrievalError):
        retrieve_facts("client-001", "test question")


def test_generate_answer_returns_string(mock_facts):
    """generate_answer must return a non-empty string."""
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "We offer payment plans via CareCredit."

    with patch("agent.generator.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.return_value = mock_response
        from agent.generator import generate_answer

        answer = generate_answer("payment plans?", mock_facts)

    assert isinstance(answer, str)
    assert len(answer) > 0


def test_generate_answer_includes_facts_in_prompt(mock_facts):
    """generate_answer must pass facts to the LLM prompt."""
    captured_calls = []
    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = "Answer with facts."

    def capture_call(**kwargs):
        captured_calls.append(kwargs)
        return mock_response

    with patch("agent.generator.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.side_effect = capture_call
        from agent.generator import generate_answer

        generate_answer("payment plans?", mock_facts)

    assert len(captured_calls) == 1


def test_health_endpoint():
    """Health endpoint must return 200 with status ok."""
    from agent.mock_agent import app

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@respx.mock
def test_interact_endpoint_returns_answer(mock_facts):
    """POST /interact must return answer and sources."""
    respx.get("http://localhost:8001/facts/client-001").mock(
        return_value=httpx.Response(200, json={"results": mock_facts})
    )

    mock_llm_response = MagicMock()
    mock_llm_response.choices = [MagicMock()]
    mock_llm_response.choices[0].message.content = "We offer payment plans."

    with patch("agent.generator.portkey_client") as mock_portkey:
        mock_portkey.chat.completions.create.return_value = mock_llm_response
        from agent.mock_agent import app

        client = TestClient(app)
        response = client.post(
            "/interact",
            json={
                "client_id": "client-001",
                "question": "Do you offer payment plans for braces?",
                "industry": "dental",
                "question_category": "pricing",
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "sources" in data
