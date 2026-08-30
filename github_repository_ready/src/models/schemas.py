from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from typing import Optional
from pydantic import BaseModel, HttpUrl

class Source(BaseModel):
    name: str
    url: HttpUrl


class ResearchPaperContent(BaseModel):
    title: str
    authors: list[str]
    paper_url: HttpUrl
    github_url: Optional[HttpUrl] = None
    github_stars: Optional[int] = Field(default=None, ge=0)
    published_date: datetime


class ResearchPaperRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schemaVersion: str = "1.0"
    recordType: str = "RESEARCH_PAPER"
    source: Source
    content: ResearchPaperContent
    collectedAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class AIStartupProduct(BaseModel):
    name: str
    description: str
    website_url: Optional[HttpUrl] = None
    category: Optional[str] = None
    source_name: str
    source_url: HttpUrl
    collectedAt: str


class AIStartupProductRecord(BaseModel):
    schemaVersion: str = "1.0"
    recordType: str = "AI_STARTUP_PRODUCT"
    content: AIStartupProduct