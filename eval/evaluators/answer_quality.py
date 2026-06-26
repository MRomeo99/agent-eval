"""LLM-as-a-judge evaluator for answer quality scoring."""

import json
import os

from portkey_ai import Portkey

portkey_client = Portkey(
    api_key=os.environ.get("PORTKEY_API_KEY", ""),
    virtual_key=os.environ.get("PORTKEY_VIRTUAL_KEY_GEMINI", ""),
)

JUDGE_SYSTEM_PROMPT = """You are an expert evaluator for AI agent responses.
Score the provided answer on three dimensions. Return ONLY a JSON object with no other text.

ACCURACY (0-1): Is the answer factually consistent with the provided facts?
  1.0 = fully accurate, no contradictions
  0.5 = partially accurate, minor inconsistency
  0.0 = factually wrong or contradicts the source facts

COMPLETENESS (0-1): Does the answer address what the user actually asked?
  1.0 = fully addresses the question
  0.5 = partially addresses it
  0.0 = misses the point entirely

GROUNDEDNESS (0-1): Is every claim in the answer supported by a retrieved fact?
  1.0 = all claims grounded in facts
  0.5 = mostly grounded, one unsupported claim
  0.0 = answer contains hallucinated information

Return exactly: {"accuracy": <float>, "completeness": <float>, "groundedness": <float>}"""

NEUTRAL_SCORES = {"accuracy": 0.5, "completeness": 0.5, "groundedness": 0.5}


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def judge_answer_quality(
    question: str,
    answer: str,
    facts: list[dict],
) -> dict[str, float]:
    """Call the Portkey-configured judge LLM and return dimension scores."""
    facts_text = "\n".join(
        f"- {f.get('content', '')}" for f in facts
    ) or "No facts provided."

    user_message = (
        f"QUESTION: {question}\n\n"
        f"FACTS USED BY THE AGENT:\n{facts_text}\n\n"
        f"AGENT ANSWER: {answer}"
    )

    try:
        response = portkey_client.chat.completions.create(
            messages=[
                {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            model="gemini-2.5-flash",
            temperature=0.1,
            max_tokens=128,
        )
        raw = response.choices[0].message.content.strip()
        parsed = json.loads(raw)
        return {
            "accuracy": _clamp(float(parsed.get("accuracy", 0.5))),
            "completeness": _clamp(float(parsed.get("completeness", 0.5))),
            "groundedness": _clamp(float(parsed.get("groundedness", 0.5))),
        }
    except (json.JSONDecodeError, KeyError, ValueError, TypeError):
        return NEUTRAL_SCORES.copy()
