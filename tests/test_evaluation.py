import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from market_research.evaluation.citations import (
    validate_citation_links,
    validate_citations,
)
from market_research.evaluation.judge import (
    FaithfulnessJudge,
    FaithfulnessJudgment,
)
from market_research.evaluation.retrieval import (
    mean_reciprocal_rank,
    recall_at_k,
    reciprocal_rank,
)
from market_research.evaluation.runner import (
    evaluate_retrieval,
    judge_agreement,
)


def test_recall_at_k():
    assert (
        recall_at_k(
            ["d3", "d1", "d2"],
            {"d1", "d2"},
            k=2,
        )
        == 0.5
    )


def test_reciprocal_rank():
    assert (
        reciprocal_rank(
            ["d3", "d1", "d2"],
            {"d1"},
        )
        == 0.5
    )


def test_mrr():
    examples = [
        (["d1", "d2"], {"d1"}),
        (["d3", "d2"], {"d2"}),
    ]

    assert mean_reciprocal_rank(examples) == 0.75


def test_invalid_k():
    with pytest.raises(ValueError):
        recall_at_k(["d1"], {"d1"}, k=0)


# --- Citation integrity -------------------------------------------------


def test_validate_citations_flags_unknown_ids():
    report = (
        "Customer support automation is growing [S1]. Another claim is reported [S9]."
    )

    assert validate_citations(report, {"S1", "S2"}) == {
        "valid": False,
        "cited_ids": ["S1", "S9"],
        "unknown_ids": ["S9"],
    }


def test_validate_citations_accepts_markdown_links():
    report = "Claim [S1](https://example.org/a)."

    assert validate_citations(report, {"S1"})["valid"] is True


def test_validate_citation_links_detects_wrong_url():
    report = (
        "A [S1](https://example.org/a). "
        "B [S2](https://attacker.example/b). "
        "C [S7](https://example.org/c)."
    )
    registry = {
        "S1": "https://example.org/a",
        "S2": "https://example.org/b",
    }

    result = validate_citation_links(report, registry)

    assert result["valid"] is False
    assert result["unknown_ids"] == ["S7"]
    assert result["mismatched_links"] == [("S2", "https://attacker.example/b")]


# --- Offline evaluation runner ------------------------------------------

DATASETS = Path(__file__).parent / "datasets"


def test_retrieval_evaluation():
    rankings = {
        "R01": ["doc_a_0", "doc_b_1"],
        "R02": ["doc_c_0"],
        "R03": ["doc_d_1", "doc_d_0"],
    }

    result = evaluate_retrieval(
        DATASETS / "retrieval_golden.json",
        rankings,
        k=5,
    )

    assert result["recall_at_5"] == 1.0
    assert result["mrr"] == 1.0


def test_retrieval_evaluation_requires_every_question():
    with pytest.raises(ValueError, match="R02"):
        evaluate_retrieval(
            DATASETS / "retrieval_golden.json",
            {"R01": ["doc_a_0"], "R03": ["doc_d_0"]},
        )


# --- Faithfulness judge -------------------------------------------------


def labeled_examples():
    return json.loads(
        (DATASETS / "faithfulness_labeled.json").read_text(encoding="utf-8")
    )


def test_labeled_dataset_covers_every_verdict():
    labels = {item["label"] for item in labeled_examples()}

    assert labels == {"supported", "unsupported", "contradicted", "not_assessable"}


def test_judge_agreement():
    human = {"F01": "supported", "F02": "unsupported"}
    judge = {"F01": "supported", "F02": "supported"}

    assert judge_agreement(human, judge) == {
        "agreement": 0.5,
        "disagreements": ["F02"],
    }


def test_judge_agreement_requires_every_example():
    with pytest.raises(ValueError):
        judge_agreement({"F01": "supported"}, {})


class FakeCompletions:
    def __init__(self, message):
        self.message = message

    async def parse(self, **kwargs):
        return SimpleNamespace(choices=[SimpleNamespace(message=self.message)])


def make_judge(judgment=None, refusal=None):
    message = SimpleNamespace(parsed=judgment, refusal=refusal)
    client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(message)))
    return FaithfulnessJudge(client, deployment="judge")


EVIDENCE = "Its product page lists automated ticket routing among its features."


def test_judge_returns_valid_judgment():
    judgment = FaithfulnessJudgment(
        verdict="supported",
        explanation="The evidence explicitly lists the feature.",
        evidence_quote="automated ticket routing",
        confidence=0.96,
    )

    result = asyncio.run(
        make_judge(judgment).evaluate("Offers ticket routing.", EVIDENCE)
    )

    assert result.verdict == "supported"


def test_judge_rejects_fabricated_quote():
    judgment = FaithfulnessJudgment(
        verdict="supported",
        explanation="Fabricated.",
        evidence_quote="holds 35% market share",
        confidence=0.9,
    )

    with pytest.raises(ValueError, match="quote"):
        asyncio.run(make_judge(judgment).evaluate("Holds 35% share.", EVIDENCE))


def test_judge_rejects_refusal():
    with pytest.raises(ValueError):
        asyncio.run(make_judge(refusal="I can't help").evaluate("Claim.", EVIDENCE))


def test_judge_rejects_out_of_range_confidence():
    judgment = FaithfulnessJudgment(
        verdict="supported",
        explanation="Overconfident.",
        evidence_quote="",
        confidence=1.5,
    )

    with pytest.raises(ValueError, match="confidence"):
        asyncio.run(make_judge(judgment).evaluate("Claim.", EVIDENCE))
