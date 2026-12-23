"""`tessr setup declare` and `tessr init` over a folder of `.rst` or `.adoc` files: the template they draft, what they
print of the limit, and the role they propose on counted evidence. The folder is python/peps', cut."""

from __future__ import annotations

import re

import pytest

from support.formats import land, rst, write
from support.view import ok

LIMIT = "read as text: titles and ids; no section, link or literal block"
PEPS = {f"peps/pep-{n:04}.rst": rst(f"Title {n}") for n in (1, 8)}
DECLARE = ("setup", "declare", "peps", "--prefix", "PEP")


def repository(world, files: dict[str, str]):
    """A clone of a remote whose `main` holds `files` and no configuration."""
    remote = world.bare()
    seed = world.repo("seed")
    write(seed, files)
    world.commit_all(seed, "documents")
    world.git(seed, "remote", "add", "origin", str(remote))
    world.git(seed, "push", "-q", "origin", "main")
    return world.clone(remote, "clone")


def configuration(clone) -> str:
    return (clone / ".tessera/registries.toml").read_text("utf-8")


def test_declare_drafts_the_template_of_the_format_and_prints_its_limit(world):
    # refs: AC-draft-198223-2, AC-draft-198223-5
    clone = repository(world, {**PEPS, "peps/notes.rst": rst("Notes"), "peps/README.rst": rst("Readme")})
    done = ok(world.tessr(clone, *DECLARE, "--candidates", "named"), "declare")
    lines = [line.strip() for line in done.out.splitlines()]
    assert 'file_name = "pep-{n:04}.rst"\n' in configuration(clone), done.out
    assert "2 numbered, PEP-1 to PEP-8" in lines and LIMIT in lines, done.out


def test_without_candidates_the_unnumbered_file_is_listed_and_refused_once_landed(world):
    # refs: AC-draft-198223-2
    clone = repository(world, {**PEPS, "peps/notes.rst": rst("Notes"), "peps/README.rst": rst("Readme")})
    done = ok(world.tessr(clone, *DECLARE), "declare")
    listed = [line for line in done.out.splitlines() if "not numbered" in line and "peps/notes.rst" in line]
    assert len(listed) == 1 and "README" not in listed[0], done.out
    land(world, clone, "declare")
    ok(world.tessr(clone, "init"), "init")
    checked = world.tessr(clone, "check", "--tree", "default")
    assert re.findall(r"error\[(E-[A-Z-]+)\]: (\S+):", checked.err) == [("E-ENTRY-UNREGISTERED", "peps/notes.rst")], \
        checked.err


def test_the_next_that_declare_prints_leads_to_the_adopted_documents(world):
    # refs: AC-draft-198223-2
    clone = repository(world, PEPS)
    ok(world.tessr(clone, *DECLARE, "--candidates", "named"), "declare")
    land(world, clone, "the next: of declare, its commit and its push")
    done = ok(world.tessr(clone, "init"), "init, which ends the next:")
    assert "adopted 2 in peps" in done.out, done.out
    checked = world.tessr(clone, "check")
    assert (checked.code, checked.err) == (0, ""), checked.err


@pytest.mark.parametrize("files, ending, others", [
    ({"0001-t.rst": rst("T"), "0002-u.rst": rst("U")}, "rst", None),
    ({"0001-t.adoc": "= T\n", "0002-u.adoc": "= U\n"}, "adoc", None),
    ({"0001-t.md": "# T\n", "0002-u.md": "# U\n", "0003-v.rst": rst("V"), "0004-w.rst": rst("W"),
      "0005-x.rst": rst("X")}, "rst", ("2", ".md")),
    ({"0001-t.md": "# T\n", "0002-u.md": "# U\n", "0003-v.rst": rst("V"), "0004-w.rst": rst("W")}, "md", ("2", ".rst")),
    ({"0001-t.md": "# T\n", "0002-u.adoc": "= U\n", "0003-v.adoc": "= V\n"}, "adoc", ("1", ".md")),
], ids=["rst", "adoc", "more rst", "equal", "more adoc"])
def test_init_drafts_a_recognised_folder_in_the_format_of_more_numbered_files(world, files, ending, others):
    # refs: AC-draft-198223-2
    clone = repository(world, {f"docs/adr/{name}": text for name, text in files.items()})
    for argv in (("init", "--plan"), ("setup", "declare", "docs/adr", "--plan")):
        plan = ok(world.tessr(clone, *argv), " ".join(argv)).out
        assert re.findall(r'file_name = "(.+)"', plan) == [f"{{n:04}}-{{title}}.{ending}"], plan
        if others:
            count, suffix = others
            assert any(re.search(rf"(?<!\w){count}(?!\w)", line) and re.search(rf"{re.escape(suffix)}(?!\w)", line)
                       for line in plan.splitlines() if "file_name" not in line), f"no line names {others}:\n{plan}"


def test_init_offers_a_folder_of_no_known_name_as_it_offers_a_markdown_one(world):
    # refs: AC-draft-198223-2
    clone = repository(world, PEPS)
    plan = ok(world.tessr(clone, "init", "--plan"), "init --plan").out
    assert "peps holds 2 numbered documents: tessr setup declare peps --key peps --prefix PEP" in plan, plan
    assert 'file_name = "pep-{n:04}.rst"' in plan, plan


def roles(*numbers: object, role: str = "pep") -> str:
    return "".join(f"See :{role}:`{number}`.\n" for number in numbers)


THREE = {f"peps/pep-{n:04}.rst": rst(f"Title {n}") for n in (1, 8, 484)}


def declared(world, text: str) -> tuple[str, str]:
    clone = repository(world, {**THREE, "docs/a.rst": text})
    done = ok(world.tessr(clone, *DECLARE), "declare")
    return configuration(clone), done.out


@pytest.mark.parametrize("text, times", [
    (roles(1, 8, 484), 3), (roles(1, 8, 484, 8, 0), 4),
    (roles(1, 8) + roles(484, role="PEP") + roles(2119, 822, 3986, role="rfc"), 3)], ids=["three", "a zero", "rfc"])
def test_a_role_whose_every_number_is_an_entry_is_drafted(world, text, times):
    # refs: AC-draft-198223-7
    written, said = declared(world, text)
    assert 'cite_roles = ["pep"]\n' in written, written
    assert f"ids: also cited by the role :pep:, {times} times for 3 numbers, each an Entry" in \
        [line.strip() for line in said.splitlines()], said


@pytest.mark.parametrize("text, times, numbers, absent", [
    (roles(1, 8, 484, 9999), 4, 4, 1), (roles(1, 8, 8), 3, 2, 0)], ids=["one names no Entry", "two numbers"])
def test_a_role_without_that_evidence_is_counted_and_not_drafted(world, text, times, numbers, absent):
    # refs: AC-draft-198223-7
    written, said = declared(world, text)
    assert "cite_roles" not in written, written
    lines = [line for line in said.splitlines() if ":pep:" in line]
    assert len(lines) == 1, said
    counts = [int(number) for number in re.findall(r"\d+", lines[0])]
    assert times in counts and numbers in counts and (absent in counts or not absent), lines[0]


def test_a_role_of_another_name_is_never_counted(world):
    # refs: AC-draft-198223-7
    written, said = declared(world, roles(1, 8, 484, role="rfc"))
    assert 'file_name = "pep-{n:04}.rst"' in written and "cite_roles" not in written, written
    assert ":rfc:" not in said, said
