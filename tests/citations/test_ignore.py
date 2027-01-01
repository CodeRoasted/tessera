"""The ignore list (ADR-11): AC-122. A finding the project judges a false positive is ignored by name in
`.tessera/ignore.toml`, the judged tree's own list; an entry of the judged tree's list beyond its
findings is stale, under `--changed` too where the change makes it so; nothing else silences `check`."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.check import located, shim
from support.identity import DEC_DOC
from support.world import FORMS_REGISTRIES, local_repo_with, padded_storage, run_bounded, strict_policy, write_lf

LIST_FILE = ".tessera/ignore.toml"
HISTORY = "docs/history.md"
QUOTED = "The former project numbered it DEC-41.\n"
HISTORY_TEXT = "# History\n\n" + QUOTED
QUOTED_AT = f"{HISTORY}:3:{QUOTED.index('DEC-41') + 1}"
REASON = "A quotation of a former project's numbering, kept verbatim."
ENTRY = f"""
[[ignore]]
code = "E-CITE-UNKNOWN"
path = "{HISTORY}"
address = "DEC-41"
count = 1
reason = "{REASON}"
"""
LISTED = "schema = 1\n" + ENTRY
ENTRY_LINE = 3


def history_repo(world, listed: str | None = LISTED, name: str = "repo") -> Path:
    """A local-mode repository whose history page quotes DEC-41, a number this repository never allocated; its
    default branch holds `listed` as the ignore list when given."""
    repo = local_repo_with(world, {"docs/dec/DEC-3.md": DEC_DOC, HISTORY: HISTORY_TEXT}, name=name)
    if listed is not None:
        write_lf(repo / LIST_FILE, listed)
        world.commit_all(repo, "ignore the quotation")
    return repo


def test_ac122_an_entry_on_the_default_branch_ignores_its_one_finding(world):
    repo = history_repo(world)
    judged = world.tessr(repo, "check", "--tree", "default")
    assert (judged.code, judged.err) == (0, ""), judged.err
    ignored = [line for line in judged.out.splitlines() if line.startswith("ignored[")]
    assert ignored == [f"ignored[E-CITE-UNKNOWN]: {QUOTED_AT}: DEC-41 was never allocated in registry dec; "
                       f"reason: {REASON}"], judged.out
    payload = world.tessr(repo, "check", "--tree", "default", "--json").json()
    assert payload["errors"] == [] and payload["exit"] == 0 and "ignore_list" not in payload, payload
    assert [(item["code"], item["location"], item["reason"]) for item in payload["ignored"]] == \
        [("E-CITE-UNKNOWN", QUOTED_AT, REASON)], payload["ignored"]


def test_ac122_a_finding_beyond_the_count_stays_an_error(world):
    repo = history_repo(world)
    write_lf(repo / HISTORY, HISTORY_TEXT + "Again DEC-41.\n")
    world.commit_all(repo, "a second citation of the quoted number")
    judged = world.tessr(repo, "check", "--tree", "default")
    assert (judged.code, located(judged)) == (1, [("E-CITE-UNKNOWN", f"{HISTORY}:4:7")]), judged.err
    payload = world.tessr(repo, "check", "--tree", "default", "--json").json()
    assert [item["location"] for item in payload["ignored"]] == [QUOTED_AT], \
        ("the first in location order is the one ignored", payload["ignored"])


def branch_commit(world, repo: Path, files: dict[str, str | None], message: str) -> str:
    """A commit on a branch `feature` off the default branch, writing (or, for None, deleting) `files`."""
    world.git(repo, "checkout", "-q", "-B", "feature", "main")
    for rel, text in files.items():
        if text is None:
            (repo / rel).unlink()
        else:
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / rel, text)
    return world.commit_all(repo, message)


FIXED = "# History\n\nThe former project's numbering is gone.\n"
OTHER = "docs/other.md"
OTHER_ENTRY = f"""
[[ignore]]
code = "E-CITE-UNKNOWN"
path = "{OTHER}"
address = "DEC-52"
reason = "Another quotation."
"""


def test_ac122_a_branch_that_fixes_the_finding_drops_its_entry(world):
    repo = history_repo(world)
    dropped = branch_commit(world, repo, {HISTORY: FIXED, LIST_FILE: None}, "fix the quotation, drop its entry")
    judged = world.tessr(repo, "check", "--tree", dropped)
    assert (judged.code, judged.err) == (0, ""), judged.err
    kept = branch_commit(world, repo, {HISTORY: FIXED}, "fix the quotation, keep its entry")
    stale = world.tessr(repo, "check", "--tree", kept)
    assert (stale.code, located(stale)) == (1, [("E-IGNORE-STALE", f"{LIST_FILE}:{ENTRY_LINE}:1")]), stale.err
    changed = world.tessr(repo, "check", "--tree", kept, "--changed")
    assert (changed.code, located(changed)) == (1, located(stale)), \
        ("the commit that clears the finding keeps its entry", changed.err)
    world.git(repo, "checkout", "-q", "-B", "feature", "main")
    write_lf(repo / HISTORY, FIXED)
    world.git(repo, "add", "-A")
    assert world.git(repo, "diff", "--cached", "--name-only") == HISTORY, "the fix is staged alone"
    hook = world.tessr(repo, "system", "pre-commit")
    assert hook.code == 1 and f"error[E-IGNORE-STALE]: {LIST_FILE}:{ENTRY_LINE}:1: " in hook.out, hook.out + hook.err


def test_ac122_a_branch_that_drops_the_entry_keeps_the_finding_red(world):
    repo = history_repo(world)
    dropped = branch_commit(world, repo, {LIST_FILE: None}, "drop the entry alone")
    judged = world.tessr(repo, "check", "--tree", dropped)
    assert (judged.code, located(judged)) == (1, [("E-CITE-UNKNOWN", QUOTED_AT)]), judged.err


def test_ac122_a_list_only_entry_matching_nothing_is_stale(world):
    repo = history_repo(world)
    added = branch_commit(world, repo, {LIST_FILE: LISTED + OTHER_ENTRY}, "an entry for no finding")
    judged = world.tessr(repo, "check", "--tree", added)
    assert (judged.code, located(judged)) == (1, [("E-IGNORE-STALE", f"{LIST_FILE}:{ENTRY_LINE + 7}:1")]), judged.err


@pytest.mark.parametrize(("code", "width"), [("E-CITE-WIDTH", None), ("E-CITE-WIDTH", 3), ("E-CITE-PADDED", 4)])
def test_ac122_a_zero_padded_lookalike_is_ignored_by_its_token_as_written(world, code, width):
    """An ignore entry names a lookalike by its code and its token as written: `DEC-0041` is `E-CITE-WIDTH` where
    `dec` pads to none or to 3 digits (ADR-7.2: an ignore entry accepts it by name), `E-CITE-PADDED` where it pads to
    4."""
    padded = "# History\n\nThe former project wrote DEC-0041.\n"
    listed = LISTED.replace('"E-CITE-UNKNOWN"', f'"{code}"').replace('"DEC-41"', '"DEC-0041"')
    registries = (strict_policy(FORMS_REGISTRIES, "dec") if width is None
                  else padded_storage(FORMS_REGISTRIES, "docs/dec", width))
    entry = "docs/dec/DEC-3.md" if width is None else f"docs/dec/DEC-{3:0{width}}.md"
    repo = local_repo_with(world, {entry: DEC_DOC, HISTORY: padded, LIST_FILE: listed}, registries)
    payload = world.tessr(repo, "check", "--tree", "default", "--json").json()
    assert payload["errors"] == [] and [(item["code"], item["location"]) for item in payload["ignored"]] == \
        [(code, f"{HISTORY}:3:{padded.splitlines()[2].index('DEC-0041') + 1}")], payload


def test_ac122_an_entry_matching_nothing_is_stale_and_under_changed_in_the_commit_that_made_it_so(world):
    repo = history_repo(world)
    write_lf(repo / HISTORY, "# History\n\nThe former project's numbering is gone.\n")
    world.commit_all(repo, "the quotation removed")
    full = world.tessr(repo, "check", "--tree", "default")
    assert (full.code, located(full)) == (1, [("E-IGNORE-STALE", f"{LIST_FILE}:{ENTRY_LINE}:1")]), full.err
    assert "remove the item or lower its count" in full.err, full.err
    assert f"the item ignoring E-CITE-UNKNOWN in {HISTORY}" in full.err, full.err
    changed = world.tessr(repo, "check", "--tree", "HEAD", "--changed")
    assert (changed.code, located(changed)) == (1, located(full)), ("this commit made the entry stale", changed.err)
    for argv in (("--changed",), ("--tree", "staged", "--changed")):
        changed = world.tessr(repo, "check", *argv)
        assert (changed.code, changed.err) == (0, ""), (argv, "HEAD holds the stale entry already", changed.err)


def test_ac122_an_entry_beyond_its_count_is_stale(world):
    repo = history_repo(world, LISTED.replace("count = 1", "count = 2"))
    judged = world.tessr(repo, "check", "--tree", "default")
    assert (judged.code, located(judged)) == (1, [("E-IGNORE-STALE", f"{LIST_FILE}:{ENTRY_LINE}:1")]), judged.err
    payload = world.tessr(repo, "check", "--tree", "default", "--json").json()
    assert [item["location"] for item in payload["ignored"]] == [QUOTED_AT], payload["ignored"]


REFUSED = {
    "a cannot-judge code": (LISTED.replace('"E-CITE-UNKNOWN"', '"E-CHECK-SHALLOW"'),
                            [("E-IGNORE-CODE", f"{LIST_FILE}#ignore[0].code")]),
    "a non-portable name": (LISTED.replace('"E-CITE-UNKNOWN"', '"E-FORM-PORTABLE"'),
                            [("E-IGNORE-CODE", f"{LIST_FILE}#ignore[0].code")]),
    "a configuration code": (LISTED.replace('"E-CITE-UNKNOWN"', '"E-CONFIG-SCHEMA"'),
                             [("E-IGNORE-CODE", f"{LIST_FILE}#ignore[0].code")]),
    "the list's own code": (LISTED.replace('"E-CITE-UNKNOWN"', '"E-IGNORE-STALE"'),
                            [("E-IGNORE-CODE", f"{LIST_FILE}#ignore[0].code")]),
    "an unresolved conflict": (LISTED.replace('"E-CITE-UNKNOWN"', '"E-CHECK-CONFLICT"'),
                               [("E-IGNORE-CODE", f"{LIST_FILE}#ignore[0].code")]),
    "no path": (LISTED.replace(f'path = "{HISTORY}"\n', ""), [("E-CONFIG-SCHEMA", f"{LIST_FILE}#ignore[0].path")]),
    "no reason": (LISTED.replace(f'reason = "{REASON}"\n', ""),
                  [("E-CONFIG-SCHEMA", f"{LIST_FILE}#ignore[0].reason")]),
    "no address for a citation code": (LISTED.replace('address = "DEC-41"\n', ""),
                                       [("E-CONFIG-SCHEMA", f"{LIST_FILE}#ignore[0].address")]),
    "another schema": (LISTED.replace("schema = 1", "schema = 2"), [("E-CONFIG-SCHEMA", f"{LIST_FILE}#schema")]),
    "two entries for one finding": (LISTED + ENTRY, [("E-IGNORE-DUPLICATE", f"{LIST_FILE}#ignore[1]")]),
}


def test_ac122_a_defective_list_is_refused_and_ignores_nothing(world):
    repo = history_repo(world, listed=None)
    for case, (text, refused) in REFUSED.items():
        write_lf(repo / LIST_FILE, text)
        world.commit_all(repo, case)
        judged = world.tessr(repo, "check", "--tree", "default")
        assert (judged.code, located(judged)) == (1, refused + [("E-CITE-UNKNOWN", QUOTED_AT)]), (case, judged.err)
        if case == "a non-portable name":
            assert "never a false positive" in judged.err, judged.err
        if refused[0][0] == "E-IGNORE-CODE":
            assert "  next: remove the item: a configuration defect," in judged.err, (case, judged.err)
        if refused[0][0] == "E-IGNORE-DUPLICATE":
            assert "a second item names the finding" in judged.err and "one item per finding" in judged.err \
                and "merge the two items into one" in judged.err, judged.err


def test_ac122_a_branch_whose_list_holds_a_defect_is_refused_with_it(world):
    repo = history_repo(world)
    broken = branch_commit(world, repo, {LIST_FILE: LISTED + ENTRY}, "a duplicate entry on a branch")
    judged = world.tessr(repo, "check", "--tree", broken)
    assert (judged.code, located(judged)) == (1, [("E-IGNORE-DUPLICATE", f"{LIST_FILE}#ignore[1]"),
                                                  ("E-CITE-UNKNOWN", QUOTED_AT)]), judged.err


def test_ac122_an_address_on_a_finding_without_one_is_refused(world):
    repo = history_repo(world, listed=None)
    listed = LISTED.replace('"E-CITE-UNKNOWN"', '"E-ENTRY-UNREGISTERED"')
    write_lf(repo / LIST_FILE, listed)
    world.commit_all(repo, "an address on a code that carries none")
    judged = world.tessr(repo, "check", "--tree", "default")
    assert (judged.code, located(judged)) == (1, [("E-CONFIG-SCHEMA", f"{LIST_FILE}#ignore[0].address"),
                                                  ("E-CITE-UNKNOWN", QUOTED_AT)]), judged.err


def test_ac122_an_unregistered_file_is_ignored_by_its_path_alone(world):
    repo = history_repo(world, listed=None)
    write_lf(repo / "docs/dec/DEC-9.md", "# DEC-9\n\nA draft numbered by hand.\n")
    listed = ('schema = 1\n\n[[ignore]]\ncode = "E-ENTRY-UNREGISTERED"\npath = "docs/dec/DEC-9.md"\n'
              'reason = "Kept unregistered on purpose."\n'
              + ENTRY)
    write_lf(repo / LIST_FILE, listed)
    world.commit_all(repo, "an unregistered file and its entry")
    judged = world.tessr(repo, "check", "--tree", "default", "--json")
    payload = judged.json()
    assert (judged.code, payload["errors"]) == (0, []), payload
    assert [item["code"] for item in payload["ignored"]] == ["E-ENTRY-UNREGISTERED", "E-CITE-UNKNOWN"], \
        payload["ignored"]


def test_ac122_nothing_but_an_entry_silences_check(world, tmp_path):
    from tessr.doors.cli import _parser
    options = _parser().commands["check"].options
    assert sorted(options) == sorted(["--changed", "--code", "--color", "--debt", "--fetched", "--json", "--path",
                                      "--propose", "--tree", "--verbose", "--was", "-h", "--help"]), options
    repo = history_repo(world, listed=None)
    attempts = {"TESSR_IGNORE": "1", "TESSERA_IGNORE": "1", "TESSR_ON_FINDINGS": "report",
                "TESSERA_ON_FINDINGS": "report", "INPUT_ON-FINDINGS": "report", "TESSR_NO_FAIL": "1"}
    for argv in ((), ("--tree", "default"), ("--tree", "HEAD"), ("--color=never",), ("--fetched",), ("--debt",)):
        judged = world.tessr(repo, "check", *argv, env=attempts)
        assert (judged.code, located(judged)) == (1, [("E-CITE-UNKNOWN", QUOTED_AT)]), (argv, judged.err)
    for argv in (("--code", "E-CITE-FROM"), ("--path", "README.md")):
        selected = world.tessr(repo, "check", *argv, env=attempts)
        assert selected.code == 1 and located(selected) == [], (argv, selected.out, selected.err)
    assert world.tessr(repo, "setup", "hooks").code == 0
    write_lf(repo / HISTORY, HISTORY_TEXT + "And DEC-42.\n")
    world.git(repo, "add", HISTORY)
    hooked = run_bounded(["git", "commit", "-q", "-m", "a dangling citation"], cwd=repo,
                         env={**world.env, **attempts, **shim(tmp_path)}, capture_output=True, encoding="utf-8")
    assert hooked.returncode == 1 and "E-CITE-UNKNOWN" in hooked.stdout + hooked.stderr, hooked.stdout + hooked.stderr
