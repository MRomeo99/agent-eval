"""Code evaluator: latency scoring for agent interactions."""


def compute_latency_checks(
    total_ms: float,
    retrieval_ms: float,
    generation_ms: float,
) -> dict:
    """
    Return latency metrics as a dict of named scores.
    All values are in milliseconds.
    """
    return {
        "total_latency_ms": total_ms,
        "retrieval_latency_ms": retrieval_ms,
        "generation_latency_ms": generation_ms,
    }
