from pydantic import BaseModel, ConfigDict, Field


class ResearchRequest(BaseModel):
    """Defines what the user wants to research."""

    model_config = ConfigDict(str_strip_whitespace=True)

    industry: str = Field(min_length=3)
    region: str = Field(min_length=2)
    objective: str = Field(min_length=10)
    max_competitors: int = Field(default=5, ge=1, le=20)


class Competitor(BaseModel):
    """Represents a competitor in the dataset."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2)
    industry: str = Field(min_length=3)
    region: str = Field(min_length=2)
    product: str = Field(min_length=3)
    features: list[str] = Field(min_length=1)
    pricing_model: str = Field(min_length=3)


class ComparisonResult(BaseModel):
    """Structured result of competitor analysis."""

    industry: str
    region: str
    competitors: list[Competitor]
    total_competitors: int = Field(ge=0)
    common_features: list[str]
