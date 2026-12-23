"""A repository that declares no `links.sites` gets the answers and the work it had (site-links C5,
`studies/adoption/designs/site-links-contract.md`, not minted): the bytes of `tessr check`, the files it opens and the git
processes it starts, against `tests/fixtures/sites_absent/`, recorded from main at 0e2b4969, before the key. These are
guards, green before the change. The fixtures hold every finding of the links arm but the one whose `next:` changes (C6)."""

from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import pytest

from support.appending import APPEND
from support.nocaps import canonical
from support.recording_git import recorded, recording, subcommand_at
from support.sites import HOME, SITE, configuration, ok, project, shown, site
from support.world import FIXTURES, SRC, World, path_first, write_sitecustomize

RECORDED = FIXTURES / "sites_absent"
SITE_LINKS = ("/faq", "/guide/start/", "faq.html", "/guide/#overview", "guide/Start.md#caps", "guide/Start.md#first-run",
              "/docs/adr/", "bare/", "/gone/")
FINDINGS = {
    "README.md": "# Readme\n\n[a](missing.md) [b](/docs) [c](../above.md) [d](docs/page.md#nothing) [e](docs/page.md#text)\n"
                 "[f](code.py#L2) [g](code.py#L9) [h](built/out.md) [i](dist/x.js) [j](docs/#any) [k](#readme) [l](#other)\n"
                 "[m](https://example.org/x) [n](docs/page) [o](docs/page.html) [p](DOCS/page.md)\n",
    ".gitignore": "/built\n", "code.py": "one\ntwo\n", "docs/page.md": "# Page\n\n## Text\n\n## Stated {#caps}\n\n[q](#caps)\n",
    "docs/old.md": "[r](missing.md)\n", "CHANGES.md": "[s](missing.md)\n", "docs/adr/note.md": "[t](missing.md)\n"}
"""One link of each kind the arm reads: dead, a folder, above the root, a lost and a held anchor, lines of a file, ignored,
untracked, a bare fragment, external, the names a site would try; then a debt file, history, and an unjudged Registry."""
CHECKS = {"text": (), "json": ("--json",), "debt": ("--debt",), "staged": ("--tree", "staged", "--changed"),
          "staged-json": ("--tree", "staged", "--json"), "default": ("--tree", "default", "--json")}

OPENED = APPEND + '''import os
import sys

_ROOT = os.environ["TESSR_TEST_OPENED_ROOT"] + os.sep


def _opened(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = os.path.abspath(os.fsdecode(args[0]))
        if path.startswith(_ROOT) and not path.startswith(_ROOT + ".git" + os.sep) and os.path.isfile(path):
            _append(os.environ["TESSR_TEST_OPENED_LOG"], path[len(_ROOT):].replace(os.sep, "/") + "\\n")


sys.addaudithook(_opened)
'''


def without_the_key(world: World) -> Path:
    """The site fixture less `links.sites`, a page removed and staged."""
    repo = site(world, *SITE_LINKS, config=configuration(), name="plain")
    world.git(repo, "rm", "-q", f"{SITE}/guide/_index.md")
    return repo


def every_finding(world: World) -> Path:
    """`FINDINGS`, one more dead link staged in the page."""
    config = configuration(untracked=["dist/**"], debt=["docs/old.md"]).replace(
        "counter_start = 1\n", "counter_start = 1\ncheck_links = false\n").replace(
        "\n[citations]\n", '\n[citations]\nhistory = ["CHANGES.md"]\n')
    repo = project(world, config, FINDINGS, "findings")
    with (repo / "docs/page.md").open("ab") as file:
        file.write(b"\n[u](gone.md)\n")
    world.git(repo, "add", "-A")
    return repo


REPOSITORIES = {"plain": without_the_key, "findings": every_finding}


def answers(world: World, repo: Path) -> dict[str, str]:
    return {name: canonical(shown(world.tessr(repo, "check", *argv)), world.root) for name, argv in CHECKS.items()}


def work(world: World, repo: Path) -> dict[str, dict[str, int]]:
    """What a cold check, then a second one, open in the working tree and start in git, each on an engine of its own,
    started by a `tessr status` whose own work is not counted: the start of an engine asks git again when it is slow."""
    shim, log = world.root / "opened-shim", world.root / "opened.log"
    write_sitecustomize(shim, OPENED)
    git, started = recording(world, "recorded-git")
    env = {**git, "PYTHONPATH": path_first(shim, str(SRC)), "TESSR_TEST_OPENED_ROOT": str(repo),
           "TESSR_TEST_OPENED_LOG": str(log)}
    out = {}
    for name in ("first", "second"):
        world.tessr(repo, "system", "engine", "stop")
        ok(world.tessr(repo, "status", env=env))
        assert recorded(started), "the recording git recorded nothing, so a count proves nothing"
        log.unlink(missing_ok=True)
        started.unlink()
        world.tessr(repo, "check", env=env)
        assert log.exists() and recorded(started), "the audit recorded nothing, so a count proves nothing"
        out[f"{name}-opened"] = dict(sorted(Counter(log.read_text("utf-8").splitlines()).items()))
        out[f"{name}-git"] = dict(sorted(Counter(argv[at] if (at := subcommand_at(argv)) is not None else "none"
                                                 for argv in recorded(started)).items()))
    return out


def record(name: str) -> dict:
    return json.loads((RECORDED / f"{name}.json").read_text("utf-8"))


@pytest.mark.parametrize("name", REPOSITORIES)
def test_check_answers_as_the_build_before_the_key(world, name):
    """site-links C5, its first point."""
    before, now = record(name)["answers"], answers(world, REPOSITORIES[name](world))
    assert list(now) == list(before)
    differ = [f"check {' '.join(CHECKS[key])} prints\n{now[key]}\nand printed\n{before[key]}" for key in now
              if now[key] != before[key]]
    assert not differ, "\n\n".join(differ)


@pytest.mark.skipif(os.name == "nt", reason="on Windows the engine runs PATH's git for a remote subcommand alone")
@pytest.mark.parametrize("name", REPOSITORIES)
def test_check_opens_and_starts_what_the_build_before_the_key_did(world, name):
    """site-links C5, its second point."""
    assert work(world, REPOSITORIES[name](world)) == record(name)["work"]


def test_the_record_holds_every_finding_of_the_links_arm():
    """The recorded answers are those of repositories that work, and no configuration refused six times."""
    text = json.dumps(record("findings")["answers"])
    for said in ("above the repository root", ".gitignore excludes", "holds no anchor #nothing", "which has 2 lines",
                 "resolves to missing.md", "untracked_links", "dist/x.js", "debt: 1 finding"):
        assert said in text, f"{said!r} is in no recorded answer"
    assert "E-CONFIG" not in text and HOME in json.dumps(record("plain")["answers"])
