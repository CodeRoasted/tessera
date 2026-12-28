"""A knowledge folder that Tessera finds by itself is read only where it belongs to the account or to root
(ADR-40.2.9), judged as three accounts of one machine (`support/kbaccounts.py`): `user` runs every command,
`other` and root own what it finds, and `shared` is root's folder that all may write in. What one account can prove is in
test_client_kb_owner_alone.py.

A refusal here is its words, and also this: nothing printed holds the word, no engine runs, and no file below the folder
that holds everything was made or changed."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pytest

from support.hint import HINT_DEADLINE_SHIM
from support.kbaccounts import ROOT, Accounts, Said
from support.kbfolders import FILE, OTHER, OURS, PRIVATE, SWAP, TRUST, Files, answers, calls, refusal
from support.world import WAIT_SECONDS, write_sitecustomize

UNREACHABLE = "E-ENGINE-UNREACHABLE"
EXPECTED = "a knowledge folder that you or root own, with the folders that hold it, or one that you name"
CACHE = "a cache folder that you or root own, and in it a tessera/ of yours"
CACHE_NEXT = "set XDG_CACHE_HOME to a folder of yours, then run the command again"
BRIEF = ("brief", "ADR-1")


@pytest.fixture
def three(world, monkeypatch, capsys):
    accounts = Accounts(world, Files(world.root / "exported", monkeypatch, capsys))
    try:
        yield accounts
    finally:
        accounts.end()


@pytest.fixture
def here(three) -> Path:
    """The user's own folder in `shared`."""
    return three.folder(three.shared / "a", three.user)


def away(folder: Path) -> str:
    """The `next:` where `folder` is the one that holds `.tessera/`."""
    return f"run it outside {folder}, and leave it to a person to name this knowledge folder in TESSR_KB_DIR"


def unread(three, ask) -> Said:
    """What `ask` gives, a command of the user's that read, wrote and started nothing."""
    before = three.tree(three.root)
    said = ask()
    assert PRIVATE not in str(said), said
    assert three.engines() == [], f"an engine was started: {said}"
    assert three.tree(three.root) == before, f"a file was written: {said}"
    return said


def refuses(three, cwd: Path, *argv: str, location: Path, found: str | None = None, following: str | None = None,
            expected: str = EXPECTED, env: dict[str, str] | None = None) -> dict[str, str]:
    """The user's `tessr <argv>` in `cwd` is refused, each part as given; what of the refusal the test may read further."""
    said = unread(three, lambda: three.tessr(three.user, cwd, *argv, env=env))
    parts = refusal(said.err or str(said))
    assert (said.code, said.out, parts["code"], parts["location"], parts["expected"]) == \
        (2, "", UNREACHABLE, str(location), expected), said
    assert found is None or parts["found"] == found, said
    assert following is None or parts["next"] == following, said
    return parts


def prints(said: Said, word: str) -> bool:
    return said.code == 0 and word in said.out and not [other for other in (OURS, OTHER, PRIVATE)
                                                        if other != word and other in str(said)]


@pytest.mark.parametrize("below", [".", "deep/er"])
def test_no_command_reads_a_folder_that_another_account_put_above(three, here, below):
    # refs: AC-661
    three.held(three.shared, PRIVATE, three.other)
    cwd = three.folder(here / "deep/er", three.user) if below != "." else here
    location = three.shared / ".tessera"
    for argv in (("status",), BRIEF, ("find", "adr", "decision"), ("system", "hint", "ADR-1"),
                 ("kb", "merge", "--out", str(here / "m.kb.zip"))):
        refuses(three, cwd, *argv, location=location, found=f"{location}, which belongs to {three.other}",
                following=away(three.shared))


def test_the_first_of_the_three_folders_that_fails_is_named(three):
    # refs: AC-661
    user, other = three.user, three.other
    above = three.folder(three.shared / "above", other)
    three.held(above, PRIVATE, user)
    refuses(three, above, *BRIEF, location=above, found=f"{above}, which belongs to {other}", following=away(above))
    for name, tessera in (("of-the-user", user), ("of-root", ROOT)):
        place = three.folder(three.shared / name, user)
        kb = three.held(place, PRIVATE, other, tessera=tessera)
        refuses(three, place, *BRIEF, location=kb, found=f"{kb}, which belongs to {other}", following=away(place))


@pytest.mark.parametrize("name", [".tessera", ".tessera/kb"])
def test_a_link_of_another_account_is_refused_wherever_it_leads(three, here, name):
    # refs: AC-661
    kept = three.held(three.folder(three.root / "kept", three.user), PRIVATE, three.user)
    target = kept if name.endswith("kb") else kept.parent
    link = here / name
    if name.endswith("kb"):
        three.folder(link.parent, three.user)
    three.link(link, target, three.other)
    refuses(three, here, *BRIEF, location=link, following=away(here),
            found=f"{link}, a link of {three.other} to {target}, which belongs to {three.user}")
    three.as_root("rm", str(link))
    three.link(link, three.root / "missing", three.other)
    refuses(three, here, *BRIEF, location=link, following=away(here),
            found=f"{link}, a link of {three.other} to {three.root / 'missing'}")


def test_the_user_s_link_is_judged_by_each_thing_on_its_way(three, here):
    # refs: AC-661
    """The last stands in a folder of the other account, which can put another in its place at any time."""
    user, other = three.user, three.other
    three.folder(here / ".tessera", user)
    link = here / ".tessera/kb"
    theirs = three.filled(three.root / "theirs", PRIVATE, other)
    kept = three.filled(three.root / "kept", PRIVATE, user)
    through = three.link(three.shared / "x", kept, other)
    between = three.folder(three.shared / "between", other)
    three.link(between / "y", kept, user)
    for target, fails in ((theirs, theirs), (through, through), (between / "y", between)):
        three.link(link, target, user)
        parts = refuses(three, here, *BRIEF, location=link, following=away(here))
        assert parts["found"] == f"{link}, a link of {user} to {fails}, which belongs to {other}", parts
        three.as_root("rm", str(link))


def test_a_refused_folder_is_not_passed_over_for_one_of_root_s_above(three):
    # refs: AC-661
    three.held(three.shared, PRIVATE, ROOT)
    place = three.folder(three.shared / "b", three.other)
    three.held(place, PRIVATE, three.other)
    refuses(three, three.folder(place / "c", three.user), *BRIEF, location=place, following=away(place))


def test_a_tessera_folder_of_another_account_with_no_kb_is_passed(three):
    # refs: AC-661
    three.held(three.shared, OURS, ROOT)
    place = three.folder(three.shared / "b", three.other)
    three.folder(place / ".tessera", three.other)
    said = three.tessr(three.user, three.folder(place / "c", three.user), *BRIEF)
    assert prints(said, OURS), said


def closed_to_the_user(three, cwd: Path, path: Path) -> None:
    """The user's command in `cwd` is refused for `path`, which the system does not let it look at."""
    given = unread(three, lambda: three.tessr(three.user, cwd, *BRIEF))
    parts = refusal(given.err or str(given))
    assert (given.code, parts["code"], parts["expected"]) == (2, UNREACHABLE, "a path that this account may look at"), given
    assert str(path) in parts["found"] and "Permission denied" in parts["found"], given
    assert parts["next"].startswith("run it outside ") and \
        parts["next"].endswith(", or have a person open it to this account"), given


def test_a_folder_that_the_system_does_not_let_the_user_look_in_is_refused(three, here):
    # refs: AC-661
    three.held(three.shared, PRIVATE, three.other)
    three.as_root("chmod", "0", str(three.shared / ".tessera"))
    closed_to_the_user(three, here, three.shared / ".tessera")


@pytest.mark.xfail(sys.platform == "darwin", strict=True, raises=AssertionError, reason=(
    "macOS tells no process the path of its folder below one that is closed to its account: tessr reads nothing and ends in a "
    "traceback (PermissionError of os.getcwd), not in the refusal"))
def test_a_folder_of_the_user_below_one_closed_to_it_is_refused(three):
    # refs: AC-661
    closed = three.folder(three.shared / "b", three.other, 0o700)
    closed_to_the_user(three, three.folder(closed / "c", three.user), closed)


def test_what_is_read(three, here):
    # refs: AC-661
    """Root's folders, a `.tessera/` that the user may pass through and not list among them; the user's own, with the other
    account's above them; and files of the other account in them, whose owner is not asked."""
    three.held(three.shared, OURS, ROOT)
    wrong = [f"root's: {said}" for said in [three.tessr(three.user, here, *BRIEF)] if not prints(said, OURS)]
    three.as_root("chmod", "711", str(three.shared / ".tessera"))
    wrong += [f"mode 0711: {said}" for said in [three.tessr(three.user, here, *BRIEF)] if not prints(said, OURS)]
    three.as_root("rm", "-r", str(three.shared / ".tessera"))
    three.held(three.shared, PRIVATE, three.other)
    three.held(here, OTHER, three.user, files=three.other)
    wrong += [f"the user's: {said}" for said in [three.tessr(three.user, here, *BRIEF)] if not prints(said, OTHER)]
    assert not wrong, "\n".join(wrong)


def test_the_mcp_door_refuses_each_call(three, here):
    # refs: AC-661
    three.held(three.shared, PRIVATE, three.other)
    tools = (("brief", {"address": "ADR-1"}), ("find", {"registry": "adr", "words": ["decision"]}))
    said = three.tessr(three.user, here, "system", "mcp", "--client", "claude-code", stdin=calls(*tools))
    assert PRIVATE not in str(said) and three.engines() == [] and three.written(PRIVATE) == [], said
    for failed, text in answers(said.out, len(tools)):
        parts = refusal(text)
        assert (failed, parts["code"], parts["location"], parts["next"]) == \
            (True, UNREACHABLE, str(three.shared / ".tessera"), away(three.shared)), text


def shim(three, source: str) -> dict[str, str]:
    """The user's environment, whose `python` runs `source` as it starts."""
    folder = three.root / "shim"
    with tempfile.TemporaryDirectory() as made:
        write_sitecustomize(Path(made), source)
        three.as_root("mkdir", "-p", str(folder))
        three.as_root("cp", *map(str, Path(made).glob("*.py")), str(folder))
        three.as_root("chmod", "-R", "a+rX", str(folder))
    return three.environment(three.user, PYTHONPATH=f"{folder}:{three.package}")


def test_the_prompt_hint_says_that_the_prompt_was_refused_and_nothing_at_the_session_s_start(three, here):
    # refs: AC-661
    three.held(three.shared, PRIVATE, three.other)
    env = shim(three, HINT_DEADLINE_SHIM.format(seconds=float(WAIT_SECONDS)))
    hook = ("system", "hint", "--hook", "claude-code")
    prompt = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": "what does ADR-1 say?"}).encode()
    said = unread(three, lambda: three.tessr(three.user, here, *hook, env=env, stdin=prompt))
    assert said.code == 0 and said.out, f"the prompt's note: {said}"
    printed = json.loads(said.out)
    note = "tessr system hint: no hint for this prompt: tessr refused it with E-ENGINE-UNREACHABLE."
    assert printed["systemMessage"] == "tessr: no hint, E-ENGINE-UNREACHABLE", said
    assert note in printed["hookSpecificOutput"]["additionalContext"], said
    began = unread(three, lambda: three.tessr(three.user, here, *hook, "--session", env=env,
                                              stdin=b'{"hook_event_name": "SessionStart"}'))
    assert (began.code, began.out, began.err) == (0, "", ""), began


@pytest.mark.parametrize("moment", ["", TRUST, ".kb.zip"], ids=["as-the-engine-starts", "before-the-trust-file", "before-the-file"])
def test_a_folder_put_in_the_place_of_the_judged_one_is_not_read(three, here, moment):
    # refs: AC-661
    kb = three.held(here, OURS, three.user)
    three.filled(Path(f"{kb}.next"), PRIVATE, three.other)
    env = shim(three, SWAP.format(at=str(kb), moment=moment, where=(True, False) if moment else (True,)))
    said = [three.tessr(three.user, here, *BRIEF, env=env) for _ in range(2)]
    assert f"{kb}.was" in three.tree(here), f"the premise: the folders were swapped: {said[0]}"
    assert PRIVATE not in f"{said[0]}{said[1]}", f"the other account's text: {said[0]}\n{said[1]}"
    assert three.written(PRIVATE) == [], "the other account's text in a file"
    parts = refusal(said[1].err or str(said[1]))
    assert (said[1].code, parts["code"], parts["location"]) == (2, UNREACHABLE, str(kb)), said[1]


def test_a_folder_of_another_account_that_a_person_names_is_read(three, here):
    # refs: AC-661
    kb = three.held(three.shared, OURS, three.other)
    env = three.environment(three.user, TESSR_KB_DIR=str(kb))
    said = three.tessr(three.user, here, *BRIEF, env=env)
    assert prints(said, OURS), said
    door = three.tessr(three.user, here, "system", "mcp", "--client", "claude-code", "--kb", str(kb),
                       stdin=calls(("brief", {"address": "ADR-1"})))
    [(failed, text)] = answers(door.out, 1)
    assert not failed and OURS in text, door
    merged = three.tessr(three.user, here, "kb", "merge", str(kb), "--out", str(here / "m.kb.zip"))
    assert merged.code == 0 and str(here / "m.kb.zip") in three.tree(here), merged


def test_what_the_user_s_git_trusts_grants_no_folder(three, here):
    # refs: AC-661
    """One of the other account's folders lies in a git working tree of that account."""
    three.ok(three.user, "git", "config", "--global", "--add", "safe.directory", "*")
    three.held(three.shared, PRIVATE, three.other)
    refuses(three, here, *BRIEF, location=three.shared / ".tessera", following=away(three.shared))
    clone = three.folder(three.shared / "b", three.other)
    three.held(clone, PRIVATE, three.other)
    three.ok(three.other, "git", "init", "-q", cwd=clone)
    three.ok(three.user, "git", "rev-parse", "--show-toplevel", cwd=clone)
    refuses(three, clone, *BRIEF, location=clone, following=away(clone))
    three.as_root("chown", str(three.user), str(clone))
    refuses(three, clone, *BRIEF, location=clone / ".tessera", following=away(clone))


def test_in_a_git_working_tree_of_another_account_a_named_folder_is_read_through_no_link(three, here):
    # refs: AC-659
    """Git refuses the tree, so what it says of it cannot be asked."""
    clone = three.folder(three.shared / "b", three.other)
    three.ok(three.other, "git", "init", "-q", cwd=clone)
    private = three.filled(three.root / "private", PRIVATE, three.user)
    three.link(clone / "kb", private, three.other)
    three.folder(clone / "files", three.other)
    three.as_root("cp", str(private / TRUST), str(clone / "files" / TRUST))
    three.link(clone / "files" / FILE, private / FILE, three.other)
    assert three.run(three.user, "git", "status", cwd=clone).code != 0, "the premise: git refuses the tree"
    for folder, code, exit_code in ((clone / "kb", UNREACHABLE, 2), (clone / "files", "E-KB-EMPTY", 1)):
        for cwd in (clone, here):
            said = three.tessr(three.user, cwd, *BRIEF, env=three.environment(three.user, TESSR_KB_DIR=str(folder)))
            assert (said.code, refusal(said.err or str(said))["code"]) == (exit_code, code), said
            merged = three.tessr(three.user, cwd, "kb", "merge", str(folder), "--out", str(here / "m.kb.zip"))
            assert (merged.code, refusal(merged.err or str(merged))["code"]) == (2, UNREACHABLE), merged
            assert PRIVATE not in f"{said}{merged}", (said, merged)
    assert three.written(PRIVATE) == [] and str(here / "m.kb.zip") not in three.tree(here)


@pytest.mark.parametrize("shown", ["its own number", "that of every other account"])
def test_where_the_system_tells_no_owner_root_s_folder_is_refused(three, here, shown):
    # refs: AC-661
    three.held(three.shared, PRIVATE, ROOT)
    left_out = Path("/proc/sys/kernel/overflowuid")
    number = three.user if shown == "its own number" else int(left_out.read_text("ascii")) if left_out.exists() else 0
    said = unread(three, lambda: three.mapped(number, here, *BRIEF))
    parts = refusal(said.err or str(said))
    assert (said.code, said.out, parts["code"], parts["location"]) == (2, "", UNREACHABLE, str(three.shared)), said


def caches(three) -> dict[str, tuple[Path, Path, str]]:
    """Each cache folder that is refused: what `XDG_CACHE_HOME` names, the folder that fails and the refusal's `found`."""
    user, other = three.user, three.other
    theirs = three.folder(three.root / "theirs", other)
    three.folder(theirs / "tessera", user)
    mixed = three.folder(three.root / "mixed", user)
    three.folder(mixed / "tessera", other)
    linked = three.folder(three.root / "linked", user)
    three.link(linked / "tessera", mixed / "tessera", user)
    deep = three.folder(three.root / "deep", user)
    three.folder(deep / "tessera", user)
    three.folder(deep / "tessera/kb", other)
    root_s = three.folder(three.root / "root-s", ROOT)
    three.folder(root_s / "tessera", ROOT)
    return {
        "the other account's": (theirs, theirs, f"{theirs}, which belongs to {other}"),
        "none, below the other account's": (theirs / "none/yet", theirs, f"{theirs}, which belongs to {other}"),
        "tessera/ of the other account": (mixed, mixed / "tessera", f"{mixed / 'tessera'}, which belongs to {other}"),
        "tessera/ a link to one": (linked, linked / "tessera", f"{linked / 'tessera'}, a link of {user} to "
                                   f"{mixed / 'tessera'}, which belongs to {other}"),
        "tessera/kb/ of the other account": (deep, deep / "tessera/kb", f"{deep / 'tessera/kb'}, which belongs to {other}"),
        "tessera/ of root": (root_s, root_s / "tessera", f"{root_s / 'tessera'}, which belongs to root")}


def test_a_cache_folder_of_another_account_refuses_the_folder_found_or_named_but_not_the_merge(three, here):
    # refs: AC-661
    kb, wrong = three.held(here, PRIVATE, three.user), []
    for name, (cache, location, found) in caches(three).items():
        for named in ({}, {"TESSR_KB_DIR": str(kb)}):
            try:
                refuses(three, here, *BRIEF, location=location, found=found, following=CACHE_NEXT, expected=CACHE,
                        env=three.environment(three.user, XDG_CACHE_HOME=str(cache), **named))
            except AssertionError as error:
                wrong.append(f"--- {name}, the folder {'named' if named else 'found'}: {error}")
                three.sweep()
        merged = three.tessr(three.user, here, "kb", "merge", str(kb), "--out", str(here / "m.kb.zip"),
                             env=three.environment(three.user, XDG_CACHE_HOME=str(cache)))
        if merged.code != 0:
            wrong.append(f"--- {name}, the merge: {merged}")
        three.as_root("rm", "-f", str(here / "m.kb.zip"))
    assert not wrong, "\n".join(wrong)


def test_a_cache_folder_of_root_s_that_all_may_write_in_is_used(three, here):
    # refs: AC-661
    three.held(here, OURS, three.user)
    cache = three.folder(three.root / "cache", ROOT, 0o1777)
    said = three.tessr(three.user, here, *BRIEF, env=three.environment(three.user, XDG_CACHE_HOME=str(cache)))
    assert prints(said, OURS), said
    assert str(cache / "tessera") in three.tree(cache), "the premise: the cache is there"


def test_an_engine_that_runs_does_not_answer_for_a_folder_of_another_account_put_in_its_place(three, here):
    # refs: AC-661
    kb = three.held(here, OURS, three.user)
    first = three.tessr(three.user, here, *BRIEF)
    assert prints(first, OURS), first
    three.as_root("mv", str(kb), f"{kb}.was")
    three.filled(kb, PRIVATE, three.other)
    said = three.tessr(three.user, here, *BRIEF)
    parts = refusal(said.err or str(said))
    assert (said.code, said.out, parts["code"], parts["location"], parts["found"]) == \
        (2, "", UNREACHABLE, str(kb), f"{kb}, which belongs to {three.other}"), said
    assert PRIVATE not in str(said) and three.written(PRIVATE) == [], said


@pytest.mark.parametrize("where", [False, True], ids=["the-door", "the-engine"])
def test_nothing_is_written_in_a_folder_put_in_the_place_of_the_judged_cache(three, here, where):
    # refs: AC-661
    """The folder that comes is the other account's, in which all may write, laid out as the cache is. It comes as the
    process opens its first file there, a file that it opens to write or to lock."""
    three.held(here, OURS, three.user)
    cache = three.folder(three.root / "cache", three.user)
    env = three.environment(three.user, XDG_CACHE_HOME=str(cache))
    first = three.tessr(three.user, here, *BRIEF, env=env)
    assert prints(first, OURS), first
    three.sweep()
    [kept] = [Path(path) for path in three.tree(cache) if Path(path).parent.name == "kb"]
    theirs = cache / "tessera.next"
    for folder in (theirs, theirs / "kb", theirs / "kb" / kept.name):
        three.folder(folder, three.other, 0o777)
    env = {**shim(three, SWAP.format(at=str(cache / "tessera"), moment="engine.lock" if where else "engine.log", where=(where,))),
           "XDG_CACHE_HOME": str(cache)}
    three.tessr(three.user, here, *BRIEF, env=env)
    after = three.tree(cache)
    assert str(cache / "tessera.was") in after, "the premise: the folders were swapped"
    assert sorted(path for path in after if path.startswith(f"{cache / 'tessera'}/")) == \
        [str(cache / "tessera/kb"), str(cache / "tessera/kb" / kept.name)], "a file in the other account's folder"
    parts = refusal((said := three.tessr(three.user, here, *BRIEF, env=env)).err or str(said))
    assert (said.code, parts["code"], parts["location"]) == (2, UNREACHABLE, str(cache / "tessera")), said
