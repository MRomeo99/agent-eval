"""Code evaluator: deterministic retrieval quality checks."""


def compute_retrieval_checks(
    facts: list[dict],
    expected_source_types: list[str] | None = None,
) -> dict:
    """
    Compute deterministic retrieval quality scores for a set of retrieved facts.

    Returns:
        retrieval_hit: any fact has score > 0.75
        kb_present: knowledge_base source type appears when expected
        source_diversity: count of distinct source_type values
        staleness: max fact_age_days across all facts
    """
    if not facts:
        return {
            "retrieval_hit": False,
            "kb_present": False,
            "source_diversity": 0,
            "staleness": 0,
        }

    expected_source_types = expected_source_types or []

    retrieval_hit = any(f.get("score", 0.0) > 0.75 for f in facts)

    source_types_seen = {f.get("source_type", "unknown") for f in facts}
    kb_present = (
        "knowledge_base" in source_types_seen
        if "knowledge_base" in expected_source_types
        else False
    )

    source_diversity = len(source_types_seen)

    staleness = max((f.get("fact_age_days", 0) for f in facts), default=0)

    return {
        "retrieval_hit": retrieval_hit,
        "kb_present": kb_present,
        "source_diversity": source_diversity,
        "staleness": staleness,
    }
