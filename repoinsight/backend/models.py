"""Validated request, GitHub data, and analysis response models."""

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

from backend.repository_url import normalize_github_repository_url


class RepositoryRequest(BaseModel):
    """Request body accepted by the analysis endpoint."""

    model_config = ConfigDict(extra="forbid")

    repository_url: str = Field(min_length=1, max_length=300)

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str) -> str:
        return normalize_github_repository_url(value)


class RepositoryDetails(BaseModel):
    """Public repository metadata returned by GitHub."""

    name: str
    full_name: str
    url: HttpUrl
    description: str | None = None
    stars: int = Field(ge=0)
    forks: int = Field(ge=0)
    watchers: int = Field(ge=0)
    open_issues: int = Field(ge=0)
    default_branch: str
    created_at: datetime
    updated_at: datetime
    license: str | None = None


class CommitInfo(BaseModel):
    """A compact representation of a recent GitHub commit."""

    sha: str
    short_sha: str
    message: str
    author: str
    committed_at: datetime
    url: HttpUrl


class SourceSample(BaseModel):
    """A bounded source excerpt selected for the AI analysis."""

    path: str
    content: str


class RepositorySnapshot(BaseModel):
    """Repository facts and bounded source material used by the LLM."""

    repository: RepositoryDetails
    languages: dict[str, int]
    recent_commits: list[CommitInfo]
    readme_excerpt: str = ""
    source_samples: list[SourceSample] = Field(default_factory=list)
    tree_truncated: bool = False


class AISummary(BaseModel):
    """Structured, evidence-grounded repository assessment."""

    model_config = ConfigDict(extra="forbid")

    overview: str
    architecture: str
    code_quality: str
    strengths: list[str]
    potential_concerns: list[str]
    evidence: list[str]
    limitations: str


class AnalyzeResponse(BaseModel):
    """API response rendered by the Streamlit dashboard."""

    repository: RepositoryDetails
    languages: dict[str, int]
    recent_commits: list[CommitInfo]
    ai_summary: AISummary
    analyzed_files: list[str]
    analyzed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
