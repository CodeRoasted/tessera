"""The relocation, user-guide and criteria repositories that `tessr registry move` and `migrate` reshape: the move, check
and dogfood tests share them."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from support.world import index_root, local_repo_with, write_lf
from tessr.documents.markdown import canonical_body
from tessr.foundation.gitio import Git
from tessr.foundation.wire import canonical_json
from tessr.registries import history


REGISTRIES = """\
schema = 15

[project]
name = "relocate"

[registries.spec]
prefix = "PLN"
title = "Specifications"
counter_start = 1

[registries.spec.storage]
kind = "directory"
path = "spec"

[registries.baseline]
prefix = "RUN"
title = "Baselines"
counter_start = 1

[registries.baseline.storage]
kind = "directory"
path = "baseline"

[citations]
exclude = ["baseline/*/raw/**"]
"""


SPEC_DOC = """# PLN-1 — Registries

Intro.

## Naming

Names are chosen by a template.

## Storage

Storage is a directory.

## Spare

Spare body.
"""


BASE_DOC = "# RUN-1 — First baseline\n\nMeasured.\n"


RAW = "Raw output that names PLN-9, an id never allocated.\n"


PLAN = "# Plan\n\nSee PLN-1.naming and PLN-1.storage, and RUN-1.\n"


def write(repo: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / rel, text)


def relocation_repo(world, name: str = "repo") -> Path:
    """`spec/` and `baseline/` adopted on main, an excluded raw file holding a dangling id, and a plan citing two
    sections of PLN-1, committed after."""
    repo = local_repo_with(world, {"spec/PLN-1.md": SPEC_DOC, "baseline/RUN-1.md": BASE_DOC,
                                   "baseline/b1/raw/out.txt": RAW}, REGISTRIES, name)
    write(repo, {"docs/plan.md": PLAN})
    world.commit_all(repo, "plan cites two sections")
    return repo


GUIDE_REGISTRIES = """\
schema = 15

[project]
name = "guide"

[registries.guide]
prefix = "GD"
title = "User guide"
counter_start = 1

[registries.guide.storage]
kind = "directory"
path = "docs/registries"
file_name = "user-guide-{n:03}-{title}.md"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "file"
path = "docs/notes.md"

[registries.notes.rows]
on = "heading"
level = 2
syntax = "{id} — {title}"

[citations]
exclude = ["docs/registries/img/**"]
"""


GUIDE_FILES = {
    "docs/registries/user-guide-001-overview.md": "# GD-1 — Overview\n\nIntro.\n",
    "docs/registries/user-guide-002-forms.md": "# GD-2 — Forms\n\nIntro.\n\n## Naming\n\nNames.\n\n## Storage\n\nStorage.\n",
    "docs/registries/user-guide-003-ledger.md": "# GD-3 — Ledger\n\nIntro.\n",
    "docs/registries/img/fig.png": "not really an image, GD-99\n",
    "docs/notes.md": "# Notes\n",
}


GUIDE_README = ("# Readme\n\nSee GD-2.naming.\n\nThe [forms](docs/registries/user-guide-002-forms.md#storage) page.\n\n"
                "In prose: docs/registries/user-guide-002-forms.md.\n")


GUIDE_NEW = "docs/user-guide/registries"


def guide_repo(world, name: str) -> Path:
    repo = local_repo_with(world, GUIDE_FILES, GUIDE_REGISTRIES, name)
    assert world.tessr(repo, "adopt", "docs/registries").code == 0
    write(repo, {"README.md": GUIDE_README})
    world.commit_all(repo, "a readme cites and links the guide")
    return repo


LINKED_REGISTRIES = """\
schema = 15

[project]
name = "linked-guide"

[registries.guide]
prefix = "GUIDE"
title = "Guide"
counter_start = 1

[registries.guide.storage]
kind = "directory"
path = "docs/guide"
file_name = "{n:03}-{title}.md"

[citations]
exclude = ["notes/**"]
"""


LINKED_OVERVIEW = ("# GUIDE-1 — Overview\n\nSee [rows](002-forms.md#rows) and ![logo](../img/logo.png), and [the spec][spec].\n"
                   "\n| Page | Link |\n|---|---|\n| Forms | [forms](002-forms.md) |\n\n[spec]: ../img/logo.png\n")
LINKED_FORMS = "# GUIDE-2 — Forms\n\nIntro.\n\n## Rows\n\nRows body.\n\n## See [the logo](../img/logo.png)\n"
LINKED_LEDGER = "# GUIDE-3 — Ledger\n\nThe [readme](/README.md) explains it.\n"
LINKED_FILES = {
    "docs/guide/001-overview.md": LINKED_OVERVIEW,
    "docs/guide/002-forms.md": LINKED_FORMS,
    "docs/guide/003-ledger.md": LINKED_LEDGER,
    "docs/guide/004-index.md": "# GUIDE-4 — Index\n\nIntro.\n",
    "docs/img/logo.png": "not really an image\n",
    "notes/a.md": "# A note\n\nThe [forms](../docs/guide/002-forms.md) page.\n",
}
LINKED_README = "# Readme\n\nThe logo heading is GUIDE-2.see-the-logo.\n"
LINKED_NEW = "docs/user-guide/registries"
LINKED_TEMPLATE = "guide-{n:03}-{title}.md"


def linked_guide_repo(world, name: str) -> Path:
    """AC-212's fixture: registry `guide` (`GUIDE`) at `docs/guide` under `{n:03}-{title}.md`, entries 1 to 4 adopted,
    entry 1 linking a sibling by file name, an image out of the storage, a reference definition and a table cell,
    entry 2's last heading holding a link with an empty body, cited with segments from `README.md`, and an excluded
    `notes/a.md` linking entry 2."""
    repo = local_repo_with(world, LINKED_FILES, LINKED_REGISTRIES, name, adopt=("docs/guide",))
    write(repo, {"README.md": LINKED_README})
    world.commit_all(repo, "a readme cites the logo heading")
    return repo


PREVIOUS_BUILD = "0" * 64


def plant_previous_walks(world, repo: Path) -> int:
    """Rewrite the clone's derived index as a previous build (canonical ids alone) left it: each walk record moved to
    that build's directory under the same key, its tracks the canonical rule's at the same tip, under which a step
    that rewrites a link destination ends the chain. The count of records planted."""
    git = Git(repo)
    planted = 0
    walks = index_root(repo) / "walks"
    previous = repo / ".git/tessera/index" / PREVIOUS_BUILD / "walks"
    previous.mkdir(parents=True, exist_ok=True)
    for record_file in sorted(walks.glob("*.json")):
        record = json.loads(record_file.read_bytes())
        record_file.unlink()
        key, value = record["key"], record["value"]
        tracks = {locator: history.Track() for locator in key["locators"]}
        ids: dict[str, bytes] = {}

        def canonical(blob: str) -> bytes:
            if blob not in ids:
                ids[blob] = canonical_body(git.read_objects([blob])[blob][1])
            return ids[blob]

        for _, _, step in history.log_steps(git, value["tip"], tuple(key["path"].split("\n"))):
            for locator, track in tracks.items():
                if locator in step.added:
                    track.seen, track.current = True, locator
                elif track.current is not None and track.current in step.deleted:
                    wanted = canonical(step.deleted[track.current])
                    targets = [path for path, blob in step.added.items()
                               if path not in tracks and canonical(blob) == wanted]
                    track.current = targets[0] if len(targets) == 1 else None
        payload = {"key": key, "value": {"tip": value["tip"], "tracks": {
            locator: track.to_json() for locator, track in sorted(tracks.items())}}}
        (previous / f"{hashlib.sha256(canonical_json(key)).hexdigest()}.json").write_bytes(canonical_json(payload) + b"\n")
        planted += 1
    return planted


AC_REGISTRIES = """\
schema = 15

[project]
name = "criteria"

[registries.acceptance]
prefix = "CRIT"
title = "Acceptance criteria"
counter_start = 1

[registries.acceptance.storage]
kind = "directory"
path = "docs/acceptance"
"""
AC_ROWS = '\n[registries.acceptance.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n'
AC_DIRECTORY = 'kind = "directory"\npath = "docs/acceptance"\n'
AC_FILE = 'kind = "file"\npath = "docs/acceptance-criteria.md"\n'
AC_14 = """# CRIT-14 — Criterion 14

Body of 14.

## Alpha {#a}

Alpha body.

## Beta

Beta body.

### Beta detail

Detail body.
"""
CITING = "# Notes\n\nSee CRIT-14.a, CRIT-14.beta and CRIT-3.\n"


def criterion(number: int) -> str:
    return AC_14 if number == 14 else f"# CRIT-{number} — Criterion {number}\n\nBody of {number}.\n"


def criteria_repo(world, name: str = "criteria", files: dict[str, str] | None = None) -> Path:
    documents = {f"docs/acceptance/CRIT-{number}.md": criterion(number) for number in range(1, 31)}
    documents.update(files or {})
    repo = local_repo_with(world, documents, AC_REGISTRIES, name)
    write(repo, {"notes.md": CITING})
    world.commit_all(repo, "notes cite three criteria")
    return repo


def declare_file(repo: Path) -> None:
    registries = repo / ".tessera/registries.toml"
    text = registries.read_text("utf-8")
    assert text.count(AC_DIRECTORY) == 1, text
    write_lf(registries, text.replace(AC_DIRECTORY, AC_FILE) + AC_ROWS)


SHAPE = re.compile(r"^tessr: error\[(E-[A-Z-]+)\]: (\S+?): .+; expected .+, found .+\.$")


def errors(result) -> list[tuple[str, str]]:
    return [(match.group(1), match.group(2)) for match in map(SHAPE.match, result.err.splitlines()) if match]
