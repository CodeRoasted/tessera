"""Arm C5, links (UGD-7.1, ADR-8.2): AC-167 (relative markdown links land), AC-168 (anchors land), AC-171 (a registry's
links may be left unjudged, `check_links = false`; its `validate` clause is in test_config_shape.py) and AC-175 (a link
destination is not a citation, UG-8.1)."""

from __future__ import annotations

import json
from pathlib import Path

from support.check import stamp_block
from support.world import local_repo_with, strict_policy, write_lf
from tessr.citations.citations import padded_pattern, scan, token_pattern

TREES = ("worktree", "staged", "HEAD", "default")

REGISTRIES = """\
schema = 14

[project]
name = "links"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "notes"

[citations]
exclude = ["excluded/**"]
history = ["CHANGELOG.md"]
"""
NOTE_11 = "# NOTE-11 — Eleven\n\n## Body\n\nText.\n"


def findings(result) -> list[tuple[str, str, str]]:
    """The (code, location, found) of every error of a `check --json`."""
    return [(error["code"], error["location"], error["found"]) for error in result.json()["errors"]]


def judged(world, repo: Path, expected: list[tuple[str, str, str]], trees: tuple[str, ...] = TREES) -> None:
    """Every tree of `trees` gives exactly the `expected` findings (code, location, found) and exits by them."""
    for tree in trees:
        result = world.tessr(repo, "check", "--tree", tree, "--json")
        assert (result.code, findings(result)) == (1 if expected else 0, expected), \
            f"--tree {tree}: expected exit {1 if expected else 0} with\n{json.dumps(expected, indent=1)}\nfound exit " \
            f"{result.code} with\n{json.dumps(findings(result), indent=1)}"


# -- AC-167: relative markdown links land ------------------------------------------------------------------------

GUIDE = """\
# Guide

[a](other.md) and [b](../README.md) and [c](/docs/dir/) and ![d](img/x.png) and [s](my%20file.md)

[e](missing.md)

Above: [f](../../outside.md)

[g](https://example.com/x), [h](mailto:a@b), `[i](gone.md)` and <https://example.com/auto>

```
[j](gone.md)
```

[r]: missing-ref.md
[t]: other.md

| cell | link |
|---|---|
| one | [k](missing-cell.md) |
"""


def ac167_repo(world) -> Path:
    files = {"notes/NOTE-11.md": NOTE_11, "README.md": "# Readme\n", "docs/guide.md": GUIDE,
             "docs/other.md": "# Other\n", "docs/dir/inner.txt": "inner\n", "docs/my file.md": "# Spaced\n",
             "excluded/raw.md": "[x](missing.md)\n", "CHANGELOG.md": "# Changelog\n\n[y](missing.md)\n"}
    repo = local_repo_with(world, files, REGISTRIES, name="ac167")
    (repo / "docs/img").mkdir()
    (repo / "docs/img/x.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0")
    world.commit_all(repo, "an image")
    return repo


def test_ac167_relative_links_land_in_every_tree(world):
    repo = ac167_repo(world)
    judged(world, repo, [("E-LINK-TARGET", "docs/guide.md:5:1", "docs/missing.md"),
                         ("E-LINK-TARGET", "docs/guide.md:7:8", "../outside.md"),
                         ("E-LINK-TARGET", "docs/guide.md:15:1", "docs/missing-ref.md"),
                         ("E-LINK-TARGET", "docs/guide.md:20:9", "docs/missing-cell.md")])
    human = world.tessr(repo, "check", "--tree", "HEAD")
    assert ("tessr: error[E-LINK-TARGET]: docs/guide.md:5:1: the link to missing.md resolves to docs/missing.md, no "
            "tracked path of the HEAD tree; expected a tracked path, or a directory holding one, found docs/missing.md."
            ) in human.err.splitlines(), human.err
    assert "  next: correct the link's path, or add the file it names" in human.err.splitlines(), human.err


def test_ac167_a_target_removed_in_the_judged_tree_is_refused_and_changed_finds_it(world):
    repo = ac167_repo(world)
    world.git(repo, "rm", "-q", "docs/other.md")
    expected = [("E-LINK-TARGET", "docs/guide.md:3:1", "docs/other.md"),
                ("E-LINK-TARGET", "docs/guide.md:16:1", "docs/other.md")]
    for tree in ("worktree", "staged"):
        full = [item for item in findings(world.tessr(repo, "check", "--tree", tree, "--json"))
                if item[2] == "docs/other.md"]
        assert full == expected, f"--tree {tree}: {full}"
        changed = findings(world.tessr(repo, "check", "--tree", tree, "--changed", "--json"))
        assert changed == expected, \
            f"--tree {tree} --changed keeps a link whose target the change removed, and nothing else: {changed}"


FOOTNOTED = """\
# Footnotes

A claim.[^1] A note.[^2] A source.[^3]

[^1]: [CVE-2020-8554](https://nvd.nist.gov/vuln/detail/cve-2020-8554)
[^2]: missing-note.md
[^3]: [gone](gone.md)

[r]: missing-ref.md
"""
"""kubernetes/enhancements' footnote, `[^1]: [CVE-…](https://…)`, beside two more: a footnote whose text is a bare
file name, and one holding a relative link to a missing file. Under CommonMark alone each line is a link reference
definition whose destination is the text after the colon."""


def test_ac167_a_github_footnote_is_no_reference_definition_and_its_own_link_is_judged(world):
    """A line opening `[^` is a GitHub footnote definition (UGD-8.1): its text is no link destination, so neither
    `[CVE-…](https://…)` nor `missing-note.md` is judged as a path, while the inline link the third footnote holds is
    judged at its own column, and a reference definition in a paragraph of its own still is."""
    repo = local_repo_with(world, {"notes/NOTE-11.md": NOTE_11, "docs/notes.md": FOOTNOTED}, REGISTRIES,
                           name="footnotes")
    judged(world, repo, [("E-LINK-TARGET", "docs/notes.md:7:7", "docs/gone.md"),
                         ("E-LINK-TARGET", "docs/notes.md:9:1", "docs/missing-ref.md")])


# -- AC-168: anchors land ------------------------------------------------------------------------------------------

ANCHORED = """\
# Guide

## Two words

## Two words

<a id="custom"></a>

## Straße, ünïcödé — x\U0001E030y\U00001C89z!

[x](#guide) [x](#two-words) [x](#two-words-1) [x](#custom) [x](#straße-ünïcödé--x\U0001E030yz)

[x](#two-words-2)

[x](other.md#nothing) [x](other.md#other) [x](other.md#named)

[x](lines.txt#L10) [x](lines.txt#L2-L4) [x](lines.txt#L11) [x](lines.txt#anything) [x](lines.txt#L3-L12)

[x](dir/#anything) [x](img.png#L99)
"""


def test_ac168_anchors_land(world):
    files = {"notes/NOTE-11.md": NOTE_11, "docs/guide.md": ANCHORED,
             "docs/other.md": "# Other\n\n<p name=\"named\">named</p>\n\n`<a id=\"nothing\"></a>`\n",
             "docs/lines.txt": "".join(f"line {number}\n" for number in range(1, 11)), "docs/dir/a.txt": "a\n"}
    repo = local_repo_with(world, files, REGISTRIES, name="ac168")
    (repo / "docs/img.png").write_bytes(b"\0" * 16)
    world.commit_all(repo, "a binary file")
    judged(world, repo, [("E-LINK-ANCHOR", "docs/guide.md:13:1", "#two-words-2"),
                         ("E-LINK-ANCHOR", "docs/guide.md:15:1", "#nothing"),
                         ("E-LINK-ANCHOR", "docs/guide.md:17:41", "#L11"),
                         ("E-LINK-ANCHOR", "docs/guide.md:17:84", "#L3-L12")])
    human = world.tessr(repo, "check", "--tree", "HEAD")
    assert ("tessr: error[E-LINK-ANCHOR]: docs/guide.md:15:1: the link to other.md#nothing: docs/other.md holds no "
            "anchor #nothing; expected a heading's anchor or an HTML id or name of docs/other.md, found #nothing."
            ) in human.err.splitlines(), human.err
    assert ("tessr: error[E-LINK-ANCHOR]: docs/guide.md:17:41: the link to lines.txt#L11: docs/lines.txt holds no "
            "anchor #L11; expected a line of docs/lines.txt, which has 10 lines, found #L11.") in human.err.splitlines()


def test_ac168_changing_a_target_s_anchors_is_found_by_changed(world):
    files = {"notes/NOTE-11.md": NOTE_11, "docs/guide.md": "# Guide\n\n[x](other.md#kept)\n",
             "docs/other.md": "# Other\n\n## Kept\n"}
    repo = local_repo_with(world, files, REGISTRIES, name="anchors-changed")
    write_lf(repo / "docs/other.md", "# Other\n\n## Renamed\n")
    world.git(repo, "add", "docs/other.md")
    expected = [("E-LINK-ANCHOR", "docs/guide.md:3:1", "#kept")]
    for tree in ("worktree", "staged"):
        for argv in ((), ("--changed",)):
            assert findings(world.tessr(repo, "check", "--tree", tree, *argv, "--json")) == expected, (tree, argv)


# -- AC-171: a registry's links may be left unjudged -------------------------------------------------------------

UNJUDGED_REGISTRIES = """\
schema = 14

[project]
name = "unjudged"

[registries.adr]
prefix = "DEC"
title = "Decisions"
counter_start = 1
check_links = false

[registries.adr.storage]
kind = "directory"
path = "docs/adr"

[registries.notes]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.log]
prefix = "LOG"
title = "Log"
counter_start = 1
check_links = false

[registries.log.storage]
kind = "file"
path = "docs/log.md"

[registries.log.rows]
on = "heading"
level = 2
"""
UNJUDGED_FILES = {
    "docs/adr/DEC-1.md": "# DEC-1 — One\n\n[x](missing.md) [y](DEC-2.md#nothing)\n",
    "docs/adr/DEC-2.md": "# DEC-2 — Two\n",
    "docs/notes/NOTE-1.md": "# NOTE-1 — One\n\n[z](../adr/missing.md) [w](../adr/DEC-1.md#nothing)\n",
    "docs/log.md": "# Log\n\n## LOG-1 — First\n\n[q](missing.md)\n",
    "README.md": "# Readme\n\n[v](docs/adr/gone.md)\n",
}
UNJUDGED_EXPECTED = [("E-LINK-TARGET", "README.md:3:1", "docs/adr/gone.md"),
                     ("E-LINK-ANCHOR", "docs/notes/NOTE-1.md:3:24", "#nothing"),
                     ("E-LINK-TARGET", "docs/notes/NOTE-1.md:3:1", "docs/adr/missing.md")]


def test_ac171_links_written_in_an_unjudged_registry_are_left_out_links_into_it_are_judged(world):
    repo = local_repo_with(world, UNJUDGED_FILES, UNJUDGED_REGISTRIES, name="ac171")
    for tree in TREES:
        found = findings(world.tessr(repo, "check", "--tree", tree, "--json"))
        assert sorted(found) == sorted(UNJUDGED_EXPECTED), f"--tree {tree}: {found}"
        assert not [item for item in found if item[1].startswith(("docs/adr/", "docs/log.md"))], found


def test_ac171_a_declaration_with_check_links_false_is_judged_by_its_own_configuration(world):
    registries = REGISTRIES.replace('path = "notes"', 'path = "docs/notes"')
    repo = local_repo_with(world, {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n"}, registries, name="declaring")
    (repo / "docs/adr").mkdir(parents=True)
    write_lf(repo / "docs/adr/DEC-1.md", "# DEC-1 — One\n\n[x](missing.md)\n")
    world.git(repo, "add", "docs/adr/DEC-1.md")
    world.commit_all(repo, "an old folder of decisions")
    declared = registries.replace("\n[citations]", '\n[registries.adr]\nprefix = "DEC"\ntitle = "Decisions"\n'
                                                   'counter_start = 1\ncheck_links = false\n\n[registries.adr.storage]\n'
                                                   'kind = "directory"\npath = "docs/adr"\n\n[citations]')
    world.write_config(repo, declared, remote="")
    world.git(repo, "add", ".tessera")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert (staged.code, findings(staged), staged.json()["configuration"]["declares"]) == (0, [], ["adr"]), staged.out


def test_ac171_check_links_added_to_a_declared_registry_takes_effect_once_it_lands(world):
    files = {"docs/notes/NOTE-1.md": "# NOTE-1 — One\n\n[x](missing.md)\n"}
    registries = REGISTRIES.replace('path = "notes"', 'path = "docs/notes"')
    repo = local_repo_with(world, files, registries, name="adding")
    dead = [("E-LINK-TARGET", "docs/notes/NOTE-1.md:3:1", "docs/notes/missing.md")]
    world.write_config(repo, registries.replace("counter_start = 1\n", "counter_start = 1\ncheck_links = false\n"),
                       remote="")
    world.git(repo, "add", ".tessera")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert findings(staged) == dead, f"the commit adding the key is judged with the old value: {staged.out}"
    world.git(repo, "commit", "-q", "-m", "leave the notes' links unjudged")
    landed = world.tessr(repo, "check", "--tree", "default", "--json")
    assert (landed.code, findings(landed)) == (0, []), f"landed, the key takes effect: {landed.out}"


# -- AC-175: a link destination is not a citation -----------------------------------------------------------------

STRICT_REGISTRIES = strict_policy(REGISTRIES, "notes")
"""AC-175's fixture reads `NOTE` under the cite policy `strict`, so `NOTE-007` in prose is a lookalike (ADR-7.2)."""
PLAN = ("[NOTE-11](../notes/NOTE-11.md), ![d](../notes/NOTE-11.md#intro), [x](NOTE-12.md)\n\n"
        "[r]: ../notes/NOTE-007.md\n\nNOTE-12.md and NOTE-007 in prose.\n")


def test_ac175_a_destination_is_no_citation_and_is_judged_by_c5_alone(world):
    found = scan("docs/plan.md", PLAN.encode("utf-8"), token_pattern(["NOTE"], []), padded_pattern(["NOTE"]), "ascii")
    citations, lookalikes = found.citations, found.lookalikes
    assert [(item.location, item.address) for item in citations] == [("docs/plan.md:1:2", "NOTE-11"),
                                                                     ("docs/plan.md:5:1", "NOTE-12.md")], citations
    assert [(item.location, item.address) for item in lookalikes] == [("docs/plan.md:5:16", "NOTE-007")], lookalikes
    repo = local_repo_with(world, {"notes/NOTE-11.md": NOTE_11, "docs/plan.md": PLAN}, STRICT_REGISTRIES,
                           name="ac175")
    judged(world, repo, [("E-LINK-ANCHOR", "docs/plan.md:1:33", "#intro"),
                         ("E-LINK-TARGET", "docs/plan.md:1:66", "docs/NOTE-12.md"),
                         ("E-LINK-TARGET", "docs/plan.md:3:1", "notes/NOTE-007.md"),
                         ("E-CITE-UNKNOWN", "docs/plan.md:5:1", "NOTE-12"),
                         ("E-CITE-WIDTH", "docs/plan.md:5:16", "NOTE-007")])
    brief = world.tessr(repo, "brief", "NOTE-11", "--json")
    citers = [(item["path"], item["line"]) for group in brief.json()["cited_by"] for item in group["citers"]]
    assert citers == [("docs/plan.md", 1)], citers


def test_ac175_rewriters_leave_every_destination_byte_unchanged(world):
    """`fix`, `sync` and `migrate` never touch a destination, nor the padded lookalike in prose, `NOTE-007` in a
    registry whose template pads to none (`E-CITE-WIDTH`, ADR-7.2); `move` rewrites a destination only when its target
    moves (AC-131, RUL-125), and leaves the dead ones as they are."""
    repo = local_repo_with(world, {"notes/NOTE-11.md": NOTE_11, "notes/NOTE-7.md": "# NOTE-7 — Seven\n\nBody.\n",
                                   "docs/plan.md": PLAN}, STRICT_REGISTRIES, name="rewriters")
    for argv in (("fix",), ("sync",), ("registry", "migrate", "notes")):
        world.tessr(repo, *argv)
        assert (repo / "docs/plan.md").read_text("utf-8") == PLAN, f"tessr {' '.join(argv)} rewrote docs/plan.md"
    moved = world.tessr(repo, "registry", "move", "notes", "--path", "docs/notes")
    assert moved.code == 0, moved.err
    assert (repo / "docs/plan.md").read_text("utf-8") == PLAN.replace("../notes/NOTE-11.md", "notes/NOTE-11.md"), \
        (repo / "docs/plan.md").read_text("utf-8")


# -- AC-171: links to built files, `links.untracked` --------------------------------------------------------------

UNTRACKED = '\n[links]\nuntracked = ["site/**"]\n'
BUILT_GUIDE = ("# Guide\n\n[api](../site/api/index.html#intro) and [gone](../site/missing.html)\n\n"
               "[kept](../site/kept.md#nowhere)\n")
BUILT_FILES = {"notes/NOTE-11.md": NOTE_11, "docs/guide.md": BUILT_GUIDE, "site/kept.md": "# Kept\n",
               "CHANGELOG.md": "# Changelog\n\nNOTE-11 shipped.\n"}
"""`site/` holds one tracked file, `site/kept.md`; the guide links two paths under `site/` that no tree tracks, and
the tracked one by an anchor it lacks. `CHANGELOG.md` is a record holding one Citation, so `record:` is printed."""
KEPT = ("E-LINK-ANCHOR", "docs/guide.md:5:1", "#nowhere")


def built_repo(world, untracked: str | None = UNTRACKED, files: dict[str, str] = BUILT_FILES,
               name: str = "built") -> Path:
    """`files` on a local-mode default branch whose configuration ends with `untracked` (none: no `[links]` table)."""
    return local_repo_with(world, files, REGISTRIES + (untracked or ""), name=name)


def link_targets(world, repo: Path, tree: str = "worktree") -> list[tuple[str, str, str]]:
    """Every `E-LINK-TARGET` of `check --tree <tree> --json` as (code, location, found)."""
    return [item for item in findings(world.tessr(repo, "check", "--tree", tree, "--json"))
            if item[0] == "E-LINK-TARGET"]


def test_ac171_a_link_to_an_untracked_path_a_pattern_matches_is_unjudged_and_listed(world):
    """Target and fragment unjudged for the two untracked destinations, a tracked match still judged, in every tree;
    each item locates its destination as the `E-LINK-TARGET` it would otherwise be."""
    bare = built_repo(world, untracked=None, name="unlisted")
    refused = link_targets(world, bare)
    assert [found for _, _, found in refused] == ["site/api/index.html", "site/missing.html"], refused
    assert "untracked_links" not in world.tessr(bare, "check", "--json").json(), "the key is absent when undeclared"
    repo = built_repo(world)
    for tree in TREES:
        answer = world.tessr(repo, "check", "--tree", tree, "--json")
        assert (answer.code, findings(answer)) == (1, [KEPT]), f"--tree {tree}: {answer.out}"
        items = answer.json()["untracked_links"]
        assert [f"{item['path']}:{item['line']}:{item['column']}" for item in items] == \
            [location for _, location, _ in refused], f"--tree {tree}: located as the findings they replace: {items}"
        assert [{key: item[key] for key in ("path", "destination", "resolved", "pattern")} for item in items] == [
            {"path": "docs/guide.md", "destination": "../site/api/index.html#intro", "resolved": "site/api/index.html",
             "pattern": "site/**"},
            {"path": "docs/guide.md", "destination": "../site/missing.html", "resolved": "site/missing.html",
             "pattern": "site/**"}], items
        assert all(set(item) == {"path", "line", "column", "destination", "resolved", "pattern"} for item in items), \
            items


def test_ac171_untracked_links_are_listed_in_location_order_each_by_the_first_pattern_written(world):
    files = {"notes/NOTE-11.md": NOTE_11,
             "docs/b.md": "# B\n\n[two](../site/two.html) [one](../site/api/one.html)\n",
             "docs/a.md": "# A\n\n[late](../site/api/late.html)\n\n[early](../site/early.html)\n"}
    repo = built_repo(world, '\n[links]\nuntracked = ["site/api/**", "site/**", "**/*.html"]\n', files)
    items = world.tessr(repo, "check", "--json").json()["untracked_links"]
    assert [(item["path"], item["line"], item["resolved"], item["pattern"]) for item in items] == [
        ("docs/a.md", 3, "site/api/late.html", "site/api/**"), ("docs/a.md", 5, "site/early.html", "site/**"),
        ("docs/b.md", 3, "site/two.html", "site/**"), ("docs/b.md", 3, "site/api/one.html", "site/api/**")], items
    assert items[2]["column"] < items[3]["column"], items


def test_ac171_a_destination_above_the_root_stays_refused_whatever_the_patterns(world):
    files = {"notes/NOTE-11.md": NOTE_11, "docs/up.md": "# Up\n\n[up](../../outside/page.html)\n"}
    repo = built_repo(world, '\n[links]\nuntracked = ["**"]\n', files)
    answer = world.tessr(repo, "check", "--json")
    assert [code for code, _, _ in findings(answer)] == ["E-LINK-TARGET"], answer.out
    assert answer.json()["untracked_links"] == [], "declared, and C5 left no link unjudged: present and empty"


def test_ac171_a_link_above_the_root_names_the_url_as_its_route_and_a_url_is_never_judged(world):
    """A link to a sibling repository's file, `../../sibling-repo/...`, cannot be mended by adding the file to this
    repository: its `next:` names the URL, and the same target linked by URL gives no finding. A dead link below the
    root keeps the two routes."""
    files = {"notes/NOTE-11.md": NOTE_11,
             "docs/up.md": "# Up\n\n[sibling](../../sibling-repo/notes/plan.md)\n\n[gone](gone.md)\n"}
    repo = built_repo(world, None, files, name="sibling")
    errors = world.tessr(repo, "check", "--json").json()["errors"]
    assert [(error["code"], error["found"], error["next"]) for error in errors] == [
        ("E-LINK-TARGET", "../sibling-repo/notes/plan.md", "the target lies outside this repository: link to it by URL"),
        ("E-LINK-TARGET", "docs/gone.md", "correct the link's path, or add the file it names")], errors
    write_lf(repo / "docs/up.md", "# Up\n\n[sibling](https://example.com/sibling-repo/notes/plan.md)\n")
    answer = world.tessr(repo, "check", "--json")
    assert (answer.code, findings(answer)) == (0, []), answer.out


def test_ac171_a_pattern_added_takes_effect_once_it_lands_and_one_removed_is_judged_at_once(world):
    repo = built_repo(world, untracked=None)
    unlisted = link_targets(world, repo)
    world.write_config(repo, REGISTRIES + UNTRACKED, remote="")
    world.git(repo, "add", ".tessera")
    staged = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [item for item in findings(staged) if item[0] == "E-LINK-TARGET"] == unlisted, staged.out
    assert "tightened" not in staged.json()["configuration"], staged.json()["configuration"]
    world.git(repo, "commit", "-q", "-m", "the built site is untracked")
    assert link_targets(world, repo, "default") == [], "landed, the pattern takes effect"
    world.write_config(repo, REGISTRIES, remote="")
    world.git(repo, "add", ".tessera")
    removed = world.tessr(repo, "check", "--tree", "staged", "--json")
    assert [item for item in findings(removed) if item[0] == "E-LINK-TARGET"] == unlisted, removed.out
    assert removed.json()["configuration"]["tightened"] == ["links.untracked"], removed.json()["configuration"]


def relocated(world, untracked: str | None, name: str) -> Path:
    """A staged relocation of `notes` from `notes/` to `docs/notes/`, beside `[links]` written as `untracked`."""
    repo = built_repo(world, name=name)
    world.git(repo, "mv", "notes", "docs/notes")
    moved = REGISTRIES.replace('path = "notes"', 'path = "docs/notes"')
    world.write_config(repo, moved + (untracked or ""), remote="")
    world.git(repo, "add", "-A")
    return repo


def test_ac171_a_relocation_adding_a_pattern_is_refused_and_one_removing_it_carries_the_tightening(world):
    adding = relocated(world, '\n[links]\nuntracked = ["site/**", "dist/**"]\n', "adding")
    refused = world.tessr(adding, "check", "--tree", "staged", "--json")
    assert (refused.code, [error["code"] for error in refused.json()["errors"]]) == (1, ["E-CHECK-RELOCATE"]), \
        refused.out
    removing = relocated(world, None, "removing")
    judged = world.tessr(removing, "check", "--tree", "staged", "--json")
    configuration = judged.json()["configuration"]
    assert (configuration.get("relocates"), configuration.get("tightened")) == (["notes"], ["links.untracked"]), \
        configuration
    assert [found for code, _, found in findings(judged) if code == "E-LINK-TARGET"] == [
        "site/api/index.html", "site/missing.html"], judged.out


def test_ac171_the_untracked_links_line_as_the_criterion_writes_it(world):
    """Every text compared, every difference reported at once: the count line after `record:` and before the stamp,
    in the plural and the singular; absent when no link is left unjudged; the tightened tree's configuration line."""
    differ: list[str] = []

    def same(what: str, found, wanted) -> None:
        if found != wanted:
            differ.append(f"{what}:\n  found  {found!r}\n  wanted {wanted!r}")

    def around(output: str) -> list[str]:
        lines = output.splitlines()
        return lines[next(index for index, line in enumerate(lines) if line.startswith("history: ")):
                     next(index for index, line in enumerate(lines) if line.startswith("coordinate: ")) + 1]

    repo = built_repo(world)
    lines = around(world.tessr(repo, "check", "--verbose").out)
    same("two links in one file", lines[1:2], [
        "untracked links: 2 links in 1 file, to paths links.untracked lists (tessr check --json lists them)"])
    same("then the stamp", lines[2].startswith("coordinate: "), True)
    write_lf(repo / "docs/guide.md", BUILT_GUIDE.replace(" and [gone](../site/missing.html)", ""))
    same("one link in one file", around(world.tessr(repo, "check", "--verbose").out)[1:2], [
        "untracked links: 1 link in 1 file, to paths links.untracked lists (tessr check --json lists them)"])
    write_lf(repo / "docs/guide.md", "# Guide\n")
    same("no link left unjudged, no line", [line for line in world.tessr(repo, "check").out.splitlines()
                                             if line.startswith("untracked links:")], [])
    write_lf(repo / "docs/guide.md", BUILT_GUIDE)
    world.write_config(repo, REGISTRIES, remote="")
    world.git(repo, "add", "-A")
    configuration = stamp_block(world.tessr(repo, "check", "--verbose", "--tree", "staged").out).configuration
    same("the tightened line's end", configuration.endswith("; tightened by the staged tree: links.untracked"), True)
    assert not differ, "\n".join(differ)


# -- AC-370: a dead link whose target the tree's .gitignore excludes ------------------------------------------------

SIBLING = {"notes/NOTE-11.md": NOTE_11, ".gitignore": "sibling/\n",
           "README.md": "# Readme\n\nSee [the client](sibling/README.md).\n"}
"""A tracked `.gitignore` holding `sibling/`, and `README.md` linking `sibling/README.md`."""
IGNORED_MESSAGE = ("the link to sibling/README.md resolves to sibling/README.md, which the tree's .gitignore excludes, "
                   "so no clone holds it")
IGNORED_NEXT = ("if it belongs in the repository: git add -f sibling/README.md; if every clone holds it beside the "
                "repository: list its pattern in links.untracked; if neither: link a tracked file")


def link_texts(world, repo: Path, tree: str) -> list[tuple[str, str, str, str]]:
    """Every `E-LINK-TARGET` of `check --tree <tree> --json` as (code, location, message, next)."""
    errors = world.tessr(repo, "check", "--tree", tree, "--json").json()["errors"]
    return [(error["code"], error["location"], error["message"], error["next"]) for error in errors
            if error["code"] == "E-LINK-TARGET"]


def test_ac370_a_link_into_a_path_the_trees_gitignore_excludes_says_no_clone_holds_it_in_every_tree(world):
    repo = local_repo_with(world, SIBLING, REGISTRIES, "sibling")
    expected = [("E-LINK-TARGET", "README.md:3:5", IGNORED_MESSAGE, IGNORED_NEXT)]
    for tree in TREES:
        assert link_texts(world, repo, tree) == expected, f"--tree {tree}"
    (repo / "sibling").mkdir()
    write_lf(repo / "sibling/README.md", "# The client, checked out beside\n")
    for tree in TREES:
        assert link_texts(world, repo, tree) == expected, f"--tree {tree}, with sibling/README.md on disk"


def test_ac370_only_the_trees_own_gitignore_counts_never_info_exclude_or_a_global_excludes_file(world, tmp_path):
    files = {**SIBLING, ".gitignore": "build/\n"}
    repo = local_repo_with(world, files, REGISTRIES, "excluded")
    (repo / ".git/info").mkdir(exist_ok=True)
    write_lf(repo / ".git/info/exclude", "sibling/\n")
    excludes = tmp_path / "excludes"
    write_lf(excludes, "sibling/\n")
    world.git(repo, "config", "--global", "core.excludesFile", str(excludes))
    assert world.git(repo, "check-ignore", "sibling/README.md") == "sibling/README.md", "git itself ignores it here"
    dead = ("E-LINK-TARGET", "README.md:3:5",
            "the link to sibling/README.md resolves to sibling/README.md, no tracked path of the {} tree",
            "correct the link's path, or add the file it names")
    for tree, label in (("worktree", "worktree"), ("staged", "staged"), ("HEAD", "HEAD")):
        found = link_texts(world, repo, tree)
        assert found == [(*dead[:2], dead[2].format(label), dead[3])], f"--tree {tree}: {found}"


def test_ac370_with_the_pattern_in_links_untracked_landed_the_link_gives_no_finding(world):
    repo = local_repo_with(world, SIBLING, REGISTRIES + '\n[links]\nuntracked = ["sibling/**"]\n', "untracked")
    for tree in TREES:
        assert link_texts(world, repo, tree) == [], f"--tree {tree}"


def test_ac370_a_destination_ending_in_a_slash_is_asked_as_a_directory(world):
    """`build/` in the tree's `.gitignore` excludes a directory: a link to `build/`, which says it is one, is told no
    clone holds it; a link to `build`, which may be a file, keeps the message of any dead link."""
    files = {"notes/NOTE-11.md": NOTE_11, ".gitignore": "build/\n",
             "README.md": "# Readme\n\n[dir](build/) and [file](build)\n"}
    repo = local_repo_with(world, files, REGISTRIES, "directory")
    assert [(location, message) for _, location, message, _ in link_texts(world, repo, "HEAD")] == [
        ("README.md:3:1", "the link to build/ resolves to build, which the tree's .gitignore excludes, so no clone "
                          "holds it"),
        ("README.md:3:19", "the link to build resolves to build, no tracked path of the HEAD tree")]
