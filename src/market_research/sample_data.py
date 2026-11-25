from market_research.models import Competitor


def load_sample_competitors() -> list[Competitor]:
    return [
        Competitor(
            name="Maple Support AI",
            industry="Customer Service AI",
            region="Canada",
            product="AI Support Assistant",
            features=[
                "Chatbot",
                "Knowledge Search",
                "Ticket Routing",
            ],
            pricing_model="Subscription",
        ),
        Competitor(
            name="Northstar CX",
            industry="Customer Service AI",
            region="Canada",
            product="Customer Experience Platform",
            features=[
                "Chatbot",
                "Analytics",
                "Knowledge Search",
            ],
            pricing_model="Usage-based",
        ),
        Competitor(
            name="Boreal Automation",
            industry="Customer Service AI",
            region="Canada",
            product="Support Workflow Automation",
            features=[
                "Ticket Routing",
                "Knowledge Search",
                "Workflow Automation",
            ],
            pricing_model="Subscription",
        ),
        Competitor(
            name="Atlantic Insight",
            industry="Customer Service AI",
            region="United States",
            product="AI Contact Center",
            features=[
                "Chatbot",
                "Analytics",
            ],
            pricing_model="Enterprise contract",
        ),
    ]
