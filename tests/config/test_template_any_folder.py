"""A file-name template that opens with `**/`: the names it numbers at any depth, those it leaves alone, and the places
where the mark is refused. Red until the mark is built: every template that holds `**` breaks rule T5 today."""

from __future__ import annotations

from support.folders import MARKED, Project, keps, located, ok, project, shown, text

NUMBERED = {7: "keps/7-a/README.md", 8: "keps/sig-a/8-b/README.md", 9: "keps/sig-a/addons/9-c/README.md",
            10: "keps/sig-a/8-b/10-d/README.md"}
NO_CANDIDATE = ("keps/sig-a/8-b/notes.md", "keps/sig-a/README.md", "keps/sig-a/x-8-b/README.md", "docs/8-b/README.md")
REFUSED = ("**", "**/", "**/**/{n}.md", "a/**/{n}.md", "**{n}.md", "*/{n}.md", "{n}/**/x.md")


def validated(made: Project, template: str):
    made.configure(keps(template))
    return made.tessr("setup", "validate", "--worktree", "--json")


def test_a_marked_template_numbers_a_file_at_any_depth_and_leaves_the_others(world):
    # refs: AC-draft-7a1c9d-2
    made = project(world, keps(), {path: text(f"Document {path}") for path in (*NUMBERED.values(), *NO_CANDIDATE)})
    made.init()
    assert made.rows() == {number: ("active", path.removeprefix("keps/")) for number, path in NUMBERED.items()}, \
        "each number at the one file that states it, its folder in the Locator, and no other row"
    assert made.counter() == 10
    ok(made.tessr("check"))
    for path in NO_CANDIDATE:
        refused = made.tessr("adopt", path, "--json")
        assert refused.code == 1 and refused.error()["code"] == "E-ADOPT-OUTSIDE", f"{path}: {shown(refused)}"
    for number, path in NUMBERED.items():
        assert made.path_of(f"KEP-{number}") == path


def test_a_padded_number_and_a_zero_are_refused_in_every_folder(world):
    # refs: AC-draft-7a1c9d-2
    """With the file itself numbered, `**/{n}-{title}.md`, where the finding without folders is `E-FORM-NAME` today."""
    made = project(world, keps("**/{n}-{title}.md"), {"keps/sig-a/8-b.md": text("B")})
    made.init()
    named = ["keps/sig-a/0000-f.md", "keps/sig-a/0752-e.md", "keps/sig-a/addons/0753-g.md"]
    made.write({path: text(path) for path in named})
    made.git("add", "-A")
    judged = made.tessr("check", "--tree", "staged")
    assert judged.code == 1 and sorted(located(judged)) == [("E-FORM-NAME", path) for path in named], shown(judged)


def test_a_padded_folder_and_a_zero_folder_are_never_entries(world):
    # refs: AC-draft-7a1c9d-2
    made = project(world, keps(), {"keps/sig-a/8-b/README.md": text("B"), "keps/sig-a/0752-e/README.md": text("E")})
    assert "KEP-752" not in ok(made.tessr("setup", "detect", "keps", "--plan")).out
    refused = made.tessr("adopt", "keps/sig-a/0752-e/README.md", "--plan")
    assert refused.code == 1, shown(refused)
    made.write({"keps/sig-a/0000-f/README.md": text("F")})
    refused = made.tessr("adopt", "keps/sig-a/0000-f/README.md", "--plan")
    assert refused.code == 1, shown(refused)


def test_the_mark_stands_once_at_the_start_and_nowhere_else(world):
    # refs: AC-draft-7a1c9d-2
    made = project(world, keps(MARKED), {})
    for template in (MARKED, "**/{PREFIX}-{n:03}.md"):
        made.configure(keps(template))
        accepted = made.tessr("setup", "validate", "--worktree")
        assert (accepted.code, accepted.out) == (0, "valid (worktree)\n"), f"{template}: {shown(accepted)}"
    for template in REFUSED:
        refused = validated(made, template)
        errors = refused.error()
        assert refused.code == 1 and [(error["code"], error["location"]) for error in errors] == [
            ("E-CONFIG-SCHEMA", ".tessera/registries.toml#registries.keps.storage.file_name")], \
            f"{template}: {shown(refused)}"
        assert template in errors[0]["found"], f"{template}: {errors[0]}"
