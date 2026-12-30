"""The notice of what a change stops judging, against the real check: a tree wrong in many ways, each key of the configuration
changed alone, then two by two. Where a finding of the first configuration is gone, the notice is not empty."""

from __future__ import annotations

import copy
import itertools
import json
import os
import re

import tomllib

from support.world import write_lf
from tessr.config import judging
from tessr.config.config import state_from
from tessr.foundation.wire import REGISTRIES_FILE

BASE = """schema = 15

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
file_name = "{PREFIX}-{n}-{title}.md"
exclude = ["raw/**"]

[registries.adr.document]
kind = "markdown"

[[registries.adr.document.labels]]
on = "heading"
shape = "number"
syntax = "{label}. "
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
file_name = "{PREFIX}-{n}-{title}.md"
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
syntax = "{id} — {title}"

[registries.task]
prefix = "TSK"
title = "Tasks"
counter_start = 1
lifetime = "temporary"
max_age = 30

[registries.task.storage]
kind = "directory"
path = "docs/tasks"
file_name = "{PREFIX}-{n}-{title}.md"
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


def changes() -> list[tuple[str, dict]]:
    """Each key of the schema with a value of its own, one change each: a list that gains and that loses, a value raised and
    lowered, a table added and taken away."""
    base = tomllib.loads(BASE)
    out: list[tuple[str, dict]] = []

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
        out.append((name, made))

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


def cited(state, path: str) -> int:
    from tessr.config import wildmatch
    if wildmatch.first(state.citation_exclude, path) is not None:
        return 0
    return 1 if state.in_history(path) else 2 if state.in_debt(path) else 3


def test_no_finding_is_gone_in_silence(world):
    repo = world.repo("wrong")
    (repo / ".tessera").mkdir(exist_ok=True)
    write_lf(repo / ".tessera/registries.toml", BASE)
    for path, text in FILES.items():
        text = text.replace("@@", "::")
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    world.commit_all(repo, "a start")
    said = world.tessr(repo, "setup", "converge")
    assert said.code == 0, said.out + said.err
    for path, text in LATER.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        write_lf(repo / path, text)
    (repo / "docs/adr/DCN-3-three.md").unlink()
    world.git(repo, "add", "-A")
    world.git(repo, "commit", "-qnm", "wrong in many ways")

    def judged() -> tuple[int, set[tuple[str, str]], dict]:
        answer = world.tessr(repo, "check", "--tree", "staged", "--json").json()
        return answer["exit"], {(e["code"], e["location"]) for e in answer.get("errors", [])}, answer

    write_lf(repo / "touched.txt", "x\n")
    world.git(repo, "add", "-A")
    code, first, answer = judged()
    assert code == 1, answer
    print("codes", sorted({c for c, _ in first}), len(first))
    if os.environ.get("SHOW"):
        print("\n".join(f"first {c} {p}" for c, p in sorted(first)))
    base = tomllib.loads(BASE)
    before = state_from({REGISTRIES_FILE: base}, None, None)
    tracked = [path for path in world.git(repo, "ls-files").split("\n") if path]
    single = changes()
    asked = [(name, made) for name, made in single]
    if os.environ.get("PAIRS"):
        part, of = map(int, os.environ["PAIRS"].split("/"))
        asked = [(f"{a} & {b}", joined(base, x, y)) for i, ((a, x), (b, y)) in enumerate(itertools.combinations(single, 2))
                 if i % of == part]
    if os.environ.get("PAIRS"):  # only a silent change can break the claim
        asked = [(name, made) for name, made in asked if made is not None and _silent(base, made, before, tracked)]
    silent, lost, refused, wrong, loud = 0, 0, 0, [], []
    shown, proven = set(), set()
    for name, made in asked:
        if made is None:
            continue
        write_lf(repo / ".tessera/registries.toml", dumped(made))
        world.git(repo, "add", "-A")
        code, now, answer = judged()
        if code == 2 or any(c.startswith(("E-CONFIG", "E-CHECK", "E-CONVERGE")) for c, _ in now):
            refused += 1
            print("refused", name, sorted({c for c, _ in now})[:3] or answer.get("error", {}).get("code"))
            continue
        new = {place for _, place in now - first}
        gone = {(code, place) for code, place in first - now if place not in new}
        after = state_from({REGISTRIES_FILE: made}, None, None)
        told = judging.judged_less(base, made, before, after, tracked, tracked.__contains__, cited)
        lost += bool(gone)
        rules = {re.sub(r"registries\.\w+|scopes\.\w+", "*", less.key).split(" +=")[0].split(" -=")[0] for less in told}
        shown.update(rules)
        if gone and len(rules) == 1:
            proven.update(rules)
        silent += not told
        if gone and not told:
            wrong.append((name, sorted(gone)[:4]))
        if told and not gone:
            loud.append((name, "; ".join(map(str, told))))
        if len(asked) < 200 and (gone or told):
            print("ok" if bool(gone) == bool(told) else "--", name, "| gone", len(gone), "| told", "; ".join(map(str, told)))
    print("asked", len(asked), "refused", refused, "lost a finding", lost, "silent", silent, "told and none gone", len(loud))
    print("rules whose absence is seen", sorted(proven), "not seen", sorted(shown - proven))
    assert wrong == [], "\n".join(map(str, wrong))


def _silent(base, made, before, tracked) -> bool:
    return not judging.judged_less(base, made, before, state_from({REGISTRIES_FILE: made}, None, None), tracked,
                                   tracked.__contains__, cited)


def joined(base, one, other):
    """The two changes together, None where they touch the same value."""
    if not isinstance(base, dict) or not isinstance(one, dict) or not isinstance(other, dict):
        return one if other == base else other if one == base else None
    out = {}
    for name in {**base, **one, **other}:
        a, x, y = base.get(name), one.get(name), other.get(name)
        if x == y or y == a:
            value = x
        elif x == a:
            value = y
        else:
            value = joined(a, x, y) if isinstance(a, dict) else None
            if value is None:
                return None
        if value is not None:
            out[name] = value
    return out
