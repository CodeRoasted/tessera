"""What a change of the configuration stops judging, against the real `check` (ADR-8.2): one tree wrong in as many ways as it
can be, and each key of the schema changed alone, up and down. Where a finding of the first judgement is gone, the notice
is not empty. The two promises of the notice are proven on every small case in `tests/config/test_config_judging.py`."""

from __future__ import annotations

import copy
import json
import tomllib
from dataclasses import fields, is_dataclass

from support.world import SRC, write_lf
from tessr.config.config import SCHEMA_VERSION, state_from
from tessr.config.template import BoundTemplate
from tessr.foundation.wire import REGISTRIES_FILE

BASE = f"""schema = {SCHEMA_VERSION}

[project]
name = "wrong"
default_branch = "main"
scope = "here"

[allocator]
remote = ""

[scopes.there]
url = "https://example.org/there"

[citations]
exclude = ["out/**"]
history = ["old/**"]
debt = ["debt.md"]

[links]
untracked = ["site/**"]

[global]
prefix = "WRD"
files = ["docs/words.md", "docs/more.md"]
cite_policy = "strict"

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"

[registries.adr]
prefix = "DCN"
title = "Decisions"
names = ["Decisions"]
counter_start = 1
cite_policy = "strict"

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
exclude = ["raw/**"]

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{{label}}. "
required = true

[registries.adr.shape]
headings = "closed"
max_lines = 14
cited_from = ["adr", "rule"]

[[registries.adr.shape.sections]]
label = "1"
required = true

[[registries.adr.shape.fields]]
name = "Owner"
required = true

[[registries.adr.shape.fields]]
name = "State"
value = "enum"
values = ["Open", "Shut"]
required = false

[registries.note]
prefix = "NOTE"
title = "Notes"
counter_start = 1

[registries.note.storage]
kind = "directory"
path = "docs/notes"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
candidates = "named"
include = ["kept.md"]

[registries.rule]
prefix = "RLE"
title = "Rules"
counter_start = 1

[registries.rule.storage]
kind = "file"
path = "docs/rules.md"

[registries.rule.rows]
on = "heading"
level = 2
syntax = "{{id}} — {{title}}"

[registries.task]
prefix = "TSK"
title = "Tasks"
counter_start = 1
lifetime = "temporary"
max_age = 30

[registries.task.storage]
kind = "directory"
path = "docs/tasks"
file_name = "{{PREFIX}}-{{n}}-{{title}}.md"
"""
FILES = {
    "docs/adr/DCN-1-one.md": "# DCN-1 — One\n\n**Owner:** Ana\n\n## 1. Why\n\nText.\n",
    "docs/adr/DCN-2-two.md": "# DCN-2 — Two\n\n**State:** Ajar\n\n## 2. Other\n\n## Plain\n\nDCN-99, [dead](gone.md).\n\na\n\nb\n\nc\n",
    "docs/adr/DCN-3-three.md": "# DCN-3 — Three\n\n**Owner:** Ana\n\n## 1. Why\n\nText.\n",
    "docs/notes/NOTE-1-one.md": "# NOTE-1 — One\n\n[dead](gone.md) DCN-98\n",
    "docs/notes/loose.md": "# Loose\n\nDCN-97 [dead](gone.md)\n",
    "docs/rules.md": "# Rules\n\n## RLE-1 — One\n\nDCN-96 and DCN-1.1, DCN-0001.\n",
    "docs/tasks/TSK-1-one.md": "# TSK-1 — One\n\nDo.\n",
    "docs/words.md": "# Words\n\n| Name | Aliases |\n|---|---|\n| Lantern | lamp |\n",
    "docs/more.md": "# More\n\n| Name | Aliases |\n|---|---|\n| Harbour | lamp |\n| Decisions |  |\n",
    "plain.md": "DCN-95, DCN-1.9, DCN-001, RLE-1.7, TSK-1, NOTE-9, WRD-1, WRD-001, there@@DCN-1, nowhere@@DCN-1, here@@DCN-94.\n"
                "The Decisions of the Lantern, the lamp and the Harbour.\n\n[dead](gone.md) [built](site/x.html) [no](docs/adr/DCN-1-one.md#nowhere)\n",
    "a/plain.md": "DCN-93 and [dead](gone.md)\n",
    "debt.md": "DCN-92\n", "old/x.md": "DCN-91\n", "out/x.md": "DCN-90\n",
}
LATER = {"docs/adr/stray.md": "# Stray\n", "docs/notes/kept.md": "# Kept\n", "docs/notes/NOTE-7-seven.md": "# NOTE-7 — Seven\n",
         "docs/adr/raw/x.md": "# Raw\n\nDCN-89\n"}


def changes() -> dict[str, dict]:
    """Each key of the schema with a value of its own, one change each: a list that gains and that loses, a value raised and
    lowered, a table added and taken away."""
    base = tomllib.loads(BASE)
    out: dict[str, dict] = {}

    def put(name: str, path: str, value) -> None:
        made = copy.deepcopy(base)
        *folders, last = path.split("/")
        table = made
        for folder in folders:
            table = table[int(folder)] if isinstance(table, list) else table.setdefault(folder, {})
        if value is None:
            table.pop(last, None) if isinstance(table, dict) else table.pop(int(last))
        elif isinstance(table, list):
            table[int(last):int(last) + 1] = [value]
        else:
            table[last] = value
        assert name not in out
        out[name] = made

    def named(path: str, *values) -> None:
        for value in values:
            put(f"{path}={value}", path, value)

    named("project/name", "other")
    named("project/slugs", "unicode")
    named("project/scope", "elsewhere", None)
    named("scopes/there", None, {"url": "https://example.org/else"})
    named("scopes/nowhere", {"url": "https://example.org/n"})
    named("citations/exclude", [], None, ["out/**", "a/**"], ["out/**", "none/**"], ["plain.md"], ["**/x.md"])
    named("citations/history", [], ["old/**", "a/**"], ["old/**", "out/**"])
    named("citations/debt", [], ["debt.md", "plain.md"], ["debt.md", "old/x.md"])
    named("links/untracked", [], ["site/**", "gone.md"], ["site/**", "docs/**"])
    named("global/key", "words")
    named("global/title", "Words")
    named("global/prefix", "WORD")
    named("global/files", ["docs/words.md"], ["docs/words.md", "docs/more.md", "docs/third.md"])
    named("global/cite_policy", "relaxed", None)
    named("global/rows/aliases", None)
    named("global", None)
    named("policy/draft", "all")
    named("policy/adopt_on_commit", True)
    named("mcp", {"clients": ["x"], "max_results": 5, "max_bytes": 5000, "max_calls_per_minute": 9})
    for key in ("adr", "note", "rule", "task"):
        named(f"registries/{key}", None)
        named(f"registries/{key}/title", "Else")
        named(f"registries/{key}/description", "Else")
        named(f"registries/{key}/counter_start", 5)
        named(f"registries/{key}/check_links", False, True)
        named(f"registries/{key}/cite_policy", "strict", "relaxed")
        named(f"registries/{key}/names", ["Decisions"] if key == "adr" else ["Things"], None)
        named(f"registries/{key}/prefix", "ELSE")
        named(f"registries/{key}/shape", None, {"headings": "open", "max_lines": 9})
        named(f"registries/{key}/reused", {"1": "a" * 40})
    named("registries/adr/lifetime", "temporary")
    named("registries/note/lifetime", "temporary")
    named("registries/task/lifetime", "durable")
    named("registries/task/max_age", 90, None)
    named("registries/extra", {"prefix": "EXT", "title": "Extra", "counter_start": 1, "check_links": False,
                               "storage": {"kind": "directory", "path": "a", "file_name": "{PREFIX}-{n}-{title}.md"}},
          {"prefix": "EXT", "title": "Extra", "counter_start": 1,
           "storage": {"kind": "directory", "path": "a", "file_name": "{PREFIX}-{n}-{title}.md"}})
    for value in ("open", None):
        put(f"adr headings {value}", "registries/adr/shape/headings", value)
    named("registries/adr/shape/max_lines", 5, 30, None)
    named("registries/adr/shape/max_bytes", 20)
    named("registries/adr/shape/enforce", "new")
    named("registries/adr/shape/cited_from", None, ["adr"], ["adr", "rule", "note"])
    named("registries/adr/shape/sections/0/required", False)
    named("registries/adr/shape/sections", None)
    named("registries/adr/shape/sections/1", {"label": "2", "required": False})
    named("registries/adr/shape/fields/0/required", False)
    named("registries/adr/shape/fields/0", None)
    named("registries/adr/shape/fields/1/values", ["Open"], ["Open", "Shut", "Ajar"])
    named("registries/adr/document/labels/0/required", False)
    named("registries/adr/document/labels/0/shape", "token")
    named("registries/adr/document/unlabelled", "default")
    named("registries/adr/document", None)
    named("registries/rule/rows/syntax", "{id}: {title}")
    named("registries/rule/rows/level", 3)
    named("registries/rule/rows", {"on": "table", "column": "Id", "key": "id", "title_column": "Name"})
    named("registries/rule/shape", {"max_entries": 9})
    named("registries/adr/shape/section_max_bytes", 9)
    named("registries/adr/shape/max_sections", 1)
    named("registries/adr/storage/path", "docs", "docs/other", ".")
    named("registries/adr/storage/file_name", "{n}-{title}.md")
    named("registries/adr/storage/exclude", [], ["raw/**", "stray.md"], ["raw/**", "nothing.md"])
    named("registries/adr/storage/candidates", "named")
    named("registries/note/storage/candidates", "all")
    named("registries/note/storage/include", [], ["kept.md", "loose.md"])
    named("registries/adr/storage/include", ["stray.md"])
    return out


def dumped(document: dict) -> str:
    """`document` as TOML."""
    lines: list[str] = []

    def table(value: dict, path: tuple[str, ...]) -> None:
        plain = {name: item for name, item in value.items() if not isinstance(item, dict)
                 and not (isinstance(item, list) and item and isinstance(item[0], dict))}
        if path and (plain or not value):
            lines.append(f"[{'.'.join(path)}]")
        lines.extend(f"{name} = {json.dumps(item, ensure_ascii=False)}" for name, item in plain.items())
        for name, item in value.items():
            if isinstance(item, dict):
                table(item, (*path, name))
            elif name not in plain:
                for one in item:
                    lines.append(f"[[{'.'.join((*path, name))}]]")
                    lines.extend(f"{key} = {json.dumps(part, ensure_ascii=False)}" for key, part in one.items())
    table(document, ())
    return "\n".join(lines) + "\n"


SILENT = {
    "project/name=other", "policy/draft=all", "policy/adopt_on_commit=True", "global/title=Words",
    "mcp={'clients': ['x'], 'max_results': 5, 'max_bytes': 5000, 'max_calls_per_minute': 9}",
    "registries/task/max_age=90", "registries/task/max_age=None",
    *(f"registries/{key}/{name}=Else" for key in ("adr", "note", "rule", "task") for name in ("title", "description")),
}
"""The changes that no verdict can read (ADR-8.2): the arms take a configuration that does not say them."""
NO_LESS = {
    "citations/exclude=[]", "citations/exclude=None", "citations/history=[]", "citations/debt=[]", "links/untracked=[]",
    "citations/history=['old/**', 'out/**']",  # `exclude` has it already
    "global/files=['docs/words.md', 'docs/more.md', 'docs/third.md']",
    *(f"registries/{key}/check_links=True" for key in ("adr", "note", "rule", "task")),
    *(f"registries/{key}/cite_policy={policy}" for key in ("adr", "note", "rule", "task") for policy in ("strict", "relaxed")
      if (key, policy) != ("adr", "relaxed")),
    "registries/adr/names=['Decisions']", *(f"registries/{key}/names={value}" for key in ("note", "rule", "task")
                                            for value in ("['Things']", "None")),
    *(f"registries/{key}/shape={value}" for key in ("note", "rule", "task")
      for value in ("None", "{'headings': 'open', 'max_lines': 9}")),
    "registries/extra={'prefix': 'EXT', 'title': 'Extra', 'counter_start': 1, 'storage': {'kind': 'directory', 'path': 'a', "
    "'file_name': '{PREFIX}-{n}-{title}.md'}}",
    "registries/adr/shape/max_lines=5", "registries/adr/shape/max_bytes=20", "registries/adr/shape/section_max_bytes=9",
    "registries/adr/shape/max_sections=1", "registries/rule/shape={'max_entries': 9}",
    "registries/adr/shape/cited_from=['adr']",
    "registries/adr/shape/fields/1/values=['Open']", "registries/adr/storage/file_name={n}-{title}.md",
    "registries/adr/storage/exclude=[]", "registries/note/storage/candidates=all",
    "registries/note/storage/include=['kept.md', 'loose.md']", "registries/adr/storage/include=['stray.md']",
}
"""The changes that a verdict reads, and that judge no file and no path less."""
ELSEWHERE = {"schema", "project.default_branch", "allocator.remote", "horizon.start", "identity.baseline", "identity.vouched"}
"""The keys that a gate of their own judges, or that name the Ledgers and the Default branch, and the bump."""


def schema_keys() -> set[str]:
    """Each key of the configuration's JSON schema that holds a value, `*` for a name that the project chooses."""
    schema = json.loads((SRC / f"tessr/config/schema/tessera-config-{SCHEMA_VERSION}.json").read_text("utf-8"))
    found: set[str] = set()

    def walk(node: dict, path: tuple[str, ...]) -> None:
        while "$ref" in node:
            node = schema["$defs"][node["$ref"].rsplit("/", 1)[-1]]
        below = list(node.get("properties", {}).items())
        if isinstance(node.get("additionalProperties"), dict):
            below.append(("*", node["additionalProperties"]))
        for name, value in below:
            walk(value, (*path, name))
        if not below:
            found.add(".".join(path))

    walk(schema["$defs"]["registries"], ())
    return found


def keys_of(value, path: tuple[str, ...] = ()) -> dict[str, str]:
    """Each value of a configuration by its key as the schema names it, joined where names the project chose share one."""
    chosen = path in (("registries",), ("scopes",)) or path[-1:] == ("reused",)
    if not isinstance(value, dict):
        return {".".join(path): repr(value)}
    out: dict[str, str] = {}
    for name, below in value.items():
        for key, text in keys_of(below, (*path, "*" if chosen else name)).items():
            out[key] = out.get(key, "") + f"{name}={text};"
    return out


def test_each_key_of_the_schema_is_changed_here_or_judged_elsewhere():
    # refs: AC-draft-2b4b1f-1
    """A key added to the schema reds until somebody says, here, whether a change of it is told."""
    base, changed = keys_of(tomllib.loads(BASE)), set()
    for made in changes().values():
        now = keys_of(made)
        changed |= {key for key in {*base, *now} if base.get(key) != now.get(key)}
    assert schema_keys() - changed == ELSEWHERE
    assert SILENT | NO_LESS <= set(changes())


def said(value):
    """What a value holds, to compare: a template by its source, since it has no equality of its own."""
    if isinstance(value, BoundTemplate):
        return value.source
    if is_dataclass(value):
        return {each.name: said(getattr(value, each.name)) for each in fields(value) if each.compare}
    if isinstance(value, dict):
        return {key: said(each) for key, each in value.items()}
    return [said(each) for each in value] if isinstance(value, (tuple, list)) else value


def test_an_arm_is_given_nothing_that_a_silent_change_changes():
    # refs: AC-draft-2b4b1f-1
    from tessr.config import judging

    def read(document: dict):
        return said(judging.arms_read(state_from({REGISTRIES_FILE: copy.deepcopy(document)}, None, None)))

    before = read(tomllib.loads(BASE))
    assert before == read(tomllib.loads(BASE)), "one configuration read twice"
    # A default written out is the same configuration, so nothing says it either.
    same = {name for name, made in changes().items() if read(made) == before}
    assert SILENT <= same
    assert same - SILENT <= NO_LESS


def test_no_finding_is_gone_in_silence(world):
    # refs: AC-draft-2b4b1f-1, ADR-8.2
    repo = world.repo("wrong")
    world.write_config(repo, BASE, remote=None)

    def write(files: dict[str, str]) -> None:
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            write_lf(repo / path, text.replace("@@", "::"))

    write(FILES)
    world.commit_all(repo, "a start")
    said = world.tessr(repo, "setup", "converge")
    assert said.code == 0, said.out + said.err
    write(LATER)
    (repo / "docs/adr/DCN-3-three.md").unlink()
    world.commit_all(repo, "wrong in many ways")

    def judged() -> tuple[set[tuple[str, str]], list[dict] | None]:
        world.git(repo, "add", "-A")
        answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
        told = {("E-ENTRY-UNREGISTERED", each["path"]) for each in answer.get("unregistered", ())}  # told, or refused
        return told | {(each["code"], each["location"]) for each in answer.get("errors", [answer.get("error")])}, \
            answer.get("configuration", {}).get("loosens")

    write_lf(repo / "touched.txt", "x\n")
    first, told = judged()
    assert not told and len({code for code, _ in first}) >= 15 and len(first) >= 36, sorted(first)
    wrong, refused = [], set()
    for name, made in changes().items():
        write_lf(repo / ".tessera/registries.toml", dumped(made))
        now, told = judged()
        if any(code.startswith(("E-CONFIG", "E-CONVERGE", "E-CHECK", "E-ENGINE")) for code, _ in now):
            refused.add(name)
            wrong += [f"{name}: {code}" for code, _ in now if code.startswith(("E-CHECK", "E-ENGINE"))]
            continue
        new = {place for _, place in now - first}
        gone = sorted((code, place) for code, place in first - now if place not in new)
        if gone and not told:
            wrong.append(f"{name}: nothing told, and gone are {gone[:3]}")
        if bool(told) == (name in SILENT | NO_LESS):
            wrong.append(f"{name}: {'told, ' + str(told[:2]) if told else 'not told'}")
    assert not wrong, f"{len(wrong)} faults in {len(changes())} changes\n" + "\n".join(wrong[:12])
    assert len(refused) < 16, sorted(refused)
