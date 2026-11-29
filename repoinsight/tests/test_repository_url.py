"""Repository URL validation tests."""

import pytest
from pydantic import ValidationError

from backend.models import RepositoryRequest
from backend.repository_url import (
    InvalidRepositoryUrl,
    normalize_github_repository_url,
    parse_github_repository_url,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://github.com/fastapi/fastapi", ("fastapi", "fastapi")),
        (" https://www.github.com/Octo/demo_repo.git/ ", ("Octo", "demo_repo")),
        ("https://github.com/org/repo.name", ("org", "repo.name")),
    ],
)
def test_parse_github_repository_url(value, expected):
    assert parse_github_repository_url(value) == expected


def test_normalize_github_repository_url_removes_git_suffix():
    assert normalize_github_repository_url("https://github.com/org/project.git") == (
        "https://github.com/org/project"
    )


@pytest.mark.parametrize(
    "value",
    [
        "",
        "https://github.com/owner",
        "https://github.com/owner/repo/tree/main",
        "https://example.com/owner/repo",
        "http://github.com/owner/repo",
        "https://user:pass@github.com/owner/repo",
        "https://github.com/owner/repo?tab=readme",
        "https://github.com/owner/repo#readme",
        "https://github.com/owner/repo/extra",
    ],
)
def test_invalid_repository_urls_are_rejected(value):
    with pytest.raises(InvalidRepositoryUrl):
        parse_github_repository_url(value)


def test_request_model_canonicalizes_url():
    request = RepositoryRequest(repository_url="https://github.com/octo/demo.git/")
    assert request.repository_url == "https://github.com/octo/demo"


def test_request_model_rejects_external_host():
    with pytest.raises(ValidationError):
        RepositoryRequest(repository_url="https://example.com/octo/demo")
