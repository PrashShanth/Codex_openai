"""Application service that coordinates GitHub and LLM integrations."""

import logging

from backend.config import Settings
from backend.models import AnalyzeResponse
from backend.repository_url import parse_github_repository_url
from backend.services.ai import OpenAISummaryService
from backend.services.github import GitHubClient

logger = logging.getLogger(__name__)


class RepositoryAnalyzer:
    """Orchestrate one public repository analysis request."""

    def __init__(
        self,
        settings: Settings,
        github_client: GitHubClient | None = None,
        summary_service: OpenAISummaryService | None = None,
    ) -> None:
        self.github = github_client or GitHubClient(settings)
        self.summary = summary_service or OpenAISummaryService(settings)

    async def analyze(self, repository_url: str) -> AnalyzeResponse:
        """Fetch public repository data and generate an AI assessment."""

        owner, repository = parse_github_repository_url(repository_url)
        logger.info("Starting repository analysis for %s/%s", owner, repository)
        snapshot = await self.github.fetch_repository(owner, repository)
        ai_summary = await self.summary.summarize(snapshot)
        return AnalyzeResponse(
            repository=snapshot.repository,
            languages=snapshot.languages,
            recent_commits=snapshot.recent_commits,
            ai_summary=ai_summary,
            analyzed_files=[sample.path for sample in snapshot.source_samples],
        )
