"""The contract suite (ADR-30.2.2): it runs the `tessr` this interpreter installs, so it skips on a desk without one and
fails where `TESSERA_TESTS_REQUIRE` names `tessr`, as Tessera's tool tests fail in CI (CONTRIBUTING.md). The
repositories are built once per session (`built`); every test reads them, none changes them."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from repos import TESSR, Sandbox, scoped_graphs, view_graphs


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if TESSR.exists():
        return
    if "tessr" in os.environ.get("TESSERA_TESTS_REQUIRE", "").split():
        raise pytest.UsageError(f"TESSERA_TESTS_REQUIRE names tessr and {TESSR} does not exist")
    for item in items:
        item.add_marker(pytest.mark.skip(reason=f"no tessr beside this interpreter ({TESSR})"))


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
