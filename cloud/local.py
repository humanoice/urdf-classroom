"""Loopback-only preview. Never attach the live secret to local development."""

from classroom.api import create_app

app = create_app("local", secure=False)
