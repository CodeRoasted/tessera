"""An old version of a page, which its name numbers, is found and read with the configuration that its commit holds (ADR-6.2, ADR-8.2): over every small
case of a file that the old configuration excluded beside the Entry's page, under the Entry's own number. A Citation written then
keeps its meaning in silence where its title is kept, and is questioned where it is not.

One repository holds a Registry per case, so one judgement answers them all."""

from __future__ import annotations

import string
from itertools import product
from typing import NamedTuple

from support.world import local_repo_with, write_lf
from tessr.config.config import SCHEMA_VERSION
from tessr.engine.service import Service

CHANGES = ("another name of files", "another name of files and another folder", "moved, rewritten and relinked")
PAGE = "1-a.md"
EXCLUDED = "1-b.md"
TITLES = ("Choice", "Another")
TEXT = ("The choice.", "Written anew, every word of it.")


class Case(NamedTuple):
    change: str
    other: str | None
    """The title that the excluded file gives to section 1, None where there is no such file."""
    now: str
    """The title that the Entry's page gives to it at the end; it was `Choice`."""
    late: bool
    """Whether that title comes in a commit of its own, after the change."""


CASES = [Case(*each) for each in product(CHANGES, (None, *TITLES), TITLES, (False, True))]
KEYS = dict(zip(("c" + "".join(pair) for pair in product(string.ascii_lowercase, repeat=2)), CASES))


def page(title: str, text: str) -> str:
    return f"# A page\n\n## 1. {title}\n\n{text}\n"


def declared(key: str, case: Case, after: bool) -> str:
    renamed = after and case.change != CHANGES[2]
    folder = f"docs/{key}" + ("" if after and case.change == CHANGES[1] else "/adr")
    name = "{PREFIX}-{n:03}.md" if renamed else "{n}-{title}.md"
    exclude = f'exclude = ["{EXCLUDED}"]\n' if case.other and not after else ""
    return (f'\n[registries.{key}]\nprefix = "{key.upper()}"\ntitle = "Pages {key}"\ncounter_start = 1\n\n'
            f'[registries.{key}.storage]\nkind = "directory"\npath = "{folder}"\nfile_name = "{name}"\n{exclude}\n'
            f'[registries.{key}.document]\nkind = "markdown"\n\n[[registries.{key}.document.labels]]\n'
            'on = "heading"\nshape = "number"\nsyntax = "{label}. "\n')


def configuration(after: bool) -> str:
    return f'schema = {SCHEMA_VERSION}\n\n[project]\nname = "versions"\n' + "".join(
        declared(key, case, after) for key, case in KEYS.items())


def places(key: str, case: Case) -> tuple[str, str]:
    """Where the Entry's page stood, and where it stands."""
    was = f"docs/{key}/adr/{PAGE}"
    return was, {CHANGES[0]: f"docs/{key}/adr/{key.upper()}-001.md", CHANGES[1]: f"docs/{key}/{key.upper()}-001.md",
                 CHANGES[2]: f"docs/{key}/adr/1-z.md"}[case.change]


def test_a_page_is_read_in_each_version_with_the_exclusions_of_that_version(world):
    # refs: AC-680, AC-draft-2b4b1f-1, ADR-6.2, ADR-8.2
    first = {places(key, case)[0]: page(TITLES[0], TEXT[False]) for key, case in KEYS.items()}
    repo = local_repo_with(world, first, registries=configuration(False), name="versions")

    def service() -> Service:
        found = Service(repo)
        found.begin_operation()
        return found

    for key, case in KEYS.items():
        brought = {f"guide/{key}.md": f"See {key.upper()}-1.1.\n"}
        if case.other:
            brought[f"docs/{key}/adr/{EXCLUDED}"] = page(case.other, "Notes.")
        for path, text in brought.items():
            (repo / path).parent.mkdir(exist_ok=True)
            write_lf(repo / path, text)
    world.commit_all(repo, "the Citations, and the files that the configuration excludes")
    assert service().check("HEAD", False, None)["errors"] == []
    for key, case in KEYS.items():
        was, now = places(key, case)
        (repo / was).unlink()
        write_lf(repo / now, page(TITLES[0] if case.late else case.now, TEXT[case.change == CHANGES[2]]))
        if case.other:
            (repo / f"docs/{key}/adr/{EXCLUDED}").unlink()
    world.write_config(repo, configuration(True), remote="")
    for key, case in KEYS.items():
        if case.change == CHANGES[2] or case.now != TITLES[0] and not case.late:
            service().relink(f"{key.upper()}-1", places(key, case)[1])
    world.commit_all(repo, "the change")
    for key, case in KEYS.items():
        write_lf(repo / places(key, case)[1], page(case.now, TEXT[case.change == CHANGES[2]]))
    world.commit_all(repo, "the titles that come late")
    errors = service().check("HEAD", False, None)["errors"]
    asked = {(error["location"], error["code"]) for error in errors}
    assert asked == {(f"guide/{key}.md:1:5", "E-CITE-IDENTITY") for key, case in KEYS.items() if case.now != TITLES[0]}, \
        [(tuple(case), key) for key, case in KEYS.items()
         if (f"guide/{key}.md:1:5" in {at for at, _ in asked}) != (case.now != TITLES[0])]
