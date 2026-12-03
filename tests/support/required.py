"""The tools whose absence skips a test on a desk and fails it in the tests workflow (CONTRIBUTING.md)."""

from __future__ import annotations

import os

import pytest

REQUIRE = "TESSERA_TESTS_REQUIRE"
TOOLS = ("claude", "pre-commit")


def absent(tool: str, reason: str) -> None:
    """`tool` is not installed: the test skips with `reason`, unless the environment's TESSERA_TESTS_REQUIRE names
    the tool, which .github/workflows/tests.yml sets for every tool it installs; there the test fails, so a tool CI
    lost never turns its tests into skips. A name the variable lists that is not one of TOOLS fails as well."""
    assert tool in TOOLS, tool
    required = os.environ.get(REQUIRE, "").split()
    unknown = sorted(set(required) - set(TOOLS))
    if unknown:
        pytest.fail(f"{REQUIRE} names {unknown}, which no test requires; the tools are {list(TOOLS)}", pytrace=False)
    if tool in required:
        pytest.fail(f"{reason}, and {REQUIRE} requires {tool}", pytrace=False)
    pytest.skip(reason)
