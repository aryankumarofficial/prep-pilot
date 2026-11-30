"""Playwright test server. Only the outbound provider transport is simulated."""

from app.main import app
from .provider_fixture import install_provider

install_provider(app)
