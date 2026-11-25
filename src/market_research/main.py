import logging

from market_research.analysis import compare_competitors
from market_research.config import get_settings
from market_research.logging_config import configure_logging
from market_research.models import ResearchRequest
from market_research.sample_data import load_sample_competitors

logger = logging.getLogger(__name__)


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)

    logger.info("Starting %s", settings.app_name)

    request = ResearchRequest(
        industry="Customer Service AI",
        region="Canada",
        objective="Compare AI customer support providers",
        max_competitors=5,
    )

    competitors = load_sample_competitors()
    result = compare_competitors(request, competitors)

    print("\n=== MARKET RESEARCH ANALYSIS ===")
    print(f"Industry: {result.industry}")
    print(f"Region: {result.region}")
    print(f"Competitors found: {result.total_competitors}")

    print("\nCompetitors:")
    for competitor in result.competitors:
        print(f"- {competitor.name}: {competitor.product}")

    print("\nCommon features:")
    for feature in result.common_features:
        print(f"- {feature}")


if __name__ == "__main__":
    main()
