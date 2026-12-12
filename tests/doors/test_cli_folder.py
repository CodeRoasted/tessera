"""A command run in a folder above its one Tessera clone (ADR-37.2.3): it reads the clone (AC-552), answers what the
same read answers inside it, its paths written from the folder (AC-553), and refuses every command that changes it
(AC-556)."""

from __future__ import annotations

import os
import subprocess

import pytest

from support.above import bare_clone, clone_paths, same_from_folder, unread, widget
from support.mcp import Mcp
from tessr.doors.client import Client, clone_header
from support.world import COMMAND_SECONDS, write_lf

READS = (("brief", "DOC-1"), ("brief", "DOC-1", "--short"), ("brief", "Ledger"), ("resolve", "DOC-1"), ("status",),
         ("status", "doc"), ("check",))
"""AC-553's reads of the command line, each run with `--json`."""
TOOLS = (("resolve", {"address": "DOC-1"}), ("cites", {"address": "DOC-2"}), ("citers", {"address": "DOC-1"}),
         ("brief", {"address": "DOC-1"}), ("brief", {"address": "DOC-1", "short": True}), ("check", {}),
         ("list", {"registry": "doc"}), ("kinds", {}))
"""AC-553's tools of the MCP door, each with the arguments it takes; its `hint` tool is not built (ADR-22), and the
hint's own answer is compared at the folder by AC-554's test."""
CLONE_LINE = "clone: widget, below this folder\n"


def answered(world, folder, *argv: str) -> dict:
    result = world.tessr(folder, *argv, "--json")
    assert result.err == "", f"tessr {' '.join(argv)} in {folder}: {result}"
    return result.json()


# -- AC-552 ---------------------------------------------------------------------------------------------------------

def test_ac552_the_one_clone_below_is_read(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    brief = answered(world, ws, "brief", "DOC-1")
    assert (brief["clone"], brief["node"]["address"]) == ("widget", "DOC-1"), brief
    resolved = answered(world, ws, "resolve", "DOC-1")
    assert (resolved["clone"], resolved["path"]) == ("widget", "widget/docs/doc/DOC-1.md"), resolved
    status = world.tessr(ws, "status")
    assert status.code == 0 and status.out.startswith(CLONE_LINE), status
    for rel in ("docs", "."):
        inside = answered(world, repo / rel, "brief", "DOC-1")
        assert "clone" not in inside and inside["node"]["path"] == "docs/doc/DOC-1.md", (rel, inside)


def test_ac552_what_is_no_candidate_is_not_read(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    gizmos = [bare_clone(world, ws / rel, "gizmo") for rel in (".hidden/gizmo", "deep/a/b/gizmo")]
    gizmos.append(bare_clone(world, repo / "vendor/gizmo", "gizmo"))
    world.git(ws.parent, "init", "-q", str(ws / "other"))
    try:
        os.symlink(repo, ws / "alias", target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"this machine makes no symbolic link: {exc}")
    for argv in (("brief", "DOC-1"), ("status",)):
        result = world.tessr(ws, *argv, "--json")
        assert result.code == 0 and "gizmo" not in result.out and "alias" not in result.out, (argv, result)
        assert result.json()["clone"] == "widget", result
    assert unread(*gizmos) == []


def test_ac552_two_levels_down_through_a_superprojects_ignore_file(world):
    sp = world.repo("sp")
    write_lf(sp / ".gitignore", "/group/\n")
    world.commit_all(sp, "ignore")
    widget(world, "sp/group/widget")
    assert answered(world, sp, "brief", "DOC-1")["clone"] == "group/widget"


def test_ac552_a_linked_worktree_is_a_clone(world):
    repo = widget(world, "widget")
    ws2 = world.root / "ws2"
    ws2.mkdir()
    world.git(repo, "worktree", "add", "-q", "-b", "side", str(ws2 / "wt"))
    world.clones.append(ws2 / "wt")
    brief = answered(world, ws2, "brief", "DOC-1")
    assert (brief["clone"], brief["node"]["path"]) == ("wt", "wt/docs/doc/DOC-1.md"), brief


# -- AC-553 ---------------------------------------------------------------------------------------------------------

def test_ac553_every_read_of_the_command_line_is_the_clones_own(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    paths = clone_paths(repo)
    for argv in READS:
        inside = answered(world, repo, *argv)
        same_from_folder(answered(world, ws, *argv), inside, "widget", paths, " ".join(argv))
        assert answered(world, repo, *argv) == inside, f"{' '.join(argv)}: the clone's answer changed once read above"
    finding = answered(world, ws, "check")["errors"][0]
    assert finding["location"].startswith("widget/docs/doc/DOC-2.md:"), finding
    outline = answered(world, ws, "brief", "DOC-1", "--short")["node"]
    assert outline["path"] == "widget/docs/doc/DOC-1.md", outline


def test_ac553_every_tool_of_the_mcp_door_is_the_clones_own(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    paths = clone_paths(repo)
    doors = {name: Mcp(world, folder) for name, folder in (("ws", ws), ("widget", repo))}
    try:
        for tool, arguments in TOOLS:
            above, inside = (doors[name].data(tool, arguments) for name in ("ws", "widget"))
            same_from_folder(above, inside, "widget", paths, f"the MCP tool {tool} {arguments}")
    finally:
        for door in doors.values():
            door.close()


def test_ac553_the_text_answer_too(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    for argv in (("brief", "DOC-1"), ("check",), ("status", "doc"), ("resolve", "DOC-1")):
        above, inside = world.tessr(ws, *argv), world.tessr(repo, *argv)
        assert above.code == inside.code and above.out.startswith(CLONE_LINE), (argv, above)
        shown = above.out[len(CLONE_LINE):]
        for stream, at, there in (("stdout", shown, inside.out), ("stderr", above.err, inside.err)):
            assert at == there.replace("docs/", "widget/docs/"), f"{argv} {stream}:\n{at}\n---\n{there}"


# -- AC-556 ---------------------------------------------------------------------------------------------------------

def state(repo) -> str:
    """The clone's working tree, index and refs, as git lists them."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True,
                              timeout=COMMAND_SECONDS).stdout.decode()
    return git("status", "--porcelain=v2", "--untracked-files=all", "--ignored") + git("ls-files", "-s") + \
        git("for-each-ref") + git("rev-parse", "HEAD")


def test_ac556_a_command_that_changes_the_clone_is_refused(world):
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    before = state(repo)
    for argv in (("mint", "doc", "Next step"), ("draft", "start"), ("sync",), ("retire", "DOC-1", "--reason", "gone",
                 "--force"), ("system", "fetch"), ("system", "mcp", "close")):
        result = world.tessr(ws, *argv, "--json")
        error = result.error()
        quoted = " ".join(f'"{word}"' if " " in word else word for word in argv)
        assert (result.code, error["code"], error["next"]) == (
            1, "E-ROOT-WRITE", f"cd widget && tessr {quoted} --json"), (argv, result)
        assert state(repo) == before, argv
    text = world.tessr(ws, "mint", "doc", "Next step")
    assert text.code == 1 and 'next: cd widget && tessr mint doc "Next step"' in text.err, text


def test_ac556_init_and_setup_act_on_the_folders_own_repository(world):
    sp = world.repo("sp")
    write_lf(sp / ".gitignore", "/group/\n")
    world.commit_all(sp, "ignore")
    widget(world, "sp/group/widget")
    for argv in (("init", "--plan"), ("setup", "validate")):
        result = world.tessr(sp, *argv)
        assert "group/widget" not in result.out + result.err and "E-ROOT" not in result.out + result.err, (argv, result)


def test_ac556_what_needs_no_clone(world):
    ws = world.root / "ws"
    widget(world, "ws/widget")
    explained = world.tessr(ws, "explain", "E-ROOT-WRITE")
    assert explained.code == 0 and "E-ROOT-WRITE" in explained.out, explained


def test_the_hint_reads_the_clone_below(world):
    ws = world.root / "ws"
    widget(world, "ws/widget")
    hint = answered(world, ws, "system", "hint", "how does the Ledger work")
    assert hint["clone"] == "widget" and [item["address"] for item in hint["items"]] == ["LEX-1"], hint


def test_ac556_the_engine_refuses_a_write_that_names_its_clone_from_the_folder(world):
    """ADR-37.2.3: a request carrying `X-Tessera-Clone` is a read; the engine refuses any other row `E-ROOT-WRITE`
    before anything runs, its answer naming the clone, whatever door sent it."""
    repo = widget(world, "ws/widget")
    before = state(repo)
    status, answer = Client(repo, clone_header("widget")).request(
        "POST", "/v1/mint", {"registry": "doc", "title": "Next step", "provisional": False, "plan": False})
    errors = answer["error"] if isinstance(answer["error"], list) else [answer["error"]]
    assert (status, [error["code"] for error in errors], answer["clone"]) == (422, ["E-ROOT-WRITE"], "widget"), answer
    assert state(repo) == before


def test_ac553_a_refusal_and_a_finding_are_written_from_the_folder(world):
    """AC-553: a refusal read from the folder names the clone, and the folders `check`'s summary counts findings in
    are written from the folder, as its `--path` selection reads them."""
    ws = world.root / "ws"
    repo = widget(world, "ws/widget")
    refused = world.tessr(ws, "brief", "DOC-99", "--json")
    assert refused.code == 1 and refused.json()["clone"] == "widget", refused
    write_lf(repo / "docs/doc/DOC-1.md", "# DOC-1 — Notes\n\nSee DOC-77.\n")
    above, inside = (world.tessr(folder, "check") for folder in (ws, repo))
    assert above.code == inside.code == 1 and "by folder:\n  2  docs/doc\n" in inside.out, inside
    assert above.out.split("\n", 1)[1] == inside.out.replace("  2  docs/doc\n", "  2  widget/docs/doc\n").replace(
        "docs/doc/DOC-", "widget/docs/doc/DOC-"), (above.out, inside.out)
    selected = world.tessr(ws, "check", "--path", "widget/docs/doc/DOC-1.md")
    assert "1 shown" in selected.out and "widget/docs/doc/DOC-1.md:3:5: DOC-77" in selected.err, selected
    assert "DOC-9 " not in selected.err, selected


def test_e_root_write_quotes_each_operand_as_every_next_line_does(world):
    """UGD-20.1: the `next:` line quotes each operand with the house function, the clone's path after `cd` included:
    double quotes around a blank, the single-quoted form for an operand holding `$`."""
    ws = world.root / "w s"
    widget(world, "w s/my widget")
    result = world.tessr(ws, "mint", "doc", "Costs in $", "--json")
    assert result.error()["next"] == "cd \"my widget\" && tessr mint doc 'Costs in $' --json", result
