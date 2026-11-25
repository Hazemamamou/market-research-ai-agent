from collections import Counter

from market_research.models import (
    ComparisonResult,
    Competitor,
    ResearchRequest,
)


def find_competitors(
    request: ResearchRequest,
    competitors: list[Competitor],
) -> list[Competitor]:
    """Return matching competitors in input order."""

    matches = [
        competitor
        for competitor in competitors
        if competitor.industry.casefold() == request.industry.casefold()
        and competitor.region.casefold() == request.region.casefold()
    ]

    return matches[: request.max_competitors]


def find_common_features(
    competitors: list[Competitor],
) -> list[str]:
    """Find features appearing in at least two competitors."""

    counts: Counter[str] = Counter()

    for competitor in competitors:
        unique_features = {
            feature.casefold(): feature for feature in competitor.features
        }

        counts.update(unique_features.keys())

    return sorted(feature for feature, count in counts.items() if count >= 2)


def compare_competitors(
    request: ResearchRequest,
    competitors: list[Competitor],
) -> ComparisonResult:
    """Run deterministic competitor comparison."""

    matches = find_competitors(request, competitors)
    common_features = find_common_features(matches)

    return ComparisonResult(
        industry=request.industry,
        region=request.region,
        competitors=matches,
        total_competitors=len(matches),
        common_features=common_features,
    )
