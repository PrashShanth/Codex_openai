"""ASGI entry point for Uvicorn."""

from backend.api import create_app

app = create_app()
