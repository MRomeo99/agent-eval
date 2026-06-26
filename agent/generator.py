"""Generator module — uses Portkey+LLM to synthesize an answer from retrieved facts."""

import os
from portkey_ai import Portkey

portkey_client = Portkey(
    api_key=os.environ.get("PORTKEY_API_KEY", ""),
    virtual_key=os.environ.get("PORTKEY_VIRTUAL_KEY_GEMINI", ""),
)

SYSTEM_PROMPT = (
    "You are a helpful AI assistant for a local business. "
    "Answer the user's question using ONLY the provided facts. "
    "Be concise, accurate, and professional. "
    "If the facts do not contain enough information, say so honestly."
)


def _format_facts(facts: list[dict]) -> str:
    lines = []
    for i, fact in enumerate(facts, 1):
        content = fact.get("content", "")
        source = fact.get("source_type", "unknown")
        lines.append(f"[Fact {i} | source: {source}]: {content}")
    return "\n".join(lines) if lines else "No facts available."


def generate_answer(question: str, facts: list[dict]) -> str:
    """Generate an answer from facts using the Portkey-configured LLM."""
    facts_text = _format_facts(facts)
    user_message = f"Question: {question}\n\nAvailable facts:\n{facts_text}"

    response = portkey_client.chat.completions.create(
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        model="gemini-2.5-flash",
        temperature=0.2,
        max_tokens=512,
    )
    return response.choices[0].message.content
