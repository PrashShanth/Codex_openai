"""FastAPI application and HTTP routes."""

import logging
from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Request

from backend.config import Settings, get_settings
from backend.errors import (
    AIConfigurationError,
    AISummaryError,
    GitHubAPIError,
    GitHubNotFoundError,
    GitHubRateLimitError,
)
from backend.logging_config import configure_logging
from backend.models import AnalyzeResponse, RepositoryRequest
from backend.services.analyzer import RepositoryAnalyzer

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    analyzer_factory: Callable[[Settings], RepositoryAnalyzer] = RepositoryAnalyzer,
) -> FastAPI:
    """Build an application instance; injectable settings keep tests isolated."""

    configure_logging()
    runtime_settings = settings or get_settings()
    app = FastAPI(
        title="RepoInsight API",
        description="Analyze public GitHub repositories with metadata and an evidence-grounded AI review.",
        version="1.0.0",
    )
    app.state.analyzer = analyzer_factory(runtime_settings)

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/analyze", response_model=AnalyzeResponse, tags=["analysis"])
    async def analyze_repository(request: RepositoryRequest, http_request: Request) -> AnalyzeResponse:
        try:
            return await http_request.app.state.analyzer.analyze(request.repository_url)
        except GitHubNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitHubRateLimitError as exc:
            raise HTTPException(status_code=429, detail=str(exc)) from exc
        except GitHubAPIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except AIConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except AISummaryError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Unexpected repository analysis failure")
            raise HTTPException(
                status_code=500,
                detail="Repository analysis failed unexpectedly. Check the server logs and try again.",
            ) from exc

    return app
