import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from market_research.evaluation.retrieval import (
    mean_reciprocal_rank,
    recall_at_k,
)


def evaluate_retrieval(
    dataset_path: Path,
    rankings: dict[str, list[str]],
    k: int = 5,
) -> dict[str, float]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    if not dataset:
        raise ValueError("Evaluation dataset is empty")

    recalls = []
    mrr_cases = []

    for item in dataset:
        question_id = item["id"]
        relevant = set(item["relevant_chunk_ids"])

        if question_id not in rankings:
            raise ValueError(f"Missing retrieval results: {question_id}")

        retrieved = rankings[question_id]

        recalls.append(recall_at_k(retrieved, relevant, k=k))
        mrr_cases.append((retrieved, relevant))

    return {
        f"recall_at_{k}": sum(recalls) / len(recalls),
        "mrr": mean_reciprocal_rank(mrr_cases),
    }


def judge_agreement(
    human_labels: Mapping[str, str],
    judge_verdicts: Mapping[str, str],
) -> dict[str, object]:
    """Compare LLM-judge verdicts with human labels, keyed by example ID.

    Use this to validate the judge; never treat its self-reported
    confidence as a calibrated probability.
    """
    if not human_labels:
        raise ValueError("Labeled dataset cannot be empty")

    missing = sorted(set(human_labels) - set(judge_verdicts))

    if missing:
        raise ValueError(f"Missing judge verdicts: {missing}")

    disagreements: Sequence[str] = sorted(
        example_id
        for example_id, label in human_labels.items()
        if judge_verdicts[example_id] != label
    )

    return {
        "agreement": 1 - len(disagreements) / len(human_labels),
        "disagreements": list(disagreements),
    }
