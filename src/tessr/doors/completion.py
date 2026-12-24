"""Shell completion (ADR-31): `tessr system completion <shell>` prints the script a shell loads, which holds no
candidate, and `tessr system complete -- <word>…` is the callback it runs at each Tab. The callback walks the words
through the parser that parses them (`walk`); a static position answers from that parser alone, with no repository,
no git and no engine; an engine kind costs one `POST /v1/complete` within `DEADLINE_SECONDS` of the door's start.

The answer's first line is its mode, `words`, `files`, `folders` or `unanswered`; under `words`, one candidate a line:
the candidate, a tab, `word` or `stem`, a tab and its description (ADR-31.2.3)."""

from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass
from pathlib import Path

from ..foundation.continuation import continued
from ..foundation.errors import CATALOG
from ..foundation.clonefiles import leads_to_file
from ..foundation.slug import casefold, slug
from ..foundation.wire import REGISTRIES_FILE, UNANSWERED
from . import cli

DEADLINE_SECONDS = 1.0
"""The bound of an engine kind's answer, counted from the door's start, the Prompt hint's (ADR-31.2.7)."""
WORDS, FILES, FOLDERS, UNANSWERED_MODE = "words", "files", "folders", UNANSWERED
WORD, STEM = "word", "stem"
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
HELP_LINE = "print the short help, a command's, or every command's with --all"
"""`help`'s description: the word the door reads before the parser (ADR-26.2.2)."""
ALL = "--all"
ALL_LINE = "every command and subcommand, each with its line"
VERSION_LINE = "print the version and the build"
HELP_OPTION_LINE = "show this help message and exit"
CASES_LINE = "every question the cases answer"
"""The root's `--help`, as argparse describes every command's."""


@dataclass(frozen=True)
class Answer:
    """One answer of the callback: its mode, the stamp of an engine answer (`<coordinate> <ledger digest>`), and its
    candidates, each `(candidate, word|stem, description)`."""

    mode: str
    stamp: str | None = None
    candidates: tuple[tuple[str, str, str], ...] = ()

    def text(self) -> str:
        head = self.mode + (f" {self.stamp}" if self.stamp else "")
        lines = [f"{candidate}\t{kind}\t{_CONTROL.sub(' ', described)}"
                 for candidate, kind, described in self.candidates]
        return "\n".join([head, *lines]) + "\n"


NOTHING = Answer(WORDS)


@dataclass(frozen=True)
class Position:
    """Where the walk left the word under the cursor: the parser it reached; the kind to complete and, for an
    option's value written `--option=`, its prefix; or the static candidates already decided."""

    kind: str | None
    prefix: str = ""
    word: str = ""
    answer: Answer | None = None
    action: argparse.Action | None = None


def _option_line(action: argparse.Action) -> str:
    """An option's description: the help its command's help prints for it."""
    return action.help or ""


def _long(action: argparse.Action) -> str:
    """An option's long form, the one a completion offers (`--help`, never `-h`)."""
    return next((option for option in action.option_strings if option.startswith("--")), action.option_strings[0])


def _options(parser: cli._Parser, given: set[str], word: str) -> Answer:
    """The options of `parser` that begin with `word`, by their long forms in byte order, each described by its help;
    an option already given left out unless it repeats."""
    found = []
    for action in parser._actions:
        if not action.option_strings:
            continue
        name = _long(action)
        if name in given and not isinstance(action, argparse._AppendAction):
            continue
        if name.startswith(word):
            found.append((name, WORD, _option_line(action)))
    return Answer(WORDS, None, tuple(sorted(found, key=lambda line: line[0].encode("utf-8"))))


def _subcommands(parser: cli._Parser, word: str) -> Answer:
    """The subcommands of `parser` that begin with `word`, in the command table's order, each by its line."""
    declared = parser.declared.subcommands if parser.declared is not None else ()
    return Answer(WORDS, None, tuple((sub.name, WORD, sub.line) for sub in declared if sub.name.startswith(word)))


def _root(word: str, helping: bool) -> Answer:
    """The top-level commands in the short help's order, then `help` (not after `help`)."""
    found = [(command.name, WORD, command.line) for _, commands in cli.COMMANDS for command in commands]
    if not helping:
        found.append((cli.HELP, WORD, HELP_LINE))
    return Answer(WORDS, None, tuple(line for line in found if line[0].startswith(word)))


def _choices(parser: cli._Parser, action: argparse.Action, prefix: str, word: str) -> Answer:
    """A closed set in its declared order: a command's actions with their lines, else the parser's `choices`."""
    lines = dict(parser.declared.actions) if action.dest == "action" and parser.declared is not None else {}
    return Answer(WORDS, None, tuple((prefix + choice, WORD, lines.get(choice, ""))
                                     for choice in action.completion_values if choice.startswith(word)))


def _codes(prefix: str, word: str) -> Answer:
    """`code` (ADR-31.2.5): every code of the build's catalog that begins with `word`, in code order, each described
    by the first sentence of its meaning; no family; continued past `LIMIT`."""
    found = [(prefix + code, WORD, _first_sentence(CATALOG[code].meaning)) for code in sorted(CATALOG)
             if code.startswith(word)]
    return Answer(WORDS, None, tuple(continued(found)))


def _explained(prefix: str, word: str) -> Answer:
    """`explained` (ADR-31, ADR-32.2.7): the words `tessr explain` defines, each primary name and alias that begins
    with `word` ignoring case, in slug order and described by the first sentence of its meaning, then the codes that
    begin with it, then the word `cases` and each case Entry's id, in id order, described by its title; read from the
    package, with no engine; continued past `LIMIT`."""
    from ..foundation.words import plain, shipped_words
    from .manual import CASES, cases

    folded = casefold(word)
    names = sorted(((name, word_row) for word_row in shipped_words() for name in word_row.names
                    if casefold(name).startswith(folded)), key=lambda pair: (slug(pair[0]), pair[0]))
    found = [(prefix + name, WORD, _first_sentence(plain(row.meaning)[0])) for name, row in names]
    found += [(prefix + code, WORD, _first_sentence(CATALOG[code].meaning)) for code in sorted(CATALOG)
              if code.startswith(word.upper())]
    found += [(prefix + CASES, WORD, CASES_LINE)] if CASES.startswith(folded) else []
    found += [(prefix + case.id, WORD, case.title) for case in cases() if casefold(case.id).startswith(folded)]
    return Answer(WORDS, None, tuple(continued(found)))


def _first_sentence(meaning: str) -> str:
    """A meaning's first sentence: up to its first `. ` or its end."""
    head, stop, _ = meaning.partition(". ")
    return head + "." if stop else meaning


def _operands(parser: cli._Parser) -> list[argparse.Action]:
    return [action for action in parser._actions
            if not action.option_strings and not isinstance(action, argparse._SubParsersAction)]


def walk(root: cli._Parser, words: list[str]) -> Position:
    """The position of the last of `words`, the word under the cursor, read through the parser from the root as
    ADR-31.2.4 states."""
    *before, word = words or [""]
    parser, helping, given, taken = root, False, set(), 0
    at = 0
    while at < len(before):
        current = before[at]
        at += 1
        if parser is root and not helping and current == cli.HELP:
            helping = True
            continue
        if current.startswith("-"):
            if helping and parser is root and current == ALL and at == 1 + (1 if helping else 0):
                return Position(None, answer=NOTHING)
            name, equals, _ = current.partition("=")
            known = parser.known(name if equals else current)
            if known is None:
                return Position(None, answer=NOTHING)
            action = next(action for action in parser._actions if known[0] in action.option_strings)
            if isinstance(action, argparse._HelpAction):
                return Position(None, answer=NOTHING)
            given.add(_long(action))
            if action.nargs != 0 and not equals and not known[1]:
                at += 1
            continue
        child = parser.commands.get(current)
        if child is not None and taken == 0:
            parser, given, taken = child, set(), 0
            continue
        if helping:
            return Position(None, answer=NOTHING)
        operands = _operands(parser)
        if not operands or (taken >= len(operands) and operands[-1].nargs not in ("*", "+")):
            return Position(None, answer=NOTHING)
        taken += 1
    if word.startswith("-"):
        name, equals, value = word.partition("=")
        if equals:
            known = parser.known(name)
            if known is None or not parser.options[known[0]]:
                return Position(None, answer=NOTHING)
            action = next(action for action in parser._actions if known[0] in action.option_strings)
            return Position(action.completion, prefix=f"{name}=", word=value, action=action)
        if helping:
            return Position(None, answer=Answer(WORDS, None, ((ALL, WORD, ALL_LINE),) if ALL.startswith(word)
                                                and not before[1:] else ()))
        if parser is root:
            return Position(None, answer=Answer(WORDS, None, tuple(
                line for line in (("--help", WORD, HELP_OPTION_LINE), (cli.VERSION, WORD, VERSION_LINE))
                if line[0].startswith(word))))
        return Position(None, answer=_options(parser, given, word))
    if before:
        last = before[-1]
        name, equals, _ = last.partition("=")
        known = parser.known(last) if last.startswith("-") and not equals else None
        if known is not None and parser.options[known[0]] and not known[1]:
            action = next(action for action in parser._actions if known[0] in action.option_strings)
            return Position(action.completion, word=word, action=action)
    if helping:
        if parser is root:
            return Position(None, answer=_root(word, True))
        return Position(None, answer=_subcommands(parser, word) if parser.commands else NOTHING)
    if parser is root:
        return Position(None, answer=_root(word, False))
    if parser.commands and taken == 0 and not _operands(parser):
        return Position(None, answer=_subcommands(parser, word))
    operands = _operands(parser)
    if taken < len(operands):
        return Position(operands[taken].completion, word=word, action=operands[taken])
    if operands and operands[-1].nargs in ("*", "+"):
        return Position(operands[-1].completion, word=word, action=operands[-1])
    if word:
        return Position(None, answer=NOTHING)
    return Position(None, answer=_options(parser, given, word))


def static(parser: cli._Parser, position: Position) -> Answer | None:
    """The answer a position gives with no engine; None for an engine kind."""
    if position.answer is not None:
        return position.answer
    kind = position.kind
    if kind == cli.NONE:
        return NOTHING
    if kind == cli.FILES:
        return Answer(FILES)
    if kind == cli.FOLDERS:
        return Answer(FOLDERS)
    if kind == cli.CHOICE:
        owner = _owner(parser, position.action)
        return _choices(owner, position.action, position.prefix, position.word)
    if kind == cli.CODE:
        return _codes(position.prefix, position.word)
    if kind == cli.EXPLAINED:
        return _explained(position.prefix, position.word)
    return None


def _owner(root: cli._Parser, action: argparse.Action) -> cli._Parser:
    """The parser that declares `action`."""
    pending = [root]
    while pending:
        parser = pending.pop()
        if action in parser._actions:
            return parser
        pending.extend(parser.commands.values())
    raise ValueError("an action no parser declares")


def answer(words: list[str], started: float) -> Answer:
    """The callback's answer to `words` (ADR-31.2.3): static from the parser, or one engine read of an engine kind
    within `DEADLINE_SECONDS` of `started`, a `time.monotonic()` instant; `words` with no candidate outside a Tessera
    working tree, never starting an engine there."""
    root = cli._parser()
    position = walk(root, words)
    found = static(root, position)
    if found is not None:
        return found
    worktree = _tessera_worktree()
    if worktree is None:
        return NOTHING
    from .client import Client

    glanced = Client(worktree).glance("POST", "/v1/complete", {"kind": position.kind, "word": position.word},
                                      started + DEADLINE_SECONDS)
    if glanced is None:
        return Answer(UNANSWERED_MODE)
    status, payload = glanced
    if status != 200 or "error" in payload or payload.get(UNANSWERED) is True:
        return NOTHING
    coordinate = payload["coordinate"]
    stamp = f"{_coordinate_word(coordinate)} {payload['ledger_digest']}"
    return Answer(WORDS, stamp, tuple((position.prefix + candidate, kind, described)
                                      for candidate, kind, described in payload["candidates"]))


def _coordinate_word(coordinate: dict) -> str:
    """The coordinate as one word of the first line: `<tree>:<commit>`, then `:<digest>` when paths differ."""
    head = coordinate.get("head") or coordinate.get("commit") or "none"
    digest = coordinate.get("digest")
    return f"{coordinate['tree']}:{head}" + (f":{digest}" if digest else "")


def _tessera_worktree() -> Path | None:
    """The working tree of the current directory when it holds `.tessera/registries.toml`, found by walking up to
    the directory that holds `.git`, reading no git process; None outside one."""
    here = Path.cwd()
    for folder in (here, *here.parents):
        if (folder / ".git").exists():
            return folder if leads_to_file(folder / REGISTRIES_FILE) else None
    return None


# -- the scripts -----------------------------------------------------------------------------------------------

LOADING = cli.LOADING

BASH = r"""# tessr completion for bash 4.4 or later: `tessr system complete` answers every Tab; this script holds no candidate.
if (( BASH_VERSINFO[0] < 4 || (BASH_VERSINFO[0] == 4 && BASH_VERSINFO[1] < 4) )); then
  printf 'tessr: completion needs bash 4.4 or later; this is %s\n' "$BASH_VERSION" >&2
else
_tessr_words() {
  # The line before the cursor split as the shell passes words to tessr: unquoted blanks only, quotes removed.
  local line=$1 word='' quote='' quoted=0 c i
  _tessr_raw=''
  _tessr_list=()
  for (( i = 0; i < ${#line}; i++ )); do
    c=${line:i:1}
    if [[ $quote == "'" ]]; then
      if [[ $c == "'" ]]; then quote=''; else word+=$c; fi
      _tessr_raw+=$c; continue
    fi
    if [[ $c == '\' && $quote != "'" ]]; then
      (( i++ )); word+=${line:i:1}; _tessr_raw+=$c${line:i:1}; quoted=1; continue
    fi
    if [[ $quote == '"' ]]; then
      if [[ $c == '"' ]]; then quote=''; else word+=$c; fi
      _tessr_raw+=$c; continue
    fi
    case $c in
      "'"|'"') quote=$c; quoted=1; _tessr_raw+=$c ;;
      ' '|$'\t')
        if [[ -n $word || $quoted == 1 ]]; then _tessr_list+=("$word"); fi
        word=''; quoted=0; _tessr_raw='' ;;
      *) word+=$c; _tessr_raw+=$c ;;
    esac
  done
  _tessr_list+=("$word")
}
_tessr_complete() {
  local answer mode first kind candidate description pre='' cur=${COMP_WORDS[COMP_CWORD]}
  _tessr_words "${COMP_LINE:0:COMP_POINT}"
  answer=$(command tessr system complete -- "${_tessr_list[@]:1}" 2>/dev/null) || return 0
  first=${answer%%$'\n'*}
  mode=${first%% *}
  local word=${_tessr_list[${#_tessr_list[@]}-1]}
  case $mode in
    files) compopt -o filenames 2>/dev/null; mapfile -t COMPREPLY < <(compgen -f -- "$word"); return 0 ;;
    folders) compopt -o filenames 2>/dev/null; mapfile -t COMPREPLY < <(compgen -d -- "$word"); return 0 ;;
    words) ;;
    *) return 0 ;;
  esac
  # bash replaces the part of the word after its last = or : (COMP_WORDBREAKS); each candidate loses what precedes it.
  if [[ $cur == '=' || $cur == ':' ]]; then pre=${word%?}
  elif [[ $_tessr_raw == *[=:]* ]]; then pre=${word%"$cur"}; fi
  local -a found=() kinds=()
  while IFS=$'\t' read -r candidate kind description; do
    [[ -n $candidate ]] || continue
    found+=("${candidate#"$pre"}")
    kinds+=("$kind")
  done <<< "${answer#*$'\n'}"
  [[ $answer == *$'\n'* ]] || found=()
  if (( ${#found[@]} == 1 )) && [[ ${kinds[0]} == stem ]]; then compopt -o nospace 2>/dev/null; fi
  if [[ ${COMP_LINE:0:COMP_POINT} != *[\"\']* ]] || [[ -n $pre ]]; then
    local i
    for i in "${!found[@]}"; do found[i]=$(printf '%q' "${found[i]}"); found[i]=${found[i]//\\=/=}; found[i]=${found[i]//\\:/:}; done
  fi
  COMPREPLY=("${found[@]}")
}
complete -o nosort -F _tessr_complete tessr
fi
"""

ZSH = r"""# tessr completion for zsh 5.1 or later: `tessr system complete` answers every Tab; this script holds no candidate.
if (( ! $+functions[compdef] )); then
  print -u2 'tessr: completion needs compinit: autoload -U compinit && compinit'
else
_tessr() {
  local answer mode line candidate kind description
  local -a words_sent
  words_sent=("${(Q)words[@]:1:$((CURRENT-1))}")
  answer=$(command tessr system complete -- "${words_sent[@]}" 2>/dev/null) || return 1
  mode=${${answer%%$'\n'*}%% *}
  case $mode in
    files) _files; return ;;
    folders) _files -/; return ;;
    words) ;;
    *) return 1 ;;
  esac
  [[ $answer == *$'\n'* ]] || return 1
  for line in "${(@f)${answer#*$'\n'}}"; do
    candidate=${line%%$'\t'*}; line=${line#*$'\t'}
    kind=${line%%$'\t'*}; description=${line#*$'\t'}
    if [[ $kind == stem ]]; then
      compadd -V tessr-candidates -S '' -d "($candidate${description:+  -- $description})" -- "$candidate"
    else
      compadd -V tessr-candidates -d "($candidate${description:+  -- $description})" -- "$candidate"
    fi
  done
}
compdef _tessr tessr
fi
"""

FISH = r"""# tessr completion for fish 3.1 or later: `tessr system complete` answers every Tab; this script holds no candidate.
function __tessr_complete
    set -l words (commandline -opc)[2..-1] (commandline -ct)
    set -l answer (command tessr system complete -- $words 2>/dev/null); or return
    set -l mode (string split -m1 ' ' -- $answer[1])[1]
    switch $mode
        case files
            __fish_complete_path (commandline -ct)
        case folders
            __fish_complete_directories (commandline -ct)
        case words
            for line in $answer[2..-1]
                set -l parts (string split \t -- $line)
                printf '%s\t%s\n' $parts[1] $parts[3]
            end
    end
end
complete -c tessr -f --keep-order -a '(__tessr_complete)'
"""

SCRIPTS = {"bash": BASH, "zsh": ZSH, "fish": FISH}


def notice(shell: str, paint: cli._Paint) -> str:
    """The terminal notice after a script (ADR-31.2.1): load it in every new shell, and in this one."""
    return (f"tessr: {paint.notice('completion')}: load it in every new shell, and in this one:\n"
            f"{paint.next(LOADING[shell], '  ')}")


def printed(shell: str) -> str:
    return SCRIPTS[shell]


def run_callback(words: list[str], started: float) -> int:
    """`tessr system complete -- <word>…`: the answer on standard output, exit 0, nothing on standard error, whatever
    the words."""
    import sys

    try:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
        text = answer(words, started).text()
    except BaseException:
        text = NOTHING.text()
    sys.stdout.buffer.write(text.encode("utf-8", "surrogateescape"))
    sys.stdout.buffer.flush()
    return 0
