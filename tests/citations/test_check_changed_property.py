"""`check --changed` over generated commits (ADR-8.2, AC-74): its findings are the full check's of the same index, less
those that the full check of the base gives too. Which two findings are one is written here from the contract's words
(`same`), not from the code. The commits are the same at each run, for each has its seed.

The base is judged as AC-74 states: the full check of the staged tree while nothing is staged, so on the same branch,
against the same Ledgers. The outcome lists change on the default branch alone, where that check judges the base with the
lists that judged it; the lists a branch adds have tests of their own (test_check_changed_caused.py)."""

from __future__ import annotations

import copy
import random
from collections import Counter
from pathlib import Path

import pytest

from support.caused import (CONFIGURATION, HEADER, IGNORE, MOVES, NAMES_1, NAMES_2, NAMING, README, REC_1, REC_2,
                            ignoring, item, landed, path_of, write)
from support.world import World, configured
from tessr.citations.directives import IGNORE as DIRECTIVE
from tessr.engine.service import Service
from tessr.foundation.errors import CATALOG

REC_3 = "docs/adr/REC-3.md"
DRAFT = "docs/adr/REC-9.md"
TARGET = "target.md"
ENTRIES = {REC_1: "REC-1", REC_2: "REC-2", REC_3: "REC-3"}
ARMS = 6
"""How many arms a run that could judge everything ran."""
WAITED = {"E-NAME-UNREGISTERED": "E-NAME-DUPLICATE", "E-ENTRY-UNREGISTERED": "E-FORM-PORTABLE"}
STALE = ("E-IGNORE-STALE", "E-DEBT-STALE")


# -- the contract: which finding is old -----------------------------------------------------------------------------------

def subject(error: dict) -> tuple[str, ...]:
    """What `error` is about."""
    code, message = error["code"], error["message"]
    if code == "E-ENTRY-UNBOUND":
        return code, path_of(error), message.split(" ")[0].rpartition("-")[2]
    if code == "E-SHAPE-COUNT":
        return code, message.split(" ")[1]
    if code.startswith("E-SHAPE-"):
        return code, error["location"], error["expected"] if code == "E-SHAPE-FIELD" else code
    for written in ("E-CITE-", "E-LINK-"):
        if code.startswith(written):
            return written, error["location"]
    if code in ("E-IGNORE-UNUSED", "E-IGNORE-REASON"):
        return "directive", error["location"]
    return code, error["location"]


def worse(error: dict, before: dict) -> bool:
    """Whether a finding that counts has a worse count than the base's."""
    if error["code"] == "E-SHAPE-COUNT":
        return int(error["found"].split(" ")[0]) > int(before["found"].split(" ")[0])
    return error["code"] == "E-IGNORE-STALE" and int(error["found"]) < int(before["found"])


def same(error: dict, before: dict, changed: set[str]) -> bool:
    if subject(error) == subject(before):
        return not worse(error, before)
    return WAITED.get(error["code"]) == before["code"] and error["location"] == before["location"] \
        and MOVES not in changed


def caused(full: dict, base: dict, changed: set[str]) -> list[dict]:
    """The full check's errors less the old ones."""
    if len(base["arms_run"]) < ARMS or len(full["arms_run"]) < ARMS:
        return full["errors"]

    def old(error: dict) -> bool:
        if CATALOG[error["code"]].exit == 2 or error["code"] in STALE and changed & {CONFIGURATION, IGNORE}:
            return False
        held = path_of(error) in changed and error["code"] != "E-SHAPE-COUNT"
        return not held and any(same(error, before, changed) for before in base["errors"])
    return [error for error in full["errors"] if not old(error)]


# -- the generator ---------------------------------------------------------------------------------------------------------

class Model:
    """What the next tree holds, edited by `step` and written whole by `files`."""

    def __init__(self, seed: int, side: str):
        self.random = random.Random(seed)
        self.acts, self.mine = SIDES[side]
        self.temporary = seed % 2 == 1
        self.entries = {path: [("First", "Text.")] for path in ENTRIES}
        self.held = dict.fromkeys(ENTRIES, True)
        self.pages = {README: ["See REC-1.1."], "a.md": ["See REC-2."], "b.md": []}
        self.names: dict[str, list[str]] = {NAMES_1: [], NAMES_2: []}
        self.target: str | None = None
        self.items: list[str] = []
        self.debt: list[str] = []
        self.keys = {"title": "Decisions", "shape": ""}
        self.draft: list[tuple[str, str]] | None = None
        self.drafted = False

    def section(self) -> tuple[str, str]:
        return self.random.choice(["First", "Other", "Third"]), self.random.choice(["Text.", "Other words.", "Yet more."])

    def edit_entry(self, found: list[dict]) -> None:
        path = self.random.choice(self.mine)
        sections = self.entries[path] if self.draft is None or self.random.random() < .6 else self.draft
        act = self.random.randrange(4)
        if act == 0:
            sections.insert(0, self.section())
        elif act == 1 and sections:
            sections.pop(self.random.randrange(len(sections)))
        elif act == 2 and sections:
            sections[self.random.randrange(len(sections))] = self.section()
        else:
            sections.append(self.section())

    def edit_page(self, found: list[dict]) -> None:
        page = self.pages[self.random.choice(list(self.pages))]
        if page and self.random.random() < .5:
            page.pop(self.random.randrange(len(page)))
        else:
            page.append(self.random.choice([
                "See REC-1.1.", "See REC-2.1.", "See REC-3.2.", "See REC-9.", "See REC-9.2.", "See REC-1.2.",
                f"See [the part]({TARGET}#part).", f"See [the target]({TARGET}).", f"The Engine. <!-- {DIRECTIVE} -->",
                f"See REC-8. <!-- {DIRECTIVE} quoted -->", "Nothing cited."]))

    def edit_target(self, found: list[dict]) -> None:
        self.target = self.random.choice([None, "# Target\n", "# Target\n\n## Part\n"])

    def edit_names(self, found: list[dict]) -> None:
        rows = self.names[self.random.choice(list(self.names))]
        name = self.random.choice(["Engine", "Engine", "Valve"])
        rows.remove(name) if name in rows else rows.insert(0, name)

    def remove_or_restore(self, found: list[dict]) -> None:
        path = self.random.choice(self.mine)
        self.held[path] = not self.held[path]

    def edit_keys(self, found: list[dict]) -> None:
        if self.random.random() < .4:
            self.keys["title"] = self.random.choice(["Decisions", "Decided"])
        else:
            self.keys["shape"] = self.random.choice([
                "", *["max_entries = 1\n", "max_entries = 2\n"] * self.temporary, "max_lines = 6\n", "max_lines = 4\n",
                '\n[[registries.adr.shape.fields]]\nname = "Owner"\n',
                '\n[[registries.adr.shape.fields]]\nname = "Owner"\n\n[[registries.adr.shape.fields]]\nname = "Status"\n'])

    def edit_lists(self, found: list[dict]) -> None:
        cites = [error for error in found if error["code"] in ("E-CITE-STALE", "E-CITE-IDENTITY", "E-CITE-UNKNOWN",
                                                               "E-CITE-SECTION")]
        act = self.random.randrange(5)
        if act < 2 and cites:
            error = self.random.choice(cites)
            text = item(error["code"], path_of(error), self.address(error))
            self.items = [*self.items, text] if text not in self.items else self.items
        elif act == 2 and found:
            paths = {path_of(error) for error in found} & set(self.pages) - set(self.debt)
            self.debt += sorted(paths)[:1]
        elif act == 3 and self.items:
            self.items.pop()
        elif self.debt:
            self.debt.pop()

    def address(self, error: dict) -> str:
        """The Address as `error`'s line writes it."""
        line, column = map(int, error["location"].split(":")[1:3])
        return self.text(path_of(error)).split("\n")[line - 1][column - 1:].split(" ")[0].rstrip(".")

    def edit_draft(self, found: list[dict]) -> None:
        if not self.drafted:
            self.edit_page(found)
        else:
            self.draft = [("Kept", "Text."), ("Cited", "More.")] if self.draft is None else None

    def step(self, found: list[dict]) -> None:
        for act in self.random.choices(self.acts, k=self.random.choice([1, 1, 2, 3])):
            act(self, found)

    def text(self, path: str) -> str:
        return "# Page\n" + "".join(f"\n{line}\n" for line in self.pages[path])

    def files(self) -> dict[str, str | None]:
        def entry(name: str, sections: list[tuple[str, str]]) -> str:
            return f"# {name} — One\n" + "".join(f"\n## {at}. {title}\n\n{body}\n"
                                                   for at, (title, body) in enumerate(sections, 1))
        registries = NAMING.replace('title = "Decisions"', f'title = "{self.keys["title"]}"')
        shape = self.keys["shape"] and f"\n[registries.adr.shape]\n{self.keys['shape']}"
        if self.temporary:
            registries = registries.replace("counter_start", 'lifetime = "temporary"\ncounter_start')
            shape = f'\n[registries.adr.shape]\ncited_from = ["adr", "unregistered"]\n{self.keys["shape"]}'
        debt = f"\n[citations]\ndebt = [{', '.join(f'\"{path}\"' for path in self.debt)}]\n" if self.debt else ""
        moves = "drafting\n" + (f"draft\tREC-draft-abc123-1\t{DRAFT}\n" if self.draft else "") if self.drafted else None
        return {**{path: entry(name, self.entries[path]) if self.held[path] else None for path, name in ENTRIES.items()},
                **{path: self.text(path) for path in self.pages},
                **{path: HEADER + "".join(f"| {name} | What it is. |\n" for name in rows)
                   for path, rows in self.names.items()},
                TARGET: self.target, IGNORE: ignoring(*self.items) if self.items else None, MOVES: moves,
                CONFIGURATION: registries + shape + debt, DRAFT: entry("REC-9", self.draft) if self.draft else None}


SIDES = {
    "main": ([Model.edit_entry] * 4 + [Model.edit_page] * 3 + [Model.edit_lists] * 3 + [
        Model.edit_target, Model.edit_names, Model.edit_keys, Model.remove_or_restore], list(ENTRIES)),
    "topic": ([Model.edit_entry] * 4 + [Model.edit_page] * 3 + [Model.edit_draft] * 2 + [
        Model.edit_names, Model.remove_or_restore], [REC_1, REC_2]),
    "upstream": ([Model.edit_entry, Model.edit_keys, Model.edit_target, Model.remove_or_restore], [REC_3]),
}
"""What each side edits, an act as often as it is listed, and its entries: what `upstream` lands on the default branch
while `topic` drafts never conflicts with it."""


# -- the run -----------------------------------------------------------------------------------------------------------------

class Run:
    """One sequence of commits, judged in this process."""

    def __init__(self, world: World, name: str, model: Model):
        self.world, self.model = world, model
        self.seen: Counter[str] = Counter()
        self.repo = world.from_template("repo", f"caused-generated-{model.temporary:d}",
                                        lambda builder, name: first_commit(builder, name, model.temporary)).rename(world.root / name)
        world.clones.append(self.repo)
        self.service = Service(self.repo)

    def check(self, changed: bool = False) -> dict:
        self.service.begin_operation()
        return self.service.check("staged", changed, None)

    def stage(self) -> set[str]:
        """The model written and staged; the paths that differ from `HEAD`."""
        files = self.model.files()
        files[CONFIGURATION] = configured(files[CONFIGURATION], "")
        write(self.repo, {path: text for path, text in files.items() if text is not None or (self.repo / path).exists()})
        self.world.git(self.repo, "add", "-A")
        return set(self.world.git(self.repo, "diff", "--cached", "--name-only", "--no-renames").split("\n")) - {""}

    def compare(self, base: dict, changed: set[str], what: str) -> dict:
        """`--changed`'s errors asserted to be the rule's; the full check of what is staged."""
        full, hook = self.check(), self.check(changed=True)
        expected = caused(full, base, changed)
        assert hook["errors"] == expected, "\n".join([
            f"{what}, which changes {sorted(changed)}:", *(f"  {name}: {[(e['code'], e['location'], e['message']) for e in errors]}"
            for name, errors in (("HEAD", base["errors"]), ("full", full["errors"]), ("rule", expected),
                                 ("--changed", hook["errors"])))])
        elsewhere = [error for error in expected if path_of(error) not in changed]
        self.seen.update({"refused elsewhere": len(elsewhere), "left out": len(full["errors"]) - len(expected),
                          "lists": bool(changed & {CONFIGURATION, IGNORE}), "from green": not base["errors"], "from red": bool(base["errors"]),
                          "in other words": len([error for error in full["errors"] if error not in expected
                                                 and error not in base["errors"]])})
        return full

    def commit(self, message: str) -> None:
        self.world.git(self.repo, "commit", "-q", "--no-verify", "--allow-empty", "-m", message)


def first_commit(builder: World, name: str, temporary: bool) -> Path:
    files = Model(int(temporary), "main").files()
    registries = files.pop(CONFIGURATION)
    assert registries is not None
    return landed(builder, {path: text for path, text in files.items() if text is not None}, registries, name)


def generated(world: World, seed: int, red: bool, commits: int) -> Counter[str]:
    """Commits on the default branch, its lists edited too; with `red`, each lands whatever the full check says."""
    run = Run(world, f"main-{seed}-{red:d}", Model(seed, "main"))
    base = run.check()
    for at in range(commits):
        before = copy.deepcopy(run.model)
        run.model.step(base["errors"])
        changed = run.stage()
        full = run.compare(base, changed, f"seed {seed}, commit {at}")
        if red or not full["errors"]:
            run.commit(f"commit {at}")
            base = run.check()
        else:
            world.git(run.repo, "reset", "-q", "--hard")
            before.random = run.model.random
            run.model = before
    return run.seen


def merging(world: World, seed: int, commits: int) -> Counter[str]:
    """Commits on a branch that drafts its acts, each third one the merge of a commit of the default branch."""
    run = Run(world, f"topic-{seed}", Model(seed, "topic"))
    upstream = Model(seed + 1000, "upstream")
    world.git(run.repo, "checkout", "-q", "-b", "topic")
    run.model.drafted = True
    run.stage()
    run.commit("draft every act")
    for at in range(commits):
        if at % 3 != 2:
            base = run.check()
            run.model.step(base["errors"])
            run.compare(base, run.stage(), f"seed {seed}, commit {at}")
            run.commit(f"commit {at}")
            continue
        world.git(run.repo, "checkout", "-q", "main")
        run.model, topic = upstream, run.model
        upstream.step([])
        run.stage()
        run.commit(f"upstream {at}")
        run.model = topic
        for path in (REC_3,):
            topic.entries[path], topic.held[path] = list(upstream.entries[path]), upstream.held[path]
        topic.target, topic.keys = upstream.target, dict(upstream.keys)
        world.git(run.repo, "checkout", "-q", "topic")
        base = run.check()
        world.git(run.repo, "merge", "-q", "--no-commit", "--no-ff", "main")
        changed = run.stage()
        run.compare(base, changed, f"seed {seed}, the merge {at}")
        run.commit(f"merge {at}")
        run.seen["merges"] += 1
    return run.seen


@pytest.mark.parametrize("commits,seeds,must", [
    pytest.param(lambda world, seed: generated(world, seed, True, 7), (214, 310), {"from red", "in other words"},
                 id="a-red-base"),
    pytest.param(lambda world, seed: generated(world, seed, False, 7), (300, 423), {"from green"}, id="a-green-base"),
    pytest.param(lambda world, seed: merging(world, seed, 7), (515, 645), {"merges", "in other words"},
                 id="a-drafting-branch")])
def test_ac74_the_hook_refuses_what_the_full_check_gives_less_what_the_base_gives(world, commits, seeds, must):
    """The seeds are those of a search whose commits decide the most; `must` keeps them so."""
    seen: Counter[str] = Counter()
    for seed in seeds:
        seen += commits(world, seed)
    assert all(seen[kind] for kind in must | {"refused elsewhere"}), f"the commits decide too little: {dict(seen)}"
