"""`tessr registry move` rewrites exact links (RUL-125): every markdown link destination whose resolved target the move
relocates is rewritten to the target's new path, in the link's own form, its `?query` and `#fragment` kept; a link
inside a moved file is recomputed from its new directory, an entry's file included, the entry still followed since
only its link destinations change (AC-212); a record and an excluded file are listed, never rewritten; a prose mention
of a path is listed only; a file whose git conversion changes more than line endings is refused, and so is a rewrite
inside a moving entry its masked form cannot prove (E-MOVE-IDENTITY)."""

from __future__ import annotations

import shutil
from pathlib import Path

from support.move import LINKED_NEW, LINKED_TEMPLATE, linked_guide_repo, plant_previous_walks
from support.world import local_repo_with, write_lf

REGISTRIES = """\
schema = 15

[project]
name = "linked"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"
file_name = "{n:03}-{title}.md"

[citations]
history = ["CHANGELOG.md"]
exclude = ["generated/**"]
"""
NOTE_1 = "# NOTE-1 — One\n\n## Body\n\n[two](002-two.md) [readme](../../README.md) ![fig](img/fig.png)\n"
NOTE_2 = "# NOTE-2 — Two\n\nText.\n"
GUIDE = ("# Guide\n\n[a](../docs/notes/001-one.md#body) [b](/docs/notes/002-two.md?plain=1) "
         "![c](<../docs/notes/img/fig.png>) [d](../docs/notes/)\n\n[r]: ../docs/notes/002-two.md\n\n"
         "[kept](../README.md) and `docs/notes/001-one.md` in prose.\n")
FILES = {"docs/notes/001-one.md": NOTE_1, "docs/notes/002-two.md": NOTE_2, "docs/notes/img/fig.png": "an image\n",
         "README.md": "# Readme\n", "guide/index.md": GUIDE,
         "CHANGELOG.md": "# Changelog\n\n[one](docs/notes/001-one.md)\n",
         "generated/out.md": "[one](../docs/notes/001-one.md)\n"}
MOVED = "docs/kept/notes"


def linked_repo(world, name: str) -> Path:
    return local_repo_with(world, FILES, REGISTRIES, name=name)


def test_move_rewrites_every_exact_link_in_its_own_form(world):
    repo = linked_repo(world, "rewrites")
    plan = world.tessr(repo, "registry", "move", "notes", "--path", MOVED, "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    links = [(item["path"], item["line"], item["column"], item["from"], item["to"], item["rewritten"])
             for item in plan.json()["links"]]
    assert links == [
        ("CHANGELOG.md", 3, 1, "docs/notes/001-one.md", f"{MOVED}/001-one.md", False),
        ("docs/notes/001-one.md", 5, 19, "../../README.md", "../../../README.md", True),
        ("generated/out.md", 1, 1, "../docs/notes/001-one.md", f"../{MOVED}/001-one.md", False),
        ("guide/index.md", 3, 1, "../docs/notes/001-one.md#body", f"../{MOVED}/001-one.md#body", True),
        ("guide/index.md", 3, 36, "/docs/notes/002-two.md?plain=1", f"/{MOVED}/002-two.md?plain=1", True),
        ("guide/index.md", 3, 72, "<../docs/notes/img/fig.png>", f"<../{MOVED}/img/fig.png>", True),
        ("guide/index.md", 3, 106, "../docs/notes/", f"../{MOVED}/", True),
        ("guide/index.md", 5, 1, "../docs/notes/002-two.md", f"../{MOVED}/002-two.md", True)], links
    mentions = [(item["path"], item["line"]) for item in plan.json()["mentions"]]
    assert mentions == [("CHANGELOG.md", 3), ("generated/out.md", 1), ("guide/index.md", 7)], \
        f"a record's link and a prose mention are listed; a rewritten link's line is not: {mentions}"
    assert world.git(repo, "status", "--porcelain") == "", "a plan writes nothing"
    applied = world.tessr(repo, "registry", "move", "notes", "--path", MOVED, "--json")
    assert applied.code == 0, applied.out + applied.err
    guide = (repo / "guide/index.md").read_text("utf-8")
    assert guide == (GUIDE.replace("../docs/notes/", f"../{MOVED}/").replace("/docs/notes/002-two", f"/{MOVED}/002-two")
                     ), guide
    assert (repo / MOVED / "001-one.md").read_text("utf-8") == NOTE_1.replace("../../README.md", "../../../README.md"), \
        "a moved entry's own link is rewritten"
    assert (repo / "CHANGELOG.md").read_text("utf-8") == FILES["CHANGELOG.md"], "a record is never rewritten"
    assert (repo / "generated/out.md").read_text("utf-8") == FILES["generated/out.md"], "an excluded file neither"
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), f"every rewritten link lands: {staged.out}"
    resolved = world.tessr(repo, "resolve", "NOTE-1", "--tree", "staged", "--json").json()
    assert (resolved["state"], resolved["path"]) == ("bound", f"{MOVED}/001-one.md"), \
        f"a relocation keeps the locator below the new storage path: {resolved}"
    assert world.git(repo, "diff", "--name-only") == "", "every rewrite is staged with the moves"


def test_move_leaves_a_link_to_the_storage_directory_when_the_directory_stays(world):
    # refs: AC-131
    """`--template` alone moves only the Entry files, so `[d](../docs/notes/)` still reaches its directory."""
    repo = linked_repo(world, "directory-link")
    plan = world.tessr(repo, "registry", "move", "notes", "--template", "{n}-{title}.md", "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    rewritten = {item["from"] for item in plan.json()["links"]}
    assert "../docs/notes/001-one.md#body" in rewritten and "../docs/notes/" not in rewritten, rewritten


def test_move_refuses_a_link_rewrite_its_git_conversion_would_misplace(world):
    repo = linked_repo(world, "filtered")
    world.git(repo, "config", "filter.strip.clean", "sed -e 's/[[:space:]]*$//'")
    write_lf(repo / ".gitattributes", "guide/*.md filter=strip\n")
    world.commit_all(repo, "a clean filter")
    write_lf(repo / "guide/index.md", GUIDE.replace("in prose.\n", "in prose.   \n"))
    world.git(repo, "add", "guide/index.md")
    assert world.git(repo, "status", "--porcelain") == "", "the filter makes the trailing spaces no change"
    refused = world.tessr(repo, "registry", "move", "notes", "--path", MOVED, "--plan", "--json")
    assert refused.code == 1, refused.out
    assert (refused.error()["code"], refused.error()["location"]) == (
        "E-REWRITE-FILTER", "guide/index.md"), refused.out


def test_move_percent_encodes_what_would_open_a_code_span_or_an_entity(world):
    """A storage path cannot hold `|` since names are portable (UGD-16.1), so no moved link can split a table cell."""
    repo = linked_repo(world, "encoded")
    target = "docs/a&bc`d"
    applied = world.tessr(repo, "registry", "move", "notes", "--path", target, "--json")
    assert applied.code == 0, applied.out + applied.err
    guide = (repo / "guide/index.md").read_text("utf-8")
    assert "[a](../docs/a%26bc%60d/001-one.md#body)" in guide and "![c](<../docs/a%26bc%60d/img/fig.png>)" in guide, \
        guide
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), f"every encoded link lands: {staged.out}"


# -- AC-212: a move that rewrites its entries' links keeps every id ---------------------------------------------------

LINKED_ARGV = ("registry", "move", "guide", "--path", LINKED_NEW, "--template", LINKED_TEMPLATE)
LINKED_TARGETS = {number: f"{LINKED_NEW}/guide-{number:03}-{title}.md"
                  for number, title in ((1, "overview"), (2, "forms"), (3, "ledger"), (4, "index"))}


def entry_states(world, repo: Path, tree: str) -> list[tuple[str, str | None]]:
    out = []
    for number in sorted(LINKED_TARGETS):
        resolved = world.tessr(repo, "resolve", f"GUIDE-{number}", "--tree", tree, "--json")
        out.append((resolved.json()["state"], resolved.json().get("path")) if resolved.code == 0
                   else (resolved.error()["code"], None))
    return out


def test_ac212_the_plan_rewrites_the_links_inside_moving_entries(world):
    repo = linked_guide_repo(world, "plan")
    status = world.git(repo, "status", "--porcelain")
    plan = world.tessr(repo, *LINKED_ARGV, "--plan", "--json")
    assert plan.code == 0, plan.out + plan.err
    links = [(item["path"], item["line"], item["column"], item["from"], item["to"], item["rewritten"])
             for item in plan.json()["links"]]
    assert links == [
        ("docs/guide/001-overview.md", 3, 5, "002-forms.md#rows", "guide-002-forms.md#rows", True),
        ("docs/guide/001-overview.md", 3, 35, "../img/logo.png", "../../img/logo.png", True),
        ("docs/guide/001-overview.md", 7, 11, "002-forms.md", "guide-002-forms.md", True),
        ("docs/guide/001-overview.md", 9, 1, "../img/logo.png", "../../img/logo.png", True),
        ("docs/guide/002-forms.md", 9, 8, "../img/logo.png", "../../img/logo.png", True),
        ("notes/a.md", 3, 5, "../docs/guide/002-forms.md", f"../{LINKED_TARGETS[2]}", False)], links
    assert world.git(repo, "status", "--porcelain") == status, "a plan writes nothing"


def test_ac212_the_applied_move_passes_check_and_keeps_every_id(world):
    repo = linked_guide_repo(world, "apply")
    applied = world.tessr(repo, *LINKED_ARGV, "--json")
    assert applied.code == 0, applied.out + applied.err
    assert (repo / "notes/a.md").read_bytes() == b"# A note\n\nThe [forms](../docs/guide/002-forms.md) page.\n", \
        "an excluded file is never rewritten"
    assert (repo / LINKED_TARGETS[2]).read_text("utf-8").endswith("## See [the logo](../../img/logo.png)\n")
    assert world.git(repo, "diff", "--name-only") == "", "every rewrite is staged with the moves"
    expected = [("followed", LINKED_TARGETS[number]) for number in sorted(LINKED_TARGETS)]
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, staged.json()["errors"]) == (0, []), staged.out
    assert entry_states(world, repo, "staged") == expected
    heading = world.tessr(repo, "resolve", "GUIDE-2.see-the-logo", "--tree", "staged", "--json")
    assert (heading.code, heading.json().get("path")) == (0, LINKED_TARGETS[2]), heading.out + heading.err
    world.git(repo, "commit", "-q", "-m", "move the guide")
    for label in ("live", "index deleted", "previous engine"):
        if label == "index deleted":
            world.tessr(repo, "system", "engine", "stop")
            shutil.rmtree(repo / ".git/tessera/index")
        if label == "previous engine":
            world.tessr(repo, "system", "engine", "stop")
            assert plant_previous_walks(world, repo) > 0, "no walk record to plant"
        landed = world.tessr(repo, "check", "--tree", "HEAD", "--json")
        assert (landed.code, landed.json()["errors"]) == (0, []), f"{label}: {landed.out}"
        assert entry_states(world, repo, "HEAD") == expected, label
    synced = world.tessr(repo, "sync", "--json")
    assert synced.code == 0, synced.out + synced.err
    assert [(move["id"], move["to"]) for move in synced.json()["moves"]] == [
        (f"GUIDE-{number}", LINKED_TARGETS[number]) for number in sorted(LINKED_TARGETS)], synced.out
    assert synced.json()["mappings"] == [], "sync grants no number"


def test_ac212_a_second_move_before_the_commit_is_refused(world):
    repo = linked_guide_repo(world, "second")
    assert world.tessr(repo, *LINKED_ARGV).code == 0
    before = world.git(repo, "status", "--porcelain")
    again = world.tessr(repo, "registry", "move", "guide", "--template", "again-{n:03}-{title}.md", "--plan", "--json")
    assert again.code == 1, again.out
    error = again.json()["refusal"]
    assert error["code"] == "E-REWRITE-DIRTY", again.out
    named = error["location"].split(", ")
    assert all(path in named for path in LINKED_TARGETS.values()), f"the first move's files are named: {named}"
    assert world.git(repo, "status", "--porcelain") == before, "a refused move writes nothing"


def test_ac212_a_rewrite_its_masked_form_cannot_prove_is_refused(world):
    repo = linked_guide_repo(world, "not-utf8")
    entry = repo / "docs/guide/001-overview.md"
    entry.write_bytes(entry.read_bytes().replace(b"Overview\n", b"Overview \xff\n", 1))
    world.commit_all(repo, "a byte that is not UTF-8")
    before = world.git(repo, "status", "--porcelain")
    refused = world.tessr(repo, *LINKED_ARGV, "--plan", "--json")
    assert refused.code == 1, refused.out
    assert (refused.error()["code"], refused.error()["location"]) == (
        "E-MOVE-IDENTITY", "docs/guide/001-overview.md"), refused.out
    assert world.tessr(repo, *LINKED_ARGV, "--json").code == 1
    assert world.git(repo, "status", "--porcelain") == before, "nothing is written"
