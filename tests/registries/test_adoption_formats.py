"""A Registry whose template ends in `.rst` or `.adoc` is adopted, minted and checked by its file names, as one of
Markdown files is. Where the contract says "as in Markdown", a Markdown twin in the same repository gives the expected
answer. The fixtures are cut from the trials of python/peps and jenkinsci/jep."""

from __future__ import annotations

import pytest

from support.formats import (HEAD, MD, brief, findings, jep, land, landed, located, peps, registry, rst, second,
                             status_lines, titles, write)
from support.view import ok
from support.world import write_lf

PEPS = {"peps/pep-0001.rst": "PEP: 1\nTitle: PEP Purpose and Guidelines\n\nBody of one.\n",
        "peps/pep-0008.rst": "PEP: 8\nTitle: Style Guide\n\nIntroduction\n============\n\nBody of eight.\n",
        "peps/notes.rst": "Notes\n=====\n", "peps/README.rst": "Readme\n======\n"}
JEPS = {"jep/1/README.adoc": "= JEP-1: Jenkins Enhancement Proposal Process\n\nBody of one.\n",
        "jep/200/README.adoc": "= JEP-200: Switch the list\n\nBody of two hundred.\n"}


@pytest.fixture
def both(world):
    return landed(world, peps() + jep(), {**PEPS, **JEPS})


def adopted(world, repo) -> dict[str, str]:
    found = {}
    for key in ("jep", "peps"):
        answer = ok(world.tessr(repo, "status", key, "--json"), f"status {key}").json()
        found.update({entry["address"]: entry["path"] for entry in answer["entries"]})
    return found


def test_init_adopts_each_document_at_the_number_its_name_states_and_changes_no_byte(world):
    # refs: AC-draft-198223-2
    remote = world.seeded_remote(HEAD + peps() + jep(), {**PEPS, **JEPS})
    clone = world.clone(remote, "clone")
    ok(world.tessr(clone, "setup", "validate", "--worktree"), "validate")
    ok(world.tessr(clone, "init"), "init")
    assert adopted(world, clone) == {"PEP-1": "peps/pep-0001.rst", "PEP-8": "peps/pep-0008.rst",
                                     "JEP-1": "jep/1/README.adoc", "JEP-200": "jep/200/README.adoc"}
    assert status_lines(world, clone) == "", "init changed a file"
    checked = world.tessr(clone, "check")
    assert (checked.code, checked.err) == (0, ""), checked.out + checked.err


def test_validate_takes_the_two_templates_and_rule_t6_names_the_three_endings(world):
    # refs: AC-draft-198223-2
    remote = world.seeded_remote(HEAD + registry("notes", "NOTE", None), {"notes/NOTE-1.md": "# NOTE-1 — One\n"})
    clone = world.clone(remote, "clone")
    world.write_config(clone, HEAD + jep())
    valid = world.tessr(clone, "setup", "validate", "--worktree")
    assert (valid.code, valid.out) == (0, "valid (worktree)\n"), valid.out + valid.err
    world.write_config(clone, HEAD + peps("pep-{n:04}.txt"))
    refused = world.tessr(clone, "setup", "validate", "--worktree")
    assert refused.code == 1 and "T6" in refused.err, refused.err
    assert all(f'{ending}' in refused.err.split("found")[0] for ending in (".md", ".rst", ".adoc")), refused.err


def test_a_new_document_is_unregistered_until_it_is_adopted_at_its_number(world, both):
    # refs: AC-draft-198223-2
    _, clone = both
    write(clone, {"peps/pep-0009.rst": rst("Nine")})
    [error] = findings(world, clone)
    assert (error["code"], error["location"]) == ("E-ENTRY-UNREGISTERED", "peps/pep-0009.rst"), error
    assert error["next"].endswith("tessr adopt peps/pep-0009.rst --plan"), error
    ok(world.tessr(clone, "adopt", "peps/pep-0009.rst", "--plan"), "the next: as printed")
    taken = ok(world.tessr(clone, "adopt", "peps/pep-0009.rst"), "adopt")
    assert taken.out.splitlines()[0] == "adopted PEP-9\tpeps/pep-0009.rst", taken.out
    assert findings(world, clone) == []


def test_a_number_two_clones_state_is_given_to_the_first_alone(world):
    # refs: AC-draft-198223-2
    """The template holds a title, so two files can state 9: under `pep-{n:04}.rst` the second file is the same path."""
    remote, clone = landed(world, peps("pep-{n:04}-{title}.rst"), {"peps/pep-0008-style.rst": rst("Style")})
    other = second(world, remote)
    write(clone, {"peps/pep-0009-mine.rst": rst("Mine")})
    write(other, {"peps/pep-0009-yours.rst": rst("Yours", "\nAnother document.\n")})
    ok(world.tessr(clone, "adopt", "peps/pep-0009-mine.rst"), "the first adoption")
    refused = world.tessr(other, "adopt", "peps/pep-0009-yours.rst")
    assert refused.code == 1 and "error[E-ADOPT-NUMBER-TAKEN]: peps/pep-0009-yours.rst" in refused.err, refused.err


def test_two_clones_that_write_the_same_path_never_both_get_the_number(world):
    # refs: AC-draft-198223-2
    """Under the template of python/peps the second file has the first one's path: whatever the refusal, it is one."""
    remote, clone = landed(world, peps(), {"peps/pep-0008.rst": rst("Style")})
    other = second(world, remote)
    write(clone, {"peps/pep-0009.rst": rst("Mine")})
    write(other, {"peps/pep-0009.rst": rst("Yours", "\nAnother document.\n")})
    ok(world.tessr(clone, "adopt", "peps/pep-0009.rst"), "the first adoption")
    refused = world.tessr(other, "adopt", "peps/pep-0009.rst")
    assert refused.code == 1 and "adopted" not in refused.out, refused.out + refused.err


def test_all_candidates_refuses_the_unnumbered_file_and_none_of_the_four_names(world):
    # refs: AC-draft-198223-2
    four = {f"peps/{name}.rst": rst(name) for name in ("README", "index", "template", "_template")}
    _, clone = landed(world, peps(candidates="all"), {"peps/pep-0008.rst": rst("Style"), **four})
    assert findings(world, clone) == []
    write(clone, {"peps/notes.rst": rst("Notes")})
    assert located(findings(world, clone)) == [("E-ENTRY-UNREGISTERED", "peps/notes.rst")]


def test_a_name_of_another_numbering_is_withheld_from_the_adoption_of_the_folder(world):
    # refs: AC-draft-198223-2
    _, clone = landed(world, peps(candidates="all"), {"peps/pep-0008.rst": rst("Style")})
    write(clone, {"peps/eip-1.rst": rst("Another"), "peps/notes.rst": rst("Notes")})
    plan = ok(world.tessr(clone, "adopt", "peps", "--plan"), "adopt --plan")
    assert "would adopt PEP-9\tpeps/notes.rst" in plan.out, plan.out
    assert "withheld\tpeps/eip-1.rst\t(the name states EIP-1" in plan.out, plan.out


def test_a_document_renamed_out_of_its_template_is_sent_back_to_a_name_of_its_suffix(world, both):
    # refs: AC-draft-198223-2
    _, clone = both
    world.git(clone, "mv", "peps/pep-0008.rst", "peps/style.rst")
    [error] = findings(world, clone)
    assert (error["code"], error["location"]) == ("E-ENTRY-NAME", "peps/style.rst"), error
    assert "peps/pep-0008.rst" in error["next"] and ".md" not in error["message"] + error["next"], error


def test_the_rename_offered_to_a_misnamed_file_ends_as_the_template_does(world, both):
    # refs: AC-draft-198223-2
    _, clone = both
    write(clone, {"peps/sub/pep-0009.rst": rst("Nine")})
    refused = world.tessr(clone, "adopt", "peps/sub/pep-0009.rst")
    assert refused.code == 1 and "error[E-ADOPT-OUTSIDE]" in refused.err, refused.err
    assert "pep-{n:04}.rst" in refused.err and ".md" not in refused.err, refused.err


def test_a_move_of_an_unchanged_document_is_followed_and_a_removal_is_unbound(world):
    # refs: AC-draft-198223-2
    _, clone = landed(world, peps("pep-{n:04}-{title}.rst"), {"peps/pep-0008-style.rst": rst("Style", "\nBody.\n")})
    world.git(clone, "mv", "peps/pep-0008-style.rst", "peps/pep-0008-guide.rst")
    assert findings(world, clone) == []
    assert brief(world, clone, "PEP-8")["node"]["path"] == "peps/pep-0008-guide.rst"
    world.git(clone, "reset", "-q", "--hard")
    world.git(clone, "rm", "-q", "peps/pep-0008-style.rst")
    assert located(findings(world, clone)) == [("E-ENTRY-UNBOUND", "peps/pep-0008-style.rst")]


@pytest.mark.parametrize("plan", [("--plan",), ()])
def test_a_move_to_a_template_of_another_suffix_is_refused_and_writes_nothing(world, both, plan):
    # refs: AC-draft-198223-2
    _, clone = both
    refused = world.tessr(clone, "registry", "move", "jep", "--template", "{n}/README.md", *plan)
    assert refused.code == 1 and "converts no document" in refused.err, refused.out + refused.err
    assert status_lines(world, clone) == ""


@pytest.mark.parametrize("key, source, target", [("peps", MD, "pep-{n:04}.rst"), ("peps", "pep-{n:04}.rst", MD),
                                                 ("peps", MD, "pep-{n:04}.adoc")])
def test_a_change_of_suffix_is_refused_whichever_way_it_goes(world, key, source, target):
    # refs: AC-draft-198223-2
    path = "peps/" + source.replace("{n:04}", "0008")
    _, clone = landed(world, peps(source), {path: "# Style\n"})
    refused = world.tessr(clone, "registry", "move", key, "--template", target)
    assert refused.code == 1 and "converts no document" in refused.err, refused.out + refused.err
    assert status_lines(world, clone) == "" and (clone / path).exists()


def test_a_move_inside_the_format_keeps_every_number(world, both):
    # refs: AC-draft-198223-2
    _, clone = both
    ok(world.tessr(clone, "registry", "move", "jep", "--template", "{n}/doc.adoc"), "move")
    assert (clone / "jep/200/doc.adoc").read_text("utf-8") == JEPS["jep/200/README.adoc"]
    assert findings(world, clone) == []
    land(world, clone)
    assert titles(world, clone, "jep").keys() == {"JEP-1", "JEP-200"}


def test_a_file_of_another_suffix_is_no_candidate(world, both):
    # refs: AC-draft-198223-2
    _, clone = both
    write(clone, {"peps/pep-0008.md": "# Eight\n", "peps/pep-0010.adoc": "= Ten\n"})
    assert findings(world, clone) == []
    refused = world.tessr(clone, "adopt", "peps/pep-0010.adoc")
    assert refused.code == 1 and "error[E-ADOPT-OUTSIDE]" in refused.err, refused.err


def test_a_file_registry_and_a_declaring_file_stay_markdown(world):
    # refs: AC-draft-198223-5
    remote = world.seeded_remote(HEAD + peps(), {"peps/pep-0001.rst": rst("One")})
    clone = world.clone(remote, "clone")
    rows = ('\n[registries.jobs]\nprefix = "JOB"\ntitle = "Jobs"\ncounter_start = 1\n\n[registries.jobs.storage]\n'
            'kind = "file"\npath = "docs/jobs{}"\n\n[registries.jobs.rows]\non = "heading"\nlevel = 2\n')
    names = ('\n[global]\nfiles = ["docs/names{}"]\nprefix = "WORD"\ntitle = "Names"\n\n[global.rows]\non = "table"\n'
             'column = "Name"\n')
    write_lf(clone / "peps/pep-0001.rst", rst("One"))
    for table, where in ((rows, "registries.jobs"), (names, "global")):
        for ending in (".rst", ".adoc"):
            world.write_config(clone, HEAD + peps() + table.format(ending))
            refused = world.tessr(clone, "setup", "validate", "--worktree")
            assert refused.code == 1 and "error[E-CONFIG-SEMANTIC]" in refused.err and where in refused.err, \
                f"{where} in {ending}:\n{refused.out}{refused.err}"
