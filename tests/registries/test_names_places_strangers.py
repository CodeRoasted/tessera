"""What somebody who can push decides, met where an Entry's place or a change of names is judged: the bytes of a commit
or of a Ledger commit, how many documents a branch holds, a link in the place of a document, and the words of a title."""

from __future__ import annotations

import json
import os

import pytest

from support.coins import KINDS, LEDGER, MOVES, Coins, Clone, page, place, registries, storage, written
from support.exchanged import Names, document
from support.recording_git import recorded, recording
from support.spent import MOST_TIMES, ON_LINUX, _engine, spent
from support.strangers import KINDS as TRIES
from support.strangers import WRITTEN, amended, loose
from support.world import SYMLINKS, World, local_repo_with, run_bounded, write_lf

DIGITS = "9" * 5_000


def codes(world: World, repo, *argv: str) -> tuple[int, list[tuple[str, str]]]:
    result = world.tessr(repo, *argv, "--json")
    answer = result.json()
    errors = answer.get("errors") or ([answer["error"]] if "error" in answer else [])
    return result.code, [(each["code"], each["location"]) for each in errors]


# -- numbers and dates ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("line", [f"mint {DIGITS} Gold", f"title {DIGITS} Gold", "mint \u00b2 Gold", "title \u0663 Gold"],
                         ids=["long-mint", "long-title", "superscript", "another-script"])
def test_a_number_in_an_older_ledger_commit_that_is_none_stops_no_command(world, line):
    # refs: AC-draft-32c1f8-4, ADR-draft-32c1f8-13.2.3, AC-648
    coins = Coins(world, "file")
    his = coins.b
    view = next(ref for ref in his.git("for-each-ref", "--format=%(refname)").splitlines()
                if ref.startswith("refs/tessera/") and ref.endswith("/coins"))
    head = his.git("rev-parse", view)
    odd = amended(world, his.repo, head, op=f"{line}\n")
    sound = amended(world, his.repo, odd, op=his.git("show", f"{head}:op") + "\n")
    his.git("push", "-q", "origin", f"{sound}:{LEDGER}")
    his.fetch()
    his.branch("work")
    his.put(1, "Changed", "Another text.")
    his.stage()
    assert codes(world, his.repo, "check", "--tree", "staged") == (0, [])
    assert codes(world, his.repo, "brief", "COIN-2") == (0, [])


def test_a_commit_whose_date_is_no_day_stops_no_command_where_names_changed_hands(world):
    # refs: ADR-draft-32c1f8-13.2.3, AC-draft-32c1f8-4, ADR-5.2
    names = Names(world)
    names.on_main(lambda: write_lf(names.repo / "main.md", "On main.\n"))
    tree, parent = names.git("rev-parse", "HEAD^{tree}"), names.git("rev-parse", "HEAD")
    data = (f"tree {tree}\nparent {parent}\nauthor A <a@example.invalid> 1767312000 +0000\n"
            f"committer A <a@example.invalid> {DIGITS} +0000\n\nodd\n")
    made = run_bounded(["git", "hash-object", "-t", "commit", "-w", "--literally", "--stdin"], cwd=names.repo, env=world.env,
                       input=data.encode("ascii"), capture_output=True)
    names.git("reset", "-q", "--hard", made.stdout.decode("ascii").strip())
    names.holds({"old": document(6), "other": document(5)})
    assert codes(world, names.repo, "check", "--tree", "staged") == \
        (1, [("E-ENTRY-UNBOUND", "docs/adr/old.md"), ("E-ENTRY-UNBOUND", "docs/adr/other.md")])


# -- how many documents ----------------------------------------------------------------------------------------------------

def rows(count: int, title: str) -> list[tuple[int, str, str]]:
    return [(number, f"{title} {number}", "b") for number in range(1, count + 1)]


def retitled(world: World, kind: str, count: int, name: str):
    """A branch that gives each of `count` documents another title and another text."""
    files = {place("file", row[0]): page(*row) for row in rows(count, "First")} if kind == "file" else \
        {storage(kind): written(kind, rows(count, "First"))}
    repo = local_repo_with(world, files, registries(kind), name, adopt=(storage(kind),))
    world.git(repo, "switch", "-q", "-c", "work")
    clone = Clone(world, repo, kind, remote=False)
    clone.holds(rows(count, "Other"))
    clone.stage()
    return repo


@pytest.mark.parametrize("kind", KINDS)
def test_no_command_line_of_git_grows_with_the_documents_of_a_branch(world, kind):
    # refs: ADR-draft-32c1f8-13.2.2, AC-649, ADR-5.2
    longest = []
    for count in (4, 40):
        repo = retitled(world, kind, count, f"of-{count}")
        env, log = recording(world, f"recording-{count}")
        kept = dict(world.env)
        world.env.update(env)
        world.tessr(repo, "system", "engine", "stop")
        answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
        assert len(answer["retitled"]) == count, "the premise"
        world.env.clear()
        world.env.update(kept)
        longest.append(max(sum(len(arg) for arg in argv[2:]) for argv in recorded(log)))
    assert longest[1] <= longest[0] + 20, longest


@ON_LINUX
def test_the_time_of_a_file_whose_every_row_stands_twice_grows_with_its_length(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, ADR-9.2
    taken = []
    for count in (0, 3_000, 12_000):
        repo = local_repo_with(world, {storage("table"): written("table", rows(max(count, 1), "First"))},
                               registries("table"), f"of-{count}", adopt=(storage("table"),))
        world.git(repo, "switch", "-q", "-c", "work")
        write_lf(repo / storage("table"), written("table", rows(max(count, 1), "First") + rows(count, "Other")))
        world.git(repo, "add", "-A")
        world.tessr(repo, "status")
        engine = _engine(repo)
        before = spent(engine)
        code, errors = codes(world, repo, "check", "--tree", "staged")
        taken.append(spent(engine) - before)
        assert (code, len(errors)) == (int(count > 0), count), "the premise"
        world.tessr(repo, "system", "engine", "stop")
    fixed, short, long = taken
    assert long - fixed <= MOST_TIMES * max(short - fixed, 0.15), taken


# -- a link in the place of a document -----------------------------------------------------------------------------------------

@SYMLINKS
@pytest.mark.parametrize("staged", [False, True], ids=["on-the-disk", "staged"])
@pytest.mark.parametrize("name", ["old", "third"])
def test_a_link_to_a_document_outside_gives_no_number_and_shows_no_word_of_it(world, name, staged):
    # refs: AC-draft-32c1f8-6, ADR-draft-32c1f8-13.2.6, ADR-5.2
    names = Names(world)
    outside = names.root / "outside.md"
    write_lf(outside, document(5) + "\nzqxsecretqzx\n")
    path = names.repo / f"docs/adr/{name}.md"
    (names.repo / "docs/adr/old.md").unlink()
    os.symlink(outside, path)
    if staged:
        names.git("add", "-A")
    said = ""
    for argv in (("check",), ("brief", "DEC-5"), ("relink", "DEC-5", f"docs/adr/{name}.md"), ("adopt", "docs/adr"),
                 ("sync", "--plan")):
        ran = world.tessr(names.repo, *argv)
        said += ran.out + ran.err
        assert "error[E-ENGINE" not in ran.err, (argv, ran)
    assert codes(world, names.repo, "check")[1] == [("E-ENTRY-UNBOUND", "docs/adr/old.md")]
    assert "zqxsecretqzx" not in said and outside.read_text("utf-8").endswith("zqxsecretqzx\n")


# -- a title ---------------------------------------------------------------------------------------------------------------------

def steps(value: object) -> list[str]:
    """Every `next` of a JSON answer."""
    if isinstance(value, dict):
        return [text for key, each in value.items() for text in
                ([each] if key == "next" and isinstance(each, str) else steps(each))]
    return [text for each in value for text in steps(each)] if isinstance(value, list) else []


@pytest.mark.parametrize("text", WRITTEN, ids=TRIES)
@pytest.mark.parametrize("kind", KINDS)
def test_no_word_of_a_title_at_the_place_of_another_document_is_a_word_of_a_next_line(world, kind, text):
    # refs: AC-647, ADR-26.2.24.14, AC-648, AC-649
    coins = Coins(world, kind)
    hers, his, at = coins.a, coins.b, place(kind, 3)
    hers.branch("first")
    hers.minted(f"g {text}")
    hers.push("first")
    his.fetch()
    his.branch("second")
    his.put(3, f"d {text}", "His own.")
    his.write("n.md", "His coin is COIN-3.\n")
    his.save()
    hers.put(3, f"e {text}", "Another text.")
    hers.save()
    found = []
    for clone, argv in [(hers, ("check", "--tree", "HEAD")), (his, ("check", "--tree", "HEAD")), (his, ("resolve", "COIN-3")),
                        (his, ("adopt", at, "--plan")), (his, ("relink", "COIN-3", at, "--now"))]:
        given = steps(json.loads(world.tessr(clone.repo, *argv, "--json").out))
        shown = world.tessr(clone.repo, *argv)
        given += [line.split("next: ", 1)[1] for line in (shown.out + shown.err).splitlines() if "next: " in line]
        assert given, (argv, shown)
        found += [(argv, step) for step in given if loose(step)]
    assert found == []


# -- a line of the Moves file ----------------------------------------------------------------------------------------------------

@ON_LINUX
def test_the_time_of_a_moves_file_whose_lines_wait_for_one_another_grows_with_its_length(world):
    # refs: AC-draft-32c1f8-3, ADR-draft-32c1f8-13.2.2, ADR-5.2
    taken = []
    for count in (1, 400, 1_600):
        texts = {f"a{'bcdefghijk'[number % 10]}{'x' * (number // 10 % 10)}{'y' * (number // 100 % 10)}{'z' * (number // 1000)}w":
                 f"# Page {number}\n\nOnly {number}.\n" for number in range(count)}
        repo = local_repo_with(world, {f"docs/coins/{name}.md": text for name, text in texts.items()},
                               registries("file").replace('file_name = "{PREFIX}-{n}.md"\n', ""), f"of-{count}", adopt=("docs/coins",))
        world.git(repo, "switch", "-q", "-c", "work")
        held = {line.split("\t")[-2] if not line.endswith(".md") else line.split("\t")[-1]: line for line in
                world.git(repo, "show", f"{LEDGER}:entries").splitlines() if ".md" in line}
        numbers = sorted((int(line.split("\t")[0]), next(part for part in line.split("\t") if part.endswith(".md"))) for line in held.values())
        write_lf(repo / MOVES, "".join(f"relink\tCOIN-{number}\tdocs/coins/{after}\n"
                                       for (number, _), (_, after) in zip(numbers, numbers[1:])))
        world.git(repo, "add", "-A")
        world.tessr(repo, "status")
        engine = _engine(repo)
        before = spent(engine)
        code, _ = codes(world, repo, "check", "--tree", "staged")
        taken.append(spent(engine) - before)
        assert code == int(count > 1), "the premise"
        world.tessr(repo, "system", "engine", "stop")
    fixed, short, long = taken
    assert long - fixed <= MOST_TIMES * max(short - fixed, 0.15), taken
