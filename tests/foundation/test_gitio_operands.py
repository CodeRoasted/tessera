"""ADR-29.2.4 (AC-draft-4d8e4d-1): the spawn point gives `fetch`, `push` and `ls-remote` one checked repository operand, after
`--end-of-options`, and starts no process for any other; the name check judges a ref component as `git check-ref-format`
does, and the scope URL check admits ADR-33.2.3's forms alone."""

from __future__ import annotations

import pytest

from support.world import run_bounded
from tessr.foundation import gitio
from tessr.foundation.errors import TesseraError
from tessr.foundation.gitio import END_OF_OPTIONS, Git, Repository, remote_fault, scope_url_fault

TEST_OPTION = "--tessr-test-option"


class Started(Exception):
    """Raised by the recording Popen once it has recorded an argument list: no git runs."""


@pytest.fixture
def started(monkeypatch) -> list[list[str]]:
    """Every argument list the spawn point hands Popen, none of which starts."""
    calls: list[list[str]] = []

    def record(argv, **_):
        calls.append(list(argv))
        raise Started

    monkeypatch.setattr(gitio.subprocess, "Popen", record)
    return calls


def refused(git: Git, *args) -> str:
    with pytest.raises(TesseraError) as caught:
        git.run(*args)
    diagnostic = caught.value.diagnostics[0]
    assert diagnostic.code == "E-ENGINE-INTERNAL", diagnostic
    return diagnostic.found


def test_ac561_the_spawn_point_refuses_an_unchecked_operand(tmp_path, started):
    """A plain string where `fetch`, `push` or `ls-remote` takes its repository, a second checked operand, none, or a
    non-option before it: an internal error, and Popen is never called."""
    git = Git(tmp_path)
    for args in (("ls-remote", "origin"), ("ls-remote", TEST_OPTION), ("fetch", "--quiet", "origin", "+a:b"),
                 ("push", "--porcelain", "origin", "a:b"), ("ls-remote",), ("fetch", "x", Repository("origin")),
                 ("fetch", Repository("origin"), Repository("other")), ("fetch", "--depth", "1", Repository("o"))):
        refused(git, *args)
    assert started == [], started


def test_ac561_the_spawn_point_marks_the_end_of_options_before_a_checked_operand(tmp_path, started):
    """With a `Repository`, the argument list Popen is given holds `--end-of-options` immediately before it; a git
    subcommand that takes no repository is started as given."""
    git = Git(tmp_path)
    for args, operand in ((("ls-remote", "--symref", Repository("origin"), "HEAD"), "origin"),
                          (("fetch", "--quiet", "--depth=1", Repository("/srv/kb.git"), "+HEAD:refs/x"), "/srv/kb.git"),
                          (("push", "--porcelain", Repository("origin"), "a:b"), "origin")):
        with pytest.raises(Started):
            git.run(*args)
        argv = started[-1]
        at = argv.index(END_OF_OPTIONS)
        assert argv[at + 1] == operand and argv.count(END_OF_OPTIONS) == 1, argv
        assert argv[at - 1] == args[args.index(operand) - 1], argv
    with pytest.raises(Started):
        git.run("remote")
    assert END_OF_OPTIONS not in started[-1], started[-1]


def test_ac561_a_repository_refuses_an_option_or_a_control_character():
    """`Repository` itself refuses a value that begins with `-`, holds a control character or is empty: a call that
    builds one unchecked still gives git no option."""
    for value in (TEST_OPTION, "-x", "a\u0007b", "a\nb", ""):
        with pytest.raises(TesseraError) as caught:
            Repository(value)
        assert caught.value.diagnostics[0].code == "E-ENGINE-INTERNAL", value


NAMES = ("origin", "up/stream", "a b", "or*gin", "a\u0007b", "a\u007fb", "a..b", ".hidden", "a/.x", "a.lock",
         "a.lock/b", "x/a.lock", "a//b", "/a", "a/", "a@{b", "@", "a@b", "@{", "~a", "a^b", "a:b", "a?b", "a[b",
         "a\\b", "é", "a.b", "a.", "a/.", "..", ".", "a\tb", "x" * 200, "a/b/c", "a.lock.b", "lock", "a.loc")
"""Names the check and `git check-ref-format` both judge, each written as `refs/remotes/<name>/HEAD`."""


def test_ac561_the_name_check_judges_a_ref_component_as_git_does(tmp_path):
    """For each name of `NAMES`, `remote_fault` refuses it exactly when `git check-ref-format refs/remotes/<name>/HEAD`
    does; and every name that begins with `-` is refused whatever git says."""
    differ = []
    for name in NAMES:
        git_says = run_bounded(["git", "check-ref-format", f"refs/remotes/{name}/HEAD"], cwd=tmp_path,
                               capture_output=True).returncode == 0
        if git_says == remote_fault(name):
            differ.append(f"{name!r}: git {'accepts' if git_says else 'refuses'}, the check "
                          f"{'refuses' if remote_fault(name) else 'accepts'}")
    assert differ == [], "\n".join(differ)
    assert all(remote_fault(name) for name in (TEST_OPTION, "-x", "-"))


SCOPE_ACCEPTED = ("https://example.invalid/kb.git", "https://user:token@example.invalid:8443/kb.git",
                  "ssh://git@example.invalid/kb.git", "ssh://example.invalid:22/kb.git", "git@example.invalid:kb.git",
                  "example.invalid:kb.git", "/srv/kb.git", "file:///srv/kb.git", "git@[::1]:kb.git")
SCOPE_REFUSED = ("http://example.invalid/kb.git", "git://example.invalid/kb.git", "ftp://example.invalid/kb.git",
                 "ext::sh", "fd::0", "helper::example.invalid/kb", "../kb.git", "kb.git", "~/kb.git", TEST_OPTION,
                 "-x:kb.git", "git@-x:kb.git", "ssh://-x/kb.git", "https://-x/kb.git", "https://example.invalid/k\u0007b",
                 "file://srv/kb.git", "file://", "https://", "ssh://", "", "host:", "HTTPS://example.invalid/kb.git",
                 "https://user@-x/kb.git", "path/to:kb.git", "./kb:git", "../up:kb.git")
WINDOWS_ACCEPTED = ("C:\\srv\\kb.git", "C:/srv/kb.git", "\\\\server\\share\\kb.git", "file://C:/srv/kb.git")


def test_ac562_the_scope_url_check_admits_its_forms_alone():
    """ADR-33.2.3's forms are admitted and every other value refused, on POSIX and as Windows reads a path."""
    for windows in (False, True):
        assert [url for url in SCOPE_ACCEPTED if scope_url_fault(url, windows)] == [], windows
        assert [url for url in SCOPE_REFUSED if not scope_url_fault(url, windows)] == [], windows
    assert [url for url in WINDOWS_ACCEPTED if scope_url_fault(url, True)] == []
    assert scope_url_fault("\\\\server\\share\\kb.git", False), "a UNC path is relative on POSIX"
