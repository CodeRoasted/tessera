"""AC-39: a `next:` names its commands so they paste. Every `next:` template of the package's source is read,
statically (`next_templates`), and each command it names is judged by the rules of `paste_defects`:

- a `next:` that starts with a command is a command line, pasted whole: its commands are joined by ` && `, each is
  a command of its program and nothing else, and it holds no placeholder (`<title>`, `<its digest>`), since the
  engine fills every value of a line it offers to run;
- a `next:` that starts with prose names each command after the prose that says why, and the command ends the line or
  its clause (`,`, `;`, `:`, ` then `, ` or `): no gloss after it, in parentheses, after `#` or after two spaces;
  it may hold a placeholder the reader fills;
- every command, its placeholders filled, parses in bash (`bash -n`) and holds nothing zsh reads otherwise than bash
  does in its default options: no unquoted `*`, `?`, `[`, no word led by `#`, `=`, `~` or `^`, and its parentheses
  balance; a `tessr` command is one the command line accepts (`_parser`), so a word of prose after its operands is
  refused as an operand.

A template is found from the places a `next:` is written: the `next_action` (or `next`) argument of every function,
record and constructor of the package that takes one (`fail`, `Diagnostic`, each module's own helper), a `"next"` key of
a dict, a `.next(...)` call of a paint, and a constant named `*_NEXT`; from there, through conditionals, concatenations,
tuples and lists, the values an f-string formats, `.format` and `.join`, a name bound in the same module (else a module
constant of another), a constant table read by a subscript, and the return values of a function of the package, a list's
items added by `append`, `extend` or `insert` included, a text's end added by `+=` and a name bound in a tuple too; and
the fields of the records that carry a `next:` text by another name (`NEXT_FIELDS`). A command whose words hold a word
of English no operand is (`PROSE`) has prose after it. An f-string is read with each string constant of the package
written in its place and `{}` for any other value it formats; a value the template does not hold literally is filled at
run time, so a `{}` is read as a word."""

from __future__ import annotations

import ast
import functools
import re
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from support.world import run_bounded
from tessr.doors.cli import _parser
from tessr.foundation import wire
from tessr.foundation.errors import TesseraError

SOURCE = Path(__file__).resolve().parents[2] / "src" / "tessr"
GLOSSED = re.compile(r"\S {2,}\(|\S +# |next: \{\} {2,}\S")
"""A gloss after a command: two spaces or more then `(`, a ` # ` comment, or a second value printed after a `next:`
value; an f-string is read with `{}` for each value it formats, so `f"tessr retire {entry_id}   (…)"` is read."""
NEXT_NAMES = frozenset({"next_action", "next"})
"""The names a function's parameter or a record's field carries when it is a `next:` text."""
NEXT_FIELDS = {"Undecided": frozenset({"landed", "branch"})}
"""Records whose `next:` texts carry other names: an absent ledger's undecided item names what decides it for a
registry the default branch declares and for one only the judged tree declares."""
PROSE = frozenset({"a", "again", "an", "and", "as", "before", "by", "each", "for", "if", "in", "is", "it", "its", "of",
                   "on", "once", "or", "so", "that", "the", "then", "this", "to", "when", "which", "with"})
"""Words of English no operand of a command is: one among a command's words is prose after the command, though the
command line takes any word where it takes a list of operands (`tessr fix renumber <from>=<to>…`)."""
FILES = ("cd", "mkdir", "mv", "unset")
"""The programs of a repair line that take any word: a folder, a file or a variable."""
HEAD = re.compile(r"(?<![\w/.<{-])(?:(tessr|git) (?=[a-z-])|(cd|mkdir|mv) (?=\S)|(unset) (?=[A-Z{]))")
"""Where a command may start: the program, then a space and a word, not inside a path or a placeholder; `tessr` and
`git` start one only when that word is one of their commands (`_command_at`), so "git refuses it" is prose, and `unset`
only before a variable, so "unset it" is."""
CLAUSE_END = re.compile(r", |; |: | then | or | && |\.$|\. ")
"""What ends a command named in prose: a clause separator, a sequence word, `&&`, or the sentence's end."""
PLACEHOLDER = re.compile(r"<[^<>]+>|\{\}")
"""A value the reader fills (`<title>`), or one the engine fills at run time (`{}`)."""
FILLED = "x1"
"""What a placeholder is read as when a command is parsed: one plain word."""
FLOOR = re.compile(r"(--floor )<[^<>]+>")
"""The one placeholder that stands for a number, which the command line reads as one."""
ZSH_UNQUOTED = re.compile(r"[*?\[]|(^| )[#=~^]")
"""What zsh reads, unquoted, otherwise than bash does: a glob character, which zsh refuses when nothing matches where
bash passes the word on; a word led by `#`, a comment only with `interactive_comments`; a word led by `=`, `~` or `^`,
an expansion."""
HELP_WORDS = frozenset({"-h", "--help"})
"""A command line that asks for a help: accepted whatever its other words, and printing, so never parsed here."""
BASH = shutil.which("bash")
ZSH = shutil.which("zsh")


def literal(node: ast.AST) -> str | None:
    """The text of a string constant, or of an f-string with `{}` for each value it formats; None for any other
    node."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)
    return None


def strings(path: Path) -> list[tuple[int, str]]:
    """Every string of one module, an f-string whole and never its parts, with its line."""
    tree = ast.parse(path.read_text("utf-8"), str(path))
    parts = {id(part) for node in ast.walk(tree) if isinstance(node, ast.JoinedStr) for part in node.values}
    return [(node.lineno, text) for node in ast.walk(tree)
            if id(node) not in parts and (text := literal(node)) is not None]


def _name(node: ast.AST) -> str | None:
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


@dataclass(frozen=True)
class Template:
    where: str
    text: str


class _Package:
    """The package's modules, and what reading a `next:` template out of them needs: who takes a `next:` text at
    which position, where each name is bound, and what each function returns."""

    def __init__(self, source: Path):
        self.source = source
        self.modules = {path: ast.parse(path.read_text("utf-8"), str(path)) for path in sorted(source.rglob("*.py"))}
        self.takers: dict[str, list[tuple[int, int]]] = {}
        self.bound: dict[str, list[tuple[Path, ast.AST, int | None]]] = {}
        self.returns: dict[str, list[tuple[Path, ast.AST]]] = {}
        self.scope: dict[int, int] = {}
        self.classes: dict[str, list[ast.ClassDef]] = {}
        self.imported: dict[tuple[Path, str], str] = {}
        for path, tree in self.modules.items():
            self._scoped(tree, None)
            for node in ast.walk(tree):
                self._read(path, node)
        for name in self.classes:
            self.takers[name].extend(self._constructor(name))

    def _scoped(self, node: ast.AST, function: int | None) -> None:
        """Each node's innermost enclosing function, by id; a module's own statements have none."""
        for child in ast.iter_child_nodes(node):
            if function is not None:
                self.scope[id(child)] = function
            inner = id(child) if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) else function
            self._scoped(child, inner)

    def _read(self, path: Path, node: ast.AST) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            names = [argument.arg for argument in node.args.args]
            names = names[1:] if names[:1] in (["self"], ["cls"]) else names
            self.takers.setdefault(node.name, []).extend(
                (len(names), at) for at, name in enumerate(names) if name in NEXT_NAMES)
            self.returns.setdefault(node.name, []).extend(
                (path, sub.value) for sub in ast.walk(node) if isinstance(sub, ast.Return) and sub.value is not None)
        elif isinstance(node, ast.ImportFrom) and node.module:
            for name in node.names:
                self.imported[path, name.asname or name.name] = node.module.rsplit(".", 1)[-1]
        elif isinstance(node, ast.ClassDef):
            self.classes.setdefault(node.name, []).append(node)
            fields = [item.target.id for item in node.body
                      if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)]
            named = NEXT_NAMES | NEXT_FIELDS.get(node.name, frozenset())
            self.takers.setdefault(node.name, []).extend(
                (len(fields), at) for at, name in enumerate(fields) if name in named)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    self.bound.setdefault(target.id, []).append((path, node.value, self.scope.get(id(node))))
                elif isinstance(target, ast.Tuple):
                    self._unpacked(path, target, node.value, self.scope.get(id(node)))
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            self.bound.setdefault(node.target.id, []).append((path, node.value, self.scope.get(id(node))))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            self.bound.setdefault(node.target.id, []).append((path, node.value, self.scope.get(id(node))))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.attr in ("append", "extend", "insert") and node.args:
            self.bound.setdefault(node.func.value.id, []).append((path, node.args[-1], self.scope.get(id(node))))

    def _unpacked(self, path: Path, target: ast.Tuple, value: ast.AST, scope: int | None) -> None:
        """Each name of `target` bound to the item of `value` at its position, a tuple or a choice between tuples."""
        if isinstance(value, ast.IfExp):
            for choice in (value.body, value.orelse):
                self._unpacked(path, target, choice, scope)
        elif isinstance(value, ast.Tuple) and len(value.elts) == len(target.elts):
            for name, item in zip(target.elts, value.elts):
                if isinstance(name, ast.Name):
                    self.bound.setdefault(name.id, []).append((path, item, scope))

    def _constructor(self, name: str) -> list[tuple[int, int]]:
        """The `next:` positions of the `__init__` that a call of class `name` runs: its own, else the first a base of
        the package holds."""
        for node in self.classes.get(name, []):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == "__init__":
                    names = [argument.arg for argument in (*item.args.posonlyargs, *item.args.args)][1:]
                    return [(len(names), at) for at, held in enumerate(names) if held in NEXT_NAMES]
            for base in node.bases:
                inherited = self._constructor(_name(base) or "")
                if inherited:
                    return inherited
        return []

    def seeds(self) -> list[tuple[str, Path, ast.AST]]:
        """Every expression a `next:` text is written from, with where it is written."""
        found = []
        for path, tree in self.modules.items():
            for node in ast.walk(tree):
                where = f"{path.relative_to(self.source.parent).as_posix()}:{getattr(node, 'lineno', 0)}"
                found.extend((where, path, value) for value in self._written(node))
        return found

    def _written(self, node: ast.AST) -> list[ast.AST]:
        if isinstance(node, ast.Call):
            name = _name(node.func)
            written = [keyword.value for keyword in node.keywords if keyword.arg in NEXT_NAMES]
            if name == "next" and isinstance(node.func, ast.Attribute) and node.args:
                written.append(node.args[0])
            written.extend(node.args[at] for count, at in self.takers.get(name, [])
                           if len(node.args) > at and count >= len(node.args))
            return written
        if isinstance(node, ast.Dict):
            return [value for key, value in zip(node.keys, node.values)
                    if isinstance(key, ast.Constant) and key.value == "next"]
        if isinstance(node, ast.Assign):
            return [node.value for target in node.targets
                    if isinstance(target, ast.Name) and target.id.endswith("_NEXT")]
        return []

    def templates(self) -> list[Template]:
        """Every literal a `next:` text is built from, once each, with the first place it is written from."""
        reached: dict[int, Template] = {}
        visited: set[int] = set()
        for where, path, value in self.seeds():
            stack = [(path, value)]
            while stack:
                module, node = stack.pop()
                if id(node) in visited:
                    continue
                visited.add(id(node))
                text = self._filled(module, node)
                if text is not None:
                    reached.setdefault(id(node), Template(f"{where} (string at line {node.lineno})", text))
                    if isinstance(node, ast.JoinedStr):
                        stack.extend((module, part.value) for part in node.values
                                     if isinstance(part, ast.FormattedValue) and self._constant(module, part) is None)
                    continue
                stack.extend(self._parts(module, node))
        return list(reached.values())

    def _filled(self, module: Path, node: ast.AST) -> str | None:
        """`literal`, each string constant of the package an f-string formats written in its place, so that a command
        held by a constant is read where the line prints it."""
        if not isinstance(node, ast.JoinedStr):
            return literal(node)
        return "".join(part.value if isinstance(part, ast.Constant) else
                       "{}" if (held := self._constant(module, part)) is None else held for part in node.values)

    def _constant(self, module: Path, part: ast.AST) -> str | None:
        """The text of the one module constant that `part`, a value an f-string formats bare, names; else None. A
        constant that is a value the reader fills, as `<the URL of the repository you forked>`, stays one."""
        if not isinstance(part, ast.FormattedValue) or part.conversion != -1 or part.format_spec is not None \
                or not (_name(part.value) or "").isupper():
            return None
        bindings = self._binding(module, part.value)
        held = self._filled(*bindings[0]) if len(bindings) == 1 else None
        return None if held is None or PLACEHOLDER.fullmatch(held) else held

    def _parts(self, module: Path, node: ast.AST) -> list[tuple[Path, ast.AST]]:
        if isinstance(node, ast.IfExp):
            return [(module, node.body), (module, node.orelse)]
        if isinstance(node, ast.BoolOp):
            return [(module, value) for value in node.values]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return [(module, node.left), (module, node.right)]
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return [(module, item) for item in node.elts]
        if isinstance(node, (ast.ListComp, ast.GeneratorExp)):
            return [(module, node.elt)]
        if isinstance(node, ast.Starred):
            return [(module, node.value)]
        if isinstance(node, ast.Subscript):
            return [(where, value) for where, value in self._binding(module, node.value)
                    if isinstance(value, (ast.Dict, ast.List, ast.Tuple))]
        if isinstance(node, ast.Dict):
            return [(module, value) for value in node.values]
        if isinstance(node, (ast.Name, ast.Attribute)):
            return self._binding(module, node)
        if isinstance(node, ast.Call):
            name = _name(node.func)
            if name in ("format", "join") and isinstance(node.func, ast.Attribute):
                return [(module, node.func.value), *((module, argument) for argument in node.args)]
            return self._returned(module, node.func)
        return []

    def _returned(self, module: Path, function: ast.AST) -> list[tuple[Path, ast.AST]]:
        """What a call of `function` returns: of the functions of that name, the one that a bare name's import names, else
        the one of its own module, or that of the module that stands before the dot."""
        found = self.returns.get(_name(function), [])
        source = self.imported.get((module, _name(function)), module.stem) if isinstance(function, ast.Name) else \
            _name(function.value) if isinstance(function, ast.Attribute) and isinstance(function.value, ast.Name) else None
        return [(path, value) for path, value in found if path.stem == source] or found

    def _binding(self, module: Path, node: ast.AST) -> list[tuple[Path, ast.AST]]:
        """What a name is bound to: in the function it is read in, else at its module's top level, else at the top
        level of another module; an attribute, at a module's top level."""
        bindings = self.bound.get(_name(node), [])
        function = self.scope.get(id(node)) if isinstance(node, ast.Name) else None
        local = [(path, value) for path, value, scope in bindings if function is not None and scope == function]
        here = [(path, value) for path, value, scope in bindings if path == module and scope is None]
        return local or here or [(path, value) for path, value, scope in bindings if scope is None]


@functools.cache
def next_templates() -> tuple[Template, ...]:
    return tuple(_Package(SOURCE).templates())


@functools.cache
def _verbs() -> dict[str, frozenset[str]]:
    """The words that may follow each program as its command: tessr's commands and `--help`, git's commands as this
    git lists them."""
    listed = run_bounded(["git", "--list-cmds=main,others"], capture_output=True, encoding="utf-8", check=True)
    return {"tessr": frozenset([*_parser().commands, "--help", "-h"]), "git": frozenset(listed.stdout.split())}


def _command_at(text: str, head: re.Match) -> bool:
    if head.group(1) is None:
        return True
    words = text[head.end():].split(" ")
    while head.group(1) == "git" and len(words) > 1 and words[0].startswith("-"):  # git's own options come first
        words = words[2 if words[0] in ("-c", "-C") else 1:]
    word = words[0].rstrip(",;:.") if words else ""
    return word in _verbs()[head.group(1)]


def _commands(text: str) -> tuple[bool, list[str]]:
    """Whether `text` is a command line (it starts with a command), and each command it names: on a command line,
    each ` && `-joined part of its first clause (a last empty one is what the line formats after it), the line split
    at `; ` outside quotes (`clauses`, ADR-26.2.24.7), then each command the clauses after it name; in prose, from
    each program to the end of its clause."""
    started = HEAD.match(text)
    if started and _command_at(text, started):
        first, *after = clauses(text)
        return True, [*filter(None, first.split(" && ")), *(command for clause in after for command in _commands(clause)[1])]
    found = []
    for head in (head for head in HEAD.finditer(text) if _command_at(text, head)):
        rest = text[head.start():]
        held = [(match.start(), match.end()) for match in PLACEHOLDER.finditer(rest)]
        end = next((match.start() for match in CLAUSE_END.finditer(rest) if match.start() > len(head.group(0))
                    and not any(start < match.start() < stop for start, stop in held)), len(rest))
        found.append(rest[:end])
    return False, found


def _words(command: str) -> list[str] | str:
    """The words of a command, its placeholders filled; a string naming the defect when it holds what zsh or bash
    reads otherwise than a word."""
    filled = PLACEHOLDER.sub(FILLED, FLOOR.sub(r"\g<1>9", command))
    if filled.count("(") != filled.count(")"):
        return "unbalanced parentheses"
    lexer = shlex.shlex(filled, posix=True, punctuation_chars=";&|()<>")
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        words = list(lexer)
    except ValueError as exc:
        return f"no shell reads it: {exc}"
    unquoted = PLACEHOLDER.sub(FILLED, re.sub(r'"[^"]*"|\'[^\']*\'', FILLED, command))
    if ZSH_UNQUOTED.search(unquoted):
        return "zsh reads a character of it as a glob, a comment or an expansion"
    if any(word in (";", "&", "|", "(", ")", "<", ">") for word in words):
        return "a shell operator inside one command"
    return words


def _refused(words: list[str]) -> str | None:
    """What the command line refuses in `tessr <words>`, None when it accepts them: a placeholder where the command
    line takes one of a few fixed words (`tessr system mcp <action>`) is a value filled at run time, and accepted."""
    try:
        _parser().parse_args(words)
    except TesseraError as exc:
        found = exc.diagnostics[0].found
        return None if found == FILLED or found.endswith(f" {FILLED}") else found
    return None


def _closed(text: str, at: int) -> int | None:
    """Where the command in parentheses that opens at `at` ends, its quotes read as a shell reads them; None where nothing
    closes it."""
    depth, quote = 0, ""
    while at < len(text):
        character = text[at]
        if character == "\\" and quote != "'":
            at += 1
        elif quote:
            quote = "" if character == quote else quote
        elif character in "'\"":
            quote = character
        elif character in "()":
            depth += 1 if character == "(" else -1
            if depth == 0:
                return at + 1
        at += 1
    return None


def groups(text: str) -> list[tuple[int, int]]:
    """Each command in parentheses of a `next:` line (ADR-26.2.24.7): it is the line, or stands after a `: ` or a `; `
    outside quotes, opens with `( `, closes with ` )`, and ends its clause. Any other parenthesis is prose."""
    found, at, quoted = [], 0, False
    while at < len(text):
        end = None
        if text[at] == '"':
            quoted = not quoted
        elif not quoted and text.startswith("( ", at) and (at == 0 or text[:at].endswith((": ", "; "))):
            end = _closed(text, at)
        if end is not None and text[at:end].endswith(" )") and (end == len(text) or text.startswith("; ", end)):
            found.append((at, end))
            at = end
        else:
            at += 1
    return found


def without_groups(text: str) -> tuple[str, list[str]]:
    """`text` less its commands in parentheses, and what keeps each of those from pasting: a shell that does not read it."""
    defects = []
    for start, end in reversed(groups(text)):
        group = PLACEHOLDER.sub(FILLED, text[start:end])
        for shell in (shell for shell in (BASH, ZSH) if shell is not None):
            parsed = run_bounded([shell, "-n", "-c", group], capture_output=True, encoding="utf-8")
            if parsed.returncode != 0:
                defects.append(f"{Path(shell).name} -n refuses it ({parsed.stderr.strip()}): {group!r}")
        text = text[:start].rstrip(": ") + text[end:]
    return text, defects


def paste_defects(template: Template) -> list[str]:
    """What keeps one template's commands from pasting, by the rules of this module's docstring."""
    text, defects = without_groups(template.text.split("\n", 1)[0])
    if GLOSSED.search(template.text):
        defects.append(f"a gloss after its command: {text!r}")
    whole, commands = _commands(text)
    for command in commands:
        stated = command if whole else command.rstrip(".")
        if whole and PLACEHOLDER.sub("", stated) != stated.replace("{}", ""):
            defects.append(f"a command line holding a placeholder: {stated!r}")
        words = _words(stated)
        if isinstance(words, str):
            defects.append(f"{words}: {stated!r}")
            continue
        if not words:
            continue  # what follows the `&& ` of a fragment that another text completes: that text is judged
        if whole and any(word.endswith((",", ";", ":", ".")) for word in words):
            defects.append(f"prose in a command line: {stated!r}")
            continue
        if PROSE & set(words):
            defects.append(f"prose after the command ({', '.join(sorted(PROSE & set(words)))}): {stated!r}")
            continue
        if words[0] == "tessr" and not HELP_WORDS & set(words):
            refused = _refused(words[1:])
            if refused is not None:
                defects.append(f"no command tessr accepts ({refused}): {stated!r}")
        if BASH is not None:
            parsed = run_bounded([BASH, "-n", "-c", PLACEHOLDER.sub(FILLED, stated)], capture_output=True,
                                 encoding="utf-8")
            if parsed.returncode != 0:
                defects.append(f"bash -n refuses it ({parsed.stderr.strip()}): {stated!r}")
    return defects


WAITING_BUMP = ("the default branch is at schema {} and this tool reads schema {}: land the schema bump alone, judged by "
                "its own configuration: tessr check --tree staged")
"""The `next:` of a schema bump that waits to land (RUL-208.5), handed to a class through its own `__init__`."""


def test_the_scan_reads_the_templates_it_was_written_against():
    """The collector is an instrument: a change of the package that hid the `next:` texts from it would pass the
    property vacuously. Templates it must reach, of each kind of place a `next:` is written from."""
    texts = {template.text for template in next_templates()}
    for known in ("tessr sync", "if the project has a clone elsewhere: run the command inside it; if this directory is the project: git init", "tessr setup agents",
                  "write the command first and its options after it; to list the commands: tessr --help",
                  WAITING_BUMP,
                  "move {}'s configuration to schema {} in its own repository, then fetch it: tessr system fetch",
                  "tessr fix name --plan", "; if it is the same section renamed: tessr fix confirm --plan {}",
                  "; if it was taken out: take this citation out"):
        assert known in texts, (known, sorted(texts))
    assert len(texts) > 150, len(texts)


def test_no_next_follows_its_command_with_a_gloss():
    found = [f"{path.relative_to(SOURCE.parent)}:{line}: {text!r}" for path in sorted(SOURCE.rglob("*.py"))
             for line, text in strings(path) if GLOSSED.search(text)]
    assert found == [], "\n".join(found)


PUT_BACK_LAST = "git mv <that new name> {}"
"""The last command of the line that puts exchanged names back (ADR-5.2), which the source joins to the words that open the
line: read alone, it starts with a command. `test_names_paste.py` reads that line as it is printed."""


def test_every_command_a_next_names_pastes_in_bash_and_zsh():
    found = [f"{template.where}: {defect}" for template in next_templates() if template.text != PUT_BACK_LAST
             for defect in paste_defects(template)]
    assert found == [], f"{len(found)} commands a next: names do not paste:\n" + "\n".join(found)


@pytest.mark.parametrize("text, defect", [
    ("git remote set-head origin --auto, then run the command again", "prose in a command line"),
    ("tessr setup agents   (instructions)", "a gloss after its command"),
    ("tessr fix name --plan [\"<old>\" \"<new>\"]", "a command line holding a placeholder"),
    ("correct the address; tessr brief {} prints the entry", "prose after the command"),
    ("correct the address; tessr brief {} lists", "no command tessr accepts"),
    ("make main its default branch (in the settings, or git symbolic-ref HEAD refs/heads/main in the bare "
     "repository), then run set-head again", "unbalanced parentheses"),
    ("name the files: tessr adopt docs/*.md", "zsh reads a character"),
    ("tessr retire {} --by <address>", "a command line holding a placeholder"),
])
def test_paste_defects_names_each_shape_of_defect(text, defect):
    """The judge itself, on one template of each defect it names: each is refused for that defect."""
    defects = paste_defects(Template("here", text))
    assert any(defect in found for found in defects), defects


@pytest.mark.parametrize("text", [
    "git remote set-head origin --auto && tessr init",
    "correct the id, or mint the entry with tessr mint notes \"<title>\"",
    "tessr ledger purge {} --plan",
    "if ADR-9 is a typo, correct it; else fetch the ledgers: tessr sync --plan",
])
def test_paste_defects_passes_a_command_that_pastes(text):
    assert paste_defects(Template("here", text)) == []


# -- ADR-26.2.24.7: where the command of a next: stands ---------------------------------------------------------------

RECORD_CHOICE = "if it is a record: "
"""How the `next:` of `E-ENTRY-UNREGISTERED` for a candidate `citations.debt` lists starts (ADR-26.2.24.7): its
second clause, the exclusion, is words holding `: `, which the re-ruled reader judges (`clause_defects`)."""
CHOICES = ("if the section moved: ", "if it is that entry: ", "if it is one of the unbound entries ",
           "to retire it now, ", "to answer at a terminal: ", "to take every default, ", RECORD_CHOICE)
"""How the `next:` of each code of ADR-26.2.24.7's table of named choices starts: `E-CITE-IDENTITY`,
`E-ENTRY-UNREGISTERED` beside one unbound entry and beside several, `E-RETIRE-STATE` for a relinked entry,
`E-AGENTS-ASK`, `E-INIT-ASK`, and `E-ENTRY-UNREGISTERED` for a candidate `citations.debt` lists."""
LINE_TO_EDIT = "edit or delete the line of .tessera/moves that says where it is"
"""What ADR-5.2 prescribes for an entry whose document moved on from the file its relink line names: an edit by hand,
which no command makes. A clause of a choice that ends on it is judged by the re-ruled reader (`reading_defect`), under
which words may hold `: ` and name no command."""
MOVED_CHOICE, TAKEN_OUT = CHOICES[0], "if it was taken out: take this citation out"
"""How the choice of a section that is not proven to be itself starts, and its last clause, which names no command: the
edit is the author's."""
AFTER_A_COMMA = re.compile(r", (?:tessr|git) ")


def _is_command(text: str) -> bool:
    """Whether `text` is a command line whole: it starts with a command of `tessr` or of `git`, or with a value the
    engine fills at run time with one."""
    started = HEAD.match(text)
    return text.startswith("{}") or bool(started and _command_at(text, started))


def clause_defects(clause: str, opening: str = "") -> list[str]:
    """How one clause of a `next:` departs from `<prose>: <command>` or `<prose>` alone (ADR-26.2.24.7): a command
    after a comma, or, where the clause holds `: `, anything but a command line after its last one. A clause that is
    a command whole is read first, so a title it holds may hold `: `. A clause that ends on `LINE_TO_EDIT`, and a clause
    of a choice whose `opening` is `RECORD_CHOICE`, is read by the re-ruled reader (`reading_defect`), under which words may hold `: `: its second
    clause, `if it is not: exclude it in registries.<key>.storage.exclude`, names no command."""
    if opening == RECORD_CHOICE or clause.endswith(LINE_TO_EDIT):
        defect = reading_defect(clause)
        return [f"{defect}: {clause!r}"] if defect else []
    if _is_command(clause):
        return []
    if AFTER_A_COMMA.search(clause):
        return [f"a command after a comma: {clause!r}"]
    if ": " in clause and not _is_command(clause.rsplit(": ", 1)[1]):
        return [f"prose after the last `: `: {clause!r}"]
    return []


def choice_defects(text: str) -> list[str]:
    """How a named choice departs from its form: two clauses joined by `; `, each passing alone (`clause_defects`),
    or the one clause left when the tree rules the other route out (`E-CITE-IDENTITY` for a section that is gone). The
    choice of a section that is not proven may hold `TAKEN_OUT` after them, and nothing after it."""
    clauses = text.split("; ")
    if text.startswith(MOVED_CHOICE) and clauses[-1] == TAKEN_OUT:
        clauses.pop()
    if len(clauses) > 2:
        return [f"{len(clauses)} clauses, where a named choice holds two: {text!r}"]
    opening = RECORD_CHOICE if text.startswith(RECORD_CHOICE) else ""
    return [defect for clause in clauses for defect in clause_defects(clause, opening)]


@pytest.mark.parametrize("text, defect", [
    ("if the section moved, tessr fix renumber --plan {}=<its new address>", "a command after a comma"),
    ("if the section moved: tessr fix renumber --plan {}=<its new address>; if it is the same section renamed, tessr "
     "fix confirm --plan {}", "a command after a comma"),
    ("if the section moved: read the ledgers first; if it is the same section renamed: tessr fix confirm --plan {}",
     "prose after the last `: `"),
    ("if it is that entry: tessr relink {} {}; if it is a new document: tessr adopt {}; else leave it", "3 clauses"),
    ("if the section moved: tessr fix renumber --plan {}=<its new address>; if it was taken out: take this citation out; "
     "if it is the same section renamed: tessr fix confirm --plan {}", "3 clauses"),
    ("if it is that entry: tessr relink {} {}; if it was taken out: take this citation out", "prose after the last `: `"),
])
def test_the_judge_of_a_named_choice_names_each_shape_of_defect(text, defect):
    found = choice_defects(text)
    assert len(found) == 1 and found[0].startswith(defect), (text, found)


@pytest.mark.parametrize("text, defect", [
    ("if it is a record: tessr adopt docs/spec/notes.md; if it is not: exclude it in registries.spec.storage.exclude",
     "an adoption with no plan"),
    ("if it is a record: tessr adopt docs/spec/notes.md --plan; if it is not: exclude it with git rm --cached "
     "docs/spec/notes.md", "a command in its prose"),
    ("if it is a record: tessr adopt docs/spec/notes.md --plan; or move it away: mv docs/spec/notes.md notes.md",
     "an alternative before its command"),
    ("if it is a record: tessr adopt docs/spec/notes.md --plan; if it is not: exclude it; or adopt it: tessr adopt "
     "docs/spec/notes.md --plan", "3 clauses"),
])
def test_the_judge_of_the_adoption_or_the_exclusion_names_each_shape_of_defect(text, defect):
    """ADR-26.2.24.7: the choice a candidate `citations.debt` lists is offered is judged by the re-ruled reader, clause
    by clause; proven first on planted texts, each refused."""
    found = choice_defects(text)
    assert len(found) == 1 and found[0].startswith(defect), (text, found)


def test_the_judge_passes_the_adoption_or_the_exclusion_as_printed():
    """ADR-26.2.24.7: the line AC-30 prints for `docs/spec/notes.md`, listed in `citations.debt`, passes: its first
    clause ends on the adoption's plan, its second is words that name no command, though they hold `: `; the judge as
    first built, reading prose after the last `: `, refuses it."""
    line = ("if it is a record: tessr adopt docs/spec/notes.md --plan; if it is not: exclude it in "
            "registries.spec.storage.exclude")
    assert choice_defects(line) == [] and line_defects(line) == []
    assert [defect for clause in line.split("; ") for defect in clause_defects(clause)] != [], \
        "the choice's second clause is prose after its last `: ` under the judge as first built"


@pytest.mark.parametrize("text", [
    "if the section moved: tessr fix renumber --plan {}=<its new address>; if it is the same section renamed: tessr fix "
    "confirm --plan {}",
    "if the section moved: tessr fix renumber --plan {}=<its new address>; if it is the same section renamed: tessr fix "
    "confirm --plan {}; if it was taken out: take this citation out",
    "if the section moved: tessr fix renumber --plan {}=<its new address>; if it was taken out: take this citation out",
    "to keep {}, retire the name --by the name that replaces it; to retire the entry with its names: tessr retire {}",
    "to answer at a terminal: {}; to answer in writing, read what it would add: {} --plan, then answer each file: {} {}",
])
def test_the_judge_passes_a_choice_whose_clauses_each_end_with_their_action(text):
    assert choice_defects(text) == []


def test_the_judge_reads_the_line_to_edit_as_words_and_refuses_a_command_beside_it():
    """ADR-26.2.24.7: a clause that names no command is words, though it holds `: `; one that names a command in its
    prose, or a file of another name to edit, is still refused."""
    line = f"if it is that entry: {LINE_TO_EDIT}; if it is a new document: tessr adopt {{}} --plan"
    assert choice_defects(line) == []
    assert [found.split(":")[0] for found in choice_defects(line.replace("edit or", "run tessr sync, then edit or"))] \
        == ["a command in its prose"]
    assert choice_defects(line.replace("the line of .tessera/moves", "the lines")) != []


def test_a_command_whole_is_read_first_so_a_title_holding_a_colon_is_no_prose():
    assert clause_defects('tessr mint decisions "Cache: reads"') == []
    assert clause_defects('declare it first: tessr mint decisions "Cache: reads"') != [], \
        "the last `: ` of a clause that is no command whole is the one before its command"


def test_no_next_names_a_command_after_a_comma():
    """ADR-26.2.24.7: a `next:` writes its condition, then `: `, then its command, never `, `; so no text of the
    package holds `, tessr ` or `, git `."""
    found = [f"{template.where}: {template.text!r}" for template in next_templates()
             if AFTER_A_COMMA.search(template.text.split("\n", 1)[0])]
    assert found == [], "\n".join(found)


def test_each_named_choice_is_two_clauses_and_each_ends_with_its_command():
    """The `next:` of each code of the table of named choices holds two clauses, and `TAKEN_OUT` where its section is not proven,
    each `<prose>: <command>` or prose alone. The collector reads a text of every row of the table; the clause
    `E-CITE-IDENTITY` adds where the section still stands is added to its text at run time, and
    tests/citations/test_identity.py holds the whole line, byte for byte."""
    texts = sorted({template.text.split("\n", 1)[0] for template in next_templates()})
    choices = {start: [text for text in texts if text.startswith(start)] for start in CHOICES}
    assert all(choices.values()), [start for start, found in choices.items() if not found]
    found = [defect for held in choices.values() for text in held for defect in choice_defects(text)]
    assert found == [], "\n".join(found)


# -- ADR-26.2.24.7, re-ruled: a clause carries a command or carries none, and its text says which ---------------------

COMMAND_WORDS = ("tessr", "git", "cd", "mv", "mkdir", "pip", "lsof", "uv")
"""The programs a clause may start a command with, a closed list: a program enters it through the section."""
NAMED = re.compile(r"(?<![\w/.<{-])(tessr|git|cd|mv|mkdir|pip|lsof|uv) (?=\S)")
QUOTED = re.compile(r'"[^"]*"')


def unquoted(text: str) -> str:
    """`text` with each command in parentheses and each quoted run written as `x`s of its length: a `; `, a `: ` or a command
    word inside one separates and names nothing."""
    for start, end in groups(text):
        text = text[:start] + "x" * (end - start) + text[end:]
    return QUOTED.sub(lambda quoted: "x" * len(quoted.group(0)), text)


def clauses(text: str) -> list[str]:
    """The clauses of a `next:` line: the line split at every `; ` outside quotes."""
    plain, out, at = unquoted(text), [], 0
    for separator in re.finditer("; ", plain):
        out.append(text[at:separator.start()])
        at = separator.end()
    return [*out, text[at:]]


def starts_a_command(text: str) -> bool:
    """Whether `text` starts with a command word, the variables that a shell gives that command alone aside, and the
    commands before it that are filled at run time with their ` && ` (`{}git fsck`); or is one command in parentheses."""
    return groups(text) == [(0, len(text))] or re.sub(r"^(?:\{\})?(?:GIT_[A-Z_]+=\S+ )*", "", text).startswith(tuple(f"{word} " for word in COMMAND_WORDS))


def names_a_command(text: str) -> bool:
    """Whether prose names a command: a command word followed by a word its program takes as a command, outside
    quotes. `git cannot prove` names none, `inside a git clone` names one; `cd`, `mv`, `mkdir` and `lsof` take any
    word, `pip` takes `install`, and `uv` takes `tool`."""
    plain = unquoted(text)
    for found in NAMED.finditer(plain):
        word = plain[found.end():].split(" ", 1)[0].rstrip(",;:.")
        program = found.group(1)
        if word in _verbs()[program] if program in ("tessr", "git") else word == "install" if program == "pip" \
                else word == "tool" if program == "uv" else True:
            return True
    return False


def command_line_defect(text: str) -> str | None:
    """How `text` departs from a command line: commands joined by ` && `, each starting with a command word, and
    nothing after the last, neither `, then …` nor `, or …`; and, by ADR-26.2.24.7's rule 1, a `tessr adopt` with no
    `--plan`, since an adoption grants for good and its plan is the line that puts a review before it. A part filled
    at run time, or left for the text that continues the line, is read as a command."""
    if groups(text) == [(0, len(text))]:
        return None
    plain = unquoted(text)
    parts = plain.split(" && ")
    if not all(starts_a_command(part) or part.startswith("{}") or part == "" for part in parts):
        return "a part of its command line starts with no command word"
    if re.search(r", (?:then|or) ", plain):
        return "prose after its command"
    if any(part.startswith(ADOPT) and "--plan" not in part.split() for part in parts):
        return "an adoption with no plan"
    return None


ADOPT = "tessr adopt "
"""The adoption, which a command line names by its plan (ADR-26.2.24.7's rule 1)."""


def reading_defect(clause: str) -> str | None:
    """How one clause departs from the three forms, read by the first that holds: it starts with a command word, and
    is a command line whole; the text after its last `: ` outside quotes starts with one, is its command line and
    ends it, and the prose before names no command and offers no alternative; else it is prose, and names no command.
    A part of a text that continues a command line (` && git push …`) is read as its continuation, and a value
    filled at run time as one word, which starts a command only where ` && ` joins it to one (`{} <file> <new name>
    && tessr adopt <new name>`, its `git mv` or `mv` filled at run time), at the clause's start too when its first
    part holds no `: `, as the name notice's `next:` starts (ADR-5.2); a value that is the whole of what follows the
    last `: ` stands where the command stands, and is read as it (`or bind it: {}`, a `tessr relink`)."""
    if clause.startswith(" && "):
        return command_line_defect(clause[len(" && "):])
    defect = _clause_defect(clause)
    if defect is None and clause.startswith("then ") and not _ends_on_a_command(clause):
        return "a then clause that ends on words"
    return defect


def _ends_on_a_command(clause: str) -> bool:
    """Whether `clause`, which opens with `then`, ends on a command line (ADR-26.2.24.7's rule 3): after its last `: `
    outside quotes, or as the whole of what follows `then `. A value filled at run time there is read as the command
    it is filled with, as `{}` is read as one word elsewhere: the printed line is judged by AC-467."""
    plain = unquoted(clause)
    tail = clause[plain.rindex(": ") + 2:] if ": " in plain else clause.removeprefix("then ")
    return starts_a_command(tail) or tail.startswith("{}")


def _clause_defect(clause: str) -> str | None:
    """`reading_defect`'s three forms, a clause that opens with `then` aside."""
    if starts_a_command(clause) or clause.startswith("{}") and " && " in unquoted(clause) \
            and ": " not in unquoted(clause).split(" && ")[0]:
        return command_line_defect(clause)
    plain = unquoted(clause)
    if ": " in plain:
        cut = plain.rindex(": ")
        prose, tail = clause[:cut], clause[cut + 2:]
        if starts_a_command(tail) or tail.startswith("{}") and " && " in unquoted(tail) or tail == "{}":
            return (command_line_defect(tail) or ("a second command in its prose" if names_a_command(prose) else None)
                    or ("an alternative before its command" if ", or " in unquoted(prose) or prose.startswith("or ")
                        else None))
    return "a command in its prose" if names_a_command(clause) else None


def line_defects(text: str) -> list[str]:
    if re.search(r"\( (?!\))", unquoted(text)):
        return [f"a command in parentheses that stands or ends within a clause: {text!r}"]
    return [f"{defect}: {clause!r}" for clause in clauses(text) for defect in [reading_defect(clause)] if defect]


@pytest.mark.parametrize("text, defect", [
    ("if the section moved, tessr fix renumber --plan a=b", "a command in its prose"),
    ("edit the citation by hand, then run " + "tessr check --tree worktree", "a command in its prose"),
    ("see the change in flight, which git diff -- a.toml shows, then declare again: tessr setup declare docs",
     "a second command in its prose"),
    ("move the file away, or adopt it: tessr adopt docs/a.md --plan", "an alternative before its command"),
    ("restore a.md, retire DEC-1, or bind it: tessr relink DEC-1 b.md", "an alternative before its command"),
    ("adopt it: tessr adopt docs/a.md", "an adoption with no plan"),
    ("tessr setup converge && tessr adopt docs/a.md", "an adoption with no plan"),
    ("list them: tessr status --json; then fix each, and remove check_links = false", "a then clause that ends on words"),
    ("or create the conventional one: mkdir -p docs/adr", "an alternative before its command"),
    ("make it the first command of that hook: tessr system pre-commit || exit $?", None),
    ("read the plan: tessr ledger purge a --plan, then tessr ledger purge a --confirm a", "prose after its command"),
    ("tessr sync, then tessr check", "prose after its command"),
])
def test_the_reader_of_a_clause_names_each_shape_of_defect(text, defect):
    """The judge is proven on planted texts first: a command after a comma, a command in prose with no `: `, a
    second command in the prose of a clause that ends on one, an alternative before a command, and prose after a
    command. A line to write that starts with `tessr` and stands in no quotes is read as a command, which is the
    defect its quotes remove: the judge cannot see it, so the two lines of the hook notice are held byte for byte
    (tests/doors/test_cli_hook_notice.py)."""
    found = line_defects(text)
    assert (found[0].split(":", 1)[0] if found else None) == defect, (text, found)


@pytest.mark.parametrize("text", [
    "( cd /srv/shop && for p in refs logs; do [ ! -e \"$p.1.new\" ] && cp -RP \"$p\" \"$p.1.new\" || exit 1; done )",
    "put a copy of your own in its place, then run the command again: ( cd '/srv/it'\"'\"'s a shop' && mv tessera tessera.1 )",
    "copy it whole: ( cp -RP a b ); go on without each file that the copy names; then tie it: ( printf 'gitdir: %s\\n' a > "
    "b/.git; git -C b worktree repair c ); run the command again in b, and work no more in a",
    "say it: ( echo ') then'; printf \"%s; \" b )",
    "do each: ( for p in a; do ( cd $p && ls ); done )",
])
def test_a_command_in_parentheses_is_one_command_line_whatever_it_holds(text):
    # refs: AC-39
    """ADR-26.2.24.7: whichever word it starts with, whatever `;`, `: ` or parenthesis stands inside, nested or quoted."""
    assert paste_defects(Template("here", text)) + line_defects(text) == []


@pytest.mark.parametrize("text", [
    "put a copy in its place: ( cd a && mv b c ), then run the command again",
    "put a copy in its place: ( for p in a; do b; done ), then run the command again",
    "( for p in a; do b; done ) once no other git runs",
    "put a copy in its place ( for p in a; do b; done )",
    "put a copy in its place: ( cd a; mv b c",
    "put a copy in its place: ( cd a; ls ) && ( cd b; ls )",
    "put a copy in its place, tessr sync: ( cd a; ls )",
    "put a copy in its place, or wait: ( cd a; ls )",
    "copy it: ( cp a b ); tessr sync, then run the command again",
    "for p in a; do git status; done",
    "do each: ( for p in a; done )",
])
def test_the_judge_accepts_nothing_more_beside_a_command_in_parentheses(text):
    # refs: AC-39
    """Words after it in its clause, a place within the prose, one that nothing closes, a second one joined to it, a second
    command or an alternative before it, a defect of another clause, a `;` with no parentheses, and one no shell reads."""
    assert paste_defects(Template("here", text)) + line_defects(text) != []


REPAIR = ("cd /home/ana/shop && git init -q --bare .git/repair && git --git-dir=.git/repair -c "
          "include.path=/home/ana/shop/.git/config fetch -q origin '+refs/*:refs/all/*' && "
          "GIT_OBJECT_DIRECTORY=.git/repair/objects GIT_ALTERNATE_OBJECT_DIRECTORIES=.git/objects git repack -a && "
          "mv .git/objects/pack .git/repair/ && mv .git/repair/objects/pack .git/objects/")
"""The commands of ADR-29.2.5 for a damaged pack."""


@pytest.mark.parametrize("command, defect", [
    (REPAIR, None),
    (REPAIR.replace("'+refs/*:refs/all/*'", "+refs/*:refs/all/*"), "zsh reads a character of it as a glob"),
    ("mkdir -p .git/repair && GIT_OBJECT_DIRECTORY=.git/repair git index-pack a.pack", None),
    ("mv .git/repair/objects/pack .git/objects/ to put the packs back", "prose after the command"),
])
def test_the_judge_reads_a_repair_line_whole_or_after_its_reason(command, defect):
    # refs: AC-638
    for text in (command, f"take again what is damaged: {command}"):
        found = paste_defects(Template("a repair line", text)) + line_defects(text)
        assert bool(found) is (defect is not None), (text, found)
        assert defect is None or any(defect in one for one in found), (text, found)


@pytest.mark.parametrize("text", [
    "nothing to do: the row's names are bound",
    'tessr mint decisions "Cache: reads; and writes"',
    'declare it first: tessr mint decisions "Cache: reads; and writes"',
    'make it the first command of that hook, after its #! line: "tessr system pre-commit || exit $?"',
    "git cannot prove which entry it is",
    "to keep the move, land the line on main, then record it and retire it: tessr sync && tessr retire ADR-3 --force",
    "list them: tessr status --json; fix each, then remove check_links = false from [registries.notes]",
    "tessr adopt docs/a.md --plan; then, once adopted: tessr init",
])
def test_the_reader_of_a_clause_passes_a_reason_a_quoted_title_and_a_quoted_line_to_write(text):
    assert line_defects(text) == []


ROUTED = (
    "if this clone should reach the remote: git ls-remote origin; if you work offline: run the command again with "
    "--provisional",
    "if it is that registry: declare it again in [registries.decisions]; if nothing cites that ledger's ids: tessr "
    "ledger purge decisions --plan; if something does: choose another prefix",
    "if nothing cites the purged ids: tessr setup horizon 8c329f8a8354; if something does: choose another prefix",
    "if your documents are in a folder, as a not declared: line above names it: tessr setup declare <folder> --prefix "
    "<PREFIX>; if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr",
    "to restore it: put docs/decisions/DEC-1-use-postgres.md back; to bind it to another file: tessr relink DEC-1 "
    "docs/decisions/DEC-1-postgres.md; to end it, drafted, if it is superseded: tessr retire DEC-1 --by <its "
    "successor>; if it is withdrawn for good: tessr retire DEC-1 --force",
    'to keep the move git proves, commit it alone, then the edit: git commit -m "Move ADR-1"; to bind it to the new '
    "path instead: tessr relink ADR-1 docs/adr/ADR-1-one.md",
    "to keep it: restore its row in a declaring file; to end it, drafted: tessr retire LEX-4",
    "if it belongs in the repository: git add -f sibling/README.md; if every clone holds it beside the repository: "
    "list its pattern in links.untracked; if neither: link a tracked file",
    "if its work is done: delete this row; if it goes on, reopen it under a new number, move its text there and "
    'delete this row: tessr mint tasks "<title>"',
    "to adopt it as DEC-9, the number its name states: mv -n docs/decisions/0009-retry-jobs.md "
    "docs/decisions/DEC-9-retry-jobs.md && tessr adopt docs/decisions/DEC-9-retry-jobs.md --plan; to number every "
    "such file by its name: declare {n:04}-{title}.md as registries.decisions.storage.file_name, which takes effect "
    "once .tessera/registries.toml lands on the default branch; if it is no record: exclude it in "
    "registries.decisions.storage.exclude",
    'if this branch has not merged the release yet: git merge origin/main; if you declared it since: remove "Cache" '
    "from the row, since a released name is never bound again",
    "if a table there names its rows in another column: tessr setup declare docs/lexicon.md --global --column "
    "<header>; if it holds none: add a table whose header row is | Name | Aliases | Meaning | to docs/lexicon.md",
    "to set up the configuration already there: tessr init; to change it: edit .tessera/registries.toml by hand",
    "if it is a document of yours: tessr adopt docs/decisions/DEC-3-queue.md --plan; if it is not: move it away, "
    "then mint again",
    'if it is mistyped: name an address that resolves; if the draft is not written yet: tessr mint decisions '
    '--provisional "<title>"',
    'to name another successor: tessr retire --name "Cache" --by "<another name>"; to name none: tessr retire --name '
    '"Cache"',
    'to rewrite one name\'s citations: tessr fix name --plan "<old name>" "<new name>"; to rewrite every retired '
    "name's: tessr fix name --plan",
    "if a section holds it now: tessr fix renumber --plan DEC-2.decision=<its address>; if only the Entry does: tessr "
    "fix renumber --plan DEC-2.decision=DEC-3; if nothing does: tessr fix renumber --plan DEC-2.decision=-",
    "if the project has a clone elsewhere: run the command inside it; if this directory is the project: git init",
    "to launch it as .claude/plugins/tessera/.claude-plugin/plugin.json declares, a file this writes: tessr setup "
    "agents; to launch it by hand: tessr system mcp --client <name>",
    "if the remote is on a hosting service: make main its default branch in the service's settings; if it is a bare "
    "repository: git -C <its path> symbolic-ref HEAD refs/heads/main",
    "if a process you started holds the engine's connections: end it; if none does: raise the shell's limits with "
    "ulimit -n and ulimit -u, then stop the engine so its next start inherits them: tessr system engine stop; then "
    "read the state before sending it again: tessr status && git status",
    "if a process you started holds the engine's connections: end it; if none does: tessr system engine stop; then "
    "read the state before sending it again: tessr status && git status",
    "if a process you started holds the engine's connections: end it, then send the request again; if none does: "
    "raise the shell's limits with ulimit -n and ulimit -u, stop the engine so its next start inherits them, then "
    "send the request again: tessr system engine stop",
    "if a process you started holds the engine's connections: end it, then send the request again; if none does: "
    "stop the engine, then send the request again: tessr system engine stop",
)
"""ADR-26.2.24.7's 23 texts whose alternative ended on a command, each as ruled, rendered with the values the guide's
runs give it: each is now a choice, a clause per route, each opening with its condition, `if ` or `to `, before its
`: `, then the route's command or its words; `E-ENGINE-EXHAUSTED`'s four, two forms on two platforms: the forms of a
side effect whose operation had begun end on their `then` clause, those of a request sent again name the sending in
each route's words (amended 2026-12-02)."""
CONDITIONS = ("if ", "to ")
"""How a route of a choice opens (ADR-26.2.24.7): with its condition."""


def routes_of(line: str) -> list[str]:
    """The routes of a line that offers them: its clauses, a `then` clause that follows them aside."""
    routes = clauses(line)
    while routes and routes[-1].startswith("then "):
        routes = routes[:-1]
    return routes


def ends_on_a_command(clause: str) -> bool:
    """Whether `clause` is a command line whole, or ends on one after its last `: ` outside quotes."""
    plain = unquoted(clause)
    return starts_a_command(clause) or ": " in plain and starts_a_command(clause[plain.rindex(": ") + 2:])


def route_defects(line: str) -> list[str]:
    """How a line offering routes departs from a choice (ADR-26.2.24.7, AC-467): two routes or more (`routes_of`),
    each opening with its condition (`CONDITIONS`), a route that ends on a command after its `: `, and each clause
    passing the clause reader (`reading_defect`)."""
    routes = routes_of(line)
    found = [f"{len(routes)} route, where a choice offers two or more: {line!r}"] if len(routes) < 2 else []
    found += [f"a route opening with no condition: {route!r}" for route in routes if not route.startswith(CONDITIONS)]
    return found + line_defects(line)


def held(line: str) -> list[Template]:
    """The templates of the package `line` prints, every value a template formats read as any text, each writing
    the condition of one route of it or more in its own words: a template made of values alone, `{}; {}`, matches
    any line, and holds none. A template may print the routes alone, the `then` clause after them formatted into
    the line by another (`E-ENGINE-EXHAUSTED`'s `{}; then {}`)."""
    routes = routes_of(line)
    conditions = [route.split(": ", 1)[0] for route in routes]
    printed = {line, "; ".join(routes)}
    return [template for template in next_templates() if any(condition in template.text for condition in conditions)
            and any(re.fullmatch("".join(".+" if part == "{}" else re.escape(part)
                                         for part in re.split(r"(\{\})", template.text.split("\n")[0])), text)
                    for text in printed)]


@pytest.mark.parametrize("line", ROUTED)
def test_each_of_the_routed_lines_is_a_choice_the_package_prints_and_its_first_command_pastes(line):
    """Each ruled line is printed by a text of the package byte for byte, every value it formats aside; it is a
    choice (`route_defects`); and the command its first clause ends on, filled, parses in bash and in zsh and holds
    nothing zsh reads otherwise than bash. A clause is pasted alone: a whole line opens with `if`, a keyword of both
    shells."""
    assert held(line), f"no text of the package prints {line!r}"
    assert route_defects(line) == [], route_defects(line)
    first = clauses(line)[0]
    command = first[unquoted(first).rindex(": ") + 2:]
    if not starts_a_command(command):
        return
    assert isinstance(_words(command), list), _words(command)
    assert BASH is not None, "bash judges the paste"
    for shell in (shell for shell in (BASH, ZSH) if shell is not None):
        parsed = run_bounded([shell, "-n", "-c", PLACEHOLDER.sub(FILLED, command)], capture_output=True,
                             encoding="utf-8")
        assert parsed.returncode == 0, (shell, command, parsed.stderr)


OF_THE_LEDGER = (
    "if a ledger ever gave numbers of adr: tessr explain E-ALLOC-ABSENT; if none did, the owner of these numbers starts "
    "one at a terminal: tessr setup converge",
    "if origin is a fork or a copy: tessr explain E-ALLOC-ABSENT; if its ledger was deleted, the owner of these numbers "
    "puts it back at a terminal: tessr setup converge",
)
"""The choices AC-39 adds whose words no value splits: a missing Ledger and a deleted one. The three others are built of
parts that hold ids, so no text of the package holds their line: the tests that make a command print each, whole, are
tests/registries/test_ledger_landed.py and tests/registries/test_entries_stated_pending.py."""


@pytest.mark.parametrize("line", OF_THE_LEDGER, ids=["absent", "deleted"])
def test_each_choice_of_the_ledger_holds_two_actions_each_after_its_condition(line):
    # refs: AC-39
    assert held(line), f"no text of the package prints {line!r}"
    assert (len(routes_of(line)), route_defects(line)) == (2, []), route_defects(line)


def test_a_floor_left_to_the_reader_is_read_as_a_number_and_another_word_there_is_refused():
    # refs: AC-39, AC-636
    line = "tessr ledger reset adr --unknown released --floor {} --plan"
    assert paste_defects(Template("planted", f"start above it: {line.format('<a number above the last one given>')}")) == []
    assert paste_defects(Template("planted", f"start above it: {line.format('high')}")) != []


def test_each_routed_line_opens_as_a_text_of_the_package_does():
    """The ruled lines are an instrument: there are 25, the 23 rows' and the two forms rows 22 and 23 gained for a
    request sent again, and each is printed by its own text, so no line of the list stands for another."""
    printing = [{template.text for template in held(line)} for line in ROUTED]
    assert len(ROUTED) == 25 and all(printing), [line for line, texts in zip(ROUTED, printing) if not texts]


@pytest.mark.parametrize("line, defect", [
    ("pass --provisional, or check that this clone reaches the remote: git ls-remote origin",
     "an alternative before its command"),
    ("restore docs/decisions/DEC-1-use-postgres.md, retire DEC-1, or bind it: tessr relink DEC-1 "
     "docs/decisions/DEC-1-postgres.md", "an alternative before its command"),
    ("to adopt it as DEC-9, the number its name states: mv docs/decisions/0009-retry-jobs.md "
     "docs/decisions/DEC-9-retry-jobs.md && tessr adopt docs/decisions/DEC-9-retry-jobs.md --plan; or declare "
     "{n:04}-{title}.md as registries.decisions.storage.file_name, which takes effect once .tessera/registries.toml "
     "lands on the default branch; or exclude it (registries.decisions.storage.exclude)",
     "a route opening with no condition"),
    ("if the remote is on a hosting service: make main its default branch; git -C <its path> symbolic-ref HEAD "
     "refs/heads/main", "a route opening with no condition"),
    ("if the remote is on a hosting service, make main its default branch", "1 route"),
])
def test_the_judge_of_a_choice_refuses_rows_1_5_and_10_as_built(line, defect):
    """ADR-26.2.24.7: the judge is proven on rows 1, 5 and 10 as built, each refused, and on a route with no
    condition and a line of one route; rows 1, 5 and 10 as ruled pass (`ROUTED`)."""
    found = route_defects(line)
    assert any(item.startswith(defect) for item in found), (line, found)


def test_the_install_line_a_hook_names_is_a_command_line_of_uv():
    """`wire.INSTALL_LINE`, the `next:` of a hook that finds no `tessr`, is judged as every `next:` is:
    `uv` names a command, and only before `tool`."""
    assert line_defects(wire.INSTALL_LINE) == [], line_defects(wire.INSTALL_LINE)
    assert (names_a_command("the uv tool install command"), names_a_command("a uv lock file")) == (True, False)


def test_every_clause_of_a_next_carries_a_command_or_none_and_its_text_says_which():
    # refs: AC-467
    """Over every `next:` text the collector reads, each clause: one that starts with a command word is a command
    line; one whose text after its last `: ` starts with a command word ends with a command line, its prose naming no
    command and offering no alternative, `, or ` outside quotes or a clause opening with `or `; any other names no
    command (ADR-26.2.24.7: no text is exempt)."""
    texts = sorted({template.text.split("\n", 1)[0] for template in next_templates()})
    found = [f"{text!r}: {'; '.join(defects)}" for text in texts for defects in [line_defects(text)] if defects]
    assert found == [], "\n".join(found)


VALIDATION = "once its owner has reviewed the draft: tessr draft stop --digest {}"
"""The last line of the validation's plan (ADR-34.2.11.6): the one `next:` that names `tessr draft stop` without `--plan`,
which its owner reads."""
NAMES_THE_VALIDATION = re.compile(r"tessr draft stop(?! --plan\b)")


def validation_defects(texts: list[str]) -> list[str]:
    """The `next:` texts that name `tessr draft stop` followed by anything but ` --plan`, the plan's last line aside."""
    return [text for text in texts if text != VALIDATION and NAMES_THE_VALIDATION.search(text)]


def test_ac481_the_judge_of_the_validation_refuses_a_bare_stop_and_a_digest_and_passes_the_plan():
    """The judge is proven on planted texts first: one that names `tessr draft stop` alone, one that names it with
    `--digest`, and two that pass, one naming `tessr draft stop --plan` and the plan's last line."""
    refused = ["once its owner has reviewed the draft: tessr draft stop",
               "apply it: tessr draft stop --digest 0123456789abcdef"]
    passed = [("when the work is done, review the draft's plan (an agent shows it to its human): tessr draft stop --plan; "
               "nothing is granted until the draft is validated"), VALIDATION]
    assert validation_defects(refused + passed) == refused


def test_ac481_no_next_of_the_build_names_the_validation_but_the_plan_s_last_line():
    texts = [template.text for template in next_templates()]
    assert VALIDATION in texts, "the collector reads the plan's last line, so the judge is no vacuous one"
    assert validation_defects(texts) == [], validation_defects(texts)
