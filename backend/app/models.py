"""Request and response shapes for the API."""

from typing import Literal

from pydantic import BaseModel, Field

VOLUME_ID_PATTERN = r"^[A-Za-z0-9_-]{4,40}$"


class BookSummary(BaseModel):
    volume_id: str
    title: str
    authors: list[str] = []
    description: str = ""
    categories: list[str] = []
    published_year: str | None = None
    thumbnail: str | None = None


class Beverage(BaseModel):
    id: str
    name: str
    category: str
    temperature: str
    sweetness: int = Field(ge=1, le=5)
    intensity: int = Field(ge=1, le=5)
    flavors: list[str]
    ingredients: list[str]
    moods: list[str]
    description: str
    seasonal: bool = False
    verified: bool = False
    kind: Literal["menu", "custom"] = "menu"
    based_on: str | None = None
    customizations: list[str] = []


class Analysis(BaseModel):
    moods: list[str]
    source: Literal["ai", "rules"]


class Recommendation(BaseModel):
    beverage: Beverage
    score: float
    shared_moods: list[str]
    explanation: str


class PairingResponse(BaseModel):
    book: BookSummary
    analysis: Analysis
    recommendations: list[Recommendation]


class ShareCreate(BaseModel):
    volume_id: str = Field(pattern=VOLUME_ID_PATTERN)
    beverage_id: str = Field(min_length=1, max_length=64)
    note: str = Field(default="", max_length=280)


class Share(BaseModel):
    id: str
    volume_id: str
    book_title: str
    note: str
    created_at: float
    beverage: Beverage


class MonthlyRead(BaseModel):
    month: str
    title: str
    author: str
    blurb: str
    beverage: Beverage
