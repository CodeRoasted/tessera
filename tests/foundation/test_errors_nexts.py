"""Each value that a `next:` of the source writes passes through a helper of `foundation/errors.py` (ADR-draft-32c1f8-13.2.10,
AC-draft-b5b3dd-1), or is of a kind listed here with its reason. The source is read, never run (`support.nextsources`), and its
reader is proven first on planted lines."""

from __future__ import annotations

import functools
import textwrap
import time
from pathlib import Path

import pytest

from support.nextsources import Exemption, Leak, Sources
from support.world import write_lf

ROOT = Path(__file__).resolve().parents[2]
ANY = r".*"
JUDGED = r"src/tessr/(registries|recovery|citations|engine|doors|foundation)/.*"
"""What reads a configuration that validation has accepted: `config/` and `kb/` read what it has not."""
EXEMPTIONS: tuple[Exemption, ...] = (
    (ANY, r"(.*\.)?(entry_id|owner_id)(\(.*\))?|(.*\.)?address(\[len\(head\):\])?|.*\['(address|id|entry)'\]|resembled|segments?|"
          r"new_id|entry|identifier|successor|new|final|drafted\.granted\[head\]|ended|again",
     "an id or an Address, whose grammar holds letters, digits, `-`, `_` and `.`, or a command of ours made of one"),
    (ANY, r"(.*\.)?(registry|reg|names|proposed|table|line|action)\.key|(.*\.)?state\.registries(\..*)?|"
          r"(.*\.)?prefix(es\[-1\])?|.*\['(registry|prefix)'\]",
     "a Registry's key or prefix, read once its grammar is checked"),
    (JUDGED, r"keys?|registry|request\.registry|name|target|owner|change\.(relocates|reforms)|declares|edits|removes|"
             r"reading\.undeclared|table\.get\('key', GLOBAL_KEY\)|guard\.table|(.*\.)?scope",
     "the key of a Registry or of a Scope, or a table of the configuration named by one, once its grammar is checked"),
    (ANY, r"(.*\.)?(commit|coordinate|seen|old|local_head|proposed|head|ref)|.*\[:(12|TIP_HEX|SHORT)\]|"
          r".*\['(commit|digest|was|mark|view|ledger)'\]|.*\['commits'\]\[0\]|args\.digest|self\.git\.refs\(ref\)\[ref\]|"
          r"lacked\[0\]|found\[1\]|found\.removed\[number\]|entries\[-1\]\[0\]|mine\[name\]|held\.purged\[-1\]\[3\]",
     "an object id or a ref of Tessera's own, that git or a Ledger commit gave"),
    (r"src/tessr/(foundation/gitio\.py:(logged|first_parent_changes|object_format|resolve|_youngest|_searched)|"
     r"recovery/purge\.py:last_declaration|citations/horizon\.py:declared)", ANY, "an object id that git printed"),
    (ANY, r"(.*\.)?(number|count|index|low|high|line|column|start|floor|first|last|default)|page\['next_offset'\]|"
          r"node\['(minimum|maximum)'\]|run\['(first|last)'\]",
     "a number, or an id made of one"),
    (r"src/tessr/(doors/(client|lsp)|engine/(kb)?(service|engine)|foundation/runtime|kb/merge)\.py:.*",
     r"(.*\.)?(log_path|path|lock|log|folder)(\.relative_to\(root\))?\.as_posix\(\)|shown|clones\[:NAMED_CLONES\]",
     "a path of this machine, which the user of the command chose or Tessera made"),
    (ANY, r"then|undo|otherwise|asks|rerun|given|route|brought\(.*\)|(query|request|replace\(request, also=\(\)\))\.command\(.*\)|"
          r"(proposal|root)\['command'\]|items\[name\]\[1\]|held\[0\]|outside\[citation\]\[1:\]|lists\[.*\]",
     "a command or words of ours, whose own values are read where they are written"),
    (ANY, r"args\.(listed|action)|wire\.[A-Z_]+|(progress\.)?verb|hook|LOADING\[shell\]|preset|move|part|answer|variable|kind|field|candidates|"
          r"version\.decode\('utf-8'\)|project\['version'\]|chr\(39\)|type\(value\)\.__name__|node\['(description|pattern)'\]|"
          r"properties\[prop\]\['description'\]|prop|tree\.label|placeholder|rule\.shape|self\._file|them|were|"
          r"(first_)?unset\.(first|last)|.*\.object_format\(\)|code|PLAIN|indent",
     "a word of Tessera's own source, one of a closed list"),
)


@functools.cache
def read() -> tuple[Sources, int, dict[Leak, str], float]:
    began = time.process_time()
    sources = Sources(ROOT, EXEMPTIONS)
    count, leaks = sources.found()
    return sources, count, leaks, time.process_time() - began


# -- the reader, proven on planted lines ----------------------------------------------------------------------------------------------

ERRORS = '''
def operand(word: str) -> str:
    return word

def title_in_next(title: str, otherwise: str) -> str:
    return title

def literal(text: str) -> str:
    return text

def fail(code, location, message, expected, found, next_action, path=None):
    return Diagnostic(code, location, message, expected, found, next_action)
'''
OPENING = "from .foundation.errors import Diagnostic, fail, literal, operand, title_in_next\n"
REFUSED = {
    "alone": ('def f(key: str):\n    return fail("E", "a", "b", "c", "d", f"remove {key} from it")\n', 3, "key"),
    "joined": ('def f(paths):\n    return fail("E", "a", "b", "c", "d", "read " + ", ".join(path for path in paths))\n', 3, "path"),
    "in-a-variable": ('def f(error):\n    said = f"if it is {error.title}"\n'
                      '    return Diagnostic("E", "a", "b", "c", "d", said)\n', 3, "error.title"),
    "in-another-function": ('def other(name: str) -> str:\n    return f"tessr brief {name}"\n\n'
                            'def f(names):\n    return {"next": other(names[0])}\n', 3, "name"),
    "by-a-writer-of-messages": ('def f(title: str):\n    return fail("E", "a", "b", "c", "d", f"if it means {literal(title)}")\n', 3,
                                "literal(title)"),
    "printed": ('def f(paint, last):\n    return paint.next(f"tessr brief {last.get(\'name\')}")\n', 3, "last.get('name')"),
    "returned": ('def way_next(path: str) -> str:\n    return f"look at {path}"\n', 3, "path"),
    "given": ('def f(finding, folder):\n    return replace(finding, next=f"look at {folder}")\n', 3, "folder")}
PASSED = {
    "a-constant": 'def f():\n    return fail("E", "a", "b", "c", "d", "run tessr check")\n',
    "a-number": 'def f(lines: list):\n    return fail("E", "a", "b", "c", "d", f"repair all {len(lines)} lines")\n',
    "an-operand": 'def f(path: str):\n    return fail("E", "a", "b", "c", "d", f"tessr adopt {operand(path)} --plan")\n',
    "a-title": 'def f(title: str):\n    return {"next": f"if you meant {title_in_next(title, \'what it cited\')}: tessr fix"}\n',
    "joined": 'def f(paths):\n    return fail("E", "a", "b", "c", "d", "git add " + " ".join(map(operand, paths)))\n',
    "in-a-variable": 'def f(path: str):\n    said = operand(path)\n    return {"apply": f"git add {said}"}\n',
    "in-another-function": 'def other(name: str) -> str:\n    return f"tessr brief {name}"\n\n'
                           'def f(name):\n    return {"next": other(operand(name))}\n',
    "in-a-message": 'def f(path: str):\n    return fail("E", path, f"{path} is odd", "c", f"{path}", "run tessr check")\n'}


def planted(tmp_path: Path, text: str) -> list[Leak]:
    package = tmp_path / "src/tessr"
    (package / "foundation").mkdir(parents=True)
    write_lf(package / "foundation/errors.py", ERRORS)
    write_lf(package / "planted.py", OPENING + textwrap.dedent(text))
    return sorted(leak for leak in Sources(tmp_path).found()[1] if leak.path.endswith("planted.py"))


@pytest.mark.parametrize("kind", REFUSED)
def test_the_reader_refuses_a_value_that_no_helper_wrote(tmp_path, kind):
    # refs: AC-draft-b5b3dd-1, ADR-26.2.24.7
    text, line, value = REFUSED[kind]
    assert [(leak.line, leak.value) for leak in planted(tmp_path, text)] == [(line, value)]


@pytest.mark.parametrize("kind", PASSED)
def test_the_reader_passes_what_a_helper_or_our_own_words_wrote(tmp_path, kind):
    # refs: AC-draft-b5b3dd-1, ADR-26.2.24.7
    assert planted(tmp_path, PASSED[kind]) == []


# -- the source -------------------------------------------------------------------------------------------------------------------------

@pytest.mark.runs_scripts
def test_each_value_of_a_next_in_the_source_passes_through_a_helper():
    # refs: AC-draft-b5b3dd-1, ADR-26.2.24.7, ADR-draft-32c1f8-13.2.10
    _, count, leaks, seconds = read()
    print(f"{count} places read in {seconds:.1f} s of processor time")
    assert count > 700, f"{count} places: the reader no longer finds where a next is built"
    assert not leaks, f"{len(leaks)} values that no helper of foundation/errors.py wrote:\n" + "\n".join(
        f"{leak}, for the next at {place}" for leak, place in sorted(leaks.items()))


@pytest.mark.runs_scripts
def test_no_exemption_is_left_that_nothing_needs():
    # refs: AC-draft-b5b3dd-1
    sources, *_ = read()
    unused = [EXEMPTIONS[at][1] for at in range(len(EXEMPTIONS)) if at not in sources.used]
    assert not unused, unused
