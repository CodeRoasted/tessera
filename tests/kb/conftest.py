"""The knowledge base exporter's tests' fixtures: `exporter`, a `tessr kb export` run in this process against a canned
graph (support/kb.py); `built`, the fixture repositories built once per session with the `tessr` this interpreter
installs (support/kbrepos.py), which every test reads and none changes."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from support.kb import Exporter
from support.kbrepos import Sandbox, scoped_graphs, view_graphs


@pytest.fixture
def exporter(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> Exporter:
    return Exporter(tmp_path, monkeypatch, capsys)


class Built:
    """The live graphs by canned name, and the sandboxes holding the repositories they were read from."""

    def __init__(self, root: Path):
        self.view = Sandbox(root / "view")
        self.scoped = Sandbox(root / "scoped")
        self.graphs: dict[str, str] = {}

    def build(self) -> None:
        self.graphs = {**view_graphs(self.view), **scoped_graphs(self.scoped)}

    def stop(self) -> None:
        self.view.stop()
        self.scoped.stop()


@pytest.fixture(scope="session")
def built(tmp_path_factory: pytest.TempPathFactory):
    root = tmp_path_factory.mktemp("repos")
    repositories = Built(root)
    try:
        repositories.build()
        yield repositories
    finally:
        repositories.stop()
        shutil.rmtree(root, ignore_errors=True)
