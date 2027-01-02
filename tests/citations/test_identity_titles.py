"""A Citation means a title (ADR-6.2, AC-54 to AC-57, AC-280): what git, the Moves file and the commands bring to the rule.
Which section a page's next version holds, and which answer counts, is on every small input in
`test_identity_title_every_case.py`; a scene is here for the wiring alone."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from support.keptmeaning import land
from support.landedrepo import DECISIONS, FIRST, MOVES, document, write
from support.lsp import Session
from support.rewritten import DEC_1, UNHOOKED, desk
from support.world import local_repo_with, run_bounded, write_lf

NOTES = "notes.md"
NUMBERED = 'schema = 15\n\n[project]\nname = "titles"\n\n' + DECISIONS
PLAIN = NUMBERED.partition("[registries.dec.document]")[0]
"""The same Registry in the Default form."""


def findings(world, repo: Path, tree: str = "HEAD") -> dict[str, dict]:
    """Each finding of `check` by the Address it is of; one for each, since every line of the notes cites one."""
    judged = world.tessr(repo, "check", "--tree", tree, "--json")
    assert judged.code in (0, 1) and "error" not in judged.json(), judged.out + judged.err
    listed = judged.json().get("errors", [])
    found = {error["message"].split(" ", 1)[0]: error for error in listed}
    assert len(found) == len(listed), listed
    return found


def codes(world, repo: Path, tree: str = "HEAD") -> dict[str, str]:
    return {address: error["code"] for address, error in findings(world, repo, tree).items()}


def cited(world, text: str, *addresses: str, registries: str = NUMBERED) -> Path:
    """One document, then a commit that cites each of `addresses` on a line of its own, `check` silent."""
    repo = local_repo_with(world, {FIRST: text}, registries, adopt=("docs/dec",))
    write_lf(repo / NOTES, "".join(f"Line {n} is for {address}.\n\n" for n, address in enumerate(addresses, 1)))
    world.commit_all(repo, "cite")
    assert codes(world, repo) == {}
    return repo


def changed(world, repo: Path, text: str, message: str = "change the page") -> str:
    write_lf(repo / FIRST, text)
    return world.commit_all(repo, message)


def confirm(world, repo: Path, address: str) -> list[str]:
    """The lines of the Moves file once `address` is confirmed."""
    done = world.tessr(repo, "fix", "confirm", address)
    assert done.code == 0, done.out + done.err
    return (repo / MOVES).read_text("utf-8").splitlines()


def anchored(*sections: tuple[str, str, str]) -> str:
    """A document whose sections keep their Addresses: each `(title, Anchor, body)`."""
    return "# First\n" + "".join(f"\n## {title} {{#{anchor}}}\n\n{body}\n" for title, anchor, body in sections)


ONE, TWO, THREE = (("One", "Text one."), ("Two", "Text two."), ("Three", "Text three."))


@pytest.mark.parametrize("tree", ["staged", "HEAD"])
def test_a_new_title_is_asked_and_one_answer_ends_it(world, tree):
    # refs: AC-54, AC-57
    """The text is kept, and the title is new. The text alone changed asks nothing."""
    repo = cited(world, document(ONE, TWO), "DEC-1.1", "DEC-1.2")
    changed(world, repo, document(("One", "Another text."), TWO), "the text alone")
    assert codes(world, repo) == {}
    write_lf(repo / FIRST, document(("Naming", "Another text."), TWO))
    world.git(repo, "add", "-A")
    if tree == "HEAD":
        world.commit_all(repo, "the title alone")
    found = findings(world, repo, tree)
    assert {address: error["code"] for address, error in found.items()} == {"DEC-1.1": "E-CITE-IDENTITY"}
    error = found["DEC-1.1"]
    assert 'cites "One"' in error["message"] and '"Naming"' in error["message"], error
    assert all(way in error["next"] for way in ("tessr fix renumber", "tessr fix confirm", "take this citation out")), error

    def held() -> tuple:
        return (repo / ".git/index").read_bytes(), world.git(repo, "for-each-ref"), (repo / MOVES).exists()
    before = held()
    plan = world.tessr(repo, "fix", "confirm", "DEC-1.1", "--plan")
    assert plan.code == 0 and held() == before, plan.out + plan.err
    [line] = confirm(world, repo, "DEC-1.1")
    assert re.fullmatch(r"confirm\tDEC-1\.1\tOne\tNaming\t[0-9a-f]{40}", line), line
    assert f"would append to {MOVES}: {line}" in plan.out.splitlines()
    assert held()[:2] == before[:2], "an answer moves no ref and stages nothing"
    assert codes(world, repo, "worktree") == {}


def test_a_section_that_moved_is_followed_by_its_title_whatever_became_of_its_text(world):
    # refs: AC-55
    repo = cited(world, document(ONE, TWO), "DEC-1.1", "DEC-1.2")
    changed(world, repo, document(("New", "New text."), ("One", "Another text."), TWO))
    assert codes(world, repo) == {"DEC-1.1": "E-CITE-STALE", "DEC-1.2": "E-CITE-STALE"}
    done = world.tessr(repo, "fix")
    assert done.code == 0, done.out + done.err
    assert (repo / NOTES).read_text("utf-8") == "Line 1 is for DEC-1.2.\n\nLine 2 is for DEC-1.3.\n\n"
    assert codes(world, repo, "worktree") == {}


def test_the_index_is_a_step_between_the_last_commit_and_the_working_tree(world):
    # refs: AC-55, AC-56
    """The index edits the cited section, the working tree adds a namesake: each step tells. As one step, they do not."""
    repo = cited(world, document(ONE, TWO), "DEC-1.1")
    write(repo, {FIRST: document(("One", "Edited."), TWO)})
    world.git(repo, "add", FIRST)
    write(repo, {FIRST: document(("One", "Edited."), TWO, ("One", "Of another."))})
    assert codes(world, repo, "worktree") == {}
    world.git(repo, "add", FIRST)
    assert codes(world, repo, "staged") == {"DEC-1.1": "E-CITE-IDENTITY"}


def test_a_label_is_no_part_of_a_title_and_a_number_without_its_mark_is(world):
    # refs: AC-55
    """In the Default form, each number grows by one and each text changes."""
    def page(one: int, text: str) -> str:
        titles = (f"{one}. Errors", f"{one}.1. Scope", f"{one}) Names", f"{one} ways to fail")
        return "# First\n" + "".join(f"\n## {title}\n\n{text} {n}.\n" for n, title in enumerate(titles))
    addresses = ("DEC-1.2-errors", "DEC-1.2-1-scope", "DEC-1.2-names", "DEC-1.2-ways-to-fail")
    repo = cited(world, page(2, "Text"), *addresses, registries=PLAIN)
    changed(world, repo, page(3, "Another text"))
    found = findings(world, repo)
    assert {address: error["code"] for address, error in found.items()} == {
        **dict.fromkeys(addresses[:3], "E-CITE-STALE"), addresses[3]: "E-CITE-IDENTITY"}
    assert [found[address]["expected"] for address in addresses[:3]] == ["DEC-1.3-errors", "DEC-1.3-1-scope", "DEC-1.3-names"]


def test_a_title_that_the_page_holds_twice_is_asked_until_the_other_section_has_another(world):
    # refs: AC-56
    first, second = ("Overview", "Text one."), ("Overview", "Text two.")
    repo = cited(world, document(first, second, THREE), "DEC-1.1")
    changed(world, repo, document(first, second, ("Three", "Another text.")), "another section")
    assert codes(world, repo) == {}
    edited = ("Overview", "Another text.")
    changed(world, repo, document(edited, second, THREE), "the text of the first")
    found = findings(world, repo)
    assert {address: error["code"] for address, error in found.items()} == {"DEC-1.1": "E-CITE-IDENTITY"}
    way = found["DEC-1.1"]["next"]
    assert "DEC-1.2" in way and way.index("another title") < way.index("tessr fix confirm"), way
    refused = world.tessr(repo, "fix", "confirm", "DEC-1.1", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-CONFIRM-STATE", refused.out
    assert refused.json()["error"]["next"] == "give DEC-1.2 another title, then: tessr fix confirm DEC-1.1"
    assert not (repo / MOVES).exists()
    write_lf(repo / FIRST, document(edited, ("Scope", "Text two."), THREE))
    confirm(world, repo, "DEC-1.1")
    assert codes(world, repo, "worktree") == {}


def test_two_retitles_take_one_answer(world):
    # refs: AC-57
    repo = cited(world, document(ONE, TWO), "DEC-1.1")
    for title in ("Uno", "Eins"):
        changed(world, repo, document((title, "Text one."), TWO), title)
    [line] = confirm(world, repo, "DEC-1.1")
    assert line.split("\t")[:4] == ["confirm", "DEC-1.1", "One", "Eins"], line
    assert codes(world, repo, "worktree") == {}


def test_the_same_answer_is_given_again_years_later(world):
    # refs: AC-57
    """The line that the Moves file holds answers its own step; the same question, asked again, takes the same line again,
    and `tessr sync` keeps both."""
    repo = cited(world, anchored(("One", "a", "Text one.")), "DEC-1.a", registries=PLAIN)
    changed(world, repo, anchored(("Uno", "a", "Text one.")), "retitle")
    [line] = confirm(world, repo, "DEC-1.a")
    world.commit_all(repo, "answer")
    changed(world, repo, anchored(("One", "a", "Text one.")), "its old title again")
    assert codes(world, repo) == {"DEC-1.a": "E-CITE-IDENTITY"}
    back = confirm(world, repo, "DEC-1.a")
    world.commit_all(repo, "answer again")
    changed(world, repo, anchored(("Uno", "a", "Text one.")), "the same retitle")
    assert codes(world, repo) == {"DEC-1.a": "E-CITE-IDENTITY"}
    assert confirm(world, repo, "DEC-1.a") == [*back, line]
    world.commit_all(repo, "the same answer")
    done = world.tessr(repo, "sync")
    assert done.code == 0, done.out + done.err
    assert (repo / MOVES).read_text("utf-8").splitlines() == [*back, line]
    assert codes(world, repo, "worktree") == {}


def test_an_answer_whose_line_was_taken_off_is_written_as_often_as_it_was_given(world):
    # refs: AC-57
    """`One` becomes `Uno`, then `One` again, each answered; the commit that makes it `Uno` once more takes the first line off.
    That line answers two changes: the command writes it twice, and nothing is asked after it."""
    repo = cited(world, anchored(("One", "a", "Text one.")), "DEC-1.a", registries=PLAIN)
    for title in ("Uno", "One"):
        changed(world, repo, anchored((title, "a", "Text one.")), title)
        lines = confirm(world, repo, "DEC-1.a")
        world.commit_all(repo, "answered")
    write_lf(repo / MOVES, f"{lines[1]}\n")
    changed(world, repo, anchored(("Uno", "a", "Text one.")), "the same retitle, and a line less")
    assert codes(world, repo) == {"DEC-1.a": "E-CITE-IDENTITY"}
    assert confirm(world, repo, "DEC-1.a") == [lines[1], lines[0], lines[0]]
    assert codes(world, repo, "worktree") == {}


def test_an_answer_holds_where_only_a_link_of_the_title_leads_elsewhere(world):
    # refs: AC-54, AC-57
    def page(title: str, target: str) -> str:
        return document((f"{title} [x](http://{target}.example)", "Text one."), TWO)
    repo = cited(world, page("One", "a"), "DEC-1.1")
    changed(world, repo, page("Scope", "a"))
    confirm(world, repo, "DEC-1.1")
    world.commit_all(repo, "answered")
    assert codes(world, repo) == {}
    changed(world, repo, page("Scope", "b"), "the link alone")
    assert codes(world, repo) == {}


def moved_then(*last: tuple[str, str, str]) -> list[str]:
    """Three versions of a page: `Alpha` at `alpha`, then at `a1`, then `last` in its place."""
    beta = ("Beta", "beta", "Text two.")
    return [anchored(*sections, beta) for sections in ((("Alpha", "alpha", "Text one."),), (("Alpha", "a1", "Text one."),), last)]


@pytest.mark.parametrize("last", [(("Omega", "a1", "Text one."),), ()], ids=["retitled", "taken-out"])
def test_a_break_at_another_address_is_answered_at_the_address_where_the_section_last_stood(world, last):
    # refs: AC-57
    """A line cites the section at its first Address. Where it is retitled, another cites it at the second: one answer is for
    both. Where it is taken out, no line cites the Address that the commands take."""
    addresses = ("DEC-1.alpha", "DEC-1.a1") if last else ("DEC-1.alpha",)
    before, there, after = moved_then(*last)
    repo = cited(world, before, "DEC-1.alpha", registries=PLAIN)
    changed(world, repo, there)
    if last:
        write_lf(repo / NOTES, (repo / NOTES).read_text("utf-8") + "Line 2 is for DEC-1.a1.\n\n")
        world.commit_all(repo, "cite it where it is")
    changed(world, repo, after)
    asked = findings(world, repo)
    assert {address: error["code"] for address, error in asked.items()} == dict.fromkeys(addresses, "E-CITE-IDENTITY")
    for error in asked.values():
        named = re.findall(r"tessr fix (renumber|confirm) --plan ([^\s=;]+)", error["next"])
        assert named == [("renumber", "DEC-1.a1"), *([("confirm", "DEC-1.a1")] if last else [])], error
    refused = world.tessr(repo, "fix", "renumber", "DEC-1.alpha=DEC-1.beta", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-RENUMBER-SOURCE", refused.out
    assert not (repo / MOVES).exists()
    if last:
        assert len(confirm(world, repo, "DEC-1.a1")) == 1
        assert codes(world, repo, "worktree") == {"DEC-1.alpha": "E-CITE-STALE"}
        done = world.tessr(repo, "fix")
        assert done.code == 0, done.out + done.err
        assert (repo / NOTES).read_text("utf-8") == "Line 1 is for DEC-1.a1.\n\nLine 2 is for DEC-1.a1.\n\n"
        assert codes(world, repo, "worktree") == {}
        return
    done = world.tessr(repo, "fix", "renumber", "DEC-1.a1=-")
    assert done.code == 0, done.out + done.err
    assert codes(world, repo, "worktree") == dict.fromkeys(addresses, "E-CITE-DROPPED")
    again = world.tessr(repo, "fix", "renumber", "DEC-1.a1=DEC-1.beta", "--json")
    assert again.code == 1 and again.json()["error"]["code"] == "E-MOVES-CONFLICT", again.out


def test_a_told_check_names_the_address_where_the_section_last_stood(world):
    # refs: AC-57, AC-640
    """`main` moves the cited section and puts another at its Address, which a check told nothing takes for the cited one. Once
    rebased, the branch's next commit retitles and moves the section: the command printed is run as it is, but for the new Address."""
    def page(title: str, at: str) -> str:
        return anchored(("Other", "alpha", "Text three."), (title, at, "Text one."))
    here = desk(world)
    here.land({DEC_1: anchored(("Alpha", "alpha", "Text one."))})
    old = here.topic({NOTES: "It is DEC-1.alpha.\n"})
    here.land({DEC_1: page("Alpha", "a1")})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.commit({DEC_1: page("Omega", "a2")})
    assert here.tessr("check").code == 0, "the premise: told nothing, the line is right"
    [error] = here.tessr("check", "--was", old, "--json").json()["errors"]
    assert error["code"] == "E-CITE-IDENTITY" and 'cites "Alpha"' in error["message"], error
    [argv] = re.findall(r"tessr (fix renumber --was \w+ --plan \S+?=)", error["next"])
    assert argv.endswith(" DEC-1.a1="), error
    for told in (argv, argv.replace(" --plan", "")):
        done = here.tessr(*f"{told}DEC-1.a2".split())
        assert done.code == 0, done.out + done.err
    assert here.read() == "It is DEC-1.a2.\n"
    assert here.tessr("check", "--was", old).code == 0


def test_a_line_left_at_an_older_address_is_answered_by_the_address_where_the_section_is(world):
    # refs: AC-57
    """The section is retitled where it stands. The line that has that Address already is neither written nor named, and the
    command run again changes nothing."""
    before, there, after = moved_then(("Omega", "a1", "Text one."))
    repo = cited(world, before, "DEC-1.alpha", registries=PLAIN)
    changed(world, repo, there)
    write_lf(repo / "later.md", "It is DEC-1.a1.\n")
    world.commit_all(repo, "cite it where it is")
    changed(world, repo, after)
    assert codes(world, repo) == dict.fromkeys(("DEC-1.alpha", "DEC-1.a1"), "E-CITE-IDENTITY")
    done = world.tessr(repo, "fix", "renumber", "DEC-1.a1=DEC-1.a1", "--json")
    assert done.code == 0, done.out + done.err
    assert [(one["path"], one["from"], one["to"]) for one in done.json()["rewrites"]] == [(NOTES, "DEC-1.alpha", "DEC-1.a1")]
    assert "later.md" not in done.out + done.err

    def held() -> list[bytes]:
        return [(repo / path).read_bytes() for path in (NOTES, "later.md", FIRST, MOVES)]
    written = held()
    assert written[:2] == [b"Line 1 is for DEC-1.a1.\n\n", b"It is DEC-1.a1.\n"]
    assert codes(world, repo, "worktree") == {}
    again = world.tessr(repo, "fix", "renumber", "DEC-1.a1=DEC-1.a1", "--json")
    assert (again.code, again.json()["error"]["code"], again.json()["error"]["next"]) == (
        1, "E-CLI-USAGE", "tessr check --tree worktree"), again.out
    assert held() == written


def test_a_section_sent_to_another_is_not_said_to_be_where_it_was(world):
    # refs: AC-57
    """A line of the Moves file sends the section to `Beta`: the pair that says it stands where it was is in conflict with it."""
    before, there, after = moved_then(("Omega", "a1", "Text one."))
    repo = cited(world, before, "DEC-1.alpha", registries=PLAIN)
    changed(world, repo, there)
    changed(world, repo, after)
    cites = (repo / NOTES).read_bytes()
    sent = world.tessr(repo, "fix", "renumber", "DEC-1.a1=DEC-1.beta")
    assert sent.code == 0, sent.out + sent.err
    (repo / NOTES).write_bytes(cites)
    line = (repo / MOVES).read_bytes()
    refused = world.tessr(repo, "fix", "renumber", "DEC-1.a1=DEC-1.a1", "--json")
    assert refused.code == 1 and refused.json()["error"]["code"] == "E-MOVES-CONFLICT", refused.out
    assert ((repo / NOTES).read_bytes(), (repo / MOVES).read_bytes()) == (cites, line)


@pytest.mark.parametrize("cites", ["It is {}.\n", "- {}\n- DEC-1.beta\n"], ids=["a line", "rows"])
@pytest.mark.parametrize("taken", [True, False], ids=["taken", "empty"])
def test_a_told_check_is_answered_for_a_section_retitled_where_it_stands(world, taken, cites):
    # refs: AC-57, AC-640
    """`main` moves the cited section, and gives its Address to another or to none. The branch is rebased, cites the section
    where it is, and retitles it there. The command printed is run to its end, `<its new address>` being where it is."""
    beta = ("Beta", "beta", "Text two.")

    def page(title: str) -> str:
        return anchored(*[("Other", "alpha", "Text three.")] * taken, (title, "a1", "Text one."), beta)
    here = desk(world)
    here.land({DEC_1: anchored(("Alpha", "alpha", "Text one."), beta)})
    old = here.topic({NOTES: cites.format("DEC-1.alpha")})
    here.land({DEC_1: page("Alpha")})
    here.must(*UNHOOKED, "rebase", "-q", "main")
    here.commit({"later.md": "It is DEC-1.a1.\n"})
    here.commit({DEC_1: page("Omega")})
    asked = [one for one in here.tessr("check", "--was", old, "--json").json()["errors"] if one["location"].startswith(NOTES)]
    assert [one["code"] for one in asked] == ["E-CITE-IDENTITY"] and 'cites "Alpha"' in asked[0]["message"], asked
    [argv] = re.findall(r"tessr (fix renumber --was \w+ --plan \S+?=)<its new address>", asked[0]["next"])
    assert argv.endswith(" DEC-1.a1="), asked
    apply = f"{argv.replace(' --plan', '')}DEC-1.a1".split()
    for told in (f"{argv}DEC-1.a1".split(), apply):
        done = here.tessr(*told, "--json")
        assert done.code == 0, done.out + done.err
        assert [(one["path"], one["from"], one["to"]) for one in done.json()["rewrites"]] == [(NOTES, "DEC-1.alpha", "DEC-1.a1")]

    def held() -> list[str]:
        return [here.read(path) for path in (NOTES, "later.md", DEC_1, MOVES)]
    written = held()
    assert written[:2] == [cites.format("DEC-1.a1"), "It is DEC-1.a1.\n"]
    judged = [here.verdict("--tree", "worktree", *was) for was in ((), ("--was", old))]
    again = here.tessr(*apply, "--json")
    assert (again.code, again.json()["error"]["code"], again.json()["error"]["next"]) == (
        1, "E-CLI-USAGE", "tessr check --tree worktree"), again.out
    assert held() == written
    here.commit({})
    judged += [here.verdict("--tree", "HEAD", *was) for was in ((), ("--was", old))]
    assert judged == [[]] * 4


def test_an_address_is_another_when_only_the_case_of_a_letter_differs(world):
    # refs: AC-378, ADR-6.2
    """The page takes a second section at `d4` in the commit that retitles the one at `D4`: the question is about the title."""
    repo = cited(world, anchored(("Alpha", "D4", "Text one.")), "DEC-1.D4", registries=PLAIN)
    write_lf(repo / FIRST, anchored(("Alpha", "D4", "Text one."), ("Beta", "d4", "Text two.")))
    beside = world.tessr(repo, "check", "--json").json()["errors"]
    assert [error["location"] for error in beside if error["location"].startswith(NOTES)] == [], beside
    assert beside, "the premise: the form refuses two Addresses that differ by case alone"
    write_lf(repo / FIRST, anchored(("Omega", "D4", "Text one."), ("Beta", "d4", "Text two.")))
    [error] = [one for one in world.tessr(repo, "check", "--json").json()["errors"] if one["location"].startswith(NOTES)]
    assert error["code"] == "E-CITE-IDENTITY" and 'the title "Omega"' in error["message"], error
    assert "tessr fix confirm --plan DEC-1.D4" in error["next"], error


def test_a_refused_form_speaks_first_in_check_and_in_the_editor(world):
    # refs: AC-378, ADR-8.2
    """The cited `Errors` goes from `2` to `3`, which `Limits` holds: no heading holds `2`. Then a new one does."""
    def page(errors: int, *others: tuple[int, str]) -> str:
        return "# First\n" + "".join(f"\n## {label}. {title}\n\nText of {title}.\n" for label, title in
                                     ((1, "Context"), (errors, "Errors"), (3, "Limits"), *others))
    repo = cited(world, page(2), "DEC-1.2")
    text = (repo / NOTES).read_text("utf-8")
    for changed_page, code in ((page(3), "E-CITE-SECTION"), (page(3, (2, "New")), "E-CITE-IDENTITY")):
        write_lf(repo / FIRST, changed_page)
        [error] = [one for one in world.tessr(repo, "check", "--json").json()["errors"] if one["location"].startswith(NOTES)]
        assert error["code"] == code, error
        session = Session(world, repo)
        session.open(NOTES, text)
        shown = session.diagnostics((repo / NOTES).as_uri())
        session.close()
        assert [one["code"] for one in shown] == [code], shown


def test_no_line_of_two_that_conflict_is_an_answer(world):
    # refs: AC-57, ADR-6.2
    """One side confirmed the section; the other sent it to another one, whose title the page holds no more."""
    repo = cited(world, document(ONE, THREE), "DEC-1.1")
    changed(world, repo, document(("Two", "Text one."), THREE))
    [line] = confirm(world, repo, "DEC-1.1")
    assert codes(world, repo, "worktree") == {}
    write_lf(repo / MOVES, f"{line}\nsection\tDEC-1.1\tOne\tDEC-1.2\tGone\t{line.rsplit(chr(9), 1)[1]}\n")
    judged = world.tessr(repo, "check", "--json").json()["errors"]
    assert sorted(error["code"] for error in judged) == ["E-CITE-IDENTITY", "E-MOVES-CONFLICT", "E-MOVES-CONFLICT"], judged


def test_one_page_read_in_two_forms_is_two_histories(world):
    # refs: AC-280, ADR-6.2
    """The label and the Anchor of each section are crossed: `DEC-1.D1` is `One` by its label, `Two` by its Anchor. `main` holds
    the texts in one form; then, begun again from its first commit, the same texts in the other. One index serves both."""
    def page(title: str) -> str:
        return f"# First\n\n## D1. {title} {{#D2}}\n\nText one.\n\n## D2. Two {{#D1}}\n\nText two.\n"
    repo = local_repo_with(world, {FIRST: page("One")}, PLAIN, adopt=("docs/dec",))
    first, found = world.git(repo, "rev-parse", "HEAD").strip(), {}
    labelled = NUMBERED.replace('shape = "number"', 'shape = "code"')
    for form in (labelled, PLAIN):
        world.git(repo, "reset", "-q", "--hard", first)
        world.write_config(repo, form, remote="")
        for path, text in ((NOTES, "It is DEC-1.D1.\n"), (FIRST, page("Uno"))):
            write_lf(repo / path, text)
            world.git(repo, "add", "-A")
            world.git(repo, "commit", "-q", "--no-verify", "-m", path)
        found[form] = codes(world, repo)
    assert found == {PLAIN: {}, labelled: {"DEC-1.D1": "E-CITE-IDENTITY"}}


def test_a_branch_that_answers_a_question_of_main_ends_it_once_merged(world):
    # refs: AC-57
    """Then `main` gives the title back, and puts another section with the new title at that Address: the same merge asks."""
    one = ("One", "a", "Text one.")
    repo = cited(world, anchored(one), "DEC-1.a", registries=PLAIN)
    asks = changed(world, repo, anchored(("Uno", "a", "Text one.")), "retitle")
    assert codes(world, repo) == {"DEC-1.a": "E-CITE-IDENTITY"}
    world.git(repo, "switch", "-q", "-c", "answer")
    confirm(world, repo, "DEC-1.a")
    world.commit_all(repo, "answer")
    world.git(repo, "switch", "-q", "main")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge the answer", "answer")
    assert codes(world, repo) == {}
    world.git(repo, "switch", "-q", "-c", "later", asks)
    changed(world, repo, anchored(one), "its old title")
    changed(world, repo, anchored(("Uno", "a", "Of another section.")), "another section")
    world.git(repo, "merge", "-q", "--no-ff", "--no-verify", "-m", "merge the answer", "answer")
    assert codes(world, repo) == {"DEC-1.a": "E-CITE-IDENTITY"}


@pytest.mark.parametrize(("ours", "theirs", "merged"), [("xAL", "xLB", "xALLB"), ("xL", "xL", "xL")], ids=["twice", "once"])
def test_git_s_union_keeps_a_line_of_both_sides_once_or_twice(tmp_path, ours, theirs, merged):
    # refs: AC-57
    """What the model takes for granted of git, and why a merge's own answers are asked of its parents."""
    for name, lines in (("base", "x"), ("ours", ours), ("theirs", theirs)):
        write_lf(tmp_path / name, "".join(f"{line}\n" for line in lines))
    done = run_bounded(["git", "merge-file", "-p", "--union", "ours", "base", "theirs"], cwd=tmp_path, capture_output=True, check=True)
    assert done.stdout.decode().split() == list(merged)


BRANCHES = {
    "edited, retitled, answered, edited": [("One", "Edited."), ("Uno", "Edited."), None, ("Uno", "Edited again.")],
    "retitled and answered twice": [("Uno", "Text one."), None, ("Eins", "Text one."), None]}


@pytest.mark.parametrize("steps", BRANCHES.values(), ids=BRANCHES)
def test_an_answer_of_a_branch_holds_however_the_branch_lands(world, steps):
    # refs: AC-57
    repo = cited(world, document(ONE, TWO), "DEC-1.1")
    fork = world.git(repo, "rev-parse", "HEAD")
    write(repo, {"other.md": "Main moves.\n"})
    main = world.commit_all(repo, "main moves")
    world.git(repo, "switch", "-q", "-c", "topic", fork)
    for step in steps:
        if step is None:
            confirm(world, repo, "DEC-1.1")
            world.commit_all(repo, "answer")
        else:
            changed(world, repo, document(step, TWO), f"{step}")
    told = world.tessr(repo, "check", "--tree", "HEAD")
    assert (told.code, "notice[move]" in told.out + told.err) == (0, False), told.out + told.err
    given = (repo / MOVES).read_bytes()
    assert world.tessr(repo, "sync").code == 0 and (repo / MOVES).read_bytes() == given

    landings = {"merge": [("merge", "-q", "--no-ff", "--no-verify", "-m", "land", "topic")],
                "squash": [("merge", "-q", "--squash", "topic"), ("commit", "-q", "--no-verify", "-m", "land")],
                "rebase": [("reset", "-q", "--hard", "topic"), ("rebase", "-q", main)]}
    found = {}
    for how, commands in landings.items():
        world.git(repo, "switch", "-q", "-c", how, main)
        for command in commands:
            world.git(repo, *command)
        assert world.git(repo, "show", "HEAD:other.md") == "Main moves."
        found[how] = codes(world, repo)
    assert found == dict.fromkeys(landings, {})


@pytest.mark.parametrize("behind", [False, True], ids=["staged", "merged by a branch behind"])
def test_a_section_edited_in_the_commit_that_declares_its_label_is_followed(world, behind):
    # refs: AC-280, AC-55
    page = "# First\n\n## 1. Frames\n\nx\n\n## 2. Errors\n\n{}\n"
    repo = cited(world, page.format("y"), "DEC-1.2-errors", registries=PLAIN)
    if behind:
        world.git(repo, "switch", "-q", "-c", "behind")
        write(repo, {"late.md": "This line is for DEC-1.1-frames.\n"})
        world.commit_all(repo, "cite on the branch")
        world.git(repo, "switch", "-q", "main")
    world.write_config(repo, NUMBERED, remote="")
    write_lf(repo / FIRST, page.format("Another text."))
    world.git(repo, "add", "-A")
    expected = {"DEC-1.2-errors": "DEC-1.2"}
    if behind:
        assert world.tessr(repo, "fix").code == 0
        world.commit_all(repo, "declare the labels")
        world.git(repo, "switch", "-q", "behind")
        world.git(repo, "merge", "-q", "--no-verify", "-m", "take main in", "main")
        expected = {"DEC-1.1-frames": "DEC-1.1"}
    found = findings(world, repo, "HEAD" if behind else "staged")
    assert {address: (error["code"], error["expected"]) for address, error in found.items()} == {
        address: ("E-CITE-STALE", new) for address, new in expected.items()}


def test_two_sections_that_shared_an_address_are_asked_about_and_the_line_older_than_that_is_not(world):
    # refs: AC-378
    def page(errors: int, limits: int) -> str:
        return (f"# First\n\n## 1. Context\n\nBody.\n\n## {errors}. Errors\n\nText one.\n\n"
                f"## {limits}. Limits\n\nText two.\n")

    def landed(text: str) -> None:
        """What git takes with no hook."""
        write_lf(repo / FIRST, text)
        world.git(repo, "add", "-A")
        world.git(repo, "commit", "-q", "--no-verify", "-m", "change the page")

    def judged() -> list[dict]:
        listed = world.tessr(repo, "check", "--tree", "HEAD", "--json").json()["errors"]
        return [error for error in listed if error["location"].startswith(NOTES)]
    repo = cited(world, page(2, 3), "DEC-1.2")
    notes = (repo / NOTES).read_text("utf-8")
    write_lf(repo / NOTES, notes + "Written beside two: DEC-1.2.\n")
    landed(page(2, 2))
    landed(page(2, 3))
    [found] = judged()
    assert (found["code"], found["location"]) == ("E-CITE-HISTORY", f"{NOTES}:3:21"), found
    assert "where two sections held DEC-1.2" in found["message"], found
    confirm(world, repo, "DEC-1.2")
    world.commit_all(repo, "answer")
    assert judged() == []

    cites = (repo / NOTES).read_bytes()
    for text, code in ((page(3, 3), "E-CITE-SECTION"), (page(3, 3) + "\n## 2. New\n\nText three.\n", "E-CITE-IDENTITY")):
        landed(text)
        both = judged()
        assert [error["code"] for error in both] == [code] * 2, both
        assert all(error["next"].startswith(f"repair the form at {FIRST}:") for error in both), both
        world.tessr(repo, "fix")
        assert (repo / NOTES).read_bytes() == cites
    landed(page(3, 4))
    assert [(error["code"], error["expected"]) for error in judged()] == [("E-CITE-STALE", "DEC-1.3")] * 2


@pytest.mark.parametrize("ending", ["\r\n", "\r"], ids=["CR LF", "bare CR"])
def test_line_endings_are_no_change_of_a_text(world, ending):
    # refs: AC-185
    """Two sections share a title, so their texts are compared."""
    first, second = ("Overview", "Text one.\nAnd more."), ("Overview", "Text two.")
    repo = cited(world, document(first, second), "DEC-1.1")
    world.git(repo, "config", "core.autocrlf", "false")
    write(repo, {FIRST: document(first, second).replace("\n", ending).encode()})
    world.commit_all(repo, "flip the line endings")
    assert codes(world, repo) == {}
    write(repo, {FIRST: document(("Overview", "Text one!\nAnd more."), second).encode()})
    world.commit_all(repo, "back, with another character")
    assert codes(world, repo) == {"DEC-1.1": "E-CITE-IDENTITY"}


# -- a heading that its form gives no Address (AC-draft-bcc7b7-4) ---------------------------------------------------------------------

LABELLED = NUMBERED.replace("required = true\n", "")
SCOPE, ROLLBACK = "## 1. Scope\n\nWhat it holds.\n", "## 2. Rollback\n\nWe go back in a day.\n"
BARE = ROLLBACK.replace("2. ", "")


def decision(*sections: str, title: str = "First") -> str:
    return "\n".join((f"# {title}\n", *sections))


def judged(world, before: str, after: str, *landing: str, registries: str = LABELLED) -> tuple[Path, dict[str, dict]]:
    """A line that cites `DEC-1.2` of `before`, and the findings once the page is `after`: in the working tree, or landed on `main` so."""
    repo = cited(world, before, "DEC-1.2", registries=registries)
    if not landing:
        write_lf(repo / FIRST, after)
        return repo, findings(world, repo, "worktree")
    world.git(repo, "switch", "-q", "-c", "work")
    changed(world, repo, after)
    land(world, repo, *landing)
    return repo, findings(world, repo)


@pytest.mark.parametrize("after", [(BARE, ROLLBACK.replace("in a day", "never")),
                                   ("## 2. Plan\n\nA plan.\n", BARE, "## 3. Rollback\n\nNever.\n")], ids=["its address", "another"])
@pytest.mark.parametrize("landing", [(), ("merge",), ("squash",), ("rebase",)], ids=lambda held: held[0] if held else "not committed")
def test_a_section_that_lost_its_label_leaves_its_citations_to_no_new_section_of_its_title(world, after, landing):
    # refs: AC-draft-bcc7b7-4
    repo, found = judged(world, decision(SCOPE, ROLLBACK), decision(SCOPE, *after), *landing)
    assert {address: error["code"] for address, error in found.items()} == {"DEC-1.2": "E-CITE-IDENTITY"}
    said = found["DEC-1.2"]["next"]
    assert "DEC-1.3" not in said.partition("fix renumber")[0], found
    if after[0] == BARE:
        assert said.startswith("give the heading with no address another title first; "), said
    before = (repo / NOTES).read_bytes()
    world.tessr(repo, "fix")
    assert (repo / NOTES).read_bytes() == before


@pytest.mark.parametrize("landing", [(), ("merge",)], ids=["not committed", "landed"])
def test_a_label_taken_out_is_refused_until_it_is_put_back(world, landing):
    # refs: AC-draft-bcc7b7-4
    repo, found = judged(world, decision(SCOPE, ROLLBACK), decision(SCOPE, BARE), *landing)
    assert list(found) == ["DEC-1.2"] and "label" in found["DEC-1.2"]["next"], found
    write_lf(repo / FIRST, decision(SCOPE, ROLLBACK))
    assert codes(world, repo, "worktree") == {}


@pytest.mark.parametrize(("text", "expected"), [("We go back in a day.", {}), ("Never.", {"DEC-1.2": "E-CITE-IDENTITY"})], ids=["kept", "new"])
def test_a_namesake_with_no_label_taken_out_leaves_the_section_where_its_address_and_its_text_are_kept(world, text, expected):
    # refs: AC-draft-bcc7b7-4
    _, found = judged(world, decision(SCOPE, "## Rollback\n\nAnother one.\n", ROLLBACK), decision(SCOPE, f"## 2. Rollback\n\n{text}\n"))
    assert {address: error["code"] for address, error in found.items()} == expected


@pytest.mark.parametrize("beside", [{"sections": ("```\n## Rollback\n```\n",)}, {"sections": ("Rollback\n",)}, {"title": "Rollback"}],
                         ids=["in a code block", "a paragraph", "the title of the document"])
def test_a_title_written_elsewhere_than_in_a_heading_of_the_page_counts_for_none(world, beside):
    # refs: AC-draft-bcc7b7-4
    """The text of the section changes, which asks nothing of a title that stands once."""
    after = decision(SCOPE, ROLLBACK.replace("in a day", "in a week"), *beside.get("sections", ()), title=beside.get("title", "First"))
    assert judged(world, decision(SCOPE, ROLLBACK), after)[1] == {}


def test_a_heading_with_no_address_whose_title_holds_a_link_is_read_beside_the_cited_section(world):
    # refs: AC-draft-bcc7b7-4
    beside = "## See [the site](https://example.org)\n\nElsewhere.\n"
    assert judged(world, decision(SCOPE, ROLLBACK, beside), decision(SCOPE, beside, ROLLBACK))[1] == {}


def test_where_every_heading_has_an_address_a_lost_label_reads_as_it_did(world):
    # refs: AC-draft-bcc7b7-4
    default = LABELLED.replace('kind = "markdown"\n', 'kind = "markdown"\nunlabelled = "default"\n')
    _, found = judged(world, decision(SCOPE, ROLLBACK), decision(SCOPE, BARE), registries=default)
    assert (found["DEC-1.2"]["code"], found["DEC-1.2"]["expected"]) == ("E-CITE-STALE", "DEC-1.rollback")


def test_a_section_retitled_after_its_label_was_lost_is_one_question_that_its_address_answers(world):
    # refs: AC-draft-bcc7b7-4, AC-57
    """Both commands take the Address where the section last stood, which the heading with no label has not."""
    repo, _ = judged(world, decision(SCOPE, ROLLBACK), decision(SCOPE, BARE), "merge")
    write_lf(repo / FIRST, decision(SCOPE, ROLLBACK.replace("Rollback", "Undo")))
    found = findings(world, repo, "worktree")
    assert found["DEC-1.2"]["code"] == "E-CITE-IDENTITY" and "tessr fix confirm --plan DEC-1.2" in found["DEC-1.2"]["next"], found
    confirm(world, repo, "DEC-1.2")
    assert codes(world, repo, "worktree") == {}
