"""What a committed Citation of a draft's section promises when the draft's sections change before its number is granted:
some command names the citing line and refuses, or the final Citation names the section its writer meant. Nothing here
says which command refuses, nor with which code. The sections cited are numbered ones, and in one case the items of a list;
the last cases are the edits that must not be refused.

Every test runs one road (`road`): a branch that drafts, a draft and a line citing it committed, an edit of the draft,
the checks of the working tree and of the staged tree, the grant, and the check of what the final commit would record.
A premise that breaks ends in `pytest.fail`, which the marks do not expect: no mark hides it."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.drafts import DRAFTS_REGISTRIES, FILES
from support.premises import premises
from support.world import Result, World, write_lf

ALPHA = ("Alpha", "Reads expire after an hour.")
BETA = ("Beta", "Writes go to one queue.")
GAMMA = ("Gamma", "Every job has an owner.")
NEW = ("Inserted", "Passwords are never stored.")
NOTES_FILE = "docs/prose.md"
UNLABELLED = re.sub(r"\[registries\.adr\.document\].*?(?=\[registries\.tasks\])", "", DRAFTS_REGISTRIES, flags=re.DOTALL)
"""The same registries, an ADR's sections and list items addressed by slug and position: `rules.1`."""
CHECKS = (("check",), ("check", "--tree", "staged"))

shifted = pytest.mark.xfail(strict=True, raises=AssertionError, reason=(
    "a Citation of a draft's section has no identity before the grant, so once the sections moved it ends on another "
    "section, and every check is green"))


@dataclass
class Draft:
    """A clone on the branch `work`, whose one draft is committed with a line that cites one of its sections."""

    world: World
    repo: Path
    id: str
    file: Path
    citing: str

    def write(self, *sections: tuple[str, str], cites: str | None = None) -> None:
        """The draft holding `sections`, numbered from 1 in that order, and, when `cites` is given, the line that
        cites `cites`: at the draft's top when the draft is the citing file, else in a file of its own."""
        line = None if cites is None else f"The rule of {self.id}.{cites} holds here.\n"
        inside = "" if self.citing == NOTES_FILE or line is None else f"{line}\n"
        body = "\n".join(f"## {n} {title}\n\n{text}\n" for n, (title, text) in enumerate(sections, 1))
        write_lf(self.file, f"# {self.id} — Rules\n\n{inside}{body}")
        if self.citing == NOTES_FILE and line is not None:
            write_lf(self.repo / NOTES_FILE, line)

    def list(self, *items: tuple[str, str]) -> None:
        """The draft holding one section, `Rules`, a list of the titles of `items`."""
        write_lf(self.file, f"# {self.id} — Rules\n\n## Rules\n\n" + "".join(f"- {title}\n" for title, _ in items))

    def commit(self, message: str) -> None:
        with premises():
            self.world.commit_all(self.repo, message)

    def judged(self) -> list[Result]:
        """Both checks, each reading the tree a commit would record."""
        return [self.staged(argv) for argv in CHECKS]

    def staged(self, argv: tuple[str, ...]) -> Result:
        """`tessr <argv>`, everything staged first."""
        with premises():
            self.world.git(self.repo, "add", "-A")
            return self.world.tessr(self.repo, *argv)

    def granted(self) -> list[Result]:
        """The checks, the command that grants, and the check of what the final commit would record. A grant that fails
        when no run named the citing line is a broken premise: no number was granted, so nothing was tried."""
        results = [*self.judged(), self.staged(("draft", "stop"))]
        if results[-1].code != 0 and not named(self, results):
            premise(results[-1])
        return [*results, self.staged(CHECKS[1])]


def premise(result: Result) -> Result:
    if result.code != 0:
        pytest.fail(f"the premise is refused: {result.out}{result.err}")
    return result


def road(world, inside: bool = False, registries: str = DRAFTS_REGISTRIES) -> Draft:
    """The clone and its draft, not written yet. `inside`, the draft itself holds the citing line."""
    with premises():
        repo = world.clone(world.seeded_remote(registries, FILES), "a")
        world.git(repo, "switch", "-q", "-c", "work")
    premise(world.tessr(repo, "setup", "converge"))
    premise(world.tessr(repo, "draft", "start"))
    minted = premise(world.tessr(repo, "mint", "adr", "Rules"))
    draft, path = minted.out.split("\t")[:2]
    path = path.strip()
    return Draft(world, repo, draft, repo / path, path if inside else NOTES_FILE)


def cited_and_committed(draft: Draft, *sections: tuple[str, str], cites: str) -> None:
    """The premise: the draft and its citing line are committed, and both checks of them are green."""
    draft.write(*sections, cites=cites)
    committed(draft)


def committed(draft: Draft) -> None:
    for result in draft.judged():
        premise(result)
    draft.commit("a draft, and a line that cites it")


def named(draft: Draft, results: list[Result]) -> bool:
    """Whether a run refused and its output locates the citing line, in the draft under its new name too."""
    at = r"docs/prose\.md:1:" if draft.citing == NOTES_FILE else r"docs/adr/DEC-[\w-]+\.md:3:"
    return any(result.code != 0 and re.search(at, result.out + result.err) for result in results)


def reads(draft: Draft) -> str:
    """The title of the section, or of the list item, the citing line names in the working tree, its Citation a final
    id's."""
    files = [draft.repo / NOTES_FILE, *sorted((draft.repo / "docs/adr").glob("*.md"))]
    lines = [line for file in files if file.exists() for line in file.read_text("utf-8").splitlines()
             if line.startswith("The rule of ")]
    assert len(lines) == 1, f"one citing line: {lines}"
    cited = re.match(r"The rule of (DEC-\d+)\.(rules\.)?(\d+) ", lines[0])
    assert cited is not None, f"no run named the citing line, and it holds no final id: {lines[0]}"
    entry = (draft.repo / f"docs/adr/{cited[1]}.md").read_text("utf-8")
    titles = re.findall(r"^- (.+)$" if cited[2] else rf"^## {cited[3]} (.+)$", entry, re.MULTILINE)
    at = int(cited[3]) - 1 if cited[2] else 0
    assert at < len(titles), f"no run named the citing line, and it names no section: {lines[0]}"
    return titles[at]


def kept(draft: Draft, results: list[Result], meant: str) -> None:
    """The promise: a run refused and named the citing line, or the final Citation names the section `meant`."""
    if named(draft, results):
        return
    found = reads(draft)
    assert found == meant, (f"no run named the citing line, and the Citation written for {meant} names {found}; "
                            f"exits {[result.code for result in results]}")


def green(draft: Draft, results: list[Result], meant: str) -> None:
    """Nothing refused, and the final Citation names the section `meant`."""
    for result in results:
        assert result.code == 0, result.out + result.err
    assert reads(draft) == meant


@shifted
def test_a_shift_already_committed_without_a_check_is_named_or_followed_by_the_validation(world):
    """The working tree equals `HEAD` at each run, so that no comparison of the two finds the shift."""
    draft = road(world)
    cited_and_committed(draft, ALPHA, BETA, cites="1")
    draft.write(NEW, ALPHA, BETA)
    draft.commit("a section before the cited one, no hook installed")
    kept(draft, draft.granted(), "Alpha")


@shifted
def test_a_cited_section_removed_whose_number_the_next_one_takes_is_named(world):
    """No section is left to follow: only a refusal keeps the promise."""
    draft = road(world)
    cited_and_committed(draft, ALPHA, BETA, GAMMA, cites="1")
    draft.write(BETA, GAMMA)
    kept(draft, draft.granted(), "Alpha")


@shifted
def test_a_draft_that_cites_its_own_section_is_named_or_followed_when_the_section_moves(world):
    draft = road(world, inside=True)
    cited_and_committed(draft, ALPHA, BETA, cites="1")
    draft.write(NEW, ALPHA, BETA, cites="1")
    kept(draft, draft.granted(), "Alpha")


@shifted
def test_a_cited_list_item_that_moves_is_named_or_followed(world):
    draft = road(world, registries=UNLABELLED)
    draft.list(ALPHA, BETA)
    write_lf(draft.repo / NOTES_FILE, f"The rule of {draft.id}.rules.1 holds here.\n")
    committed(draft)
    draft.list(NEW, ALPHA, BETA)
    kept(draft, draft.granted(), "Alpha")


def test_a_right_citation_stays_right_through_a_harmless_edit_of_the_draft(world):
    """A neighbour retitled, text added to the cited section and to another, a section added at the end."""
    draft = road(world)
    cited_and_committed(draft, ALPHA, BETA, GAMMA, cites="2")
    draft.write(("Alpha, reworded", ALPHA[1]), (BETA[0], f"{BETA[1]}\n\nThe queue keeps its order."),
                (GAMMA[0], f"{GAMMA[1]} The owner is a person."), NEW)
    green(draft, draft.granted(), "Beta")


def test_a_shift_whose_citing_line_is_corrected_with_it_is_not_refused(world):
    draft = road(world)
    cited_and_committed(draft, ALPHA, BETA, cites="1")
    draft.write(NEW, ALPHA, BETA, cites="2")
    green(draft, draft.granted(), "Alpha")


def test_a_citation_written_after_the_draft_shifted_is_not_refused(world):
    """The section had another number when the draft was first committed, and this one when the line was."""
    draft = road(world)
    draft.write(ALPHA, BETA)
    draft.commit("a draft nothing cites")
    cited_and_committed(draft, NEW, ALPHA, BETA, cites="1")
    green(draft, draft.granted(), "Inserted")
