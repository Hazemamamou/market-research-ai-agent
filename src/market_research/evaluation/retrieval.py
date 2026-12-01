from collections.abc import Sequence


def recall_at_k(
    retrieved: Sequence[str],
    relevant: set[str],
    k: int = 5,
) -> float:
    if k <= 0:
        raise ValueError("k must be positive")

    if not relevant:
        raise ValueError("Relevant set cannot be empty")

    top_k = set(retrieved[:k])
    return len(top_k & relevant) / len(relevant)


def reciprocal_rank(
    retrieved: Sequence[str],
    relevant: set[str],
) -> float:
    if not relevant:
        raise ValueError("Relevant set cannot be empty")

    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in relevant:
            return 1.0 / rank

    return 0.0


def mean_reciprocal_rank(
    results: Sequence[tuple[list[str], set[str]]],
) -> float:
    if not results:
        raise ValueError("Evaluation dataset cannot be empty")

    return sum(
        reciprocal_rank(retrieved, relevant) for retrieved, relevant in results
    ) / len(results)
