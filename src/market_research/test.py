from market_research.models import ResearchRequest

request = ResearchRequest(
    industry="Artificial Intelligence",
    region="Canada",
    objective="Compare AI customer service providers",
    # max_competitors=100
)

print(request.model_dump())
