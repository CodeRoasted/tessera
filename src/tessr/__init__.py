"""Tessera: registries, desired state and atomic minting for software projects."""

import os
from functools import cache
from pathlib import Path

PACKAGE_DIRECTORY = Path(__file__).resolve().parent
"""The imported package's directory, where a copy with no version is refused (`E-INSTALL`)."""


class Uninstalled(Exception):
    """A copy of the package that states no version (ADR-3.2): neither installed metadata nor a source tree's
    `pyproject.toml`. Every door refuses it as `E-INSTALL`, at `directory`."""

    def __init__(self, directory: Path):
        super().__init__(f"{directory.as_posix()}: a copy of the package with no metadata")
        self.directory = directory


def stated_version() -> str:
    """The product's one version as the package states it now (ADR-3.2): `[project] version`, written once, in
    `pyproject.toml`. A package imported from its source tree, `src/tessr` beside that file (a checkout, an editable
    install), reads the file the metadata is built from, its parser imported by this branch alone; an installed package
    reads its distribution's metadata beside it (`installed_version`). A copy with neither raises `Uninstalled`: no
    fallback number is kept."""
    source = PACKAGE_DIRECTORY.parents[1] / "pyproject.toml"
    if source.is_file():
        import tomllib

        project = tomllib.loads(source.read_text("utf-8")).get("project", {})
        if project.get("name") == "tessr":
            return project["version"]
    return installed_version()


def installed_version() -> str:
    """The `Version:` of the `METADATA` of the one `tessr-<version>.dist-info` directory beside the package directory,
    the distribution the imported package was installed from (ADR-3.2), read without a search of every path entry.
    None, several, or one whose `METADATA` states no version raises `Uninstalled`."""
    beside = PACKAGE_DIRECTORY.parent
    try:
        with os.scandir(beside) as entries:
            found = [entry.path for entry in entries
                     if entry.name.startswith("tessr-") and entry.name.endswith(".dist-info") and entry.is_dir()]
    except OSError:
        found = []
    if len(found) == 1:
        try:
            with open(os.path.join(found[0], "METADATA"), "rb") as metadata:
                for line in metadata:
                    if not line.strip():
                        break
                    if line.startswith(b"Version:") and (version := line[len(b"Version:"):].strip()):
                        return version.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            pass
    raise Uninstalled(PACKAGE_DIRECTORY)


@cache
def product_version() -> str:
    """The product's version every output names (AC-269), read at its first use in this process and kept: importing
    the package reads no metadata, and the first command that needs the version refuses a copy with none."""
    return stated_version()


API_VERSION = 1
"""The wire protocol's version, not the product's (ADR-3.2)."""


def quantity(count: int, one: str, many: str) -> str:
    """A count and its noun as every output writes it (AC-281): `count`, a space, and `one` when `count` is 1, else
    `many`, 0 included; each may hold the verb the count governs, which agrees too (`quantity(n, "path differs",
    "paths differ")`). Every domain imports the package root (AC-137), so every message writes a count through it."""
    return f"{count} {one if count == 1 else many}"
