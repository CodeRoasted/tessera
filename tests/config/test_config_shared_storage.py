"""Rule S3 as an exact question, over the paths that two storages can hold: `tessr setup validate` accepts two
registries whose storages share no path, whatever their folders, and a refusal shows a path that both would hold. Red
until the rule is built: today two equal storage paths are refused before any file name is read, and `**/` breaks
rule T5."""

from __future__ import annotations

import random
import re
from collections.abc import Iterator

from support.folders import HEAD, Project, project, registry, shown
from support.world import configured
from tessr.config.config import REGISTRIES_FILE, format_context, validate_documents
from tessr.config.template import check as broken_rule
from tessr.foundation.gitio import Git

Storage = dict
"""One storage as `registry` takes it: `path`, `file_name`, `candidates`, `include`."""


def held(path: str, file_name: str, **more) -> Storage:
    return {"path": path, "file_name": file_name, **more}


def every(path: str) -> Storage:
    """A storage with `candidates = "all"`."""
    return held(path, "{PREFIX}-{n}.md", candidates="all")


SA, SX = held("documentation", "SA{n:04}.md"), held("documentation", "SX{n:04}.md")
ACCEPTED = [
    (SA, SX),
    (held(".", "**/MASTG-TEST-{n:04}.md"), held("demos", "**/MASTG-DEMO-{n:04}.md")),
    (held("criteres", "1.{n}/index.md"), held("criteres", "10.{n}/index.md")),
    (held(".", "adr-{n:03}-{title}.md"), every("docs/rulings")),
]
REFUSED = [
    (held("docs", "{n}-{title}.md"), held("docs", "{n:04}-{title}.md")),
    (held("docs", "{title}-{n}.md"), held("docs", "SA-{n}.md")),
    (held("docs", "sa{n}.md"), held("docs", "SA{n}.md")),
    (held(".", "**/{n}-{title}.md"), every("docs/rulings")),
    ({**SA, "include": ("SX1101.md",)}, SX),
    (held("docs", "{n}-{title}.md", include=("sub/notes.md",)), every("docs/sub")),
]


def two(first: Storage, second: Storage, **exclude: tuple[str, ...]) -> str:
    """The configuration of two registries, `one` and `two`, over these storages; `exclude` by key."""
    return HEAD + "".join(registry(key, prefix, storage["path"], storage["file_name"], exclude=exclude.get(key, ()),
                                   **{name: storage[name] for name in ("candidates", "include") if name in storage})
                          for key, prefix, storage in (("one", "ONE", first), ("two", "TWO", second)))


def holds(storage: Storage, prefix: str, path: str) -> bool:
    """Whether `storage` can hold `path`, read from the contract alone: letter case set aside, `{title}` any text without
    `/`, a number at least 1 written as its field writes it, `**/` any folders or none, an `include` line its one path."""
    below = path if storage["path"] == "." else path.removeprefix(storage["path"] + "/")
    if storage["path"] != "." and below == path:
        return False
    if below.casefold() in (line.casefold() for line in storage.get("include", ())):
        return True
    if storage.get("candidates") == "all":
        return below.endswith(".md")
    rest = storage["file_name"].replace("{PREFIX}", prefix)
    marked = rest.startswith("**/")
    pattern = "(?:[^/]+/)*" if marked else ""
    for piece in re.split(r"(\{[^}]*\})", rest.removeprefix("**/")):
        field = re.fullmatch(r"\{n(?::0(\d))?\}", piece)
        if field and field[1]:
            pattern += rf"(?:(?=0*[1-9])[0-9]{{{field[1]}}}|[1-9][0-9]{{{field[1]},}})"
        else:
            pattern += "[1-9][0-9]*" if field else "[^/]+" if piece == "{title}" else re.escape(piece)
    return re.fullmatch(pattern, below, re.I) is not None


def shared_path(told: str) -> str:
    named = re.search(r"both would hold ([^\s;,]+\.md)", told)
    assert named, f"the refusal shows no path that both would hold: {told}"
    return named[1]


def judged(made: Project, registries: str) -> list[tuple[str, str, str]]:
    """The rule, the code and the whole text of each defect of `registries`, validated in this process."""
    _, defects = validate_documents({REGISTRIES_FILE: configured(registries, "origin").encode("utf-8")},
                                    format_context(Git(made.clone)))
    return [(defect.rule, defect.code, f"{defect.message}; {defect.expected}; {defect.found}") for defect in defects]


def test_two_registries_share_a_folder_when_no_path_can_belong_to_both(world):
    # refs: AC-draft-7a1c9d-8
    made = project(world, HEAD, {})
    for first, second in ACCEPTED:
        for pair in ((first, second), (second, first)):
            made.configure(two(*pair))
            valid = made.tessr("setup", "validate", "--worktree")
            assert (valid.code, valid.out) == (0, "valid (worktree)\n"), f"{pair}: {shown(valid)}"


def test_two_registries_that_can_hold_one_path_are_refused_with_such_a_path(world):
    # refs: AC-draft-7a1c9d-8
    made = project(world, HEAD, {})
    for first, second in REFUSED:
        made.configure(two(first, second))
        refused = made.tessr("setup", "validate", "--worktree", "--json")
        errors = refused.error()
        assert refused.code == 1 and [error["code"] for error in errors] == ["E-CONFIG-SEMANTIC"], \
            f"{first}, {second}: {shown(refused)}"
        told = f"{errors[0]['message']}; {errors[0]['expected']}; {errors[0]['found']}"
        path = shared_path(told)
        assert holds(first, "ONE", path) and holds(second, "TWO", path), f"{path} is no path of both {first}, {second}"
        assert [rule for rule, *_ in judged(made, two(first, second))] == ["S3"]


def test_a_file_registry_and_a_declaring_file_are_asked_the_same_question(world):
    # refs: AC-draft-7a1c9d-8
    made = project(world, HEAD, {})
    marked = HEAD + registry("one", "ONE", ".", "**/{title}-{n}.md")
    rows = '\n[registries.risks]\nprefix = "RSK"\ntitle = "Risks"\ncounter_start = 1\n\n[registries.risks.storage]\n' \
           'kind = "file"\npath = "{path}"\n\n[registries.risks.rows]\non = "heading"\nlevel = 2\n'
    names = '\n[global]\nfiles = ["{path}"]\n\n[global.rows]\non = "table"\ncolumn = "Term"\n'
    for rule, table, inside, outside in (("S8", rows, "docs/risk-1.md", "docs/risks.md"),
                                         ("S14", names, "docs/lex-1.md", "docs/names.md")):
        defects = judged(made, marked + table.replace("{path}", inside))
        assert [(name, code) for name, code, _ in defects] == [(rule, "E-CONFIG-SEMANTIC")], defects
        assert inside in defects[0][2], defects
        assert judged(made, marked + table.replace("{path}", outside)) == [], rule


def test_an_exclude_line_changes_no_verdict(world):
    # refs: AC-draft-7a1c9d-8
    made = project(world, HEAD, {})
    for pairs, rules in ((ACCEPTED, []), (REFUSED, ["S3"])):
        for first, second in pairs:
            for exclude in ({}, {"one": ("**",)}, {"two": ("**",)}):
                found = [rule for rule, *_ in judged(made, two(first, second, **exclude))]
                assert found == rules, f"{first}, {second}, exclude {exclude}: {found}"


FIELDS = ("{n}", "{title}")
CHARACTERS = "a1-/"


def templates(source: random.Random) -> Iterator[tuple[bool, tuple[str, ...]]]:
    """Valid templates of one to four characters or fields before `.md`, one in two after the mark."""
    while True:
        parts = tuple(source.choice((*FIELDS, *CHARACTERS)) for _ in range(source.randint(1, 4)))
        if broken_rule("".join(parts) + ".md") is None:
            yield source.random() < 0.5, parts


def opened(marked: bool, parts: tuple[str, ...], reached: set[tuple[int, bool]]) -> frozenset[tuple[int, bool]]:
    """`reached` with the states no character separates from it: a field or the mark is left once it holds enough. A
    state is a part's index and whether that part has begun; the mark is part 0, and in a folder's name once begun."""
    out = set(reached)
    for at, begun in reached:
        if marked and at == 0:
            out |= set() if begun else {(1, False)}
        elif begun:
            out.add((at + 1, False))
    return frozenset(out)


def stepped(marked: bool, parts: tuple[str, ...], states: frozenset[tuple[int, bool]], char: str
            ) -> frozenset[tuple[int, bool]]:
    """Where one more character of a path leads."""
    out = set()
    for at, begun in states:
        if marked and at == 0:
            if char != "/":
                out.add((0, True))
            elif begun:
                out.add((0, False))
            continue
        part = parts[at - marked] if at - marked < len(parts) else ""
        if part == "{title}" and char != "/" or part == "{n}" and char == "1":
            out.add((at, True))
        elif not begun and part == char:
            out.add((at + 1, False))
    return opened(marked, parts, out)


def common(first: tuple[bool, tuple[str, ...]], second: tuple[bool, tuple[str, ...]]) -> str | None:
    """A shortest path over `CHARACTERS` that both templates name, or None. Every string is tried, shortest first, but
    that two strings which leave both templates in the same states are tried on once: no bound of length is needed."""
    start = tuple(opened(marked, parts, {(0, False)}) for marked, parts in (first, second))
    seen, layer = {start}, [(start, "")]
    while layer:
        following = []
        for states, path in layer:
            if all((len(parts) + marked, False) in held_by for (marked, parts), held_by in zip((first, second), states)):
                return path + ".md"
            for char in CHARACTERS:
                after = tuple(stepped(*template, held_by, char) for template, held_by in zip((first, second), states))
                if all(after) and after not in seen:
                    seen.add(after)
                    following.append((after, path + char))
        layer = following
    return None


def test_the_verdict_on_200_generated_pairs_is_that_of_a_search_of_every_path(world):
    # refs: AC-draft-7a1c9d-8
    made = project(world, HEAD, {})
    drawn = templates(random.Random(20260616))
    wrong, verdicts = [], []
    while len(verdicts) < 200:
        first, second = next(drawn), next(drawn)
        path = common(first, second)
        if path is None and verdicts.count(True) == 140:
            continue  # seven pairs in eight share no path: the others fill the 200
        storages = [held("docs", "**/" * marked + "".join(parts) + ".md") for marked, parts in (first, second)]
        defects = judged(made, two(*storages))
        verdicts.append(path is None)
        if [rule for rule, *_ in defects] != ([] if path is None else ["S3"]):
            wrong.append((storages, f"a common path: {path}", defects))
        elif path is not None:
            shown_path = shared_path(defects[0][2])
            if not all(holds(storage, prefix, shown_path) for storage, prefix in zip(storages, ("ONE", "TWO"))):
                wrong.append((storages, f"shown {shown_path}, which both do not hold", defects))
    assert (verdicts.count(True), verdicts.count(False)) == (140, 60)
    assert wrong == [], f"{len(wrong)} of 200 pairs judged wrong; first: {wrong[0]}"
