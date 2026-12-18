"""AC-571's merge fixture, which the merge's criteria share (AC-571 to AC-575): the scoped fixture citing `lib`'s
`DEC-1` and `DEC-2`, exported and signed, with the files of `lib` at the tip it fetched and after a later commit, of a
namesake made from `lib`'s files in a new history, and of a third repository `team`, each signed by its team's key.

Each file is written by `tessr kb export` from a repository the sandbox builds, with the `tessr` of this tree, and
signed by `ssh-keygen -Y sign`, as its publisher signs it. A token of a scope this repository does not declare is spelled
with `foreign` (support/kbrepos.py)."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from support.kbimport import Key, key, manifest_of
from support.kbrepos import (ADR_1_MOVED, ADR_2, CONFIG, KEPT, LEXICON, LIB, LIB_DECLARED, LINE, Sandbox, foreign,
                             lib_repository, variant, view_fixture)

APP_VIEW = f'schema = 1\n[views.app]\ninclude = ["*"]\nopen = ["{LIB}"]\n'
"""The view fixture's view: everything, the scope `lib` open."""
LIB_URL = "https://example.invalid/acme/lib"
"""The repository URL `lib`'s view declares."""
LIB_VIEW = f'schema = 1\n[views.all]\ninclude = ["*"]\nhistory = true\nrepository = "{LIB_URL}"\n'
ALL_VIEW = 'schema = 1\n[views.all]\ninclude = ["*"]\n'
DEC_1 = "docs/dec/DEC-1.md"
DEC_2 = "docs/dec/DEC-2.md"
DEC_4 = "docs/dec/DEC-4.md"
DEC_5 = "docs/dec/DEC-5.md"
DEC_5_TEXT = "# DEC-5 — Gone rule\n\nIt held for one release, and its file is gone.\n"
"""`lib`'s `DEC-5`, retired, then its file removed, so `lib`'s tip holds no document of it."""
DEC_1_TEXT = ("# DEC-1 — Shared rule\n\nIt stands beside DEC-2.\n\n## 1. Scope\n\nIt holds for every part.\n\n"
              + "".join(f"Clause {number:02d} keeps the shared rule whole for each part that reads it.\n"
                        for number in range(1, 161)))
"""`lib`'s `DEC-1`, with the section `DEC-1.1-scope` that `app-section` cites, and 160 clauses, about 10 KB, so its
brief is cut at 8 192 bytes, and at the size measured there, more than the smallest `max_bytes` (AC-574)."""
DEC_2_TEXT = "# DEC-2 — Other rule\n\nThe other rule holds for every part.\n"
DEC_2_LATER = "# DEC-2 — Other rule\n\nThe other rule holds for most parts.\n"
TEAM_GLOBAL = """
[global]
key = "lexicon"
prefix = "WORD"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
"""`team`'s Global registry, declared as the view fixture's is, so both parts declare the key `lexicon`, the prefix
`WORD` and the name `Ledger` (AC-578)."""
CARRIES = '\n[[registries.tasks.shape.fields]]\nname = "Carries"\ncites = ["adr"]\nrequired = false\n'
"""A field of the view fixture's `tasks` that cites `adr`, which `JOB-1` writes (`CARRIED`): a `where` value has an
Address to cite (ADR-30.2.6)."""
CARRIED = ("It carries out ADR-1.\n", "It carries out ADR-1.\n\n**Carries:** ADR-1\n")
"""`JOB-1`'s edit in the merge fixture: its `Carries` field, citing `ADR-1`."""
CITES = f"the Ledger keeps the Vault.\nIt follows {foreign(LIB, 'DEC-1')} and {foreign(LIB, 'DEC-2')}.\n"
"""`ADR-1`'s line in the merge fixture: `lib`'s `DEC-9` taken out of the scoped fixture's, `DEC-2` cited in its place."""


@dataclass
class MergeFixture:
    """The merge fixture's sandbox, its keys, its signed files by name (`merge_fixture`), each a `<name>.kb.zip` in `out`
    beside its signature, the commit each was exported at, `view`, the clone of the view fixture `app` exports, and
    `app`, a second clone of it that fetched `lib` at the tip `app` was exported against and never fetches again."""

    box: Sandbox
    out: Path
    view: Path
    keys: dict[str, Key] = field(default_factory=dict)
    files: dict[str, Path] = field(default_factory=dict)
    commits: dict[str, str] = field(default_factory=dict)
    app: Path | None = None
    lib_at_export: Path | None = None
    """A mirror of `lib`'s remote as `lib.kb.zip` was exported, its ledgers included, to clone `lib` at that tip."""

    def export(self, clone: Path, name: str, policy: str, view: str, signer: str, tree: str = "HEAD") -> Path:
        """`clone` exported under `policy`'s `view` at `tree` as `<name>.kb.zip`, signed by `signer`'s key."""
        policy_file = self.out / f"{name}.views.toml"
        self.box.write(policy_file, policy)
        file = self.out / f"{name}.kb.zip"
        self.box.tessr(clone, "kb", "export", view, "--policy", str(policy_file), "--tree", tree, "--out", str(file))
        self.keys[signer].sign(manifest_of(file))
        self.files[name] = file
        return file

    def trust(self, extra: str = "") -> str:
        """The trust file pinning `app-key` as team `app` and `lib-key` as team `lib`, then `extra`."""
        return (f'schema = 1\n{extra}\n[teams.app]\nkey = "{self.keys["app"].line}"\n'
                f'[teams.lib]\nkey = "{self.keys["lib"].line}"\n')

    def folder(self, directory: Path, names: tuple[str, ...], trust: str | None = None) -> Path:
        """A knowledge folder at `directory` holding the files `names`, each with its signature, and a trust file."""
        directory.mkdir(parents=True)
        for name in names:
            file = self.files[name]
            shutil.copy(file, directory / file.name)
            signature = manifest_of(file).with_name(manifest_of(file).name + ".sig")
            shutil.copy(signature, directory / signature.name)
        (directory / "trust.toml").write_bytes((trust if trust is not None else self.trust()).encode("utf-8"))
        return directory


def merge_fixture(root: Path) -> MergeFixture:
    """AC-571's merge fixture, built under `root`, and the files its criteria derive from it:

    - `app`, the view fixture under `app`, citing `lib`'s `DEC-1` twice and `DEC-2` once, its `JOB-1` citing `ADR-1` in
      the field `Carries`, and the clone `app` made then; `app-chain`, a commit of it
      also citing `lib`'s retired `DEC-3`, whose successor is `DEC-4`; `app-broken`, a commit of it also citing
      `lib`'s `DEC-99`, which `lib` never allocated, exported under `foreign_broken = "mark"`; `app-section`, a commit
      of it also citing `lib`'s section `DEC-1.1-scope`;
    - `lib`, at the tip the view fixture fetched, its remote mirrored then (`lib_at_export`); `lib-withheld`, the same commit under a view excluding `DEC-1`;
    - `lib-later`, after a commit that rewrites one sentence of `DEC-2` and renames `DEC-4`, leaving `DEC-1` and
      `DEC-3` unchanged; `lib-other`, that commit under another view; `lib-cut`, under a view that redacts the
      Citation of `DEC-2` inside `DEC-1`; `lib-retired`, after `DEC-1` is retired, its text unchanged; `lib-gone`,
      after `DEC-5` "Gone rule" is minted, retired with `DEC-2` as its successor and its file removed, and `app-gone`,
      a commit of the view fixture, fetched again at that tip, also citing `lib`'s `DEC-5`;
    - `twin`, a namesake made from `lib`'s files in a new history, of scope `lib`, signed by `lib-key`; `twin-url`,
      the same declaring the repository URL `lib`'s view declares;
    - `team`, a third repository of scope `team` whose `adr` holds `ADR-1` "Team decision" and whose Global registry
      declares `Ledger`, as the view fixture's does, and declares no `JOB`, signed by `app-key`; `team-withheld`, a later
      commit that mints `ADR-2` "Team record", under a view excluding `ADR-1`: a view shows a Registry only through a
      node it shows, so `adr` stays declared; `team-no-adr`, `team`'s commit under a view excluding the Registry `adr`."""
    box = Sandbox(root / "sandbox")
    clone = view_fixture(box, "scoped")
    made = MergeFixture(box, root / "files", clone)
    made.out.mkdir(parents=True)
    made.keys = {"app": key(root / "keys", "app-key"), "lib": key(root / "keys", "lib-key")}
    remote = lib_repository(box)
    lib = box.root / "lib-clone"
    for title in ("Other rule", "Old rule", "New rule"):
        box.tessr(lib, "mint", "dec", title)
    assert (lib / DEC_2).is_file(), f"lib's DEC-2 is not at {DEC_2}"
    box.write(lib / DEC_1, DEC_1_TEXT)
    box.write(lib / DEC_2, DEC_2_TEXT)
    made.commits["lib"] = box.commit_all(lib, "lib: another rule, and an old one replaced")
    box.push(lib)
    box.tessr(lib, "retire", "--now", "DEC-3", "--by", "DEC-4", "--reason", "replaced by the new rule")
    config = clone / CONFIG
    box.write(config, config.read_text("utf-8") + f'\n[scopes.{LIB}]\nurl = "{remote.as_posix()}"\n' + CARRIES)
    tasks = clone / "docs/tasks.md"
    box.write(tasks, tasks.read_text("utf-8").replace(*CARRIED, 1))
    box.commit_all(clone, "the view cites lib")
    box.push(clone)
    box.tessr(clone, "system", "fetch")
    for path, (old, new) in {ADR_1_MOVED: (LINE, CITES), ADR_2: KEPT}.items():
        text = (clone / path).read_text("utf-8")
        assert old in text, f"{path} holds no {old!r}"
        box.write(clone / path, text.replace(old, new, 1))
    made.commits["app"] = box.commit_all(clone, "the view cites lib's DEC-1 and DEC-2")
    box.push(clone)
    made.export(clone, "app", APP_VIEW, "app", "app")
    made.app = box.clone(box.root / "scoped.git", "app")
    box.tessr(made.app, "system", "fetch")
    for name, cited, policy in (("app-chain", "DEC-3", APP_VIEW),
                                ("app-broken", "DEC-99", APP_VIEW + 'foreign_broken = "mark"\n'),
                                ("app-section", "DEC-1.1-scope", APP_VIEW)):
        commit = variant(box, clone, name, {ADR_2: (KEPT[1], KEPT[1] + f"It also names {foreign(LIB, cited)}.\n")},
                         f"the view cites lib's {cited}")
        made.commits[name] = commit
        made.export(clone, name, policy, "app", "app", commit)
    made.export(lib, "lib", LIB_VIEW, "all", "lib")
    made.lib_at_export = box.root / "lib-at-export.git"
    box.git(box.root, "clone", "-q", "--mirror", str(remote), str(made.lib_at_export))
    made.export(lib, "lib-withheld", LIB_VIEW.replace('include = ["*"]', 'include = ["dec"]\nexclude = ["DEC-1"]'),
                "all", "lib")
    box.write(lib / DEC_2, DEC_2_LATER)
    box.write(lib / DEC_4, (lib / DEC_4).read_text("utf-8").replace(" — New rule", " — Newer rule"))
    made.commits["lib-later"] = box.commit_all(lib, "lib: one sentence of DEC-2 rewritten, DEC-4 renamed")
    box.push(lib)
    made.export(lib, "lib-later", LIB_VIEW, "all", "lib")
    made.export(lib, "lib-other", LIB_VIEW.replace("[views.all]", "[views.other]"), "other", "lib")
    made.export(lib, "lib-cut", LIB_VIEW.replace('include = ["*"]', 'include = ["*"]\nexclude = ["DEC-2"]\n'
                                                 'dangling = "redact"'), "all", "lib")
    twin = box.initialised(box.bare(f"twin/{LIB}.git"), "twin-clone")
    box.tessr(twin, "system", "identity")
    box.write(twin / CONFIG, (twin / CONFIG).read_text("utf-8") + LIB_DECLARED)
    box.commit_all(twin, "twin declares dec")
    box.push(twin)
    box.tessr(twin, "setup", "converge")
    for title in ("Shared rule", "Other rule"):
        box.tessr(twin, "mint", "dec", title)
    for path in (DEC_1, DEC_2):
        box.write(twin / path, (lib / path).read_text("utf-8"))
    made.commits["twin"] = box.commit_all(twin, "twin: lib's rules, as a template holds them")
    box.push(twin)
    made.export(twin, "twin", ALL_VIEW, "all", "lib")
    made.export(twin, "twin-url", LIB_VIEW, "all", "lib")
    box.tessr(lib, "retire", "--now", "DEC-1", "--by", "DEC-2", "--reason", "folded into the other rule")
    made.export(lib, "lib-retired", LIB_VIEW, "all", "lib")
    box.tessr(lib, "mint", "dec", "Gone rule")
    box.write(lib / DEC_5, DEC_5_TEXT)
    box.commit_all(lib, "lib: a rule that will go")
    box.push(lib)
    box.tessr(lib, "retire", "--now", "DEC-5", "--by", "DEC-2", "--reason", "it went")
    box.git(lib, "rm", "-q", DEC_5)
    made.commits["lib-gone"] = box.commit_all(lib, "lib: DEC-5's file removed")
    box.push(lib)
    made.export(lib, "lib-gone", LIB_VIEW, "all", "lib")
    box.tessr(clone, "system", "fetch")
    made.commits["app-gone"] = variant(box, clone, "app-gone", {
        ADR_2: (KEPT[1], KEPT[1] + f"It also names {foreign(LIB, 'DEC-5')}.\n")}, "the view cites lib's DEC-5")
    made.export(clone, "app-gone", APP_VIEW, "app", "app", made.commits["app-gone"])
    team = box.initialised(box.bare("team.git"), "team-clone")
    box.tessr(team, "system", "identity")
    box.write(team / CONFIG, (team / CONFIG).read_text("utf-8") + TEAM_GLOBAL)
    box.write(team / "docs/lexicon.md", LEXICON)
    box.commit_all(team, "team declares its names")
    box.push(team)
    box.tessr(team, "setup", "converge")
    box.tessr(team, "mint", "adr", "Team decision")
    box.tessr(team, "mint", "lexicon", "Ledger")
    made.commits["team"] = box.commit_all(team, "team: a decision and a name")
    box.push(team)
    made.export(team, "team", ALL_VIEW, "all", "app")
    made.export(team, "team-no-adr", ALL_VIEW + 'exclude = ["adr"]\n', "all", "app")
    box.tessr(team, "mint", "adr", "Team record")
    made.commits["team-withheld"] = box.commit_all(team, "team: a second decision")
    box.push(team)
    made.export(team, "team-withheld", ALL_VIEW + 'exclude = ["ADR-1"]\n', "all", "app")
    return made
