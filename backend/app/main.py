"""ASGI entrypoint for Uvicorn / Gunicorn (`uvicorn backend.app.main:app`)."""

from .factory import create_app

app = create_app()
