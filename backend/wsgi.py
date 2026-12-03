"""WSGI entry point exposing `app` for Gunicorn."""

from app import create_app

app = create_app()
