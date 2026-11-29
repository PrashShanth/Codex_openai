"""GitHub REST API client with bounded repository source sampling."""

import asyncio
import base64
import binascii
import logging
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx
from pydantic import ValidationError

from backend.config import Settings
from backend.errors import GitHubAPIError, GitHubNotFoundError, GitHubRateLimitError
from backend.models import CommitInfo, RepositoryDetails, RepositorySnapshot, SourceSample

logger = logging.getLogger(__name__)

_CODE_EXTENSIONS = {
    ".c", ".cc", ".cpp", ".cs", ".css", ".ex", ".exs", ".go", ".h", ".hpp",
    ".java", ".js", ".jsx", ".kt", ".php", ".py", ".rb", ".rs", ".scala",
    ".sh", ".sql", ".swift", ".ts", ".tsx", ".vue",
}
_SKIP_PARTS = {
    ".git", ".next", ".venv", "build", "coverage", "dist", "node_modules",
    "target", "vendor", "__pycache__",
}
_PREFERRED_BASENAMES = {
    "app.py", "application.py", "index.js", "main.go", "main.py", "server.py",
    "lib.rs", "manage.py",
}


class GitHubClient:
    """Fetch public repository facts and a small, relevant source sample."""

    def __init__(
        self,
        settings: Settings,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self._injected_client = client

    async def fetch_repository(self, owner: str, repository: str) -> RepositorySnapshot:
        """Fetch metadata, languages, recent commits, README, and source snippets."""

        if self._injected_client is not None:
            return await self._fetch(self._injected_client, owner, repository)

        async with httpx.AsyncClient(
            base_url=self.settings.github_api_url.rstrip("/"),
            headers=self._headers(),
            timeout=httpx.Timeout(self.settings.request_timeout_seconds),
            follow_redirects=False,
        ) as client:
            return await self._fetch(client, owner, repository)

    def _headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "RepoInsight/1.0",
        }
        if self.settings.github_token:
            headers["Authorization"] = f"Bearer {self.settings.github_token.get_secret_value()}"
        return headers

    async def _fetch(
        self,
        client: httpx.AsyncClient,
        owner: str,
        repository: str,
    ) -> RepositorySnapshot:
        root = f"/repos/{quote(owner, safe='')}/{quote(repository, safe='')}"
        repo_data = await self._get_json(client, root)
        if not isinstance(repo_data, dict):
            raise GitHubAPIError("GitHub returned unexpected repository metadata.")
        if repo_data.get("private") is True:
            raise GitHubNotFoundError("Only public GitHub repositories can be analyzed.")

        try:
            details = self._repository_details(repo_data)
        except (ValidationError, AttributeError, TypeError) as exc:
            raise GitHubAPIError("GitHub returned unexpected repository metadata.") from exc
        languages_data, commits_data, readme, tree_data = await asyncio.gather(
            self._get_json(client, f"{root}/languages"),
            self._get_json(client, f"{root}/commits", params={"per_page": 5}),
            self._get_readme(client, root),
            self._get_json(
                client,
                f"{root}/git/trees/{quote(details.default_branch, safe='')}",
                params={"recursive": "1"},
                allow_not_found=True,
            ),
        )

        if not isinstance(languages_data, dict):
            raise GitHubAPIError("GitHub returned unexpected language metadata.")
        if not isinstance(commits_data, list):
            commits_data = []
        if not isinstance(tree_data, dict):
            tree_data = {}
        tree_entries = tree_data.get("tree", [])
        if not isinstance(tree_entries, list):
            tree_entries = []
        candidates = self._select_source_entries(tree_entries)
        samples = await asyncio.gather(
            *[
                self._fetch_source_file(client, root, entry)
                for entry in candidates[: self.settings.max_source_files]
            ]
        )

        try:
            return RepositorySnapshot(
                repository=details,
                languages={
                    str(name): max(0, int(size))
                    for name, size in languages_data.items()
                    if isinstance(size, int) and size >= 0
                },
                recent_commits=self._commit_info(commits_data),
                readme_excerpt=readme[: self.settings.max_file_chars * 2],
                source_samples=[sample for sample in samples if sample is not None],
                tree_truncated=bool(tree_data.get("truncated", False)),
            )
        except ValidationError as exc:
            raise GitHubAPIError("GitHub returned repository data in an unexpected format.") from exc

    async def _get_json(
        self,
        client: httpx.AsyncClient,
        path: str,
        *,
        params: dict[str, str | int] | None = None,
        allow_not_found: bool = False,
    ) -> dict[str, Any] | list[Any]:
        try:
            response = await client.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise GitHubAPIError("GitHub did not respond before the request timed out.") from exc
        except httpx.RequestError as exc:
            raise GitHubAPIError("Could not connect to the GitHub API.") from exc

        if response.status_code == 404 and allow_not_found:
            return {}
        if response.status_code == 404:
            raise GitHubNotFoundError("Repository not found or not publicly accessible.")
        if response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
            raise GitHubRateLimitError("GitHub API rate limit reached. Add a GitHub token and try again later.")
        if response.status_code == 429:
            raise GitHubRateLimitError("GitHub API rate limit reached. Try again later.")
        if response.is_error:
            logger.warning("GitHub API returned HTTP %s for %s", response.status_code, response.url.path)
            raise GitHubAPIError("GitHub could not complete the repository request.")

        try:
            payload = response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub returned an unreadable response.") from exc
        if not isinstance(payload, (dict, list)):
            raise GitHubAPIError("GitHub returned an unexpected response format.")
        return payload

    async def _get_readme(self, client: httpx.AsyncClient, root: str) -> str:
        try:
            response = await client.get(
                f"{root}/readme",
                headers={"Accept": "application/vnd.github+json"},
            )
        except httpx.RequestError as exc:
            raise GitHubAPIError("Could not retrieve the repository README.") from exc
        if response.status_code == 404:
            return ""
        if response.status_code == 403 and response.headers.get("X-RateLimit-Remaining") == "0":
            raise GitHubRateLimitError("GitHub API rate limit reached. Add a GitHub token and try again later.")
        if response.status_code == 429:
            raise GitHubRateLimitError("GitHub API rate limit reached. Try again later.")
        if response.is_error:
            raise GitHubAPIError("GitHub could not retrieve the repository README.")
        if "json" not in response.headers.get("content-type", ""):
            return response.text

        try:
            payload = response.json()
            content = payload.get("content", "")
            if payload.get("encoding") == "base64":
                return base64.b64decode(content).decode("utf-8", errors="replace")
            return str(content)
        except (ValueError, binascii.Error, AttributeError) as exc:
            logger.info("README payload could not be decoded; continuing without it")
            return ""

    async def _fetch_source_file(
        self,
        client: httpx.AsyncClient,
        root: str,
        entry: dict[str, Any],
    ) -> SourceSample | None:
        sha = entry.get("sha")
        path = entry.get("path")
        if not isinstance(sha, str) or not isinstance(path, str):
            return None
        try:
            payload = await self._get_json(client, f"{root}/git/blobs/{quote(sha, safe='')}")
            if not isinstance(payload, dict) or payload.get("encoding") != "base64":
                return None
            decoded = base64.b64decode(payload.get("content", ""))
            content = decoded.decode("utf-8", errors="replace")[: self.settings.max_file_chars]
            return SourceSample(path=path, content=content)
        except (GitHubAPIError, ValueError, TypeError, binascii.Error, ValidationError):
            logger.info("Skipping source sample %s after retrieval or decoding failure", path)
            return None

    def _select_source_entries(self, entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        candidates = []
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            path = entry.get("path")
            size = entry.get("size", 0)
            if entry.get("type") != "blob" or not isinstance(path, str):
                continue
            lowered_parts = path.lower().split("/")
            if any(part in _SKIP_PARTS for part in lowered_parts):
                continue
            if any(part in {"test", "tests", "__tests__", "fixtures", "examples"} for part in lowered_parts[:-1]):
                continue
            if not isinstance(size, int) or size < 0 or size > 80_000:
                continue
            basename = lowered_parts[-1]
            if basename.startswith("test_") or basename.endswith("_test.py") or ".test." in basename:
                continue
            if basename.endswith(".min.js") or basename.endswith(".min.css"):
                continue
            if any(basename.endswith(suffix) for suffix in (".lock", ".map", ".snap")):
                continue
            extension = "." + basename.rsplit(".", maxsplit=1)[-1] if "." in basename else ""
            if extension not in _CODE_EXTENSIONS:
                continue
            candidates.append(entry)

        return sorted(
            candidates,
            key=lambda item: (
                0 if str(item.get("path", "")).rsplit("/", maxsplit=1)[-1].lower() in _PREFERRED_BASENAMES else 1,
                str(item.get("path", "")).count("/"),
                str(item.get("path", "")).lower(),
            ),
        )

    @staticmethod
    def _repository_details(data: dict[str, Any]) -> RepositoryDetails:
        license_data = data.get("license") or {}
        if not isinstance(license_data, dict):
            license_data = {}
        return RepositoryDetails(
            name=data.get("name", ""),
            full_name=data.get("full_name", ""),
            url=data.get("html_url", "https://github.com"),
            description=data.get("description"),
            stars=data.get("stargazers_count", 0),
            forks=data.get("forks_count", 0),
            watchers=data.get("subscribers_count", data.get("watchers_count", 0)),
            open_issues=data.get("open_issues_count", 0),
            default_branch=data.get("default_branch", "main"),
            created_at=data.get("created_at", datetime.now(UTC)),
            updated_at=data.get("updated_at", datetime.now(UTC)),
            license=license_data.get("spdx_id") or license_data.get("name"),
        )

    @staticmethod
    def _commit_info(payload: dict[str, Any] | list[Any]) -> list[CommitInfo]:
        if not isinstance(payload, list):
            return []
        commits = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            commit = item.get("commit") or {}
            author = item.get("author") or {}
            if not isinstance(commit, dict) or not isinstance(author, dict):
                continue
            commit_author = commit.get("author") or {}
            if not isinstance(commit_author, dict):
                commit_author = {}
            sha = item.get("sha")
            if not isinstance(sha, str):
                continue
            committed_at = commit_author.get("date") or datetime.now(UTC)
            commits.append(
                CommitInfo(
                    sha=sha,
                    short_sha=sha[:7],
                    message=str(commit.get("message") or "(no commit message)").splitlines()[0][:240],
                    author=author.get("login") or commit_author.get("name") or "Unknown author",
                    committed_at=committed_at,
                    url=item.get("html_url", "https://github.com"),
                )
            )
        return commits
