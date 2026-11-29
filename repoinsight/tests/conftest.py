"""Shared test fixtures."""

from datetime import UTC, datetime

import pytest

from backend.models import (
    AISummary,
    AnalyzeResponse,
    CommitInfo,
    RepositoryDetails,
    RepositorySnapshot,
    SourceSample,
)


@pytest.fixture
def repository_snapshot() -> RepositorySnapshot:
    now = datetime(2025, 1, 1, tzinfo=UTC)
    return RepositorySnapshot(
        repository=RepositoryDetails(
            name="demo",
            full_name="octo/demo",
            url="https://github.com/octo/demo",
            description="A demo repository",
            stars=10,
            forks=2,
            watchers=5,
            open_issues=1,
            default_branch="main",
            created_at=now,
            updated_at=now,
            license="MIT",
        ),
        languages={"Python": 5_000, "HTML": 500},
        recent_commits=[
            CommitInfo(
                sha="abcdef0123456789",
                short_sha="abcdef0",
                message="Add demo endpoint",
                author="octocat",
                committed_at=now,
                url="https://github.com/octo/demo/commit/abcdef0",
            )
        ],
        readme_excerpt="# Demo\nSmall sample project.",
        source_samples=[SourceSample(path="main.py", content="def main(): return 'ok'\n")],
    )


@pytest.fixture
def ai_summary() -> AISummary:
    return AISummary(
        overview="A small Python service.",
        architecture="The sample shows a single Python entry point.",
        code_quality="The sampled function is concise; broader quality cannot be inferred.",
        strengths=["Simple entry point"],
        potential_concerns=["Only one file was sampled"],
        evidence=["main.py", "Python is the largest reported language"],
        limitations="This assessment uses a limited sample.",
    )


@pytest.fixture
def analyze_response(repository_snapshot, ai_summary) -> AnalyzeResponse:
    return AnalyzeResponse(
        repository=repository_snapshot.repository,
        languages=repository_snapshot.languages,
        recent_commits=repository_snapshot.recent_commits,
        ai_summary=ai_summary,
        analyzed_files=[sample.path for sample in repository_snapshot.source_samples],
    )
