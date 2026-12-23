"""External tests run only against explicitly supplied disposable services."""

from __future__ import annotations

import os

import pytest


def require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        if os.environ.get("RAG_REQUIRE_INTEGRATION") == "1":
            pytest.fail(f"Required integration setting is missing: {name}", pytrace=False)
        pytest.skip(f"Set {name} to run this integration")
    return value
