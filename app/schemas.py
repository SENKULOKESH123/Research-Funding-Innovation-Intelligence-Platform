"""Request and response models."""

import re

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


def _clean_email(value: str, strict: bool = True) -> str:
    value = value.strip().lower()
    if strict and not EMAIL_RE.match(value):
        raise ValueError("invalid email address")
    return value


class RegisterIn(BaseModel):
    email: str
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=200)
    institution: str | None = None

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _clean_email(value, strict=True)


class LoginIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _clean_email(value, strict=False)


class RoleUpdateIn(BaseModel):
    role: str


class ProfileIn(BaseModel):
    domains: list[str] = []
    keywords: list[str] = []
    technology_areas: list[str] = []
    organization: str | None = None
    department: str | None = None
    orcid: str | None = None
    years_experience: int | None = Field(default=None, ge=0, le=70)
    website: str | None = None


class PublicationIn(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    venue: str | None = None
    year: int | None = Field(default=None, ge=1900, le=2100)
    doi: str | None = None
    authors: list[str] = []
    citations: int = 0
    status: str = "published"


class PaperIn(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    abstract: str = ""
    authors: list[str] = []
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    keywords: list[str] = []
    trl: int | None = Field(default=None, ge=1, le=9)
    citations: int = 0


class GrantIn(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    funder: str = Field(min_length=2, max_length=200)
    funder_type: str | None = None
    country: str | None = None
    amount_inr: float = 0
    deadline: str | None = None
    eligibility: str | None = None
    themes: list[str] = []
    url: str | None = None
    paper_id: int | None = None


class PatentIn(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    assignee: str | None = None
    publication_number: str | None = None
    year: int | None = None
    filing_date: str | None = None
    classification: str | None = None
    technology_domain: str | None = None
    abstract: str = ""
    keywords: list[str] = []
    citations: int = 0


class TechnologyIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    domain: str | None = None
    description: str = ""
    maturity_stage: str | None = None
    adoption_score: int = Field(default=0, ge=0, le=100)
    growth_score: int = Field(default=0, ge=0, le=100)
    keywords: list[str] = []


class ScoreIn(BaseModel):
    """Module 7 inputs. Every weight is a percentage and they must total 100."""

    research_novelty: int = Field(ge=0, le=100)
    patent_strength: int = Field(ge=0, le=100)
    technology_maturity: int = Field(ge=0, le=100)
    market_potential: int = Field(ge=0, le=100)
    funding_relevance: int = Field(ge=0, le=100)


class ScorePaperIn(ScoreIn):
    """Score a paper straight from the catalogue: novelty comes from citations."""

    paper_id: int
    research_novelty: int = Field(default=50, ge=0, le=100)
    patent_strength: int = Field(default=30, ge=0, le=100)
    technology_maturity: int = Field(default=50, ge=0, le=100)
    market_potential: int = Field(default=50, ge=0, le=100)
    funding_relevance: int = Field(default=50, ge=0, le=100)


class SavedSearchIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    query: dict = {}


class SubscriptionIn(BaseModel):
    kind: str = Field(min_length=3, max_length=30)
    label: str = Field(min_length=2, max_length=120)
    keywords: list[str] = []

    @field_validator("kind")
    @classmethod
    def check_kind(cls, value: str) -> str:
        allowed = {"funding", "patent", "technology", "trend"}
        cleaned = value.strip().lower()
        if cleaned not in allowed:
            raise ValueError("kind must be one of: funding, patent, technology, trend")
        return cleaned


class SummaryIn(BaseModel):
    text: str = Field(min_length=20)
    max_sentences: int = Field(default=3, ge=1, le=8)


class MatchIn(BaseModel):
    themes: list[str]
    only_open: bool = False


class ReportIn(BaseModel):
    kind: str = "innovation_intelligence"
    title: str | None = None
    format: str = "pdf"

    @field_validator("kind")
    @classmethod
    def check_kind(cls, value: str) -> str:
        allowed = {
            "funding", "patent", "research_trend", "innovation_intelligence",
            "commercialization",
        }
        cleaned = value.strip().lower()
        if cleaned not in allowed:
            raise ValueError("kind must be one of: %s" % ", ".join(sorted(allowed)))
        return cleaned

    @field_validator("format")
    @classmethod
    def check_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"pdf", "excel", "json"}:
            raise ValueError("format must be pdf, excel or json")
        return cleaned
