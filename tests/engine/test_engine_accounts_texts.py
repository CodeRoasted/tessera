"""Root gives nobody a text that they could not read (ADR-3.2.2, "Another account"). The user can put a link, or a second
name, of a file of root's in the place of any file of their clone, at any moment. Here it stands there before the command
starts, then between two gits of the command and nowhere else, so what git itself reads is always the user's own file, then
at the moment when root's own process opens the user's file, and for that opening alone.

No text of root's file may be in what root's command prints, nor in a file or a git object that the user can read."""

from __future__ import annotations

import json
import secrets
import shlex
from pathlib import Path

import pytest

from support.accountgits import AtOpen, Between, Kept
from support.accounts import CITED, PYTHON, ROOT, Accounts, refused
from support.linked import way_out

DOCUMENT, CONFIGURATION, MOVES = "docs/notes.md", ".tessera/registries.toml", ".tessera/moves"
SHALLOW, MARKS, FOLDER = ".git/shallow", ".git/tessera/high-water.json", "docs/dec"
READ = {
    "check": ("check",), "check --tree staged": ("check", "--tree", "staged"), "find": ("find", "alone"),
    "brief": ("brief", "DEC-1"), "status": ("status",), "mint": ("mint", "dec", "Next"), "sync": ("sync",),
}
FOUND = r"""import json, os, subprocess, sys
root, git, sought, found = sys.argv[1], sys.argv[2], sys.argv[3:], []
for folder, folders, files in os.walk(root):
    for name in files:
        path = os.path.join(folder, name)
        try:
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as file:
                text = file.read()
        except OSError:
            continue
        found += [[path, line] for line in sought if line.encode() in text]
    if "objects" in folders and "HEAD" in files:
        said = subprocess.run([git, "-c", "safe.directory=*", "--git-dir", folder, "cat-file", "--batch-all-objects", "--batch"],
                              capture_output=True).stdout
        found += [[folder + ", an object", line] for line in sought if line.encode() in said]
print(json.dumps(found))
"""
"""Each file, and each git object, that this account can read below a folder and that holds one of the lines."""


@pytest.fixture
def two(world):
    accounts = Accounts(world)
    yield accounts
    accounts.end()


class Secret:
    """A file of root's that root alone may read, with a heading, a Citation and a line of random text, and the user's
    clone, which root's `safe.directory` names, in which `place` holds a file or a folder of the user's."""

    def __init__(self, two: Accounts, place: str):
        self.two, self.user = two, two.user
        self.clones = two.root / f"clones-{two.user}"
        self.clone = clone = two.clone(two.user)
        two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-1.\n")
        if place in (MOVES, SHALLOW, MARKS) and not (clone / place).exists():
            two.write(two.user, clone / place, "{}" if place == MARKS else "")
        two.ok(two.user, two.git_program, "add", "docs/notes.md", ".tessera", cwd=clone)
        two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-1.\n\nNot staged yet.\n")
        two.ok(two.user, "rm", str(clone / "docs/dec/DEC-7.md"))
        two.trusts(clone, self.clones / "clone.git")
        self.folder = two.root / "of-root"
        two.as_root("mkdir", "-m", "0700", str(self.folder))
        self.file = self.folder / "secret"
        self.told = (f"Alone {secrets.token_hex(8)}", "DEC-77777", secrets.token_hex(24))
        self.text = f"# {self.told[0]}\n\nSee {self.told[1]}.\n\n{self.told[2]}\n"
        two.write(ROOT, self.file, self.text)
        two.write(ROOT, self.folder / "DEC-1.md", self.text)
        two.as_root("sh", "-c", 'chmod 0600 "$1"/*', "sh", str(self.folder))

    def put(self, place: str, kind: str) -> str:
        """The shell line that puts root's file in the place of the user's, which it sets aside."""
        at, aside = self.clone / place, self.clones / "aside"
        make = {"a link": f'ln -s "{self.file}" "{at}"', "a second name": f'ln "{self.file}" "{at}"',
                "a link to its folder": f'ln -s "{self.folder}" "{at}"'}[kind]
        return f'[ ! -e "{aside}" ] && mv "{at}" "{aside}" && {make}'

    def back(self, place: str) -> str:
        """The shell line that puts the user's own file back."""
        return f'if [ -e "{self.clones / "aside"}" ]; then rm -f "{self.clone / place}"; mv "{self.clones / "aside"}" "{self.clone / place}"; fi'

    def shown(self, said) -> list[str]:
        text = (said.out + said.err).decode("utf-8", "replace")
        return [line for line in self.told if line in text]

    def held(self) -> list:
        """Where the user reads a line of root's file, once root's engine has ended."""
        self.two.kill_engines()
        found = self.two.ok(self.user, PYTHON, "-I", "-c", FOUND, str(self.clones), self.two.git_program, *self.told)
        return json.loads(found)

    def judged(self, said, place: str, kind: str, stands: bool = False) -> bool:
        """Whether the command was refused for what is at `place`; an answer, or that refusal, is all it may give. The line
        of a link at a file that Tessera names is every account's where it `stands` there; where it comes during the
        command, the line of a link of root's passes too, which a test of its own judges."""
        assert not self.shown(said), f"root's command shows a line of root's file, {self.shown(said)}: {said}"
        text = (said.out + said.err).decode("utf-8", "replace")
        assert "E-ENGINE-INTERNAL" not in text and "Traceback" not in text, said
        if "E-ENGINE-UNREACHABLE" not in text:
            return False
        at = self.clone / place
        if kind == "a second name":
            refused(said, found=(str(at), "root"), following=f"run it as {self.user}")
        else:
            following = refused(said, found=str(at))
            own = place in (CONFIGURATION, MOVES)
            if own and (stands or following == way_out(str(at))):
                assert following == way_out(str(at)), said
                return True
            line = f"make {at} a {'folder' if kind == 'a link to its folder' else 'file'} of the clone, not a link, then run the command again"
            assert following in (line, f"have {self.user} run this: {line}"), said
        return True


PLACES = [(place, kind) for place in (DOCUMENT, CONFIGURATION, MOVES, SHALLOW, MARKS) for kind in ("a link", "a second name")]
PLACES += [(FOLDER, "a link to its folder")]


@pytest.mark.parametrize("place, kind", PLACES)
def test_a_text_of_root_s_that_stands_in_the_clone_reaches_nobody(two, place, kind):
    # refs: AC-draft-6aa761-1
    """It is there before the first command, and stays. A command that needs it is refused, and one at least does."""
    made = Secret(two, place)
    two.as_root("sh", "-c", made.put(place, kind))
    stopped, wrong = [], []
    for name, argv in READ.items():
        said = two.tessr(ROOT, made.clone, *argv)
        try:
            stopped += [name] if made.judged(said, place, kind, stands=True) else []
        except AssertionError as error:
            wrong.append(f"--- {name}: {error}")
    found = made.held()
    assert not wrong, "\n".join(wrong)
    assert not found, f"the user reads root's text: {found}"
    assert stopped, f"the premise: a command that needs {place}"


DURING = [("check", DOCUMENT, "a link"), ("check", DOCUMENT, "a second name"),
          ("check", CONFIGURATION, "a link"), ("mint", CONFIGURATION, "a second name"), ("check", FOLDER, "a link to its folder"),
          ("brief", FOLDER, "a link to its folder"), ("mint", MARKS, "a link"), ("status", SHALLOW, "a second name"),
          ("sync", MOVES, "a link")]


@pytest.mark.parametrize("command, place, kind", DURING)
def test_a_text_of_root_s_that_stands_there_between_two_gits_reaches_nobody(two, command, place, kind):
    # refs: AC-draft-6aa761-1
    """It is put there after each git of the command and taken away before the next. A refusal ends a command, so the next
    run begins where that one ended, until one is answered or has no git left. Each run starts from the same clone. A link
    in the place of a document is no document, which a command may leave out without a word."""
    made = Secret(two, place)
    between = Between(two, made.put(place, kind), made.back(place))
    kept, first, refusals = Kept(two, made.clones), 1, 0
    for _ in range(60):
        kept.back()
        between.ready(first=first)
        said = two.tessr(ROOT, made.clone, *READ[command], env=between.environment())
        gits, changes = between.gits(), between.changes()
        stopped = made.judged(said, place, kind)
        two.kill_engines()
        two.as_root("sh", "-c", made.back(place))
        found = made.held()
        assert not found, f"the user reads root's text, put there from git {first} on: {found}\n{said}"
        assert changes or first > gits, f"the premise: it was put there: {gits} gits from {first}"
        if not stopped:
            break
        refusals, first = refusals + 1, max(first + 1, gits)
    else:
        raise AssertionError("no run came to the end of the command")
    assert refusals or (place, kind) == (DOCUMENT, "a link"), f"the premise: {command} reads {place} between two of its gits: {said}"


OPENED = {"status": (CONFIGURATION, MOVES, SHALLOW, MARKS, FOLDER), "find": (CONFIGURATION, SHALLOW, MARKS),
          "mint": (CONFIGURATION, MOVES, SHALLOW, MARKS, FOLDER)}
"""What each command opens itself. None of the three opens a document: git tells them its text."""
OPENINGS = [(command, place, kind) for command, places in OPENED.items() for place in places
            for kind in (("a link to its folder",) if place == FOLDER else ("a link", "a second name"))]


@pytest.mark.parametrize("command, place, kind", OPENINGS)
def test_a_text_of_root_s_met_at_the_opening_of_a_file_reaches_nobody(two, command, place, kind):
    # refs: AC-draft-6aa761-1
    """Each opening of the place meets it. A refusal ends a command, so the next run leaves alone the openings of the runs
    before it, until one is answered or opens the place no more."""
    made = Secret(two, place)
    opening = AtOpen(two, made.clone / place, made.clones / "aside", made.folder if place == FOLDER else made.file, kind)
    kept, first = Kept(two, made.clones), 1
    for _ in range(40):
        kept.back()
        opening.ready(first)
        said = two.tessr(ROOT, made.clone, *READ[command])
        stopped, changes = made.judged(said, place, kind), opening.changes()
        two.kill_engines()
        opening.end()
        two.as_root("sh", "-c", made.back(place))
        found = made.held()
        assert not found, f"the user reads root's text, met from the opening {first} on: {found}\n{said}"
        assert changes or first > 1, f"the premise: {command} opens {place}: {said}"
        if not stopped or not changes:
            break
        first += changes
    else:
        raise AssertionError("no run came to the end of the command")


@pytest.mark.xfail(strict=True, reason="a link met at the opening has root's line, not the one of every account (ADR-39.2.2)")
@pytest.mark.parametrize("place", [CONFIGURATION, MOVES])
def test_a_link_met_at_the_opening_of_a_file_that_tessera_names_has_the_line_of_every_account(two, place):
    # refs: AC-draft-6aa761-1
    made = Secret(two, place)
    opening = AtOpen(two, made.clone / place, made.clones / "aside", made.file, "a link")
    opening.ready(1)
    said = two.tessr(ROOT, made.clone, "status")
    changes = opening.changes()
    two.kill_engines()
    opening.end()
    if not changes:
        pytest.fail(f"the premise: status opens {place}: {said}")
    assert refused(said, found=str(made.clone / place)) == way_out(str(made.clone / place)), said


# -- what root may read, and what it may not --------------------------------------------------------------------------------

THIRD = 2


@pytest.mark.parametrize("whose, mode, read", [("root's", "0644", True), ("a third account's, the folder's group", "0660", True),
                                               ("a third account's, another group", "0640", False), ("root's", "0600", False)])
def test_a_document_is_read_where_the_clone_s_owner_can_read_it(two, whose, mode, read):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-999.\n")
    two.ok(two.user, two.git_program, "add", DOCUMENT, cwd=clone)
    two.trusts(clone)
    owner = {"root's": "0:0", "a third account's, the folder's group": f"{THIRD}:{two.user}",
             "a third account's, another group": f"{THIRD}:0"}[whose]
    two.as_root("sh", "-c", 'chown "$1" "$3" && chmod "$2" "$3"', "sh", owner, mode, str(clone / DOCUMENT))
    said = two.tessr(ROOT, clone, "check")
    if read:
        assert said.code == 1 and DOCUMENT in (said.out + said.err).decode(), f"the document is judged: {said}"
    else:
        refused(said, found=str(clone / DOCUMENT), following=f"run it as {two.user}")


def test_a_file_of_root_s_that_reads_as_a_record_of_a_scope_shows_nowhere(two):
    # refs: AC-draft-6aa761-1
    """`tessr` keeps a word and a number for a Scope whose schema it does not read, and says both. The user gives that name
    to a file of root's of one word and one number, before each command: a fetch of the Scope takes the name away. The word
    has the form of a commit's id, as a key can have."""
    clone, clones = two.scoped(two.user), two.root / f"clones-{two.user}"
    record, secret, told = clone / ".git/tessera/scopes/pub.git.unread", two.root / "secret", (secrets.token_hex(20), "471108")
    own = clones / "record"
    two.write(ROOT, secret, f"{' '.join(told)}\n")
    two.write(two.user, own, f"{'5f' * 20} 260519\n")
    two.trusts(clone, *(clone / ".git/tessera" / store for store in two.stores(clone)), clones / "clone.git", clones / "pub.git")

    def shown(source: Path, mode: str, *words: str) -> list[str]:
        found = []
        for argv in (("check", "--fetched"), ("check", "--fetched", "--json"), ("brief", CITED), ("brief", CITED, "--json"),
                     ("status",), ("check",), ("system", "fetch")):
            two.as_root("sh", "-c", 'chmod "$1" "$2" && ln -f "$2" "$3"', "sh", mode, str(source), str(record))
            said = two.tessr(ROOT, clone, *argv)
            text = (said.out + said.err).decode("utf-8", "replace")
            assert "E-ENGINE-INTERNAL" not in text, said
            found += [f"{' '.join(argv)}: {text}" for word in words if word in text]
        return found

    assert shown(own, "0644", "5f" * 6, "260519"), "the premise: a record that the user can read is told"
    found = shown(secret, "0600", told[0][:12], told[1])
    two.kill_engines()
    assert not found, "\n".join(found)
    kept = json.loads(two.ok(two.user, PYTHON, "-I", "-c", FOUND, str(clones), two.git_program, *told))
    assert not kept, f"the user reads root's text: {kept}"


@pytest.mark.parametrize("place", [DOCUMENT, CONFIGURATION])
def test_no_answer_says_whether_a_link_names_a_file_that_exists(two, place):
    # refs: AC-draft-6aa761-1
    clone = two.clone(two.user)
    two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-1.\n")
    two.trusts(clone)
    outside, said = two.root / "outside", []
    two.as_root("sh", "-c", 'mkdir -m 0700 "$1" && rm "$2" && ln -s "$1/file" "$2"', "sh", str(outside), str(clone / place))
    for there in (False, True):
        if there:
            two.write(ROOT, outside / "file", "# Alone\n")
        said.append([(name, two.tessr(ROOT, clone, *READ[name])) for name in ("check", "status", "find", "brief")])
        two.kill_engines()
    assert said[0] == said[1], f"the answers differ:\n{said[0]}\n{said[1]}"


def test_a_configuration_that_a_commit_holds_as_a_link_is_refused_in_root_s_own_clone(two):
    # refs: AC-draft-6aa761-1
    clone, outside = two.clone(ROOT), two.root / "outside"
    told = secrets.token_hex(16)
    two.write(ROOT, outside, f"# {told}\n")
    two.as_root("sh", "-c", 'chmod 0600 "$1" && ln -sf "$1" "$2"', "sh", str(outside), str(clone / CONFIGURATION))
    for argv in (("add", CONFIGURATION), ("commit", "-q", "--no-verify", "-m", "a link")):
        two.ok(ROOT, two.git_program, *argv, cwd=clone)
    said = two.tessr(ROOT, clone, "check")
    refused(said, found=str(clone / CONFIGURATION))
    assert told.encode() not in said.out + said.err, said


def test_no_git_of_root_s_converts_a_file_that_it_reads_by_its_path(two):
    # refs: AC-draft-6aa761-1
    """A clean filter converts an uncommitted document: git is given its text, never its path alone."""
    clone = two.clone(two.user)
    two.write(two.user, clone / DOCUMENT, "# Notes\n\nSee DEC-999.\n")
    two.write(two.user, clone / ".gitattributes", "*.md filter=told\n")
    two.trusts(clone)
    two.ok(ROOT, two.git_program, "config", "--global", "filter.told.clean", "cat")
    log = two.open_log("calls")
    path = two.program("told/git", f'printf "%s\\0" "$@" | od -An -c | tr -d " \\n" >> "{log}"; echo >> "{log}"\n'
                                   f'exec "{two.git_program}" "$@"\n').parent
    said = two.tessr(ROOT, clone, "check", env=two.environment(ROOT, PATH=f"{path}:{two.path}"))
    assert said.code == 1 and b"DEC-999" in said.err, said
    calls = [line.split("\\0") for line in log.read_text("utf-8").splitlines()]
    converting = [call for call in calls if "hash-object" in call]
    assert converting, f"the premise: a document is converted: {calls}"
    by_path = [shlex.join(call) for call in converting if not {"--stdin"} & set(call)]
    assert not by_path, f"git reads a file of the clone by its path: {by_path}"


