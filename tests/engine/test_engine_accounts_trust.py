"""What root's `safe.directory` grants, and what names a clone there (ADR-3.2.2, "Another account"): where nothing names
the clone of another account, root is refused before `tessr` writes a file, told to run it as the owner and nothing
else, and served once it has set the value that UG-19.1 gives."""

from __future__ import annotations

from pathlib import Path

import pytest

from support.accounts import ROOT, Accounts, as_owner, refused

EXPECTED = "a clone that root owns, or one that root's own git configuration trusts"
"""What a refusal of root expects, wherever the folder is another account's."""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


def refuses_the_document(said) -> bool:
    return said.code == 1 and b"DEC-999" in said.err


def patched(two) -> str:
    """A `PATH` whose `git` is Ubuntu 22.04's 2.34.1, which checks the owner, or stands in for it where there is none."""
    program = two.released_git("2.34.1", "2.34.1-ubuntu") or two.program("patched/git", f"""case " $* " in
*" --version "*) echo "git version 2.34.1"; exit 0;;
esac
exec "{two.git_program}" "$@"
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


def told_the_owner(two, said, place: Path) -> None:
    """The refusal names `place` and the user, and says to run it as the user; nothing it prints names the setting."""
    refused(said, found=(str(place), str(two.user)), following=as_owner(two.user, "store of the scope" if "/tessera/scopes/" in str(place) else "clone"))
    text = (said.out + said.err).decode("utf-8", "replace")
    assert f"expected {EXPECTED}" in text, f"`expected` says whose clone root is served in: {said}"
    assert "safe.directory" not in text and "git config " not in text, f"no line gives root the setting: {said}"


def trusted(two, *places: Path) -> None:
    """The command of UG-19.1, run by root as the guide gives it, once for each folder."""
    for place in places:
        two.ok(ROOT, "sh", "-c", 'git config --global --add safe.directory "$1"', "sh", str(place), cwd=Path("/"))


@pytest.mark.parametrize("git", ["the newest git", "git 2.34.1 of Ubuntu"])
def test_root_is_told_to_run_as_the_owner_before_anything_is_written(two, git):
    # refs: AC-draft-6aa761-1
    """`tessr` reads the owners itself, whatever git says. The path holds a space and a quote."""
    clone = two.clone(two.user, "it's a clone")
    two.ok(two.user, "rm", "-rf", str(clone / ".git/tessera"))
    path = patched(two) if git != "the newest git" else two.path
    env = two.environment(ROOT, PATH=path)
    before = two.tree(clone)
    for argv in (("check",), ("mint", "dec", "Second"), ("system", "fetch")):
        said = two.tessr(ROOT, clone, *argv, env=env)
        engines = two.engines()
        two.kill_engines()
        assert (two.tree(clone), engines) == (before, []), f"{argv}: a file or an engine left in the clone: {said}"
        told_the_owner(two, said, clone)
    trusted(two, clone, clone.with_name(f"{clone.name}.git"))
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env)), "root's own answer, once it ran the command"


@pytest.mark.parametrize("git", ["the newest git", "git 2.34.1 of Ubuntu"])
def test_root_is_refused_the_store_of_a_scope_that_the_user_fetched(two, git):
    # refs: AC-draft-6aa761-1
    clone = two.scoped(two.user)
    store = clone / ".git/tessera" / next(path for path in two.stores(clone) if path.startswith("scopes/"))
    two.trusts(clone, clone.with_name("clone.git"), clone.with_name("pub.git"))
    env = two.environment(ROOT, PATH=patched(two) if git != "the newest git" else two.path)
    before = two.tree(store)
    told_the_owner(two, two.tessr(ROOT, clone, "check", env=env), store)
    two.kill_engines()
    assert two.tree(store) == before, "root's tessr wrote in a store that nothing names"
    trusted(two, store)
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
                told_the_owner(two, said, clone)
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
    clone = two.clone(two.user)
    link, remote = two.root / "link", str(clone.with_name("clone.git"))
    two.as_root("ln", "-s", str(clone), str(link))
    forms = {"the path": str(clone), "a link to it": str(link), "*": "*", ".": ".",
             "two levels above": f"{clone.parent.parent}/*"}
    cases = {f"the value is {name}": {"GIT_CONFIG_GLOBAL": settings(two, f"form-{at}", value, remote)}
             for at, (name, value) in enumerate(forms.items())}
    including = two.root / f"home-{ROOT}/including"
    two.ok(ROOT, two.git_program, "config", "--file", str(including), "include.path", settings(two, "included", str(clone), remote))
    cases |= {"the system's file holds it": {"GIT_CONFIG_NOSYSTEM": None, "GIT_CONFIG_SYSTEM": settings(two, "system", str(clone), remote)},
              "a file that root's includes holds it": {"GIT_CONFIG_GLOBAL": str(including)},
              "GIT_CONFIG_COUNT holds it": {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "safe.directory",
                                            "GIT_CONFIG_VALUE_0": str(clone), "GIT_CONFIG_KEY_1": "safe.directory",
                                            "GIT_CONFIG_VALUE_1": remote}}
    judged(two, clone, cases, served=True)


def test_what_does_not_name_the_clone_serves_no_root(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.ok(two.user, two.git_program, "config", "safe.directory", "*", cwd=clone)
    judged(two, clone, {
        "an empty value follows the path": {"GIT_CONFIG_GLOBAL": settings(two, "emptied", str(clone), "")},
        "the value is the folder that holds the clone": {"GIT_CONFIG_GLOBAL": settings(two, "above", str(clone.parent))},
        "its name begins as the clone's folder does": {"GIT_CONFIG_GLOBAL": settings(two, "begins", f"{str(clone.parent)[:-1]}/*")},
        "the clone's own configuration alone holds *": {}}, served=False)


def test_a_linked_worktree_of_root_s_in_the_clone_of_the_user_is_refused(two):
    # refs: AC-draft-6aa761-1
    """Root's are the working tree, its `.git` file and its own git directory: git checks these alone, and serves root there,
    though what every worktree shares is the user's."""
    clone, linked = two.clone(two.user), two.root / "linked"
    two.ok(ROOT, two.git_program, "-c", f"safe.directory={clone}", "worktree", "add", "-q", "--detach", str(linked), cwd=clone)
    premise = two.run(ROOT, two.git_program, "status", cwd=linked)
    assert premise.code == 0, f"the premise: git serves root there: {premise}"
    before = two.tree(clone)
    told_the_owner(two, two.tessr(ROOT, linked, "check"), clone / ".git")
    assert (two.tree(clone), two.engines()) == (before, [])
    trusted(two, linked, clone.with_name("clone.git"))
    served = two.tessr(ROOT, linked, "check")
    assert served.code == 0 and b"0 findings" in served.out, f"{served}: served once root's own setting names the working tree"


def test_a_git_that_does_not_know_a_form_sends_root_to_the_exact_path(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.trusts(Path(f"{clone.parent.parent}/*"))
    env = two.environment(ROOT, PATH=exact_only(two))
    premise = two.run(ROOT, "git", "status", cwd=clone, env=env)
    assert premise.code != 0 and b"dubious ownership" in premise.err, f"the premise: this git refuses the clone: {premise}"
    told_the_owner(two, two.tessr(ROOT, clone, "check", env=env), clone)
    trusted(two, clone, clone.with_name("clone.git"))
    assert refuses_the_document(two.tessr(ROOT, clone, "check", env=env)), "root's own answer, once it ran the command"


def test_a_clone_named_as_every_folder_is_refused_as_any_other(two):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user, "*")
    told_the_owner(two, two.tessr(ROOT, clone, "check"), clone)
    assert two.engines() == []


@pytest.mark.parametrize("name", ["a*", "?", "[a]"])
def test_the_path_of_a_clone_named_as_a_pattern_names_it_alone(two, name):
    # refs: AC-draft-6aa761-1
    clone, beside = two.clone(two.user, name), two.clone(two.user, "a")
    trusted(two, clone, clone.with_name(f"{name}.git"))
    assert refuses_the_document(two.tessr(ROOT, clone, "check"))
    told_the_owner(two, two.tessr(ROOT, beside, "check"), beside)
