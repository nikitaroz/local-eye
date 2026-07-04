from pydantic import BaseModel, Field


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


class ModelAnswer(BaseModel):
    answer: str
    summary: str
    citation_ids: list[str]
    caveats: list[str] = []
    confidence: str = "medium"
