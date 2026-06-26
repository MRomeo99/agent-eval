"""Retrieval module — calls client-fact-library API to fetch facts for a query."""

import os
import httpx

FACT_LIBRARY_BASE_URL = os.environ.get("FACT_LIBRARY_BASE_URL", "http://localhost:8001")
REQUEST_TIMEOUT = 10.0


class RetrievalError(Exception):
    pass


def retrieve_facts(client_id: str, question: str, limit: int = 5) -> list[dict]:
    """
    Fetch relevant facts from client-fact-library API.
    Instrumented as a Langfuse span when called from within an @observe context.
    """
    url = f"{FACT_LIBRARY_BASE_URL}/facts/{client_id}"
    try:
        response = httpx.get(
            url,
            params={"q": question, "limit": limit},
            timeout=REQUEST_TIMEOUT,
        )
    except httpx.RequestError as exc:
        raise RetrievalError(f"Network error calling fact library: {exc}") from exc

    if response.status_code != 200:
        raise RetrievalError(
            f"Fact library returned {response.status_code} for client {client_id}"
        )

    data = response.json()
    return data.get("results", [])
