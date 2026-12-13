"""The exporter's unit tests' fixture: `exporter`, a `tessr-kb export` run in this process against a shim `tessr`
(kbexport.py)."""

from __future__ import annotations

from pathlib import Path

import pytest

from kbexport import Exporter


@pytest.fixture
def exporter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> Exporter:
    monkeypatch.setenv("TESSR_KB_TEST_GRAPH", "")
    return Exporter(tmp_path, monkeypatch, capsys)
