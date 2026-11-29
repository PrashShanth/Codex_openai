# RepoInsight – AI-Powered GitHub Repository Analyzer

RepoInsight is a small portfolio application for understanding public GitHub repositories. A Streamlit dashboard talks to a FastAPI backend, which retrieves repository metadata and a bounded sample of source files from GitHub, then asks an OpenAI-compatible LLM to summarize the architecture and code quality.

## Features

- Validates public GitHub repository URLs before making upstream requests.
- Displays stars, forks, open issues, languages, repository details, and recent commits.
- Reviews the README and up to five small source files; it does not clone the repository.
- Produces a structured AI summary with evidence, strengths, potential concerns, and scope limitations.
- Keeps GitHub and LLM integrations in separate services, with typed models and user-friendly API errors.
- Reads credentials and runtime settings from environment variables or a local `.env` file.
- Includes pytest coverage for URL validation, GitHub API handling, LLM parsing, and FastAPI routes.

## Requirements

- Python 3.11 or newer
- An OpenAI API key (or a compatible service with a Responses API endpoint)
- Optional GitHub token to increase the public API rate limit

## Run locally

Open a terminal in this `repoinsight` directory, create a virtual environment, and install dependencies.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set `OPENAI_API_KEY`. `GITHUB_TOKEN` is optional for public repositories. Never commit `.env` or paste credentials into issues.

Start the API and dashboard in two terminals from this directory, with the virtual environment activated in each:

```bash
uvicorn backend.main:app --reload
```

```bash
streamlit run streamlit_app.py
```

Open the Streamlit URL printed in the terminal (usually `http://localhost:8501`). FastAPI's interactive API docs are at `http://localhost:8000/docs`, and `GET /health` provides a health check.

To run the test suite:

```bash
pytest
```

The tests use mocked GitHub and LLM responses; they do not require credentials or make external API requests.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_API_KEY` | unset | Required to generate AI summaries |
| `OPENAI_MODEL` | `gpt-4o-mini` | Model used through the OpenAI Responses API |
| `OPENAI_BASE_URL` | unset | Optional compatible Responses API base URL |
| `GITHUB_TOKEN` | unset | Optional token for higher GitHub API limits |
| `GITHUB_API_URL` | `https://api.github.com` | GitHub REST API base URL |
| `REPOINSIGHT_API_URL` | `http://127.0.0.1:8000` | FastAPI URL used by Streamlit |
| `REQUEST_TIMEOUT_SECONDS` | `25` | Upstream HTTP and model request timeout |
| `MAX_SOURCE_FILES` | `5` | Maximum code excerpts retrieved per repository |
| `MAX_FILE_CHARS` | `4000` | Maximum characters sampled from each file |
| `MAX_AI_INPUT_CHARS` | `32000` | Maximum repository context sent to the LLM |

These limits keep repository sampling and model input bounded.

## API

`POST /api/analyze`

```json
{
  "repository_url": "https://github.com/fastapi/fastapi"
}
```

The response contains repository metadata, language byte counts, recent commits, the AI review, sampled file paths, and an analysis timestamp. Invalid URLs return `422`, missing or private repositories return `404`, GitHub rate limits return `429`, and upstream provider failures return `502` or `503`.

## Project layout

```text
backend/
  api.py                 FastAPI routes and error mapping
  config.py              Environment-backed settings
  models.py              Validated API and service models
  repository_url.py      Public GitHub URL validation
  services/
    analyzer.py          Analysis orchestration
    github.py            GitHub REST API and source sampling
    ai.py                OpenAI-compatible summary generation
streamlit_app.py         Dashboard UI
tests/                   Isolated unit and API tests
```

## Data and analysis scope

RepoInsight only accepts public GitHub URLs. It makes requests to the configured GitHub API host, samples a small number of source files (excluding common build, vendor, and test paths), and sends repository metadata and those excerpts to the configured LLM provider. The AI review is an aid for exploration, not a substitute for a full code review; its limitations are shown in the dashboard.
