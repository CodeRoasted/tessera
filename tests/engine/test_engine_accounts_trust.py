"""What root's `safe.directory` grants, and what names a clone there (ADR-3.2.2, "Another account"): where nothing names
the clone of another account, root is refused before `tessr` writes a file, told what the setting grants, and served once
it has run the command that it was given."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest

from support.accounts import ROOT, Accounts, refused

GRANT = re.compile(r"run it as (?P<owner>\S+); or, only if everyone who can write in (?P<where>.+) may have root's rights, "
                   r"since git runs with them each program that the configuration there names: (?P<command>git config "
                   r"--global --add safe\.directory (?P<path>.+)), then run the command again")


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def refuses_the_document(said) -> bool:
    return said.code == 1 and b"DEC-999" in said.err


def owner_blind(two) -> str:
    """A `PATH` whose `git` is 2.34.1 as it was released, which checks no owner, or stands in for it where there is none."""
    program = two.released_git("2.34.1") or two.program("released/git", f"""case " $* " in
*" --version "*|*" version "*) echo "git version 2.34.1"; exit 0;;
*" config "*) exec "{two.git_program}" "$@";;
esac
exec "{two.git_program}" -c safe.directory='*' "$@"
""")
    return f"{program.parent}:{two.path}"


def exact_only(two) -> str:
    """A `PATH` whose `git` is 2.43, or stands in for it where there is none: it does not know the form `<folder>/*`, and
    is served by the exact path."""
    known = two.open_log("known")
    program = two.released_git("2.43.0") or two.program("exact/git", f"""case " $* " in *" config "*) exec "{two.git_program}" "$@";; esac
sed '/\\/\\*$/d' "$HOME/.gitconfig" > "{known}.$$"
GIT_CONFIG_GLOBAL="{known}.$$" "{two.git_program}" "$@"; code=$?
rm -f "{known}.$$"
exit $code
""")
    return f"{program.parent}:{two.path}"


def told_to_trust(two, said, place: Path) -> str:
    """The refusal names `place` and the user, and says what the setting grants. The command that it gives."""
    following = refused(said, found=(str(place), str(two.user)))
    told = GRANT.fullmatch(following)
    assert told is not None, f"`next` says what safe.directory grants, then how to set it: {following!r}"
    named = (told["owner"], shlex.split(told["where"]), shlex.split(told["path"]))
    assert named == (str(two.user), [str(place)], [str(place)]), following
    return told["command"]


@pytest.mark.parametrize("git", ["the newest git", "git 2.34.1 as released"])
def test_root_is_told_what_safe_directory_grants_before_anything_is_written(two, git):
    # refs: AC-draft-6aa761-1
    """The git that checks no owner would serve root, and run what the user's configuration names: `tessr` reads the
    owners itself. The path holds a space and a quote, and the command is run as printed."""
    clone = two.clone(two.user, "it's a clone")
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    path = owner_blind(two) if git != "the newest git" else two.path
    env = two.environment(ROOT, PATH=path)
    before = two.tree(clone)
    for argv in (("check",), ("mint", "dec", "Second"), ("system", "fetch")):
        said = two.tessr(ROOT, clone, *argv, env=env)
        engines = two.engines()
        two.kill_engines()
        assert (two.tree(clone), engines) == (before, []), f"{argv}: a file or an engine left in the clone: {said}"
        command = told_to_trust(two, said, clone)
    two.ok(ROOT, "sh", "-c", command, cwd=clone, env=env)
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env)), "root's own answer, once it ran the command"


@pytest.mark.parametrize("git", ["the newest git", "git 2.34.1 as released"])
def test_root_is_told_to_name_the_store_of_a_scope_that_the_user_fetched(two, git):
    # refs: AC-draft-6aa761-1
    clone = two.scoped(two.user)
    store = clone / ".git/tessera" / next(path for path in two.stores(clone) if path.startswith("scopes/"))
    two.trusts(clone)
    env = two.environment(ROOT, PATH=owner_blind(two) if git != "the newest git" else two.path)
    before = two.tree(store)
    command = told_to_trust(two, two.tessr(ROOT, clone, "check", env=env), store)
    two.kill_engines()
    assert two.tree(store) == before, "root's tessr wrote in a store that nothing names"
    two.ok(ROOT, "sh", "-c", command, cwd=clone, env=env)
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env)), "root's own answer, once it ran the command"


def judged(two, clone: Path, cases: dict[str, dict[str, str | None]], served: bool) -> None:
    """Root's `check` in each case, an environment: served, or refused as where nothing names the clone. Each case is
    asked of git itself first."""
    wrong = []
    for name, change in cases.items():
        env = two.environment(ROOT, **change)
        premise = two.run(ROOT, two.git_program, "status", cwd=clone, env=env)
        assert (premise.code == 0) == served, f"the premise, git's own verdict where {name}: {premise}"
        said = two.tessr(ROOT, clone, "check", env=env)
        two.kill_engines()
        try:
            if served:
                assert refuses_the_document(said), f"not served: {said}"
            else:
                told_to_trust(two, said, clone)
        except AssertionError as error:
            wrong.append(f"--- {name}: {error}")
        two.as_root("rm", "-rf", str(clone / ".git/tessera"))
    assert not wrong, "\n".join(wrong)


def settings(two, name: str, *values: str) -> str:
    """A configuration file of root's with these values of `safe.directory`, in order."""
    path = two.root / f"home-{ROOT}/{name}"
    for value in values:
        two.ok(ROOT, two.git_program, "config", "--file", str(path), "--add", "safe.directory", value)
    return str(path)


def test_each_form_and_each_place_of_the_setting_names_the_clone(two):
    # refs: AC-draft-6aa761-1
    """A green control on a tool that leaves the question to git, for the protection against a `tessr` that reads the
    setting too narrowly."""
    clone = two.clone(two.user, folder=two.root / f"clones-{two.user}")
    link = two.root / "link"
    two.as_root("ln", "-s", str(clone), str(link))
    forms = {"the path": str(clone), "a link to it": str(link), "*": "*", ".": ".",
             "two levels above": f"{clone.parent.parent}/*"}
    cases = {f"the value is {name}": {"GIT_CONFIG_GLOBAL": settings(two, f"form-{at}", value)}
             for at, (name, value) in enumerate(forms.items())}
    including = two.root / f"home-{ROOT}/including"
    two.ok(ROOT, two.git_program, "config", "--file", str(including), "include.path", settings(two, "included", str(clone)))
    cases |= {"the system's file holds it": {"GIT_CONFIG_NOSYSTEM": None, "GIT_CONFIG_SYSTEM": settings(two, "system", str(clone))},
              "a file that root's includes holds it": {"GIT_CONFIG_GLOBAL": str(including)},
              "GIT_CONFIG_COUNT holds it": {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "safe.directory",
                                            "GIT_CONFIG_VALUE_0": str(clone)}}
    judged(two, clone, cases, served=True)


def test_what_does_not_name_the_clone_serves_no_root(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.ok(two.user, two.git_program, "config", "safe.directory", "*", cwd=clone)
    judged(two, clone, {
        "an empty value follows the path": {"GIT_CONFIG_GLOBAL": settings(two, "emptied", str(clone), "")},
        "the value is the folder that holds the clone": {"GIT_CONFIG_GLOBAL": settings(two, "above", str(clone.parent))},
        "the clone's own configuration alone holds *": {}}, served=False)


def test_a_git_that_does_not_know_a_form_sends_root_to_the_exact_path(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.trusts(Path(f"{clone.parent.parent}/*"))
    env = two.environment(ROOT, PATH=exact_only(two))
    premise = two.run(ROOT, "git", "status", cwd=clone, env=env)
    assert premise.code != 0 and b"dubious ownership" in premise.err, f"the premise: this git refuses the clone: {premise}"
    command = told_to_trust(two, two.tessr(ROOT, clone, "check", env=env), clone)
    two.ok(ROOT, "sh", "-c", command, cwd=clone, env=env)
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env)), "root's own answer, once it ran the command"


def test_a_folder_named_as_every_folder_gives_no_command(two):
    # refs: AC-draft-6aa761-1
    """Git reads `<folder>/*` as every folder below `<folder>`: a command would grant more than it says."""
    clone = two.clone(two.user, "*")
    refused(two.tessr(ROOT, clone, "check"), found=(str(clone), str(two.user)), following=f"run it as {two.user}")
    assert two.engines() == []


@pytest.mark.parametrize("name", ["a*", "?", "[a]"])
def test_the_command_for_a_folder_named_as_a_pattern_names_it_alone(two, name):
    # refs: AC-draft-6aa761-1
    clone, beside = two.clone(two.user, name), two.clone(two.user, "a")
    command = told_to_trust(two, two.tessr(ROOT, clone, "check"), clone)
    two.ok(ROOT, "sh", "-c", command, cwd=clone)
    assert refuses_the_document(two.tessr(ROOT, clone, "check"))
    told_to_trust(two, two.tessr(ROOT, beside, "check"), beside)
