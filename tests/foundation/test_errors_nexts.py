"""Each value that a `next:` of the source writes passes through a helper of `foundation/errors.py` (ADR-26.2.24.14,
AC-draft-f3c4e1-1), or is of a kind listed here with its reason. The source is read, never run (`support.nextsources`), and its
reader is proven first on planted lines."""

from __future__ import annotations

import functools
import gc
import textwrap
import time
from pathlib import Path

import pytest

from support.nextsources import Exemption, Leak, Sources
from support.world import write_lf

ROOT = Path(__file__).resolve().parents[2]
ANY = r".*"
EXEMPTIONS: tuple[Exemption, ...] = (
    # what a grammar has read
    (ANY, r"(.*\.)?(entry_id|owner_id)(\(.*\))?|(.*\.)?address(\[len\(head\):\])?|.*\['(address|id|entry)'\]|resembled|segments?|"
          r"new_id|entry|identifier|(.*\.)?successor|new|final|drafted\.granted\[head\]|ended|again",
     "an id or an Address, whose grammar holds letters, digits, `-` and `.`, or a command of ours made of one"),
    (r"src/tessr/(citations/(resolution\.py:(without_zeros|_addressed)|rewritten\.py:next|scopes\.py:_newer)|"
     r"engine/service\.py:_draft_source|kb/policy\.py:read)",
     r"padded\.group\(\d\)|node\[0\]|self\.finding\.expected|citation\.written|draft\.written|match\['number'\]",
     "an id or an Address too, or a part of one, under another name"),
    (ANY, r"(.*\.)?scope", "a Scope's name, whose grammar a Citation, an argument or the schema has read"),
    (r"src/tessr/recovery/purge\.py:.*", r"key|name|target|request\.registry",
     "the key typed, which `ledger purge` refuses where the grammar of a key does not read it"),
    # what the schema has accepted
    (ANY, r"(.*\.)?(registry|reg|names|proposed|table|line|action)\.key|(.*\.)?state\.registries(\..*)?|self\.registries|"
          r"(.*\.)?prefix(es\[-1\])?|declared\[key\]",
     "the key or the prefix of a declared Registry, or a prefix that a Ledger commit holds: its grammar was checked"),
    (r"(?!src/tessr/(citations/find|engine/(imported|kbservice))\.py).*", r".*\['(registry|prefix)'\]",
     "the same, in an answer: a file of the knowledge folder holds one that nothing checked"),
    (r"src/tessr/(citations/check\.py:(renamed_key|declaration_parts|behind_relocation|_reused_next|committed_route|in_flight_route|"
     r"former_error|lands_as|split_next)|citations/resolution\.py:former_refusal|"
     r"engine/service\.py:(command|_misnamed|refusal|_unmixed|_move|choose)|registries/(allocator|ledger)\.py:.*|"
     r"registries/converge\.py:(prefix_error|require_word|shared_history|history_error|.*join.*))",
     r"keys?|registry|name|first|value|given|declares|edits|removes|change\.(relocates|reforms)|table\.get\('key', GLOBAL_KEY\)",
     "the key of a Registry that the function found declared, or words of ours that hold it"),
    # what git or Tessera made
    (ANY, r"(.*\.)?(commit|coordinate|seen|old|local_head|proposed|head|ref)|.*\[:(12|TIP_HEX|SHORT)\]|"
          r".*\['(commit|digest|was|mark|view|ledger)'\]|.*\['commits'\]\[0\]|args\.digest|self\.git\.refs\(ref\)\[ref\]|"
          r"lacked\[0\]|found\[1\]|found\.removed\[number\]|entries\[-1\]\[0\]|mine\[name\]|held\.purged\[-1\]\[3\]",
     "an object id, or a ref of Tessera's own that names a declared Registry"),
    (r"src/tessr/(foundation/gitio\.py:(logged|first_parent_changes|object_format|resolve|_youngest|_searched|_named|changed_paths_of)|"
     r"recovery/purge\.py:last_declaration|citations/horizon\.py:declared)", ANY, "an object id that git printed"),
    (r"src/tessr/engine/service\.py:status", r"visible\(operand\(key\)\)",
     "the name of a pushed ref, an operand whose characters no line shows are escaped, as ADR-29.2.4 says"),
    (r"src/tessr/(doors/(client|lsp)|engine/(kb)?(service|engine)|foundation/runtime|kb/merge|kb/policy)\.py:.*",
     r"(.*\.)?(log_path|path|lock|log|folder)(\.relative_to\(root\))?\.as_posix\(\)|shown|clones\[:NAMED_CLONES\]|where",
     "a path of this machine, which the user of the command chose or Tessera made"),
    (ANY, r"(.*\.)?(number|count|index|low|high|line|column|start|floor|first|last|default)|page\['next_offset'\]|"
          r"node\['(minimum|maximum)'\]|run\['(first|last)'\]",
     "a number, or an id made of one"),
    # what is ours, or passed a helper out of the reader's sight
    (ANY, r"args\.(listed|action)|wire\.[A-Z_]+|(progress\.)?verb|hook|LOADING\[shell\]|move|part|answer|variable|kind|field|"
          r"version\.decode\('utf-8'\)|project\['version'\]|chr\(39\)|type\(value\)\.__name__|node\['(description|pattern)'\]|"
          r"properties\[prop\]\['description'\]|prop|placeholder|rule\.shape|self\._file|them|were|PARAGRAPH_[A-Z]+|"
          r"(first_)?unset\.(first|last)|.*\.object_format\(\)|code|PLAIN|indent",
     "a word of Tessera's own source, one of a closed list"),
    (r"src/tessr/(config/config\.py:(_validate_table|_const_next)|engine/(bounds\.py:_limits|engine\.py:_booleans)|"
     r"doors/(cli\.py:(location|_refuse_missing)|mcp\.py:_call)|engine/service\.py:_declare_registry|foundation/wire\.py:init_ask_next)",
     r"key|name|candidates|preset|describe\(const\)|self\.path|word|operands\[len\(operands\) - left\]|params\.get\('name'\)",
     "a word of the schema, of the protocol or of the command line, found in its closed list before it is written"),
    (r"src/tessr/config/config\.py:dotted", r"json\.dumps\(part\)",
     "a key that is not bare: the schema stops at one it refuses, and tests/config/test_config_strange_values.py holds it"),
    (r"src/tessr/(citations/(check\.py:(draft_error|folder_debt_next)|find\.py:(_predicate|_value)|rewritten\.py:(next|ask|settled)|"
     r"scopes\.py:foreign_named_by_number)|config/detect\.py:toml_string|foundation/(repair\.py:(bringing|_allocator_remote)|landing\.py:land)|"
     r"registries/(adoption\.py:.*|allocator\.py:owned))",
     r"document|typed|rule\['values'\]|self\.plain|self\.told(\(\))?|row\.names\[0\]\.name|json\.dumps\(value, ensure_ascii=False\)|"
     r"git\.promisors\(\)|remotes|allocator\.get\('remote'\)|what|_plans\(.*\)|renamed\(.*\)|stated\.template|command",
     "a value that a helper writes before or after this place, or one of the templates of a closed list"),
    (r"src/tessr/(citations/check\.py:out_of_operation|foundation/landing\.py:(finish|unmarked))", r"operation|option",
     "the name of the git operation under way, or an option of `git update-index`: one of a closed list of ours"),
    (r"src/tessr/(citations/find\.py:_cited|registries/converge\.py:prefix_error)", r"name\(.*\)|guard\.table",
     "a value that a helper writes, given to the function in `name`, or kept in the Guard by `declaring_table`"),
    (ANY, r"landing|then\.partition\(AGAIN\)\[2\]|then|undo|otherwise|asks|rerun|given|route|brought\(.*\)|(query|request|replace\(request, also=\(\)\))\.command\(.*\)|"
          r"(proposal|root)\['command'\]|items\[name\]\[1\]|held\[0\]|outside\[citation\]\[1:\]|lists\[.*\]",
     "a command or words of ours, whose own values are read where they are written"),
)


@functools.cache
def read() -> tuple[Sources, int, dict[Leak, str], float]:
    began = time.process_time()
    collecting = gc.isenabled()
    gc.disable()  # a million nodes that all stay: a collection finds nothing, and there would be many
    try:
        sources = Sources(ROOT, EXEMPTIONS)
        count, leaks = sources.found()
    finally:
        if collecting:
            gc.enable()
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
    "through-a-refusal-of-another-name": ('from .foundation.errors import fail as refused\n\ndef stop(what: str, next: str):\n'
                                          '    return refused("E", "a", "b", "c", what, next)\n\ndef f(key: str):\n'
                                          '    return stop("d", f"remove {key}")\n', 8, "key"),
    "through-a-method": ('class Reading:\n    def refuse(self, found: str, next: str):\n'
                         '        return fail("E", "a", "b", "c", found, next)\n\ndef f(reading, key: str):\n'
                         '    return reading.refuse("d", f"remove {key}")\n', 7, "key"),
    "in-a-pair-of-a-method": ('class Bringing:\n    def opening(self, key: str) -> tuple[str, bool]:\n'
                              '        return f"add {key}", True\n\ndef f(found, key: str):\n    said, whole = found.opening(key)\n'
                              '    return {"next": f"{said} now"}\n', 4, "key"),
    "after-a-closed-list": ('WORDS = ("a", "b")\n\ndef f(key: str):\n    if key in WORDS:\n        return {"next": f"move {key}"}\n'
                            '    return {"next": f"remove {key}"}\n', 7, "key"),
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
    "in-a-loop-of-ours": 'def f(rows):\n    out = []\n    for name in ("a", "b"):\n        out.append({"next": f"add {name}"})\n'
                         '    for name in rows:\n        out.append(name)\n    return out\n',
    "appended": 'def f(paths):\n    said = []\n    for path in paths:\n        said.append(operand(path))\n'
                '    return {"next": f"add {said[0]} and {said[-1]}"}\n',
    "in-a-message": 'def f(path: str):\n    return fail("E", path, f"{path} is odd", "c", f"{path}", "run tessr check")\n'}


def planted(tmp_path: Path, text: str) -> list[Leak]:
    package = tmp_path / "src/tessr"
    (package / "foundation").mkdir(parents=True)
    write_lf(package / "foundation/errors.py", ERRORS)
    write_lf(package / "planted.py", OPENING + textwrap.dedent(text))
    return sorted(leak for leak in Sources(tmp_path).found()[1] if leak.path.endswith("planted.py"))


@pytest.mark.parametrize("kind", REFUSED)
def test_the_reader_refuses_a_value_that_no_helper_wrote(tmp_path, kind):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    text, line, value = REFUSED[kind]
    assert [(leak.line, leak.value) for leak in planted(tmp_path, text)] == [(line, value)]


@pytest.mark.parametrize("kind", PASSED)
def test_the_reader_passes_what_a_helper_or_our_own_words_wrote(tmp_path, kind):
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    assert planted(tmp_path, PASSED[kind]) == []


# -- the source -------------------------------------------------------------------------------------------------------------------------

@pytest.mark.runs_scripts
def test_each_value_of_a_next_in_the_source_passes_through_a_helper():
    # refs: AC-draft-f3c4e1-1, ADR-26.2.24.14
    _, count, leaks, seconds = read()
    print(f"{count} places read in {seconds:.1f} s of processor time")
    assert count > 700, f"{count} places: the reader no longer finds where a next is built"
    assert not leaks, f"{len(leaks)} values that no helper of foundation/errors.py wrote:\n" + "\n".join(
        f"{leak}, for the next at {place}" for leak, place in sorted(leaks.items()))


@pytest.mark.runs_scripts
def test_no_exemption_is_left_that_nothing_needs():
    # refs: AC-draft-f3c4e1-1
    sources, *_ = read()
    unused = [EXEMPTIONS[at][1] for at in range(len(EXEMPTIONS)) if at not in sources.used]
    assert not unused, unused
