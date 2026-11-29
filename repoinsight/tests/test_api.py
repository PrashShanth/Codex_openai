"""FastAPI route tests."""

from fastapi.testclient import TestClient

from backend.api import create_app
from backend.config import Settings
from backend.errors import GitHubNotFoundError


class FakeAnalyzer:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.called_with = None

    async def analyze(self, repository_url):
        self.called_with = repository_url
        if self.error:
            raise self.error
        return self.response


def _client_for(analyzer):
    return TestClient(
        create_app(
            settings=Settings(),
            analyzer_factory=lambda settings: analyzer,
        )
    )


def test_health_endpoint_is_available():
    with _client_for(FakeAnalyzer()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analysis_endpoint_returns_structured_result(analyze_response):
    analyzer = FakeAnalyzer(response=analyze_response)
    with _client_for(analyzer) as client:
        response = client.post(
            "/api/analyze",
            json={"repository_url": "https://github.com/octo/demo.git"},
        )

    assert response.status_code == 200
    assert response.json()["repository"]["full_name"] == "octo/demo"
    assert response.json()["ai_summary"]["overview"] == "A small Python service."
    assert analyzer.called_with == "https://github.com/octo/demo"


def test_invalid_url_is_rejected_before_analysis():
    analyzer = FakeAnalyzer()
    with _client_for(analyzer) as client:
        response = client.post(
            "/api/analyze",
            json={"repository_url": "https://example.com/octo/demo"},
        )

    assert response.status_code == 422
    assert analyzer.called_with is None


def test_missing_repository_maps_to_404():
    analyzer = FakeAnalyzer(error=GitHubNotFoundError("Repository not found."))
    with _client_for(analyzer) as client:
        response = client.post(
            "/api/analyze",
            json={"repository_url": "https://github.com/octo/missing"},
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "Repository not found."
