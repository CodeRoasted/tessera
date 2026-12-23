"""`tessr registry move` to a template that opens with `**/`: the declaration changes, no document moves, and the lists
relative to the storage path follow it. Red until the mark is built: the template is refused, rule T5."""

from __future__ import annotations

from support.folders import (HEAD, Project, keps, located, nexts, ok, project, read_lines, shown, text)

NODE = "{n}-{title}/README.md"
WIDEN = ("registry", "move", "keps", "--path", "keps", "--template", f"**/{NODE}")
DOCUMENTS = {"keps/sig-node/1-one/README.md": text("One"), "keps/sig-node/4-four/README.md": text("Four")}
TWO = "keps/sig-a/2-two/README.md"
LIST = "keps/sig-node/9-old/**"


def group(world, registries: str, more: dict[str, str] | None = None) -> Project:
    """The Registry `keps` over `keps/sig-node` alone, `KEP-1` and `KEP-4` adopted, `keps/sig-a/2-two` in none."""
    made = project(world, registries, {**DOCUMENTS, TWO: text("Two"), **(more or {})})
    made.init()
    assert sorted(made.rows()) == [1, 4]
    return made


def test_a_widening_moves_no_file_and_the_ledger_records_the_new_places(world):
    # refs: AC-draft-7a1c9d-9
    made = group(world, keps(NODE, path="keps/sig-node"))
    documents = {path: data for path, data in made.files().items() if path.startswith("keps/")}
    planned = ok(made.tessr(*WIDEN, "--plan"))
    lines = planned.out.splitlines()
    for line in ('-path = "keps/sig-node"', '+path = "keps"', f'-file_name = "{NODE}"', f'+file_name = "**/{NODE}"'):
        assert line in lines, f"{line!r} is no line of the plan:\n{planned.out}"
    assert "git mv" not in planned.out, shown(planned)
    ok(made.tessr(*WIDEN))
    assert {path: data for path, data in made.files().items() if path.startswith("keps/")} == documents
    made.git("commit", "-q", "--no-verify", "-m", "widen it")
    made.push()
    ok(made.tessr("sync"))
    assert {path: data for path, data in made.files().items() if path.startswith("keps/")} == documents
    rows = made.rows()
    assert (rows[1], rows[4]) == (("active", "sig-node/1-one/README.md"), ("active", "sig-node/4-four/README.md"))
    judged = made.tessr("check")
    assert judged.code == 1 and located(judged) == [("E-ENTRY-UNREGISTERED", TWO)], shown(judged)
    ok(made.tessr("adopt", TWO))
    assert made.rows()[2] == ("active", "sig-a/2-two/README.md")
    ok(made.tessr("check"))


def test_a_widening_moves_the_storage_lists_and_leaves_the_citation_lists(world):
    # refs: AC-draft-7a1c9d-9
    listed = f'\n[citations]\nhistory = ["{LIST}"]\n'
    registries = keps(NODE, path="keps/sig-node", exclude=("9-old/**",), include=("notes.md",)) + listed
    made = group(world, registries, {"keps/sig-node/9-old/README.md": text("Old"), "keps/sig-node/1-one/pic.txt": "a picture\n"})
    planned = ok(made.tessr(*WIDEN, "--plan"))
    assert '+exclude = ["sig-node/9-old/**"]' in planned.out.splitlines(), shown(planned)
    assert '+include = ["sig-node/notes.md"]' in planned.out.splitlines(), shown(planned)
    assert not [line for line in planned.out.splitlines() if line[:1] in "+-" and LIST in line], shown(planned)
    assert "git mv" not in planned.out, shown(planned)
    ok(made.tessr(*WIDEN))
    written = (made.clone / ".tessera/registries.toml").read_text("utf-8")
    assert f'history = ["{LIST}"]' in written and (made.clone / "keps/sig-node/1-one/pic.txt").is_file(), written


def test_a_move_from_one_marked_template_to_another_keeps_every_folder(world):
    # refs: AC-draft-7a1c9d-14
    made = project(world, keps(), {TWO: text("Two"), "keps/sig-b/addons/3-three/README.md": text("Three")})
    made.init()
    move = ("registry", "move", "keps", "--template", "**/{n:04}-{title}/README.md")
    planned = ok(made.tessr(*move, "--plan"))
    assert [line for line in planned.out.splitlines() if line.startswith("git mv ")] == [
        f"git mv {TWO} keps/sig-a/0002-two/README.md",
        "git mv keps/sig-b/addons/3-three/README.md keps/sig-b/addons/0003-three/README.md"], shown(planned)
    ok(made.tessr(*move))
    assert (made.clone / "keps/sig-a/0002-two/README.md").is_file(), sorted(made.files())


def test_the_plan_of_a_widening_says_what_it_will_read_and_ends_with_the_sync(world):
    # refs: AC-draft-7a1c9d-12
    made = project(world, keps(NODE, path="keps/sig-node"), {**DOCUMENTS, "keps/sig-a/5-five/README.md": text("Five")},
                   deleted={"keps/sig-a/6-six/README.md": text("Six")})
    made.init()
    refs = made.refs()
    planned = ok(made.tessr(*WIDEN, "--plan"))
    assert read_lines(planned) == ["read: keps now reaches keps/**: 1 removed number recorded, counter 4 to 6"], \
        shown(planned)
    told = [line.removeprefix("next: ") for line in planned.out.splitlines() if line.startswith("next: ")] + nexts(planned)
    assert told and told[-1].endswith("tessr sync"), shown(planned)
    assert made.refs() == refs, "a plan moved a ref"
    assert HEAD in (made.clone / ".tessera/registries.toml").read_text("utf-8")
