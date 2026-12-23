"""ADR-29.2.4 and ADR-26.2.24: every value a suggested command holds is fixed text, or is written quoted for the shell.

**The static check.** Every string expression of the package whose text names a command (`git <command>`,
`tessr <command>`, `mkdir`, `mv`) is read from the source: an f-string, a `+` of strings, each value it formats after the
command's first word and before the end of its clause. A value passes when the source shows it cannot hold a character a
shell reads (`Reader.safe`):

- it is a constant, or is written by one of `QUOTERS`;
- it is a conditional, a concatenation, a `join`, or a local name each of whose bindings passes;
- it is a call of a package function each of whose returned values passes;
- its last name is one of `ALPHABETS`, a field whose grammar holds no such character, proved by
  `test_a_field_the_check_trusts_admits_no_character_a_shell_reads`;
- it is one of `JUDGED`, an expression of one module, or of one function of it, read by hand, with the reason.

Anything else fails, so a new place fails until its value is quoted or its reason is written: the check judges the
places of tomorrow, which a list of cases does not. It reads what a command is written from, never a value already
rendered, so a command assembled word by word at run time is out of its reach; none of the package's is.

**The lines run.** The commands the audit named, and those the check found that a repository's own names reach, printed
by the command itself over a hostile Default branch, remote or path, and read back by a shell."""

from __future__ import annotations

import ast
import json
import re
import shlex
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from support.view import ok
from support.world import run_bounded, windows_environment, write_lf
from tessr.documents import address
from tessr.doors.cli import _parser
from tessr.foundation.errors import operand, quoted

SOURCE = Path(__file__).resolve().parents[2] / "src" / "tessr"
QUOTERS = frozenset({"operand", "quoted", "_shell_quoted"})
"""The functions that write a value as one word a shell reads back."""
HEAD = re.compile(r"(?<![\w/.<{`-])(tessr|git|mkdir|mv) (?=[a-z-])")
"""Where a command may start, as the paste check reads it."""
CLAUSE_END = re.compile(r"; |, | then | or |\. |: |\n")
"""What ends a command inside a message."""
VALUE = "\0"
"""What stands for a value in an expression's text."""
UNREAD = {
    "foundation/gitio.py": "its messages name the git process that failed, in the log and in an internal error",
    "engine/connections.py": "its strings are the log's",
}
"""Modules whose strings suggest no command, and why."""


@dataclass(frozen=True)
class Place:
    """One value inside a command: the module, the line, the expression as written, and the command's text before it."""

    module: str
    line: int
    value: ast.expr
    before: str

    @property
    def written(self) -> str:
        return ast.unparse(self.value)

    def __str__(self) -> str:
        return f"{self.module}:{self.line}: {{{self.written}}} after {self.before.replace(VALUE, '{…}')!r}"


def _last_name(node: ast.AST) -> str | None:
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


def _pieces(node: ast.expr) -> list[str | ast.expr]:
    """A string expression as the constant texts and the values it is written from, in order."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        return [piece for part in node.values
                for piece in (_pieces(part.value) if isinstance(part, ast.FormattedValue)
                              and isinstance(part.value, (ast.JoinedStr, ast.Constant)) else
                              [part.value] if isinstance(part, ast.FormattedValue) else _pieces(part))]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _pieces(node.left) + _pieces(node.right)
    return [node]


class Reader:
    """The package's modules as the check reads them: every function's returned values and bindings, and the places a
    value stands inside a command."""

    def __init__(self, source: Path, alphabets: dict[str, str], judged: dict[tuple[str, str], str]):
        self.alphabets, self.judged = alphabets, judged
        self.used: set[object] = set()
        self.modules = {path.relative_to(source).as_posix(): ast.parse(path.read_text("utf-8"), str(path))
                        for path in sorted(source.rglob("*.py"))}
        self.functions: dict[str, list[tuple[str, ast.FunctionDef]]] = {}
        self.owner: dict[int, ast.FunctionDef] = {}
        self.top: dict[str, list[tuple[str, ast.expr]]] = {}
        for module, tree in self.modules.items():
            self._owned(tree, None)
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    self.functions.setdefault(node.name, []).append((module, node))
            for node in tree.body:
                if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                    for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                        if isinstance(target, ast.Name):
                            self.top.setdefault(target.id, []).append((module, node.value))
        self.verbs = {"tessr": {*_parser().commands, "help"}, "mkdir": {"-p"}, "mv": set(),
                      "git": set(run_bounded(["git", "--list-cmds=main,others"], capture_output=True, encoding="utf-8",
                                             check=True).stdout.split())}

    def _owned(self, node: ast.AST, function: ast.FunctionDef | None) -> None:
        for child in ast.iter_child_nodes(node):
            if function is not None:
                self.owner[id(child)] = function
            self._owned(child, child if isinstance(child, ast.FunctionDef) else function)

    def places(self) -> Iterator[Place]:
        """Every value inside a command, once each, with the module's lines in order."""
        for module, tree in self.modules.items():
            if module in UNREAD:
                continue
            texts = [node for node in ast.walk(tree) if isinstance(node, (ast.JoinedStr, ast.BinOp))]
            inner = {id(part) for node in texts for part in self._parts(node)}
            for node in ast.walk(tree):
                if isinstance(node, (ast.JoinedStr, ast.BinOp)) and id(node) not in inner:
                    text = ""
                    for piece in _pieces(node):
                        if isinstance(piece, str):
                            text += piece
                            continue
                        before = self._command(text)
                        if before is not None:
                            yield Place(module, piece.lineno, piece, before)
                        text += VALUE

    @staticmethod
    def _parts(node: ast.expr) -> Iterator[ast.expr]:
        """The string expressions read with `node`, as pieces of its text (`_pieces`)."""
        under = ([node.left, node.right] if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) else
                 [part.value for part in node.values if isinstance(part, ast.FormattedValue)
                  and isinstance(part.value, ast.JoinedStr)] if isinstance(node, ast.JoinedStr) else [])
        for part in under:
            yield part
            yield from Reader._parts(part)

    def _command(self, text: str) -> str | None:
        """The command `text` ends inside, from its program; None when it ends in prose."""
        for head in reversed(list(HEAD.finditer(text))):
            rest = text[head.start():]
            verb = rest.split(" ", 2)[1]
            verbs = self.verbs[head[1]]
            if (not verbs or verb in verbs) and not CLAUSE_END.search(rest):
                return rest
        return None

    def safe(self, module: str, node: ast.expr, reading: frozenset[int] = frozenset()) -> bool:
        """Whether `node`, read in `module`, can hold no character a shell reads, as this module's docstring says."""
        if id(node) in reading:
            return True
        reading |= {id(node)}

        def every(nodes: list[tuple[str, ast.expr]]) -> bool:
            return bool(nodes) and all(self.safe(where, item, reading) for where, item in nodes)

        function = self.owner.get(id(node))
        for place in (module, f"{module}:{function.name}" if function is not None else module):
            if (place, ast.unparse(node)) in self.judged:
                self.used.add((place, ast.unparse(node)))
                return True
        if isinstance(node, ast.Constant):
            return True
        if isinstance(node, (ast.JoinedStr, ast.BinOp)) and not isinstance(getattr(node, "op", None), ast.Div):
            return all(isinstance(piece, str) or (piece is not node and self.safe(module, piece, reading))
                       for piece in _pieces(node))
        if isinstance(node, ast.IfExp):
            return every([(module, node.body), (module, node.orelse)])
        if isinstance(node, ast.BoolOp):
            return every([(module, value) for value in node.values])
        if isinstance(node, (ast.GeneratorExp, ast.ListComp)):
            return self.safe(module, node.elt, reading)
        if isinstance(node, (ast.List, ast.Tuple)):
            return all(self.safe(module, item, reading) for item in node.elts)
        if isinstance(node, ast.Starred):
            return self.safe(module, node.value, reading)
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Slice):
            return self.safe(module, node.value, reading)
        name = _last_name(node.func if isinstance(node, ast.Call) else node)
        if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant):
            name = node.slice.value if isinstance(node.slice.value, str) else None
        if name in self.alphabets:
            self.used.add(name)
            return True
        if isinstance(node, ast.Call):
            if name in QUOTERS or name == "len":
                return True
            if name == "map" and node.args and _last_name(node.args[0]) in QUOTERS:
                return True
            if name == "join" and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Constant):
                return self.safe(module, node.args[0], reading)
            return every([(where, returned.value) for where, function in self.functions.get(name or "", [])
                          for returned in ast.walk(function)
                          if isinstance(returned, ast.Return) and returned.value is not None])
        if isinstance(node, (ast.Name, ast.Attribute)):
            bound = self._bound(node) if isinstance(node, ast.Name) else []
            if bound is None:
                return False
            if bound:
                return every([(module, value) for value in bound])
            named = self.top.get(name or "", [])
            return every([item for item in named if item[0] == module] or named)
        return False

    def _bound(self, node: ast.Name) -> list[ast.expr] | None:
        """What a name is bound to in the function that reads it: the values assigned to it, those appended to it; None
        when it is a parameter, a loop's variable or a part of an unpacked value, which this check cannot read."""
        function = self.owner.get(id(node))
        if function is None:
            return []
        arguments = function.args
        if any(item.arg == node.id for item in [*arguments.args, *arguments.kwonlyargs, *arguments.posonlyargs]):
            return None
        out: list[ast.expr] = []
        for item in ast.walk(function):
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id == node.id:
                        out.append(item.value)
                    elif isinstance(target, ast.Tuple):
                        for at, element in enumerate(target.elts):
                            if isinstance(element, ast.Name) and element.id == node.id:
                                values = ([item.value] if not isinstance(item.value, ast.IfExp) else
                                          [item.value.body, item.value.orelse])
                                if not all(isinstance(value, ast.Tuple) for value in values):
                                    return None
                                out += [value.elts[at] for value in values]
            elif isinstance(item, (ast.AnnAssign, ast.AugAssign, ast.NamedExpr)) and item.value is not None \
                    and isinstance(item.target, ast.Name) and item.target.id == node.id:
                out.append(item.value)
            elif isinstance(item, (ast.For, ast.comprehension)):
                if any(isinstance(part, ast.Name) and part.id == node.id for part in ast.walk(item.target)):
                    return None
            elif isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.args \
                    and item.func.attr in ("append", "extend") and _last_name(item.func.value) == node.id:
                out.append(item.args[0])
        return out


KEY = "a registry key: the schema's `registryKey`"
ID = "an Entry's id: `address.parse`"
ADDRESS = "an Address: `address.parse`"
OID = "an object id git printed, or a slice of one"
ALPHABETS = {
    "entry_id": ID, "new_id": ID, "identifier": ID, "address": ADDRESS, "prefix": "a prefix: `address.parse`",
    "scope": "a scope: the schema's `scope`", "coordinate": OID,
    "commit": OID, "oid": OID, "proposed": OID, "seen": OID,
    "removed": OID, "local_head": OID, "horizon": OID,
}
"""Fields and names whose grammar admits no character a shell reads, by the last name of the expression."""
TYPED_ACTION = "one of the parser's choices"
PROSE = "prose about a command, which nobody pastes"
JUDGED = {
    ("citations/check.py", "drafted.granted[head]"): ID,
    ("citations/check.py", "new.split('.', 1)[0]"): ID,
    ("citations/check.py", "first.code"): PROSE, ("citations/check.py", "first.location"): PROSE,
    ("citations/check.py", "key"): KEY, ("citations/check.py", "registry.key"): KEY,
    ("citations/horizon.py", "start"): OID, ("citations/horizon.py", "key"): KEY,
    ("citations/horizon.py", "code"): PROSE, ("citations/horizon.py", "where"): PROSE,
    ("citations/brief.py", "LIST_WORDS[field]"): "fixed words",
    ("citations/released.py", "cites"): ID, ("citations/released.py", "to"): ADDRESS,
    ("citations/scopes.py", "CLONE_SETTING.format(scope=scope)"): "a fixed key around a scope",
    ("config/config.py", "done.returncode"): "a number",
    ("config/config.py", "again"): "a clause fixed in its function",
    ("config/declare.py", "declared"): "a command `command` writes, its operands judged there",
    ("config/declare.py", "part"): "an option's fixed name", ("config/declare.py", "placeholder"): "a fixed placeholder",
    ("doors/cli.py", "command[len(head):]"): "the options of a command the engine wrote",
    ("doors/cli.py", "item['kind']"): PROSE, ("doors/cli.py", "branch"): PROSE,
    ("doors/cli.py", "item['registry']"): KEY, ("doors/cli.py", "created['registry']"): KEY,
    ("doors/cli.py", "CONVERGED['init-ledger'][1]"): PROSE, ("doors/cli.py", "staged"): PROSE,
    ("doors/cli.py", "quantity(shaped, 'shape finding', 'shape findings')"): PROSE,
    ("doors/cli.py", "args.action"): TYPED_ACTION, ("doors/cli.py", "word"): "one of `LIST_WORDS`",
    ("doors/cli.py", "page['next_offset']"): "a number",
    ("doors/lsp.py", "method"): PROSE, ("doors/lsp.py", "params.get('command')"): PROSE,
    ("doors/mcp.py", "method"): PROSE,
    ("doors/manual.py", "asked"): PROSE, ("doors/manual.py", "name"): "a fixed page's name",
    ("doors/manual.py", "case_id"): ID, ("doors/manual.py", "held.id"): ID,
    ("doors/manual.py", "number.group(1)"): "digits",
    ("engine/service.py:command", "key"): KEY, ("engine/service.py:_also_global", "key"): KEY,
    ("engine/service.py", "by"): "written as an operand by the caller",
    ("engine/service.py", "state.names.key"): KEY, ("engine/service.py", "proposed.key"): KEY,
    ("engine/service.py", "registry.key"): KEY, ("engine/service.py", "self.git.refs(ref)[ref]"): OID,
    ("engine/service.py", "' '.join(paths)"): "one or two of `moves`' fixed paths",
    ("engine/service.py", "command"): "a command whose operands are judged where it is written",
    ("engine/service.py", "added"): "each path written by `operand` in the lines before",
    ("engine/service.py", "last.text.strip()[:12]"): OID,
    ("engine/service.py", "' '.join((f'{source}={target}' for source, target in pairs))"): "ids of an adoption",
    ("foundation/wire.py", "hook"): "a hook's fixed name", ("foundation/wire.py", "preset"): TYPED_ACTION,
    ("foundation/wire.py", "remote"): PROSE,
    ("kb/export.py", "plural(findings, 'finding')"): PROSE,
    ("recovery/clear.py", "commands"): "a regular expression", ("recovery/clear.py", "name"): "a ref Tessera names",
    ("recovery/clear.py", "pushed"): "object ids and refs Tessera names",
    ("recovery/purge.py", "name"): KEY, ("recovery/purge.py", "key"): KEY, ("recovery/purge.py", "target"): KEY,
    ("recovery/purge.py", "request.registry"): KEY, ("recovery/purge.py", "shown"): OID,
    ("recovery/reset.py", "key"): KEY, ("recovery/restore.py", "registry.key"): KEY,
    ("registries/agents.py", "names.key"): KEY,
    ("registries/allocator.py", "ref"): "a ref Tessera names", ("registries/allocator.py", "old"): OID,
    ("registries/allocator.py", "mine[name]"): OID, ("registries/allocator.py", "name"): "a ref Tessera names",
    ("registries/allocator.py", "registry"): KEY, ("registries/allocator.py", "includes"): "object ids",
    ("registries/converge.py", "active"): ID, ("registries/converge.py", "read"): OID,
    ("registries/converge.py", "ended"): OID,
    ("registries/converge.py", "key"): KEY, ("registries/ledger.py", "head"): OID,
}
"""The other expressions read by hand, by module and text, with what they hold."""


def unproved(reader: Reader) -> list[str]:
    return [str(place) for place in reader.places() if not reader.safe(place.module, place.value)]


@pytest.fixture(scope="module")
def reader() -> Reader:
    return Reader(SOURCE, ALPHABETS, JUDGED)


def test_every_value_a_suggested_command_holds_is_fixed_or_quoted(reader):
    # refs: ADR-29.2.4
    found = unproved(reader)
    assert not found, (f"{len(found)} values stand unquoted in a command and nothing proves what they hold; write each "
                       "with `operand`, or say in JUDGED why it cannot hold a character a shell reads:\n"
                       + "\n".join(found))


def test_the_check_reads_every_kind_of_place_and_no_reason_is_stale(reader):
    # refs: ADR-29.2.4
    """The check is an instrument: one that read no place would pass."""
    places = list(reader.places())
    assert len(places) > 400, len(places)
    assert {"operand(remote)", "state.default_ref"} <= {place.written for place in places}, len(places)
    unproved(reader)
    stale = {*ALPHABETS, *JUDGED} - reader.used
    assert not stale, stale


@pytest.mark.parametrize(("source", "found"), [
    ('def f(remote):\n    return f"git push {remote} main"', ["remote"]),
    ('def f(remote):\n    return f"git push {operand(remote)} main"', []),
    ('def f(branch):\n    then = f"git commit -m x"\n    then += f" && git push origin {branch}"\n    return then',
     ["branch"]),
    ('def f(path):\n    return "if it moved: git mv " + path', ["path"]),
    ('def f(paths):\n    return "git add " + " ".join(operand(path) for path in paths)', []),
    ('def f(paths):\n    return "git add " + " ".join(paths)', ["' '.join(paths)"]),
    ('def f(state):\n    ref = state.default_ref\n    return f"git merge {ref}"', ["ref"]),
    ('def f(state):\n    ref = operand(state.default_ref)\n    return f"git merge {ref}"', []),
    ('def f(path):\n    return g(path)\ndef g(path):\n    return f"tessr adopt {path} --plan"', ["path"]),
    ('def f(remote):\n    return f"{remote} holds no ledger; git refuses it"', []),
], ids=["raw", "quoted", "added later", "concatenated", "joined quoted", "joined raw", "a name bound raw",
        "a name bound quoted", "in a helper", "in prose"])
def test_the_check_names_a_raw_value_in_each_way_a_command_is_written(tmp_path, source, found):
    # refs: ADR-29.2.4
    write_lf(tmp_path / "one.py", source + "\n")
    read = Reader(tmp_path, {}, {})
    assert [place.written for place in read.places() if not read.safe(place.module, place.value)] == found


SPECIAL = " \t\n;&|<>()$`\\\"'*?[]{}!#~=%^,:"
"""Characters a shell reads, unquoted, as other than themselves in some place, and the separators of a clause."""


def test_a_field_the_check_trusts_admits_no_character_a_shell_reads():
    # refs: ADR-29.2.4
    schema = json.loads((SOURCE / "config/schema/tessera-config-15.json").read_text("utf-8"))["$defs"]
    for name in ("registryKey", "scope"):
        pattern = re.compile(schema[name]["pattern"].removesuffix("$") + r"\Z")
        assert pattern.search("a1") and not [char for char in SPECIAL if pattern.search(f"a{char}1")], name
    assert address.parse("ADR-1.a-b") is not None
    assert not [char for char in SPECIAL for text in (f"ADR-1.a{char}b", f"ADR{char}-1", f"ADR-1{char}")
                if address.parse(text) is not None]


# -- the lines run ------------------------------------------------------------------------------------------------

BASH = shutil.which("bash")
BRANCH = "rel;echo${IFS}INJECTED"
REMOTE = "up;echo${IFS}INJECTED"
OTHER = "zz;echo${IFS}INJECTED"
"""Names git takes for a branch and for a remote."""
CONFIG = """\
schema = 15

[project]
name = "acme"

[registries.adr]
prefix = "DOC"
title = "Decisions"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/doc"
"""


def read_back(tmp_path: Path, line: str) -> list[list[str]]:
    """The commands bash reads in `line`, each as its words: every program on the PATH only records its words, so
    nothing of the line runs, and a word that was meant as an operand and is read as a command of the shell's own prints,
    which fails here. A placeholder is filled."""
    if BASH is None:
        pytest.skip("bash is not on PATH: it reads the line")
    stubs = tmp_path / "stubs"
    stubs.mkdir(exist_ok=True)
    record = tmp_path / "read.txt"
    record.unlink(missing_ok=True)
    for program in ("git", "tessr", "mkdir", "mv"):
        stub = stubs / program
        write_lf(stub, f"#!{BASH}\n{{ printf '%s\\0' {program} \"$@\"; printf '\\n'; }} >> '{record}'\n")
        stub.chmod(0o755)
    ran = run_bounded([BASH, "-c", re.sub(r"<[^<>]+>", "filled", line)], cwd=tmp_path, env={**windows_environment(), "PATH": str(stubs)},
                      capture_output=True, encoding="utf-8")
    assert (ran.returncode, ran.stdout) == (0, ""), f"bash reads another command in: {line}\n{ran.stdout}{ran.stderr}"
    return [item.split("\0")[:-1] for item in record.read_text("utf-8").split("\n") if item]


def hostile(world, folder: str = "clone") -> Path:
    """A clone in `folder`, its remote named `REMOTE` and its Default branch `BRANCH`, holding `DOC-1` granted and landed."""
    remote = world.bare()
    seed = world.repo("seed")
    world.write_config(seed, CONFIG, REMOTE)
    (seed / "docs/doc").mkdir(parents=True)
    write_lf(seed / "docs/doc/DOC-1.md", "# DOC-1 — One\n\nBody.\n")
    world.commit_all(seed, "configuration")
    world.git(seed, "push", "-q", str(remote), f"HEAD:refs/heads/{BRANCH}")
    world.git(remote, "symbolic-ref", "HEAD", f"refs/heads/{BRANCH}")
    clone = world.root / folder
    world.git(world.root, "clone", "-q", "-o", REMOTE, str(remote), str(clone))
    world.clones.append(clone)
    ok(world.tessr(clone, "setup", "converge"), "converge")
    return clone


def next_of(text: str) -> str:
    """The last `next:` of an answer."""
    return [line.split("next: ", 1)[1] for line in text.splitlines() if "next: " in line][-1]


def cleared(world, clone: Path, project: str) -> Any:
    digest = ok(world.tessr(clone, "setup", "clear", "--plan", "--json"), "the plan").json()["digest"]
    return ok(world.tessr(clone, "setup", "clear", "--confirm", project, "--digest", digest), "the clear")


def test_the_commands_of_a_clear_name_a_hostile_remote_and_default_branch_as_operands(world, tmp_path):
    # refs: ADR-29.2.4, ADR-34.2.6
    clone = hostile(world)
    first = next_of(cleared(world, clone, "acme").out)
    assert read_back(tmp_path, first) == [["git", "commit", "-m", "Clear Tessera"], ["git", "push", REMOTE, BRANCH],
                                          ["tessr", "setup", "clear", "--plan"]], first


def test_the_undo_of_a_clear_names_a_hostile_remote_and_default_branch_as_operands(world, tmp_path):
    # refs: ADR-29.2.4, ADR-34.2.6
    clone = hostile(world)
    cleared(world, clone, "acme")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "Clear Tessera")
    world.git(clone, "push", "-q", REMOTE, f"HEAD:refs/heads/{BRANCH}")
    second = cleared(world, clone, "clone").out
    undo = next(line for line in second.splitlines() if "git push" in line).split(": ", 1)[1]
    read = read_back(tmp_path, undo)
    assert [words[:3] for words in read] == [["git", "push", REMOTE], ["git", "revert", "--no-edit"],
                                             ["git", "push", REMOTE]] and read[2][3:] == [BRANCH], (undo, read)


def test_the_confirmation_of_a_clear_names_a_clones_folder_as_one_operand(world, tmp_path):
    # refs: ADR-29.2.4, ADR-34.2.6
    """Once the configuration is cleared, a clear is confirmed with the name of the clone's folder."""
    folder = "acme; echo INJECTED"
    clone = hostile(world, folder)
    cleared(world, clone, "acme")
    world.git(clone, "commit", "-q", "--no-verify", "-m", "Clear Tessera")
    world.git(clone, "push", "-q", REMOTE, f"HEAD:refs/heads/{BRANCH}")
    refused = world.tessr(clone, "setup", "clear", "--confirm", "other", "--digest", "0")
    assert "error[E-CLEAR-CONFIRM]" in refused.err, refused.err
    command = next_of(refused.err).split("with its digest: ", 1)[1]
    assert read_back(tmp_path, command) == [["tessr", "setup", "clear", "--confirm", folder, "--digest", "filled"]]


def test_a_ledger_no_registry_declares_is_purged_by_its_refs_name_as_one_operand(world, tmp_path):
    # refs: ADR-29.2.4
    """The name of a ref on the remote is whoever pushed it's to choose."""
    clone = hostile(world)
    config = clone / ".tessera/registries.toml"
    write_lf(config, config.read_text("utf-8") + CONFIG.split("\n\n", 2)[2].replace("adr", "note").replace("DOC", "NOTE")
             .replace("docs/doc", "docs/note"))
    world.commit_all(clone, "notes")
    world.git(clone, "push", "-q", REMOTE, f"HEAD:refs/heads/{BRANCH}")
    ok(world.tessr(clone, "setup", "converge"), "converge notes")
    remote = Path(world.git(clone, "remote", "get-url", REMOTE))
    key = "x;echo${IFS}INJECTED"
    world.git(remote, "update-ref", f"refs/tessera/alloc/{key}", "refs/tessera/alloc/note")
    ok(world.tessr(clone, "system", "fetch"), "fetch")
    for item in ok(world.tessr(clone, "status", "--json"), "status").json()["undeclared"]:
        if item["next"] is not None:
            assert read_back(tmp_path, item["next"]) == [["tessr", "ledger", "purge", item["registry"]]], item
            return
    pytest.fail("the ledger is listed with no command: " + world.tessr(clone, "status").out)


@pytest.mark.parametrize("held", [False, True], ids=["no remote holds the ledger", "another remote holds it"])
def test_the_way_out_of_a_clone_of_a_fork_names_hostile_remotes_as_operands(world, tmp_path, held):
    # refs: ADR-29.2.4, ADR-2.2
    clone = hostile(world)
    ok(world.tessr(clone, "mint", "adr", "Two"), "mint")
    world.commit_all(clone, "DOC-2")
    world.git(clone, "push", "-q", REMOTE, f"HEAD:refs/heads/{BRANCH}")
    source = world.git(clone, "remote", "get-url", REMOTE)
    fork = world.root / "fork.git"
    world.git(world.root, "clone", "-q", "--bare", source, str(fork))
    forked = world.root / "forked"
    world.git(world.root, "clone", "-q", "-o", REMOTE, str(fork), str(forked))
    world.clones.append(forked)
    if held:
        world.git(forked, "remote", "add", OTHER, source)
    refused = world.tessr(forked, "mint", "adr", "Three")
    assert "error[E-ALLOC-ABSENT]" in refused.err, refused.err
    rename = ["git", "remote", "rename", REMOTE, "fork"]
    fetch = ["tessr", "system", "fetch"]
    expected = ([rename, ["git", "remote", "rename", OTHER, REMOTE], fetch] if held else
                [rename, ["git", "remote", "add", REMOTE, "filled"], ["git", "fetch", REMOTE],
                 ["git", "remote", "set-head", REMOTE, "--auto"], fetch])
    assert read_back(tmp_path, next_of(refused.err)) == expected, refused.err


def test_the_commits_a_horizon_may_name_are_listed_from_a_hostile_default_branch_as_one_operand(world, tmp_path):
    # refs: ADR-29.2.4
    clone = hostile(world)
    refused = world.tessr(clone, "setup", "horizon", "nope")
    command = next_of(refused.err).split(": ", 1)[1]
    assert read_back(tmp_path, command) == [["git", "log", "--first-parent", "--format=%H", f"{REMOTE}/{BRANCH}"]]


def test_a_merge_inside_a_folder_whose_path_a_shell_reads_names_it_as_one_operand(world, tmp_path):
    # refs: ADR-29.2.4
    folder = tmp_path / "kb; echo INJECTED"
    folder.mkdir()
    write_lf(folder / "trust.toml", "schema = 1\n")
    refused = world.tessr(tmp_path, "kb", "merge", str(folder), "--out", str(folder / "out.kb.zip"))
    command = next_of(refused.err).split(": ", 1)[1]
    assert read_back(tmp_path, command) == [["tessr", "kb", "merge", folder.as_posix(), "--out", "filled"]], refused.err


@pytest.mark.parametrize("word", ["", "a b", BRANCH, "it's", 'say "x"', "$(echo INJECTED)", "`echo INJECTED`", "a\\b", "#a",
                                  "~a", "a!b", "*", "{a,b}", "a&b", "R&D's \"$x\"", "é\u00a0b"])
def test_an_operand_is_read_back_by_a_shell_as_itself(tmp_path, word):
    # refs: ADR-29.2.4
    assert shlex.split(operand(word)) == [word] == shlex.split(quoted(word))
    assert read_back(tmp_path, f"git add {operand(word)}") == [["git", "add", word]]
