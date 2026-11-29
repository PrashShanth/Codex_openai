"""GitHub service tests with an in-memory HTTP transport."""

import base64
import anyio
import httpx
import pytest
from pydantic import SecretStr

from backend.config import Settings
from backend.errors import GitHubNotFoundError, GitHubRateLimitError
from backend.services.github import GitHubClient


def _repo_payload():
    return {
        "name": "demo",
        "full_name": "octo/demo",
        "html_url": "https://github.com/octo/demo",
        "description": "A demo repository",
        "private": False,
        "stargazers_count": 12,
        "forks_count": 3,
        "subscribers_count": 8,
        "open_issues_count": 2,
        "default_branch": "main",
        "created_at": "2025-01-01T00:00:00Z",
        "updated_at": "2025-02-01T00:00:00Z",
        "license": {"spdx_id": "MIT"},
    }


def test_fetch_repository_collects_metadata_and_limited_source_samples():
    source = "def greet():\n    return 'hello'\n"
    encoded_source = base64.b64encode(source.encode()).decode()
    requests = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        path = request.url.path
        if path == "/repos/octo/demo":
            return httpx.Response(200, json=_repo_payload())
        if path.endswith("/languages"):
            return httpx.Response(200, json={"Python": 1200, "HTML": 100})
        if path.endswith("/commits"):
            return httpx.Response(
                200,
                json=[
                    {
                        "sha": "abcdef0123456789",
                        "html_url": "https://github.com/octo/demo/commit/abcdef0",
                        "author": {"login": "octocat"},
                        "commit": {
                            "message": "Add greeting\n\nMore detail",
                            "author": {"name": "Octo Cat", "date": "2025-02-01T00:00:00Z"},
                        },
                    }
                ],
            )
        if path.endswith("/readme"):
            return httpx.Response(200, text="# Demo project", headers={"content-type": "text/plain"})
        if path.endswith("/git/trees/main"):
            assert request.url.params["recursive"] == "1"
            return httpx.Response(
                200,
                json={
                    "truncated": False,
                    "tree": [
                        {"type": "blob", "path": "main.py", "sha": "source-blob", "size": len(source)},
                        {"type": "blob", "path": "tests/test_main.py", "sha": "test-blob", "size": 50},
                        {"type": "blob", "path": "vendor/generated.py", "sha": "vendor-blob", "size": 50},
                    ],
                },
            )
        if path.endswith("/git/blobs/source-blob"):
            return httpx.Response(200, json={"encoding": "base64", "content": encoded_source})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    async def run():
        async with httpx.AsyncClient(
            base_url="https://api.github.com",
            transport=transport,
        ) as http_client:
            service = GitHubClient(Settings(), client=http_client)
            return await service.fetch_repository("octo", "demo")

    snapshot = anyio.run(run)

    assert snapshot.repository.full_name == "octo/demo"
    assert snapshot.repository.stars == 12
    assert snapshot.languages == {"Python": 1200, "HTML": 100}
    assert snapshot.recent_commits[0].short_sha == "abcdef0"
    assert snapshot.recent_commits[0].message == "Add greeting"
    assert snapshot.readme_excerpt == "# Demo project"
    assert [sample.path for sample in snapshot.source_samples] == ["main.py"]
    assert "tests/test_main.py" not in [request.url.path for request in requests]


def test_github_404_is_reported_as_missing_or_private():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Not Found"})

    async def run():
        async with httpx.AsyncClient(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(handler),
        ) as http_client:
            service = GitHubClient(Settings(), client=http_client)
            with pytest.raises(GitHubNotFoundError):
                await service.fetch_repository("missing", "repo")

    anyio.run(run)


def test_rate_limit_response_has_actionable_error():
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={"X-RateLimit-Remaining": "0"},
            json={"message": "API rate limit exceeded"},
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(handler),
        ) as http_client:
            service = GitHubClient(Settings(), client=http_client)
            with pytest.raises(GitHubRateLimitError, match="GitHub API rate limit"):
                await service.fetch_repository("octo", "demo")

    anyio.run(run)


def test_optional_github_token_is_sent_as_bearer_auth():
    seen_headers = {}
    settings = Settings(github_token=SecretStr("test-token"))

    async def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.update(request.headers)
        return httpx.Response(404)

    async def run():
        async with httpx.AsyncClient(
            base_url="https://api.github.com",
            transport=httpx.MockTransport(handler),
            headers=GitHubClient(settings)._headers(),
        ) as http_client:
            service = GitHubClient(settings, client=http_client)
            with pytest.raises(GitHubNotFoundError):
                await service.fetch_repository("octo", "missing")

    anyio.run(run)

    assert seen_headers["authorization"] == "Bearer test-token"
