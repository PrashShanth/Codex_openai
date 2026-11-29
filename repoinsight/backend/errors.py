"""Typed service errors translated into stable API responses."""


class GitHubAPIError(RuntimeError):
    """A GitHub request failed for a reason other than a missing repository."""


class GitHubNotFoundError(GitHubAPIError):
    """The repository does not exist or is not public."""


class GitHubRateLimitError(GitHubAPIError):
    """GitHub's unauthenticated or authenticated API limit was reached."""


class AIConfigurationError(RuntimeError):
    """Required LLM credentials are missing."""


class AISummaryError(RuntimeError):
    """The LLM request failed or returned an invalid summary."""
