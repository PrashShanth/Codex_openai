"""LLM service tests without live provider calls."""

import json
from types import SimpleNamespace

import anyio
import pytest
from pydantic import SecretStr

from backend.config import Settings
from backend.errors import AIConfigurationError, AISummaryError
from backend.models import AISummary
from backend.services.ai import OpenAISummaryService


class FakeResponses:
    def __init__(self, output_text: str):
        self.output_text = output_text
        self.request = None

    async def parse(self, **kwargs):
        self.request = kwargs
        return SimpleNamespace(output_parsed=AISummary.model_validate_json(self.output_text))


class FakeOpenAIClient:
    def __init__(self, output_text: str):
        self.responses = FakeResponses(output_text)


def test_ai_summary_uses_responses_api_and_validates_output(repository_snapshot):
    expected = {
        "overview": "A small Python service.",
        "architecture": "The sample shows one entry point.",
        "code_quality": "The sampled function is simple.",
        "strengths": ["Small surface area"],
        "potential_concerns": ["Limited sample"],
        "evidence": ["main.py"],
        "limitations": "Only one source file was sampled.",
    }
    fake = FakeOpenAIClient(json.dumps(expected))
    service = OpenAISummaryService(
        Settings(
            openai_api_key=SecretStr("test-key"),
            openai_model="gpt-4o-mini",
            openai_base_url=None,
        ),
        client=fake,
    )

    async def run():
        return await service.summarize(repository_snapshot)

    result = anyio.run(run)

    assert result.overview == expected["overview"]
    assert fake.responses.request["model"] == "gpt-4o-mini"
    assert fake.responses.request["text_format"] is AISummary
    assert "untrusted data" in fake.responses.request["instructions"]
    assert "main.py" in fake.responses.request["input"]


def test_ai_summary_requires_api_key(repository_snapshot):
    service = OpenAISummaryService(Settings(openai_api_key=None))

    async def run():
        with pytest.raises(AIConfigurationError, match="OPENAI_API_KEY"):
            await service.summarize(repository_snapshot)

    anyio.run(run)


def test_ai_summary_rejects_invalid_provider_json(repository_snapshot):
    service = OpenAISummaryService(
        Settings(
            openai_api_key=SecretStr("test-key"),
            openai_model="gpt-4o-mini",
            openai_base_url=None,
        ),
        client=FakeOpenAIClient("not JSON"),
    )

    async def run():
        with pytest.raises(AISummaryError, match="valid summary"):
            await service.summarize(repository_snapshot)

    anyio.run(run)


def test_ai_prompt_stays_valid_json_when_context_limit_is_small(repository_snapshot):
    service = OpenAISummaryService(Settings(max_ai_input_chars=2_000))

    prompt = service._build_prompt(repository_snapshot)

    assert len(prompt) <= 2_000
    assert json.loads(prompt)["repository"]["full_name"] == "octo/demo"
