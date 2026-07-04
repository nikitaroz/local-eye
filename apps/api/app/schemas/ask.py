from pydantic import BaseModel, Field, field_validator


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class AnswerStatus(BaseModel):
    label: str
    effective_date: str | None = None


class AnswerCitation(BaseModel):
    citation_id: str
    title: str
    section: str | None = None
    source_url: str
    supporting_excerpt: str


class ImportantDate(BaseModel):
    label: str
    date: str


class AskResponse(BaseModel):
    answer: str
    summary: str
    jurisdictions: list[str]
    statuses: list[AnswerStatus]
    citations: list[AnswerCitation]
    important_dates: list[ImportantDate]
    caveats: list[str]
    confidence: str
    not_legal_advice: bool = True
    request_id: str
    debug_url: str | None = None
    model_provider: str
    model_name: str | None = None


class AskWarmupResponse(BaseModel):
    provider: str
    model: str | None = None
    ready: bool


class ModelAnswer(BaseModel):
    answer: str
    summary: str
    citation_ids: list[str]
    caveats: list[str] = []
    confidence: str = "medium"

    @field_validator("citation_ids", "caveats", mode="before")
    @classmethod
    def coerce_to_list(cls, value: object) -> object:
        # Small local models sometimes emit a bare string where a list is expected.
        if isinstance(value, str):
            return [value] if value.strip() else []
        if value is None:
            return []
        return value

    @field_validator("answer", "summary", mode="before")
    @classmethod
    def coerce_to_text(cls, value: object) -> object:
        if isinstance(value, list):
            return " ".join(str(part) for part in value)
        return value
