"""Strict parsing for public GitHub repository URLs."""

import re
from urllib.parse import urlsplit


_OWNER = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPOSITORY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


class InvalidRepositoryUrl(ValueError):
    """Raised when input is not a public GitHub repository URL."""


def parse_github_repository_url(value: str) -> tuple[str, str]:
    """Return owner and repository from a GitHub URL, rejecting other hosts."""

    candidate = value.strip()
    try:
        parts = urlsplit(candidate)
        path_parts = [part for part in parts.path.strip("/").split("/") if part]
    except ValueError as exc:
        raise InvalidRepositoryUrl("Enter a valid GitHub repository URL.") from exc

    if (
        parts.scheme != "https"
        or parts.hostname not in {"github.com", "www.github.com"}
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or len(path_parts) != 2
    ):
        raise InvalidRepositoryUrl(
            "Use a public repository URL in the form https://github.com/owner/repository."
        )

    owner, repository = path_parts
    if repository.endswith(".git"):
        repository = repository[:-4]
    if not _OWNER.fullmatch(owner) or not _REPOSITORY.fullmatch(repository):
        raise InvalidRepositoryUrl("The GitHub owner or repository name is invalid.")

    return owner, repository


def normalize_github_repository_url(value: str) -> str:
    """Validate and return a canonical HTTPS repository URL."""

    owner, repository = parse_github_repository_url(value)
    return f"https://github.com/{owner}/{repository}"
