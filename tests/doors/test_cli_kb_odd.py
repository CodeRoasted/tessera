"""A knowledge file that cannot be read, whatever is wrong with it, and what is no ordinary file
(ADR-40.2.9): the engine leaves the file out by name and serves the others, a command that is given it or that
merges its folder is refused with a code, and nothing waits for a writer. What the shell opened is read."""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from support.kb import Exporter, unzipped
from support.kbfolders import FILE, KNOWS_ITS_FOLDER, OURS, PRIVATE, TRUST, Files, answers, calls, ended, refusal
from support.kbimport import key, trust
from support.kblinks import SIGNATURE
from support.kbodd import DEEPEST, MANIFEST, MERGE, ODD, every_key, every_part_of_a_registry, holding_first, nested, packed, rewritten
from support.world import write_lf, write_sitecustomize

SOUND = "y.kb.zip"
UNTOLD = "the system does not tell the path of the current folder"
AT_ONCE_SECONDS = 20
"""Long after a loaded machine has answered: only a command that waits for a writer takes it."""
BRIEF = ("brief", "ADR-1")
POSIX = pytest.mark.skipif(os.name == "nt", reason="Windows has no named pipe in a folder, no /dev and no mode 0000")


class Place:
    """A folder in no git working tree, its sound knowledge folder `kb`, and a key that signs what is odd."""

    def __init__(self, world, files: Files):
        self.world, self.files, self.path = world, files, world.root / "work"
        self.path.mkdir()
        self.pair = key(world.root / "keys")
        self.whole = unzipped(files.of(PRIVATE).read_bytes())

    def folder(self, name: str, odd: dict[str, bytes], trusted: bool = True, given: tuple[str, ...] = (),
               parts: tuple[str, ...] = ()) -> Path:
        """A knowledge folder of the sound file and of `odd`, by name, each marked trusted; they and the files `given` have
        Scopes of their own, `parts` those that a merged one holds, so that nothing refuses one but what is wrong with it."""
        folder = self.path / name
        folder.mkdir()
        shutil.copyfile(self.files.of(OURS), folder / SOUND)
        text = trust({"publisher": self.pair.line}, (SOUND,)) + "same_repository = true\n"
        for file, data in odd.items():
            (folder / file).write_bytes(data)
        for at, file in enumerate((*odd, *given)):
            text += f'[files."{file}"]\ntrusted = {str(trusted).lower()}\n'
            text += "".join(f'[files."{file}".parts.{part}]\nscope = "odd-{at}-{part}"\nsame_repository = true\n' for part in parts) \
                or f'scope = "odd-{at}"\nsame_repository = true\n'
        write_lf(folder / TRUST, text)
        return folder

    def signed(self, name: str, data: bytes, manifest: bytes | None) -> Path:
        """`data` at `name`, in a folder of its own, and its manifest's signature beside it."""
        folder = self.path / "given" / name.removesuffix(".kb.zip")
        folder.mkdir(parents=True)
        (folder / name).write_bytes(data)
        if manifest is not None:
            stated = folder / f"{name.removesuffix('.zip')}.manifest.json"
            stated.write_bytes(manifest)
            self.pair.sign(stated)
        return folder / name

    def run(self, *argv: str, named: Path | None = None, **options) -> "Said":
        env = {**self.world.env, **({} if named is None else {"TESSR_KB_DIR": str(named)})}
        if "stdin" not in options and "input" not in options:
            options["stdin"] = subprocess.DEVNULL
        command = [sys.executable, "-m", "tessr", *argv]
        if first := options.pop("shell_first", ""):
            command = ["sh", "-c", f'{first} && exec "$@"', "sh", *command]
        try:
            done = subprocess.run(command, cwd=self.path, env=env, capture_output=True,
                                  timeout=AT_ONCE_SECONDS, **options)
        except subprocess.TimeoutExpired:
            raise AssertionError(f"tessr {' '.join(argv)} gave no answer in {AT_ONCE_SECONDS} s") from None
        return Said(argv, done.returncode, done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace"))


class Said:
    def __init__(self, argv: tuple[str, ...], code: int, out: str, err: str):
        self.argv, self.code, self.out, self.err = argv, code, out, err

    def __repr__(self) -> str:
        return ascii(f"tessr {' '.join(self.argv)}: exit {self.code}")[1:-1] + f"\n{self.out[-1500:]}{self.err[-1500:]}"

    def json(self) -> dict:
        return json.loads(self.out)

    @property
    def whole(self) -> bool:
        """It ended as a command ends: answered, or refused with a code that is no failure of tessr's own."""
        return "Traceback" not in self.err and "E-ENGINE-INTERNAL" not in self.out + self.err and \
            (self.code == 0 or "error[E-" in self.err or '"code":"E-' in self.out)

    @property
    def refused(self) -> bool:
        return self.whole and self.code == 1 and re.match(r"tessr: error\[E-KB-", self.err) is not None


@pytest.fixture
def place(world, monkeypatch, capsys):
    yield Place(world, Files(world.root / "exported", monkeypatch, capsys))
    ended(world)


def merged(place: Place) -> dict[str, bytes]:
    made = place.run("kb", "merge", str(place.folder("whole", {"z.kb.zip": place.files.of(PRIVATE).read_bytes()})), "--out",
                     "whole.kb.zip")
    assert made.code == 0, f"the premise: a merged file: {made}"
    return unzipped((place.path / "whole.kb.zip").read_bytes())


CONTROL = "whole.kb.zip"
"""The file that each odd one is made from, beside them: what is served shows that nothing else leaves them out."""


def odd_files(place: Place, member: str) -> tuple[dict[str, dict[str, bytes]], tuple[str, ...]]:
    """The control and each odd file whose `member` is what is wrong, their members by name; the parts of a merged one."""
    whole = merged(place) if member == MERGE else place.whole
    return {CONTROL: whole, **{f"{name}.kb.zip": change(whole) for name, change in ODD[member].items()}}, \
        ("view", "odd-0") if member == MERGE else ()


@pytest.mark.parametrize("member", ODD)
def test_a_file_that_cannot_be_read_is_left_out_by_name_and_the_others_are_served(place, member):
    # refs: AC-659
    odd, parts = odd_files(place, member)
    folder = place.folder("kb", {name: packed(members) for name, members in odd.items()}, parts=parts)
    status = place.run("status", "--json", named=folder)
    assert status.whole and status.code == 0, status
    left = {item["file"]: item["code"] for item in status.json()["refused"]}
    assert set(left) == set(odd) - {CONTROL}, f"served, or not named: {(set(odd) - {CONTROL}) ^ set(left)}"
    assert not {name: code for name, code in left.items() if not code.startswith("E-KB-")}, left
    assert {part["file"] for part in status.json()["parts"]} == {SOUND, CONTROL}, status
    ours = place.run("brief", "view" + "::" + "ADR-1", "--json", named=folder)
    assert ours.code == 0 and OURS in ours.out, ours


@pytest.mark.parametrize("member", ODD)
def test_a_command_given_a_file_that_cannot_be_read_is_refused_with_a_code(place, member):
    # refs: AC-659
    """`text` and `verify` print one of which they read nothing that is odd. A merged file holds no signature here, so its
    import is refused for that."""
    odd, parts = odd_files(place, member)
    wrong, sound = [], place.folder("sound", {}, trusted=False, given=tuple(odd), parts=parts)
    del odd[CONTROL]
    for at, (name, members) in enumerate(odd.items()):
        given = str(place.signed(name, packed(members), members.get(MANIFEST)))
        folder = place.folder(f"kb-{at}", {name: packed(members)}, parts=parts)
        for said in (place.run("kb", "import", "--kb", str(sound), given),
                     place.run("kb", "merge", str(folder), "--out", f"{at}.kb.zip")):
            wrong += [] if said.refused else [f"--- {name}: {said}"]
        for said in (place.run("kb", "text", given), place.run("kb", "verify", given),
                     place.run("kb", "verify", given, "--trust", str(sound / TRUST))):
            wrong += [] if said.refused or said.whole and said.code == 0 else [f"--- {name}: {said}"]
        if (place.path / f"{at}.kb.zip").exists():
            wrong.append(f"--- {name}: the merge wrote a file")
    assert not wrong, "\n".join(wrong)
    after = place.run("status", "--json", named=sound)
    assert after.code == 0 and [part["file"] for part in after.json()["parts"]] == [SOUND], after


def test_a_file_with_any_key_missing_or_changed_ends_no_answer(place):
    # refs: AC-659
    """Which keys a reader needs is the reader's: the file is left out, or it answers."""
    odd = {f"{name}.kb.zip": packed(change(place.whole)) for name, change in every_key(place.whole).items()}
    folder = place.folder("kb", odd)
    said = place.run("status", "--json", named=folder)
    assert said.whole and said.code == 0, said
    served, left = said.json()["parts"], said.json()["refused"]
    assert {item["file"] for item in served} | {item["file"] for item in left} == {SOUND, *odd}, said
    scopes = {item["file"]: item["scope"] for item in served}
    asked = [("brief", {"address": f"{scope}::ADR-1"}) for scope in scopes.values()]
    asked += [("find", {"registry": f"{scope}::adr", "words": ["decision"]}) for scope in scopes.values()]
    door = place.run("system", "mcp", "--client", "claude-code", "--kb", str(folder), input=calls(*asked))
    texts = [text for _, text in answers(door.out, len(asked))]
    ended_by = [(file, text[:300]) for file, text in zip([*scopes, *scopes], texts) if "E-ENGINE-INTERNAL" in text]
    assert not ended_by, "\n".join(map(str, ended_by))
    assert OURS in texts[list(scopes).index(SOUND)], "the sound file"


@pytest.mark.parametrize("member", [name for name in ODD if name != MERGE])
def test_a_file_that_nests_as_deep_as_the_limit_is_read(place, member):
    # refs: AC-659
    members = rewritten(member, holding_first(nested(DEEPEST)))(place.whole)
    folder = place.folder("kb", {FILE: packed(members)})
    said = place.run("brief", "odd-0" + "::" + "ADR-1", "--json", named=folder)
    assert said.code == 0 and PRIVATE in said.out and said.json()["knowledge_base"]["refused"] == [], said


def test_a_registry_with_any_part_missing_or_changed_ends_no_plan(place):
    # refs: AC-659
    """What `find --plan` prints of each Registry comes from the manifest: the file is left out, or its Registry is printed."""
    odd = {f"{name}.kb.zip": packed(change(place.whole)) for name, change in every_part_of_a_registry(place.whole).items()}
    folder = place.folder("kb", odd)
    wrong = [f"--- {said}" for said in (place.run("find", "--plan", named=folder), place.run("status", named=folder))
             if not said.whole or said.code != 0]
    said = place.run("find", "--plan", "--json", named=folder)
    assert not wrong and said.whole and said.code == 0, "\n".join([*wrong, str(said)])

    def no_json(name: str) -> None:
        raise AssertionError(f"{name} in an answer: no JSON")

    json.loads(said.out, parse_constant=no_json)


def test_a_file_whose_view_keeps_a_card_of_a_registry_that_it_does_not_show_is_merged_and_served(place, monkeypatch, capsys):
    # refs: AC-659
    """`tessr kb export` writes it so: the view shows `adr` alone, whose Entry cites a name, and `dangling = "allow"` keeps
    what the citation leads to, though the manifest lists no Registry of names."""
    made = place.path / "made"
    made.mkdir()
    with monkeypatch.context() as patched:
        ran = Exporter(made, patched, capsys).run('schema = 1\n[views.v]\ninclude = ["adr"]\ndangling = "allow"\n', "v", out=FILE)
    assert ran.code == 0, ran.err
    listed, cards = {row["registry"] for row in ran.manifest()["registries"]}, {}
    for node in ran.nodes():
        cards |= {} if node["registry"] in listed else {node["address"]: node["title"]}
    assert cards, f"the premise: a card of a Registry that is not among {listed}"
    folder = place.folder("kb", {FILE: ran.file.read_bytes()})
    merge = place.run("kb", "merge", str(folder), "--out", "m.kb.zip")
    assert merge.code == 0, merge
    parts = unzipped((place.path / "m.kb.zip").read_bytes())
    assert parts["parts/odd-0/nodes.jsonl"] == ran.members()["nodes.jsonl"], sorted(parts)
    status = place.run("status", "--json", named=folder)
    assert status.code == 0 and status.json()["refused"] == [], status
    scope = "odd-0" + "::"
    asked = [("brief", {"address": scope + "ADR-1"}), ("kinds", {}), ("find", {"words": ["decision"]})]
    for address, title in cards.items():
        asked += [(tool, {"address": scope + address}) for tool in ("brief", "resolve", "cites", "citers")]
        asked += [("hint", {"text": f"{scope}{address} and {title}"}), ("resolve", {"address": scope + title}),
                  ("list", {"registry": scope + address.partition("-")[0]})]
    door = place.run("system", "mcp", "--client", "claude-code", "--kb", str(folder), input=calls(*asked))
    said = answers(door.out, len(asked))
    ended_by = [f"{call}: {text[:300]}" for call, (_, text) in zip(asked, said) if "E-ENGINE-INTERNAL" in text]
    assert not ended_by, "\n".join(ended_by)
    assert not said[0][0], said[0]


@POSIX
def test_a_file_that_the_account_may_not_read_or_whose_name_is_no_utf8_is_left_out(place):
    # refs: AC-659
    if os.geteuid() == 0:
        pytest.skip("root reads a file of mode 0000")
    data = place.files.of(PRIVATE, apart=True).read_bytes()
    signed = place.signed("z.kb.zip", data, unzipped(data)[MANIFEST])
    signature, wrong = signed.with_name("z.kb.manifest.json.sig"), []
    for at, name in enumerate(("z.kb.zip", "closed.kb.zip", os.fsdecode(b"a\xff.kb.zip"))):
        folder = place.folder(f"kb-{at}", {})
        write_lf(folder / TRUST, trust({"publisher": place.pair.line}, (SOUND,)) + 'scope = "ours"\n')
        try:
            shutil.copyfile(signed, folder / name)
        except OSError:
            assert sys.platform == "darwin", "a name that is no UTF-8"
            continue
        shutil.copyfile(signature, folder / name.replace(".kb.zip", ".kb.manifest.json.sig"))
        if name.startswith("closed"):
            (folder / name).chmod(0)
        said = place.run("brief", "ours" + "::" + "ADR-1", "--json", named=folder)
        assert said.whole and said.code == 0 and OURS in said.out, said
        left = [item["code"][:5] for item in said.json()["knowledge_base"]["refused"]]
        if at == 0:
            assert left == [], f"the premise: nothing else leaves such a file out: {left}"
            continue
        ran = [place.run("kb", "merge", str(folder), "--out", "m.kb.zip"),
               place.run("kb", "import", "--kb", str(folder), str(folder / name))]
        wrong += [f"--- {ascii(name)}: {left}"] if left != ["E-KB-"] else []
        wrong += [f"--- {ascii(name)}: {each}" for each in ran if not each.refused]
        given = [place.run("kb", command, str(folder / name)) for command in ("text", "verify")]
        wrong += [f"--- {ascii(name)}: {each}" for each in given
                  if not (each.refused or each.whole and each.code == 0 and name != "closed.kb.zip")]
    assert not wrong, "\n".join(wrong)


def pipe(path: Path) -> Path:
    os.mkfifo(path)
    return path


def bound(path: Path) -> Path:
    here = os.getcwd()
    os.chdir(path.parent)  # a socket's name is short
    try:
        with socket.socket(socket.AF_UNIX) as made:
            made.bind(path.name)
    finally:
        os.chdir(here)
    return path


NO_FILE = {"a pipe": pipe, "a socket": bound, "a device": lambda path: Path("/dev/null")}


@POSIX
@pytest.mark.parametrize("kind", NO_FILE)
def test_what_is_no_ordinary_file_is_refused_at_once(place, kind):
    # refs: AC-659
    sound = place.folder("sound", {})
    odd = str(NO_FILE[kind](place.path / "odd.kb.zip"))
    wrong = []
    for argv, code in ((("text", odd), "E-KB-MEMBER"), (("verify", odd), "E-KB-MEMBER"),
                       (("import", "--kb", str(sound), odd), "E-KB-MEMBER"),
                       (("verify", str(sound / SOUND), "--trust", odd), "E-KB-TRUST")):
        try:
            said = place.run("kb", *argv)
            assert said.refused and refusal(said.err)["code"] == code, said
        except AssertionError as error:
            wrong.append(f"--- {error}")
    assert not wrong, "\n".join(wrong)


@POSIX
@pytest.mark.parametrize("make", [pipe, bound])
def test_what_stands_for_a_trust_file_and_is_none_refuses_the_folder_at_once(place, make):
    # refs: AC-659
    folder = place.folder("kb", {})
    (folder / TRUST).unlink()
    make(folder / TRUST)
    for said in (place.run("kb", "merge", str(folder), "--out", "m.kb.zip"), place.run(*BRIEF, named=folder)):
        assert said.refused and refusal(said.err)["code"] == "E-KB-TRUST", said


@POSIX
@pytest.mark.parametrize("make", [pipe, bound])
def test_what_stands_for_a_signature_and_is_none_refuses_the_file_at_once(place, make):
    # refs: AC-659
    folder = place.folder("kb", {FILE: place.files.of(PRIVATE).read_bytes()}, trusted=False)
    make(folder / SIGNATURE)
    sound = place.folder("sound", {}, trusted=False, given=(FILE,))
    for argv in (("merge", str(folder), "--out", "m.kb.zip"), ("import", "--kb", str(sound), str(folder / FILE)),
                 ("verify", str(folder / FILE), "--trust", str(sound / TRUST))):
        said = place.run("kb", *argv)
        assert said.refused and refusal(said.err)["code"] == "E-KB-SIGNATURE", said
    briefed = place.run(*BRIEF, "--json", named=folder)
    assert briefed.code == 0 and OURS in briefed.out, briefed
    assert briefed.json()["knowledge_base"]["refused"][0] == {"file": FILE, "part": "view", "code": "E-KB-SIGNATURE"} or \
        briefed.json()["knowledge_base"]["refused"] == [{"file": FILE, "code": "E-KB-SIGNATURE"}], briefed


@POSIX
@pytest.mark.parametrize("what", ["closed", "a pipe", "a folder"])
def test_a_file_marked_trusted_whose_signature_cannot_be_read_is_left_out(place, what):
    # refs: AC-659
    if os.geteuid() == 0:
        pytest.skip("root reads a file of mode 0000")
    folder = place.folder("kb", {FILE: place.files.of(PRIVATE).read_bytes()})
    signature = folder / SIGNATURE
    if what == "closed":
        shutil.copyfile(place.signed(FILE, place.files.of(PRIVATE).read_bytes(), place.whole[MANIFEST]).with_name(SIGNATURE), signature)
        signature.chmod(0)
    else:
        pipe(signature) if what == "a pipe" else signature.mkdir()
    briefed = place.run(*BRIEF, "--json", named=folder)
    assert briefed.code == 0 and OURS in briefed.out, briefed
    assert briefed.json()["knowledge_base"]["refused"] == [{"file": FILE, "code": "E-KB-SIGNATURE"}], briefed
    merge = place.run("kb", "merge", str(folder), "--out", "m.kb.zip")
    assert merge.refused and refusal(merge.err)["code"] == "E-KB-SIGNATURE", merge


@POSIX
def test_a_folder_a_pipe_or_a_socket_named_as_a_knowledge_file_is_passed_over(place):
    # refs: AC-659
    folder = place.folder("kb", {})
    (folder / "a.kb.zip").mkdir()
    pipe(folder / "b.kb.zip")
    bound(folder / "c.kb.zip")
    said = place.run(*BRIEF, "--json", named=folder)
    assert said.code == 0 and OURS in said.out and said.json()["knowledge_base"]["refused"] == [], said
    merged_too = place.run("kb", "merge", str(folder), "--out", "m.kb.zip")
    assert merged_too.code == 0, merged_too


def test_a_path_that_holds_a_nul_is_refused_by_the_door_s_import(place):
    # refs: AC-659
    folder = place.folder("kb", {})
    door = place.run("system", "mcp", "--client", "claude-code", "--kb", str(folder),
                     input=calls(("import", {"path": f"{folder}/a\0b.kb.zip"}), ("brief", {"address": "ADR-1"})))
    (failed, said), (_, briefed) = answers(door.out, 2)
    assert failed and "E-KB-MEMBER" in said and "E-ENGINE-INTERNAL" not in said, said
    assert OURS in briefed, briefed


@POSIX
def test_what_the_shell_opened_is_read_in_a_folder_closed_to_the_account_too(place):
    # refs: AC-659
    closed = place.path / "closed"
    closed.mkdir()
    shutil.copyfile(place.files.of(OURS), closed / SOUND)
    write_lf(closed / TRUST, trust({"publisher": place.pair.line}))
    with open(closed / SOUND, "rb") as file, open(closed / TRUST, "rb") as text:
        closed.chmod(0)
        try:
            for argv, options in ((("text", "/dev/stdin"), {"stdin": file}), (("verify", "/dev/stdin"), {"stdin": file}),
                                  (("text", f"/dev/fd/{file.fileno()}"), {"pass_fds": (file.fileno(),)}),
                                  (("verify", f"/dev/fd/{file.fileno()}"), {"pass_fds": (file.fileno(),)})):
                file.seek(0)
                said = place.run("kb", *argv, **options)
                assert said.code == 0 and (argv[0] == "verify" or OURS in said.out), said
            unsigned = place.run("kb", "verify", str(place.files.of(OURS)), "--trust", f"/dev/fd/{text.fileno()}",
                                 pass_fds=(text.fileno(),))
        finally:
            closed.chmod(0o755)
    assert refusal(unsigned.err)["code"] == "E-KB-SIGNATURE", f"the trust file is read, and the file has no signature: {unsigned}"
    piped = place.run("kb", "text", "/dev/stdin", input=place.files.of(OURS).read_bytes())
    assert piped.code == 0 and OURS in piped.out, piped


@POSIX
def test_an_import_reads_nothing_that_the_engine_itself_holds_open(place):
    # refs: AC-659
    """The engine's process holds a file open that it could serve, at a number that the path names."""
    given = place.signed("z.kb.zip", place.files.of(PRIVATE, apart=True).read_bytes(),
                         unzipped(place.files.of(PRIVATE, apart=True).read_bytes())[MANIFEST])
    folder = place.folder("kb", {})
    write_lf(folder / TRUST, trust({"publisher": place.pair.line}, (SOUND,)) + 'scope = "ours"\n')
    write_sitecustomize(place.world.root / "engine-starts-shim", f"""import os as _os, sys as _sys
if "tessr.engine.engine" in _sys.orig_argv:
    _os.dup2(_os.open({str(given)!r}, _os.O_RDONLY), 77)
""")
    for path in ("/dev/fd/77", "/proc/self/fd/77")[:2 if sys.platform == "linux" else 1]:
        said = place.run("kb", "import", "--kb", str(folder), path)
        assert said.refused and refusal(said.err)["code"] == "E-KB-MEMBER", said
    after = place.run("status", "--json", named=folder)
    assert [part["file"] for part in after.json()["parts"]] == [SOUND], after


def test_a_failure_of_the_machine_is_not_taken_for_one_file_s(place):
    # refs: AC-659
    """No descriptor left, as the engine opens one file: an answer without that file would hide it."""
    folder = place.folder("kb", {FILE: place.files.of(PRIVATE).read_bytes()})
    write_sitecustomize(place.world.root / "engine-starts-shim", f"""import errno as _errno, os as _os, sys as _sys
def _full(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)) and _os.fsdecode(args[0]).endswith({FILE!r}):
        raise OSError(_errno.EMFILE, _os.strerror(_errno.EMFILE))
if "tessr.engine.engine" in _sys.orig_argv:
    _sys.addaudithook(_full)
""")
    said = place.run("status", "--json", named=folder)
    assert said.whole and said.code != 0 and "Too many open files" in said.out + said.err, said


@POSIX
def test_an_import_refuses_what_the_shell_opened_since_the_engine_has_none_of_it(place):
    # refs: AC-659
    folder = place.folder("kb", {})
    with open(place.files.of(OURS), "rb") as file:
        for path in ("/dev/stdin", "/dev/fd/0"):
            said = place.run("kb", "import", "--kb", str(folder), path, stdin=file)
            assert said.refused and refusal(said.err)["code"] == "E-KB-MEMBER", said


def below_a_closed_folder(place) -> list[Said]:
    """What each command says of files given by a relative path, from a folder that the shell entered before the one above
    was closed: no path from the root leads there any more."""
    if os.geteuid() == 0:
        pytest.skip("no folder is closed to root")
    closed = place.path / "closed"
    (closed / "w").mkdir(parents=True)
    place.folder("closed/w/kb", {})
    shutil.copyfile(place.files.of(OURS), closed / "w" / SOUND)
    shutil.copyfile(closed / "w/kb" / TRUST, closed / "w" / TRUST)
    said = []
    for argv in (("text", SOUND), ("text", f"./kb/../{SOUND}"), ("verify", SOUND), ("verify", SOUND, "--trust", TRUST),
                 ("merge", "kb", "--out", "m.kb.zip")):
        try:
            said.append(place.run("kb", *argv, shell_first='cd closed/w && chmod 0 ..'))
        finally:
            closed.chmod(0o755)
    return said


@POSIX
@KNOWS_ITS_FOLDER
def test_a_relative_path_is_read_from_a_folder_whose_folders_above_are_closed(place):
    # refs: AC-659
    wrong = [f"--- {said}" for said in below_a_closed_folder(place) if said.code != 0]
    assert not wrong, "\n".join(wrong)


@pytest.mark.skipif(sys.platform != "darwin", reason="elsewhere the system tells the path of such a folder")
def test_on_macos_a_relative_path_below_a_closed_folder_is_refused_with_a_code(place):
    # refs: AC-659
    """Whether the folder stands in a git working tree cannot be told there."""
    for said in below_a_closed_folder(place):
        parts = refusal(said.err)
        assert (said.code, said.out, parts["code"], parts["message"]) == (2, "", "E-ENGINE-UNREACHABLE", UNTOLD), said
        assert parts["next"].startswith("run it outside "), said


CLOSED, GONE = "cd closed/w && chmod 0 ..", "cd closed/w && rmdir ../w"


@POSIX
@pytest.mark.parametrize("before", [pytest.param(GONE, id="gone"), pytest.param(CLOSED, id="closed", marks=pytest.mark.skipif(
    sys.platform != "darwin", reason="elsewhere the system tells the path of such a folder"))])
def test_where_the_system_does_not_tell_the_current_folder_no_door_ends_in_a_traceback(place, before):
    # refs: AC-661, AC-659
    if os.geteuid() == 0:
        pytest.skip("no folder is closed to root")
    closed, wrong = place.path / "closed", []

    def run(*argv: str, **options) -> Said:
        (closed / "w").mkdir(parents=True, exist_ok=True)
        try:
            return place.run(*argv, shell_first=before, **options)
        finally:
            closed.chmod(0o755)

    for argv in (BRIEF, ("status",), ("check",), ("init",), ("setup", "hooks"), ("setup", "converge"), ("kb", "merge"),
                 ("system", "hint", "ADR-1"), ("system", "pre-commit"), ("system", "engine", "status"), ("system", "lsp")):
        said = run(*argv)
        if not (said.code == 2 and said.out == "" and "error[E-ENGINE-UNREACHABLE]: " in said.err and UNTOLD in said.err
                and "next: run it outside " in said.err and "Traceback" not in said.err):
            wrong.append(f"--- {argv}: {said}")
    for argv in (("--hook", "claude-code"), ("--hook", "claude-code", "--session")):
        said = run("system", "hint", *argv, input=json.dumps({"prompt": "ADR-1"}).encode())
        if (said.code, said.err, "E-ENGINE-UNREACHABLE" in said.out) != (0, "", before == CLOSED and len(argv) == 2):
            wrong.append(f"--- {argv}: {said}")
    door = run("system", "mcp", "--client", "claude-code", input=calls(("brief", {"address": "ADR-1"})))
    told = answers(door.out, 1)
    if "Traceback" in door.err or not (told[0][0] and UNTOLD in told[0][1]):
        wrong.append(f"--- mcp: {door}")
    assert not wrong, "\n".join(wrong)


ESCAPE_IN_IT = "no\x1bfolder"


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such name")
@pytest.mark.parametrize("command, what", [("verify", "a file that is not there"), ("text", "a file that is not there"),
                                           ("verify", "a signature that is a folder")])
def test_a_refusal_gives_the_path_as_it_is_in_json_and_escaped_in_print(place, command, what):
    # refs: AC-659, ADR-40.2.9, AC-647
    folder = place.folder(ESCAPE_IN_IT, {FILE: place.files.of(OURS).read_bytes()}, trusted=False)
    path = folder / FILE if what.startswith("a signature") else folder / f"none{ESCAPE_IN_IT}.zip"
    named = path
    argv = [command, str(path)]
    if what.startswith("a signature"):
        named = folder / SIGNATURE
        named.mkdir()
        argv += ["--trust", str(folder / TRUST)]
    told = place.run("kb", *argv, "--json")
    printed = place.run("kb", *argv)
    assert "\x1b" not in printed.out + printed.err and "\\x1b" in printed.err, printed
    assert told.code != 0 and told.json()["error"]["location"] == str(named), told


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such name")
def test_an_import_gives_the_path_as_it_is_in_json_and_escaped_in_print(place):
    # refs: AC-659, ADR-40.2.9, AC-647
    served = place.folder("served", {FILE: place.files.of(OURS).read_bytes()})
    missing = served.parent / f"none{ESCAPE_IN_IT}.zip"
    argv = ("kb", "import", "--kb", str(served), str(missing))
    told, printed = place.run(*argv, "--json"), place.run(*argv)
    assert "\x1b" not in printed.out + printed.err and "\\x1b" in printed.err, printed
    assert told.code != 0 and told.json()["error"]["location"] == str(missing), told
