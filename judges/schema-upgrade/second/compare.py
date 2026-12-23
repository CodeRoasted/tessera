"""The verdicts of the release and of the build under judgement, over one history and its twin.

    python3 compare.py <commit> <first seed> <count>      (what `run-compare` starts in each lane)

For a seed, tessr 0.1.0.dev6 sets a repository up and lands a base of clean documents, cited at the commit W. Then some
defects and some innocent edits, drawn from the seed, land one commit each, with no check. The release judges that
history, all of it at its own schema. The build judges its twin: the same commits with the one-line bump put after every
edit, in the middle, before every edit, or in the commit of the middle edit; with no identity baseline, and with one
declared at W. Findings are compared by code and location (AC-draft-3b2d9d-1), then by message and `next:`, the names of
commits replaced by their place in the history. Each difference is given the clause that allows it, or is a
counterexample, with a control: the same history that never knew another schema than the new one."""
from __future__ import annotations

import json
import random
import re
import shutil
import sys
import time
from pathlib import Path

from journeys import GLOBAL, NUMBERED, World, table
from lab import CONFIG, OLD, Clone, full, quiet, wheel

WORDS = ("Errors", "Limits", "Inputs", "Outputs", "Timing", "Storage", "Access", "Retries")
SHAPES = """
[registries.old.shape]
enforce = "new"
max_lines = 8

[registries.all.shape]
enforce = "all"
max_lines = 14
headings = "closed"

[[registries.all.shape.sections]]
title = "Why"

[[registries.all.shape.fields]]
name = "Status"
value = "enum"
values = ["open", "closed"]
"""


class Text:
    """The tree's documents as data, each edit a function of it, so that both twins get the same bytes."""

    def __init__(self, rng: random.Random, numbered: bool):
        self.rng, self.numbered = rng, numbered
        self.specs = {n: [[i + 1, w, f"What {w.lower()} means for {n}, in one sentence."]
                          for i, w in enumerate(rng.sample(WORDS, 5))] for n in range(1, 6)}
        self.files: dict[str, str | None] = {}
        self.names = {n: f"docs/spec/SPEC-{n}.md" for n in self.specs}
        self.serial = 0
        self.touched: set = set()
        for n in self.specs:
            self.spec(n)

    def spec(self, n: int) -> None:
        body = "".join(f"\n## {f'{i}. ' if self.numbered else ''}{title}\n\n{text}\n" for i, title, text in self.specs[n])
        self.files[self.names[n]] = f"# SPEC-{n} — Subject {n}\n{body}"

    def address(self, n: int, section: list) -> str:
        return f"SPEC-{n}.{section[0]}" if self.numbered else f"SPEC-{n}.{section[1].lower()}"

    def rules(self) -> str:
        return "docs/rules.md" if "docs/rules.md" in self.files else "docs/rulings.md"

    def add(self, rel: str, line: str) -> None:
        self.files[rel] = (self.files[rel] or "") + line + "\n"

    def pick(self) -> tuple[int, list]:
        """A section no edit touched yet."""
        free = [(n, s) for n in self.specs for s in self.specs[n] if (n, s[0]) not in self.touched and self.names[n]]
        n, section = self.rng.choice(free)
        self.touched.add((n, section[0]))
        return n, section

    def new(self) -> str:
        self.serial += 1
        return f"{self.serial}{self.rng.choice('abcdefgh')}"


# The edits. Each takes the tree and changes it; its name says what a reader of a difference must know.

def rewrites_a_cited_section(t): n, s = t.pick(); s[1], s[2] = f"Changed{t.serial}{n}{s[0]}", "Nothing like it was."; t.spec(n)
def retitles_a_cited_section(t): n, s = t.pick(); s[1] = f"{s[1]} renamed"; t.spec(n)
def edits_a_body_alone(t): n, s = t.pick(); s[2] += " And one more word."; t.spec(n)
def removes_a_section(t): n, s = t.pick(); t.specs[n].remove(s); t.spec(n)


def exchanges_two_sections(t):
    n, s = t.pick()
    other = next((x for x in t.specs[n] if x is not s and (n, x[0]) not in t.touched), None)
    if other is None:
        return
    t.touched.add((n, other[0]))
    s[1:], other[1:] = other[1:], s[1:]
    t.spec(n)


def moves_a_section_to_a_free_number(t):
    n, s = t.pick()
    t.specs[n].remove(s)
    t.specs[n].append([9, s[1], s[2]])
    t.spec(n)


def moves_a_section_to_another_entry(t):
    n, s = t.pick()
    other = next(m for m in t.specs if m != n and t.names[m])
    t.specs[n].remove(s)
    t.specs[other].append([20 + t.serial + n, s[1], s[2]])
    t.spec(n), t.spec(other)


def cites_an_unknown_entry(t): t.add("README.md", f"See SPEC-{t.rng.randrange(40, 99)} ({t.new()}).")
def cites_an_unknown_section(t): t.add("docs/guide.md", f"See SPEC-{t.rng.randrange(1, 6)}.{'77' if t.numbered else 'nowhere'}.")
def cites_a_section_now(t): n, s = t.pick(); t.add("docs/guide.md", f"Again {t.address(n, s)}, {t.new()}.")
def cites_a_provisional_id(t): t.add("README.md", f"See SPEC-draft-abc123-{t.new()[:-1]}.")
def links_to_nothing(t): t.add("docs/guide.md", f"[gone](missing-{t.new()}.md)")
def links_to_no_heading(t): t.add("README.md", f"[no heading](docs/guide.md#nothing-{t.new()})")
def adds_a_file_with_no_number(t): t.files[f"docs/spec/loose-{t.new()}.md"] = "# Loose\n"
def writes_a_retired_name(t): t.add("docs/guide.md", f"The Wait list again, {t.new()}.")
def cites_an_unknown_row(t): t.add("README.md", f"As RUL-{t.rng.randrange(30, 60)} rules.")
def drops_a_row(t): t.files[t.rules()] = re.sub(r"\n## RUL-2 .*?(?=\n## )", "", t.files[t.rules()], flags=re.S)
def duplicates_a_row(t): t.add(t.rules(), "\n## RUL-1 — Never on Friday, again\n\nTwice.")
def breaks_a_field(t): t.files["docs/all/ALL-1.md"] = t.files["docs/all/ALL-1.md"].replace("** open", "** perhaps")
def drops_a_required_section(t): t.files["docs/all/ALL-2.md"] = t.files["docs/all/ALL-2.md"].replace("## Why", "## Other")
def grows_past_a_cap(t): t.add("docs/all/ALL-1.md", "\n".join(["More."] * 12))
def grows_an_old_entry(t): t.add("docs/old/OLD-1.md", "\n".join(["More."] * 5))
def shortens_an_old_entry(t): t.files["docs/old/OLD-2.md"] = "# OLD-2 — Two\n\nShort.\n"
def grows_an_old_entry_under_its_cap(t): t.add("docs/old/OLD-3.md", "One more.\n\nAnd more.\n\n1\n\n2\n\n3")
def grows_the_debt(t): t.add("journal.md", f"February: SPEC-{t.rng.randrange(200, 300)}.")
def pays_the_debt(t): t.files["journal.md"] = "# Journal\n\nNothing.\n"


def deletes_an_entry(t):
    n = t.rng.choice([m for m in t.names if t.names[m]])
    t.files[t.names[n]] = None
    t.names[n] = None


def moves_a_file(t):
    n = t.rng.choice([m for m in t.names if t.names[m]])
    t.files[t.names[n]], t.names[n] = None, f"docs/spec/SPEC-{n}-moved-{t.new()}.md"
    t.spec(n)


def moves_and_rewrites_a_file(t):
    n = t.rng.choice([m for m in t.names if t.names[m]])
    t.files[t.names[n]], t.names[n] = None, f"docs/spec/SPEC-{n}-far-{t.new()}.md"
    for s in t.specs[n]:
        s[1], s[2] = f"Other{n}{s[0]}", "All is new here."
    t.spec(n)


def moves_the_folder_of_rules(t):
    """The configuration changes too: a storage path, which a reader of the old schema must keep."""
    if "docs/rules.md" not in t.files:
        t.files["docs/rules.md"], t.files["docs/rulings.md"] = t.files["docs/rulings.md"], None
        t.config = t.config.replace('"docs/rulings.md"', '"docs/rules.md"')


EDITS = [f for f in list(globals().values()) if callable(f) and getattr(f, "__code__", None)
         and f.__code__.co_varnames[:1] == ("t",)]
IDENTITY = EDITS[:EDITS.index(cites_an_unknown_entry)]
"""The edits of a cited section, which history alone can judge: each seed draws some, one of them for the bump's place."""
ALLOWED = [
    (lambda key, side: side == "new" and key[0].startswith("E-SHAPE-") and key[1].startswith("docs/old/"),
     "AC-593 and ADR-21.2: under schema 15 the caps of `enforce = \"new\"` hold an old Entry to its size at the baseline"),
]


def base(w: World, seed: int, rng: random.Random, role) -> tuple[Clone, Text, dict]:
    remote, numbered = rng.random() < 0.6, rng.random() < 0.6
    rows = '\n[registries.rulings.rows]\non = "heading"\nlevel = 2\nsyntax = "{id} — {title}"\n'
    config = (table("spec", "SPEC", "docs/spec") + (NUMBERED.format(key="spec") if numbered else "")
              + table("rulings", "RUL", "docs/rulings.md", "file", rows) + table("old", "OLD", "docs/old")
              + table("all", "ALL", "docs/all") + GLOBAL + '\n[citations]\ndebt = ["journal.md"]\n')
    t = Text(rng, numbered)
    sections = [(n, s) for n in t.specs for s in t.specs[n]]
    cites = [t.address(n, s) for n, s in sections]
    w.root.mkdir(parents=True, exist_ok=True)
    c = w.start(role, config, {"README.md": "# base\n", "docs/rulings.md": "# Rulings\n", "docs/guide.md": "# Guide\n",
                               "docs/glossary.md": "| Name | Aliases | Meaning |\n|---|---|---|\n",
                               "journal.md": "# Journal\n\nJanuary: SPEC-150.\n"}, remote=remote, name=f"s{seed}.git")
    also = " ".join(f"--also 'Subject {n}'" for n in range(2, 6))
    c.must(f"tessr mint spec 'Subject 1' {also}; tessr mint rulings 'Never on Friday' --also Two --also Three; "
           "tessr mint old One --also Two --also Three; tessr mint all One --also Two; "
           "tessr mint lexicon 'Wait list' && tessr mint lexicon 'Dead letter'")
    old = "".join(f"\nLine {i}.\n" for i in range(6))
    t.files |= {"docs/rulings.md": c.read("docs/rulings.md"), "docs/glossary.md": c.read("docs/glossary.md"),
                "docs/old/OLD-1.md": "# OLD-1 — One\n" + old, "docs/old/OLD-2.md": "# OLD-2 — Two\n" + old,
                "docs/old/OLD-3.md": "# OLD-3 — Three\n\nShort.\n",
                "docs/all/ALL-1.md": "# ALL-1 — One\n\n**Status:** open\n\n## Why\n\nBecause.\n",
                "docs/all/ALL-2.md": "# ALL-2 — Two\n\n**Status:** closed\n\n## Why\n\nBecause.\n",
                "journal.md": "# Journal\n\nJanuary: SPEC-150.\n", "README.md": "# base\n", "docs/guide.md": "# Guide\n"}
    for rel, text in t.files.items():
        c.write(rel, text)
    w.save(c, "The documents")
    c.must("tessr retire --name 'Wait list' --by 'Wait room' --now")
    glossary = c.read("docs/glossary.md")
    c.write(CONFIG, c.read(CONFIG) + SHAPES)
    t.files["docs/glossary.md"] = glossary.replace("Wait list", "Wait room")
    c.write("docs/glossary.md", t.files["docs/glossary.md"])
    w.save(c, "The shapes, and a name replaced")
    rng.shuffle(cites)
    for rel, some in (("README.md", cites[:9]), ("docs/guide.md", cites[9:18]), ("docs/all/ALL-2.md", cites[18:20])):
        for one in some:
            t.add(rel, f"See {one} here.\n" if rel.endswith("ALL-2.md") else f"See {one} here, a Dead letter.")
        c.write(rel, t.files[rel])
    t.files["src/x.py"] = "".join(f"# {one}\n" for one in cites[20:])
    c.write("src/x.py", t.files["src/x.py"])
    w.save(c, "W: the citations")
    c.must("tessr check --tree default")
    c.sh("tessr system engine stop", show=False)
    t.config = c.read(CONFIG)
    return c, t, {"mode": "remote" if remote else "local", "sections": "numbered" if numbered else "slugs"}


def history(t: Text, rng: random.Random, count: int) -> list[tuple[str, dict[str, str | None], str]]:
    """The edits as (name, files after it, configuration after it), each on the one before."""
    out = []
    some = rng.sample(IDENTITY, 3)
    drawn = some[1:] + rng.sample([e for e in EDITS if e not in some], count - 3)
    rng.shuffle(drawn)
    drawn.insert(count // 2, some[0])
    for edit in drawn:
        edit(t)
        out.append((edit.__name__, dict(t.files), t.config))
    return out


class Twin:
    """One clone that is given one history after another, each from W, and asked for its verdicts."""

    def __init__(self, clone: Clone, start: str, remote: bool):
        self.clone, self.start, self.remote = clone, start, remote

    def commit(self, files: dict[str, str | None], config: str, message: str) -> None:
        c = self.clone
        for rel, text in files.items():
            if text is None:
                (c.path / rel).unlink(missing_ok=True)
            else:
                c.write(rel, text)
        c.write(CONFIG, config)
        c.sh(f"git add -A && git commit -q --allow-empty --no-verify -m '{message}'", ok=(0,), show=False)

    def play(self, edits: list, bump: int | None, within: bool, baseline: bool, schema: int, always: bool = False,
             unlanded: bool = False) -> dict:
        """The verdict at the tip. `bump` counts the edits before the bump; `within`, the bump's commit also holds the
        edit that follows. The release's twin (`schema` OLD) commits nothing in the bump's place, so that the commits
        keep their places. `always`: every commit is at `schema`. `unlanded`: the last commit is judged on a Default
        branch that does not hold it."""
        c = self.clone
        c.sh(f"git switch -q -C main {self.start} && git clean -qfd", ok=(0,), show=False)
        first = c.read(CONFIG)
        extra = f'\n[identity]\nbaseline = "{self.start}"\n' if baseline else ""
        at = schema if always else OLD

        def written(text: str) -> str:
            return re.sub(r"^schema = \d+$", f"schema = {at}", text, flags=re.M) + extra

        if always:
            c.write(CONFIG, written(first).removesuffix(extra) if extra else written(first))
            c.sh("git add -A && git commit -q --no-verify --amend --no-edit", ok=(0,), show=False)
            w = c.git("rev-parse", "HEAD")
            extra = extra.replace(self.start, w)
        self.commit({}, written(first), "The configuration after W")
        files: dict = {}
        config = first
        for index, (name, after, conf) in enumerate(edits):
            if bump == index:
                at = schema
                if not within:
                    self.commit(files, written(config), "bump")
            files, config = after, conf
            self.commit(files, written(config), f"{name}{' in the bump' if within and bump == index else ''}")
        if bump == len(edits):
            at = schema
            self.commit(files, written(config), "bump")
        tree = "default"
        if unlanded:
            tree = "HEAD"
            c.sh("git switch -q -C topic && git branch -q -f main HEAD~1", ok=(0,), show=False)
            if self.remote:
                c.sh("git push -q -f origin main", ok=(0,), show=False)
        elif self.remote:
            c.sh("git push -q -f origin main", ok=(0,), show=False)
        payload = c.check("--tree", tree)
        shas = c.git("rev-list", "--reverse", "HEAD").splitlines()
        return normal(payload, shas)


def normal(payload: dict, shas: list[str]) -> dict:
    def text(value) -> str:
        value = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return re.sub(r"\b[0-9a-f]{12,40}\b",
                      lambda m: next((f"<commit {i}>" for i, sha in enumerate(shas) if sha.startswith(m[0])), "<other>"),
                      value)

    out: dict = {"exit": payload.get("exit"), "found": {}}
    for group in ("errors", "debt", "ignored"):
        items = payload.get(group) or []
        if isinstance(items, dict):
            items = items.get("findings", items.get("errors", []))
        for item in items:
            if isinstance(item, dict) and "code" in item:
                key = (item["code"], item["location"], group)
                out["found"].setdefault(key, []).append((text(item.get("message", "")), text(item.get("next", ""))))
    for found in out["found"].values():
        found.sort()
    return out


def differ(old: dict, new: dict) -> list[tuple[str, tuple]]:
    out = [("release", key) for key in old["found"] if key not in new["found"]]
    out += [("new", key) for key in new["found"] if key not in old["found"]]
    return out + [("count", key) for key in old["found"] if len(old["found"][key]) != len(new["found"].get(key, old["found"][key]))]


def judged(commit: str, seed: int, w: World, roles: tuple) -> dict:
    rng = random.Random(seed)
    source, t, kind = base(w, seed, rng, roles[0])
    remote = kind["mode"] == "remote"
    first_files = dict(t.files)
    edits = history(t, rng, rng.randrange(6, 11))
    start = source.git("rev-parse", "HEAD")
    twins = {}
    for name, role in zip(("release", "new"), roles):
        path = w.root / "twins" / f"{seed}-{name}"
        path.parent.mkdir(exist_ok=True)
        shutil.copytree(source.path, path, symlinks=True)
        clone = Clone(role, path, w.log)
        clone.git("config", "user.name", "writer")
        if remote:
            shutil.copytree(w.root / f"s{seed}.git", w.root / f"s{seed}-{name}.git")
            clone.git("remote", "set-url", "origin", f"file://{w.root}/s{seed}-{name}.git")
        twins[name] = Twin(clone, start, remote)
    middle = len(edits) // 2
    schema = roles[1].schema
    names = [name for name, _, _ in edits]
    rows = []

    def size(text):
        return len((text or "").rstrip().splitlines())

    begun, ended = first_files, edits[-1][1]
    ratchet = {rel for rel in ended if rel.startswith("docs/old/OLD-") and size(ended[rel]) > max(8, size(begun[rel]))}
    places = [("after every edit", len(edits), False, False), ("in the middle", middle, False, False),
              ("before every edit", 0, False, False), (f"with {names[middle]} in it", middle, True, False),
              (f"last, with {names[-1]} in it, not landed", len(edits) - 1, True, True)]
    for baseline in (False, True):
        controls: dict = {}
        for place, bump, within, unlanded in places:
            args = dict(bump=bump, within=within, baseline=baseline, unlanded=unlanded)
            old, new = twins["release"].play(edits, schema=OLD, **args), twins["new"].play(edits, schema=schema, **args)
            found = []
            given = {k[1].split(":")[0] for k in new["found"] if k[0] == "E-SHAPE-LINES" and k[1].startswith("docs/old/")}
            for rel in sorted(ratchet - given):
                found.append(("COUNTEREXAMPLE", "neither", ("E-SHAPE-LINES", rel, "missing"), ("over its size at the baseline, not refused", "")))
            for side, key in differ(old, new):
                clause = next((text for test, text in ALLOWED if test(key, side) and (key[0] != "E-SHAPE-LINES" or key[1].split(":")[0] in ratchet)), None)
                if clause is None:
                    if unlanded not in controls:
                        controls[unlanded] = twins["new"].play(edits, bump=None, within=False, baseline=baseline,
                                                               schema=schema, always=True, unlanded=unlanded)
                    always = key in controls[unlanded]["found"]
                    clause = "COUNTEREXAMPLE" if always != (side == "new") else "NOT THE UPGRADE"
                message = (new if side == "new" else old)["found"].get(key, [("", "")])[0]
                found.append((clause, side, key, message))
            worded = [(key, old["found"][key][0], new["found"][key][0]) for key in old["found"]
                      if key in new["found"] and old["found"][key] != new["found"][key]]
            rows.append({"place": place, "baseline": baseline, "findings": sum(map(len, old["found"].values())),
                         "differences": found, "worded": worded, "codes": sorted({k[0] for k in old["found"]})})
    for twin in twins.values():
        twin.clone.sh("tessr system engine stop", show=False)
    keep = any(d[0] == "COUNTEREXAMPLE" for r in rows for d in r["differences"])
    if not keep:
        for name in twins:
            shutil.rmtree(w.root / "twins" / f"{seed}-{name}")
    return {"seed": seed, **kind, "edits": names, "rows": rows}


def main() -> int:
    commit, first, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    w = World(commit, f"compare-{first}")
    roles = w.role("release"), w.role("new")
    roles[1].install(str(wheel(commit)))
    begun, bad, compared, findings, codes, allowed, worded = time.monotonic(), 0, 0, 0, set(), {}, {}
    for seed in range(first, first + count):
        try:
            result = judged(commit, seed, w, roles)
        except Exception as exc:
            bad += 1
            print(f"seed {seed}: BROKEN {type(exc).__name__}: {str(exc)[:900]}")
            continue
        wrong = 0
        for row in result["rows"]:
            compared += 1
            findings += row["findings"]
            codes |= set(row["codes"])
            for clause, side, key, (message, following) in row["differences"]:
                if clause == "COUNTEREXAMPLE":
                    wrong += 1
                    print(f"seed {seed} COUNTEREXAMPLE, the bump {row['place']}, "
                          f"{'a baseline at W' if row['baseline'] else 'no baseline'}: {side} alone gives {key[0]} "
                          f"at {key[1]} ({key[2]}): {message}  next: {following}")
                else:
                    allowed.setdefault(clause, []).append((seed, row["place"], side, key))
            for key, old, new in row["worded"]:
                worded.setdefault(key[0], []).append((seed, row["place"], key[1], old, new))
        bad += bool(wrong)
        print(f"seed {seed}: {result['mode']}, {result['sections']}, {', '.join(result['edits'])}: "
              f"{'ok' if not wrong else f'{wrong} counterexamples, kept in {w.root}/twins/{seed}-new'}")
    for clause, items in allowed.items():
        print(f"ALLOWED (x{len(items)}) {clause}; first: seed {items[0][0]}, the bump {items[0][1]}, "
              f"{items[0][2]} alone: {items[0][3]}")
    for code, items in worded.items():
        seed, place, where, old, new = items[0]
        print(f"WORDED OTHERWISE (x{len(items)}) {code}, same code and place; first: seed {seed}, the bump {place}, {where}\n"
              f"    release: {old}\n    new:     {new}")
    w.end()
    print(f"part {first}..{first + count - 1}: {compared} comparisons, {findings} findings of the release, "
          f"{len(codes)} codes ({', '.join(sorted(codes))}), {bad} seeds bad, {time.monotonic() - begun:.0f} s")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
