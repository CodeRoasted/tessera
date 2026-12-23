"""AC-318's derivations (ADR-26.2.19): the key, title and suggested prefix a folder takes from its name, the folders no
registry may be declared at, and the command a refusal names. Pure functions of a path, read here without a
repository."""

from __future__ import annotations

import pytest

from tessr.config.declare import (Folder, command, declaring_next, derived_key, derived_title, discover, home,
                                  move_command, numbered_names, recognised, rerun, root_prefix, root_records, root_registry,
                                  scope_of_url, second_numbering,
                                  suggested_prefix, title_prefix, title_problem, typed, undeclarable)
from tessr.config.detect import propose
from tessr.config.config import make_registry
from tessr.foundation.slug import DEFAULT_POLICY


@pytest.mark.parametrize(("folder", "key"), [
    ("docs/specs", "specs"),
    ("docs/Design Notes", "design-notes"),
    ("docs/__API__ v2", "api-v2"),
    ("docs/Ünïcode-RFCs", "n-code-rfcs"),
    ("docs/" + "a" * 40, "a" * 32),
    ("docs/" + "a" * 31 + "-b", "a" * 31 + "-"),
    ("docs/2024", None),
    ("docs/---", None),
])
def test_ac318_the_key_is_the_last_component_lowercased_each_other_run_one_dash_trimmed_and_cut_to_32(folder, key):
    assert derived_key(folder) == key


@pytest.mark.parametrize(("key", "title", "prefix"), [
    ("specs", "Specs", "SPECS"),
    ("design-notes", "Design notes", "DESIGNNO"),
    ("api-v2", "Api v2", "APIV2"),
])
def test_ac318_the_title_and_the_suggested_prefix_derive_from_the_key(key, title, prefix):
    assert (derived_title(key), suggested_prefix(key)) == (title, prefix)


@pytest.mark.parametrize(("folder", "named"), [
    ("docs/rulings", ("rulings", "RUL", "Rulings")),
    ("technical_docs/rulings", ("rulings", "RUL", "Rulings")),
    ("adr", ("adr", "ADR", "Architecture decision records")),
    ("technical_docs/ADR", ("adr", "ADR", "Architecture decision records")),
    ("docs/design", ("design-notes", "DN", "Design notes")),
    ("technical_docs/design_notes", ("design-notes", "DN", "Design notes")),
    ("x/Design Notes", ("design-notes", "DN", "Design notes")),
    ("a/decisions", ("decisions", "DEC", "Decisions")),
    ("a/acceptance", ("acceptance", "AC", "Acceptance criteria")),
    ("a/roadmap", ("roadmap", "RM", "Roadmap items")),
    ("a/wip", ("wip", "WIP", "Work in progress")),
    ("docs/specs", None),
    ("adr/old", None),
    ("docs/adrs", None),
])
def test_ac299_a_folder_is_recognised_by_its_last_component(folder, named):
    assert recognised(folder) == named


DOCS_REPO = ["technical_docs/adr/001-a.md", "technical_docs/adr/002-b.md", "technical_docs/adr/README.md",
             "technical_docs/design_notes/DN-021-c.md", "technical_docs/design_notes/DN-102-d.md",
             "technical_docs/change_requests/CR-1-a.md", "technical_docs/change_requests/CR-2-b.md",
             "technical_docs/studies/001-a.md", "technical_docs/studies/002-b.md", "technical_docs/one/001-a.md",
             ".claude/notes/DN-1-x.md", ".claude/notes/DN-2-y.md", "docs/.old/001-a.md", "docs/.old/002-b.md",
             "docs/.001-a.md", "README.md", "guide/intro.md", "guide/image.png", "mixed/CR-1-a.md",
             "mixed/001-b.md", "two/CR-1-a.md", "two/DN-2-b.md", "dated/2024-01-05-audit.md"]


def test_ac299_discovery_finds_every_folder_of_documents_with_its_numbered_files_in_byte_order():
    adr = ("adr", "ADR", "Architecture decision records")
    notes = ("design-notes", "DN", "Design notes")
    assert discover(DOCS_REPO) == [
        Folder("dated", 1, 0, None, None, ("2024-01-05-audit.md",)),
        Folder("guide", 1, 0, None, None, ("intro.md",)),
        Folder("mixed", 2, 2, None, None, ("001-b.md", "CR-1-a.md")),
        Folder("technical_docs/adr", 3, 2, None, adr, ("001-a.md", "002-b.md", "README.md")),
        Folder("technical_docs/change_requests", 2, 2, "CR", None, ("CR-1-a.md", "CR-2-b.md")),
        Folder("technical_docs/design_notes", 2, 2, "DN", notes, ("DN-021-c.md", "DN-102-d.md")),
        Folder("technical_docs/one", 1, 1, None, None, ("001-a.md",)),
        Folder("technical_docs/studies", 2, 2, None, None, ("001-a.md", "002-b.md")),
        Folder("two", 2, 2, None, None, ("CR-1-a.md", "DN-2-b.md")),
    ]


def test_ac299_a_folder_is_reported_when_two_files_or_more_are_numbered_and_it_is_not_recognised():
    reported = [folder.path for folder in discover(DOCS_REPO) if folder.reported]
    assert reported == ["mixed", "technical_docs/change_requests", "technical_docs/studies", "two"]
    assert discover([]) == [] and discover(["README.md", "docs/a.txt"]) == []


ROOT_RECORDS = ["adr-001-use-adrs.md", "adr-002-configuration.md", "adr-017-simplify.md", "README.md", "LICENSE.txt",
                "docs/guide.md", ".github/adr-1-x.md"]
"""A repository whose decision records are at its root, named as adr-tools' lowercase form names them."""


def test_ac299_a_name_led_by_a_lowercase_prefix_states_that_prefix_in_capitals():
    assert discover([f"records/{name}" for name in ROOT_RECORDS[:4]]) == [
        Folder("records", 4, 3, "ADR", None, ("README.md", *ROOT_RECORDS[:3]))]
    assert discover(["notes/rfc-1-a.md", "notes/RFC-2-b.md"])[0].prefix == "RFC"


def test_ac299_numbered_records_at_the_root_are_found_and_never_a_folder_of_documents():
    assert [folder.path for folder in discover(ROOT_RECORDS)] == ["docs"]
    found = root_records(ROOT_RECORDS)
    assert found == [Folder("", 4, 3, "ADR", None, ("README.md", *ROOT_RECORDS[:3]))], found
    assert numbered_names(found[0]) == ROOT_RECORDS[:3]
    assert root_records(["adr-001-use-adrs.md", "README.md", "docs/adr-002-b.md"]) == []
    assert root_records(["README.md", "CHANGELOG.md"]) == []


def test_ac465_the_records_at_the_root_are_grouped_by_the_prefix_their_names_state():
    names = ["adr-001-a.md", "rfc-001-c.md", "0001-x.md", "adr-002-b.md"]
    assert [(found.prefix, found.numbered) for found in root_records(names)] == [("ADR", 2), ("RFC", 1), (None, 1)]
    assert root_prefix(ROOT_RECORDS) == "ADR" and root_prefix(names) is None and root_prefix(["README.md"]) is None
    assert root_registry("ADR") == ("adr", "Architecture decision records")
    assert root_registry("RFC") == ("rfc", "Rfc")


@pytest.mark.parametrize(("prefix", "homed"), [
    ("ADR", ("docs/adr", None)), ("DN", ("docs/design-notes", None)), ("RUL", ("docs/rulings", None)),
    ("AC", ("docs/acceptance", None)), ("RFC", ("docs/rfc", "rfc")), ("9X", None), (None, None)])
def test_ac299_records_at_the_root_go_to_the_docs_folder_their_prefix_is_recognised_at(prefix, homed):
    assert home(prefix) == homed


def test_ac299_the_move_of_the_records_at_the_root_names_each_file_then_the_declaration():
    assert move_command(root_records(ROOT_RECORDS)[0], True) == (
        "mkdir -p docs/adr && git mv adr-001-use-adrs.md adr-002-configuration.md adr-017-simplify.md docs/adr/ && "
        "tessr setup declare docs/adr")
    assert move_command(root_records(["rfc-1-a b.md", "rfc-2-b.md"])[0], False) == (
        'mkdir -p docs/rfc && mv "rfc-1-a b.md" rfc-2-b.md docs/rfc/ && tessr setup declare docs/rfc --key rfc '
        "--prefix RFC")
    assert move_command(root_records(["0001-a.md", "0002-b.md"])[0], True) == (
        "choose the folder and the prefix of these records: mkdir -p <folder> && git mv 0001-a.md 0002-b.md <folder>/ "
        "&& tessr setup declare <folder> --prefix <PREFIX>")


def test_ac45_a_lowercase_prefix_is_proposed_as_a_literal_of_the_template():
    """UGD-2's candidates 7 to 10: the prefix in lowercase, written in the template, so `adr-001-use-adrs.md` is
    ADR-1 under `adr-{n:03}-{title}.md`; a name in capitals keeps `{PREFIX}`."""
    registry = make_registry("adr", "ADR", "Decisions", 1, "docs/adr", None, DEFAULT_POLICY)
    paths = [f"docs/adr/{name}" for name in ROOT_RECORDS[:4]]
    proposal = propose(registry, paths)
    assert proposal.file_name == "adr-{n:03}-{title}.md", proposal
    assert [outcome.number for _, outcome in proposal.rows] == [1, 2, 17, None], proposal.rows
    assert propose(registry, ["docs/adr/adr-1.md", "docs/adr/adr-2.md"]).file_name == "adr-{n}.md"
    assert propose(registry, ["docs/adr/ADR-001-a.md", "docs/adr/ADR-002-b.md"]).file_name == \
        "{PREFIX}-{n:03}-{title}.md"


@pytest.mark.parametrize(("title", "prefix"), [
    ("DN-41 — A", "DN"),
    ("DN-041 – A", "DN"),
    ("DN-41: A", "DN"),
    ("DN-41. A", "DN"),
    ("DN-41 - A", "DN"),
    ("DN-41 A", "DN"),
    ("DN-41", "DN"),
    ("DN2-7 — x", "DN2"),
    ("ABCDEFGH-1 — x", "ABCDEFGH"),
    ("ABCDEFGHI-1 — x", None),
    ("DN-41x", None),
    ("DN-41—A", None),
    ("adr-41 — A", None),
    ("Old 41 — A", None),
    ("41 — A", None),
    ("DN — A", None),
    ("DN-: A", None),
    ("", None),
    ("DN 0001: Use Postgres", "DN"),
    ("DN-0042 — Cache", "DN"),
    ("DN 7", "DN"),
    ("DN-0041 A", "DN"),
    ("DN 41 – A", "DN"),
    ("DN 41 - A", "DN"),
    ("DN 41.2 A", "DN"),
    ("  DN 7 ", "DN"),
    ("DN 41—A", None),
    ("DN  7", None),
    ("DN 7x", None),
    ("DN -7", None),
    ("Dn 41: A", None),
    ("Dn 1", None),
    ("DNs 1", None),
    ("The DN 41 review", None),
])
def test_ac299_the_id_lead_of_a_root_title_states_its_prefix(title, prefix):
    """ADR-26.2.21's title forms, to the letter: the trimmed text begins with P exactly, in its case, then `-` or one
    space, digits padded or not, then the end or one of `:`, ` —`, ` –`, ` -`, `.` or a space."""
    assert title_prefix(title) == prefix, f"{title!r} states {title_prefix(title)!r}, expected {prefix!r}"


@pytest.mark.parametrize(("titles", "numbered_twice"), [
    ([("041-a.md", "DN-41 — A"), ("042-b.md", "DN-42 — B")], "DN"),
    ([("041-a.md", "DN-41 — A"), ("042-b.md", "Old 42 — B"), ("notes.md", None)], "DN"),
    ([("041-a.md", "Old 41 — A"), ("042-b.md", "Old 42 — B")], None),
    ([("041-a.md", "DN-41 — A"), ("042-b.md", "REC-42 — B")], None),
    ([("041-a.md", "DN-41 — A"), ("notes.md", "RFC-1 — B")], None),
    ([("041-a.md", "Old 41 — A"), ("notes.md", "DN-1 — B")], None),
    ([("041-a.md", "SPEC-41 — A"), ("042-b.md", "SPEC-42 — B")], None),
    ([("0001-a.md", "DN 0001: A"), ("0018-b.md", "DN 0018 — B")], "DN"),
    ([("0001-a.md", "DN-0001 A"), ("0002-b.md", "Dn 2: B")], "DN"),
    ([("0001-a.md", "Dn 0001: A"), ("0002-b.md", "The DN 2 review")], None),
    ([], None),
])
def test_ac299_a_folder_numbers_a_drafted_prefix_a_second_time_when_its_titles_state_it_and_no_other(
        titles, numbered_twice):
    assert second_numbering(titles, ["DN", "REC"]) == numbered_twice


@pytest.mark.parametrize(("folder", "why"), [
    ("", None),
    (".git", "under .git"),
    (".git/hooks", "under .git"),
    (".tessera", "under .tessera"),
    ("..", "outside the working tree"),
    ("../elsewhere", "outside the working tree"),
    ("docs/a\tb", "a path holding a tab or a line break"),
    ("docs/a\nb", "a path holding a tab or a line break"),
    ("docs/specs", None),
    ("docs/.tessera", None),
])
def test_ac318_ac465_a_registry_is_declared_at_the_root_and_never_outside_or_under_git_or_tessera(folder, why):
    assert undeclarable(folder) == why


def test_ac318_the_command_names_each_part_quoting_an_operand_the_shell_would_split():
    assert command("docs/specs", "specs", "SPEC") == "tessr setup declare docs/specs --key specs --prefix SPEC"
    assert command("docs/my specs", None, None, "My specs") == \
        'tessr setup declare "docs/my specs" --key <key> --prefix <PREFIX> --title "My specs"'


def test_ac318_a_refusal_that_met_a_folder_names_its_declaration():
    assert declaring_next("docs/rulings") == "tessr setup declare docs/rulings"
    assert declaring_next("docs/specs") == ("declare the registry first, its key permanent and its prefix taken for good "
                                            "once its ledger exists: tessr setup declare docs/specs --key specs "
                                            "--prefix SPECS")
    assert declaring_next("docs/2024") == ("declare the registry first, its key permanent and its prefix taken for good "
                                           "once its ledger exists: tessr setup declare docs/2024 --key <key> "
                                           "--prefix <PREFIX>")


def test_ac318_a_command_run_again_names_the_options_given_and_none_other():
    assert rerun("docs/specs", None, "SPEC", None) == "tessr setup declare docs/specs --prefix SPEC"
    assert rerun("docs/specs", "specs", "SPEC", "My specs") == \
        'tessr setup declare docs/specs --key specs --prefix SPEC --title "My specs"'


def test_ac318_a_command_run_again_leaves_an_option_given_that_is_taken_to_choose():
    assert rerun("docs/specs", "adr", "SPEC", None, key_taken=True) == \
        "tessr setup declare docs/specs --key <key> --prefix SPEC"
    assert rerun("docs/specs", "specs", "ADR", "T", prefix_taken=True) == \
        "tessr setup declare docs/specs --key specs --prefix <PREFIX> --title T"
    assert rerun("docs/specs", None, None, None, key_taken=True, prefix_taken=True) == "tessr setup declare docs/specs"


@pytest.mark.parametrize("url", ["git@host:Org/My_Repo.git", "https://host/org/my-repo", "/srv/git/My_Repo.git/",
                                 "C:\\Users\\me\\remotes\\My_Repo.git", "C:/Users/me/remotes/my-repo",
                                 "\\\\server\\share\\My_Repo.git\\"])
def test_ac423_the_scope_is_the_urls_last_path_segment_a_windows_paths_included(url):
    """A remote a Windows clone names by its path separates its segments with a backslash: its last one is the scope,
    as a URL's or a POSIX path's is."""
    assert scope_of_url(url) == "my-repo"


def test_ac513_the_command_as_typed_keeps_each_answer_and_each_record_in_the_order_given():
    """ADR-26.2.19: a `next:` naming `tessr setup declare` as typed keeps `--debt`, `--history`, `--exclude`, `--fix`
    and `--record`, each operand quoted, so it declares what the command declared."""
    given = {"debt": ["docs/a", "docs/b"], "history": ["docs/notes/old *.md"], "exclude": [], "fix": ["docs/c"]}
    assert typed("tessr setup declare docs/notes --prefix NOTE", given, ["docs/notes/NOTE-2.md"]) == (
        "tessr setup declare docs/notes --prefix NOTE --debt docs/a --debt docs/b --history \"docs/notes/old *.md\" "
        "--fix docs/c --record docs/notes/NOTE-2.md")
    assert typed("tessr setup declare docs/notes", {}, []) == "tessr setup declare docs/notes"


def test_a_title_of_80_characters_is_taken_and_one_of_81_is_not():
    # refs: UGD-15.7
    assert title_problem("x" * 80) is None and title_problem("x" * 81) is not None
