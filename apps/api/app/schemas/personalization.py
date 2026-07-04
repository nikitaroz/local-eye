from pydantic import BaseModel, Field


class PersonalizationPreferences(BaseModel):
    topics: list[str] = Field(default_factory=list, max_length=8)
    audience: str = Field(default="resident", max_length=80)
    statuses: list[str] = Field(default_factory=list, max_length=6)
    days: int = Field(default=120, ge=1, le=365)


class PersonalizedSummaryRequest(BaseModel):
    preferences: PersonalizationPreferences = Field(default_factory=PersonalizationPreferences)
    limit: int = Field(default=8, ge=1, le=15)


class PersonalizedSummarySource(BaseModel):
    id: str
    title: str
    identifier: str | None = None
    status: str
    item_kind: str
    jurisdiction: str
    source_url: str | None = None
    relevant_date: str | None = None
    excerpt: str


class PersonalizedSummaryResponse(BaseModel):
    summary: str
    highlights: list[str]
    preferences: PersonalizationPreferences
    sources: list[PersonalizedSummarySource]
    caveats: list[str]
    model_provider: str
    model_name: str | None = None
    generated_at: str | None = None
    cached: bool = False
    not_legal_advice: bool = True
