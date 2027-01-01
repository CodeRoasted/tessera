"""AC-112's `llms.txt` clause: `tessr setup agents` writes `llms.txt` at the repository root from the
declaration, between the instruction block's markers, byte-identically in two clones and unchanged by a second run.
AC-21's and AC-112's global-registry clauses: a declared `[global]` table is named last in the instruction block's
and the `tessera` skill's table and in `llms.txt`, with its mint form in their rules; none is named without one."""

from __future__ import annotations

import json

import pytest
import yaml

from support.world import write_lf
from tessr.registries.agents import BEGIN, END, MAP_SKILL, SKILL_PATH

REGISTRIES = """\
schema = 15

[project]
name = "atlas"

[registries.notes]
prefix = "NOTE"
title = "Design notes"
counter_start = 1

[registries.notes.storage]
kind = "directory"
path = "docs/notes"

[registries.glossary]
prefix = "GLOS"
title = "Glossary"
counter_start = 1

[registries.glossary.storage]
kind = "file"
path = "docs/glossary.md"

[registries.glossary.rows]
on = "table"
column = "Term"
key = "text"
"""


BLOCK = (f"{BEGIN}\n## Tessera registries\n\n"
         "> This repository's numbered documents are managed by Tessera (`tessr`): create an entry with "
         '`tessr mint <registry> "<title>"`, never by hand, and never choose an id. An agent drafts first, '
         "unless the human told it not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft "
         "start` and do what its `next:` line says; only the human validates a draft.\n\n"
         "- [Glossary](docs/glossary.md): prefix `GLOS`, registry `glossary`, file\n"
         "- [Design notes](docs/notes): prefix `NOTE`, registry `notes`, directory\n"
         f"{END}\n")


def clones(world):
    remote = world.seeded_remote(REGISTRIES, {"docs/glossary.md": "| Term | Meaning |\n|---|---|\n"})
    return world.clone(remote, "first"), world.clone(remote, "second")


def agents(world, repo, *answers: str) -> dict[str, bool]:
    """`tessr setup agents --json` with the written `answers` (ADR-26.2.24.4); each file's `changed`."""
    result = world.tessr(repo, "setup", "agents", *answers, "--json")
    assert result.code == 0, result.out + result.err
    return {item["path"]: item["changed"] for item in result.json()["files"]}


def test_ac112_llms_txt_absent_is_created_with_the_project_heading(world):
    first, second = clones(world)
    for repo in (first, second):
        assert agents(world, repo)["llms.txt"] is True
    expected = f"# atlas\n\n{BLOCK}"
    texts = [(repo / "llms.txt").read_text("utf-8") for repo in (first, second)]
    assert texts == [expected, expected], f"expected:\n{expected}\nfirst:\n{texts[0]}\nsecond:\n{texts[1]}"
    agents_md = (first / "AGENTS.md").read_text("utf-8")
    named = [line.split("`")[1] for line in agents_md.splitlines() if line.startswith("| `")]
    listed = [line.split("registry `", 1)[1].split("`")[0] for line in texts[0].splitlines() if line.startswith("- [")]
    assert sorted(named) == listed, f"instruction block names {named}, llms.txt lists {listed}"
    assert agents(world, first)["llms.txt"] is False
    assert (first / "llms.txt").read_text("utf-8") == expected, "a second run changed a byte"


def test_ac112_llms_txt_with_markers_changes_only_between_them(world):
    first, _ = clones(world)
    before = f"# Atlas for agents\n\nRead this first.\n\n{BEGIN}\nstale text\n{END}\n\nKept after the block.\n"
    write_lf(first / "llms.txt", before)
    assert agents(world, first)["llms.txt"] is True
    after = (first / "llms.txt").read_text("utf-8")
    expected = f"# Atlas for agents\n\nRead this first.\n\n{BLOCK}\nKept after the block.\n"
    assert after == expected, f"expected:\n{expected!r}\nfound:\n{after!r}"
    assert agents(world, first)["llms.txt"] is False
    assert (first / "llms.txt").read_text("utf-8") == expected, "a second run changed a byte"


def test_ac112_llms_txt_without_markers_gets_the_block_appended(world):
    first, _ = clones(world)
    before = "# Atlas\n\nHand-written context, no markers.\n"
    write_lf(first / "llms.txt", before)
    assert agents(world, first, "--edit", "llms.txt")["llms.txt"] is True
    after = (first / "llms.txt").read_text("utf-8")
    assert after == before + "\n" + BLOCK, f"expected every earlier byte kept and the block after one blank line:\n{after!r}"
    assert agents(world, first)["llms.txt"] is False
    assert (first / "llms.txt").read_text("utf-8") == before + "\n" + BLOCK, "a second run changed a byte"


GLOBAL_ONE = """
[global]
prefix = "NAME"
title = "Project names"
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""

GLOBAL_THREE = """
[global]
prefix = "NAME"
title = "Project names"
files = ["docs/names.md", "docs/b-names.md", "docs/a-names.md"]

[global.rows]
on = "table"
column = "Name"
aliases = "Aliases"
"""
"""Three declaring files, declared out of path order: the table and `llms.txt` keep the declared order, and two
further files show how `llms.txt` joins them."""

GLOBAL_NO_ALIASES = """
[global]
prefix = "NAME"
title = "Project names"
files = ["docs/names.md"]

[global.rows]
on = "table"
column = "Name"
"""

DECLARING = "| Name | Aliases | Meaning |\n|---|---|---|\n"

RULE_FIRST = '- Create an entry with `tessr mint <registry> "<title>"`, never by hand.\n'
RULES_AFTER = (
    "- Never choose an id yourself: `tessr mint` allocates it and prints it.\n"
    "- Cite an entry by writing its id in plain prose, `<PREFIX>-<n>`, or `<PREFIX>-<n>.<section>` for a section; an "
    "id in backticks, as here, cites nothing.\n"
    "- Before you cite an id, run `tessr brief <id>` and read what it holds.\n"
    "- Run `tessr check` before you commit. When a `tessr` command refuses, do what its `next:` line says. "
    "A line that asks (`if …: …; if …: …`) is a choice: take the route that is true, and ask the human when you cannot "
    "tell.\n"
    "- A document in a registry's folder that is no record of it, such as meeting notes, goes into that registry's "
    "`exclude`, in the same commit: never adopt it to pass the check.\n"
    "- Commit the file `tessr mint` writes (an entry file, or the registry file it adds a row to), on your branch; the "
    "number is already owned.\n"
    "- `tessr status` lists the registries and their counters.\n"
    "- `tessr retire`, `tessr ledger reset` and `tessr ledger purge` end or rewrite what others rely on: run them only "
    "when the human asks, `ledger reset` and `ledger purge` only with `--plan`, and show the plan to the human, who "
    "decides.\n"
    "- Draft, unless the human told you not to: before you mint, adopt, retire, relink or restore anything, run `tessr "
    "status`. If it prints `drafting: off`, run `tessr draft start` and do what its `next:` line says. While you draft, "
    "nothing you run reaches what others share, and `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: "
    "cite it as printed.\n"
    "- While you draft, never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add "
    "`--now`.\n"
    "- When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human. "
    "Never run `tessr draft stop` without `--plan`: that is the validation, and only the human runs it.\n"
    "- Do what every `next:` line says, except one that names `tessr draft stop --digest`: that line is for the human.\n"
    "- When `tessr` asks to start the numbers of a registry, or refuses because nobody has, stop and ask the human: only "
    "the owner of these numbers answers.\n"
    '- Before you write `candidates = "numbered"` or a line of `registries.<key>.reused`, or run `tessr relink`, ask the '
    "human, even where a `next:` line prints it: each says for good whose a number is.\n")
"""ADR-26.2.12's rules after the first, in order: the Global registry's rule, when declared, stands between."""
INTRO = "This repository's numbered documents are managed by Tessera (`tessr`).\n\n"
TABLE_HEAD = "| Registry | Prefix | Title | Storage |\n|---|---|---|---|\n"
TABLE_ROWS = ("| `glossary` | `GLOS` | Glossary | `docs/glossary.md` |\n"
              "| `notes` | `NOTE` | Design notes | `docs/notes` |\n")
SKILL_BODY = (
    "# Tessera: create, cite and check\n"
    "\n"
    "## Create\n"
    '- `tessr mint <registry> "<title>"` prints the new id and the file it wrote: write the document there, then '
    "commit that file on your branch.\n"
    "\n"
    "## Cite\n"
    "- Write the id in plain prose: `<PREFIX>-<n>` for an entry, `<PREFIX>-<n>.<section>` for a section, the section "
    "as `tessr brief <PREFIX>-<n>` lists it.\n"
    "- An id in backticks or in a code block is an example: it cites nothing, and `tessr check` does not judge it.\n"
    "- Before you cite, run `tessr brief <id>`. A `did you mean:` line lists candidates, never the answer: brief the "
    "one you mean.\n"
    "\n"
    "## Check and repair\n"
    "- `tessr check` judges your working tree; `tessr check --tree staged` judges what your commit holds, as the "
    "commit hook does.\n"
    "- Every finding ends with a `next:` line: do what it says, and where it asks, take the route that is true. "
    "`tessr fix --plan` shows every finding that has exactly one repair, and `tessr fix` writes them.\n"
    "\n"
    "## Draft\n"
    "- Before you mint, adopt, retire, relink or restore anything, make sure you draft, unless the human told you not "
    "to: `tessr status` prints `drafting: on`. If it prints `drafting: off`, run `tessr draft start` and do what its "
    "`next:` line says.\n"
    "- While you draft, `tessr mint` prints a provisional id, `<PREFIX>-draft-<clone>-<k>`: cite it as printed. The "
    "validation gives it its number and rewrites every citation of it.\n"
    "- Never edit `.tessera/moves` by hand, never switch branch to get a final number, and never add `--now`.\n"
    "- When your work is done, push the branch, run `tessr draft stop --plan` and report what it prints to the human.\n"
    "\n"
    "## Ask the human first\n"
    "- `tessr retire <id>` ends an entry, and its number is never given to another. Only `tessr ledger restore` "
    "returns it: drafted like a retirement, or at once with `--now`, a red button.\n"
    "- `tessr ledger reset` rewrites a declared registry's ledger, and `tessr ledger purge` deletes the ledger "
    "of a registry no longer declared: only with `--plan`, and the human decides.\n"
    "- `tessr draft stop` without `--plan` validates a draft and shares it: only the human runs it. A `next:` line "
    "that names `tessr draft stop --digest` is the one `next:` you do not follow.\n"
    "- Never delete or rename an entry's file to remove or renumber it.\n")
"""ADR-26.2.12's body of the `tessera` skill, verbatim."""


def skill_head(titles: str) -> str:
    return ("---\n"
            "name: tessera\n"
            "license: MIT-0\n"
            f"description: \"Create, cite and check this repository's numbered documents ({titles}) through tessr. "
            "Use whenever a new entry is needed, before citing an id, and when a tessr command refuses.\"\n"
            "---\n"
            "\n")


LLMS_HEAD = (f"{BEGIN}\n## Tessera registries\n\n"
             "> This repository's numbered documents are managed by Tessera (`tessr`): create an entry with "
             '`tessr mint <registry> "<title>"`, never by hand, and never choose an id. An agent drafts first, '
             "unless the human told it not to: run `tessr status`, and if it prints `drafting: off`, run `tessr draft "
             "start` and do what its `next:` line says; only the human validates a draft.\n\n"
             "- [Glossary](docs/glossary.md): prefix `GLOS`, registry `glossary`, file\n"
             "- [Design notes](docs/notes): prefix `NOTE`, registry `notes`, directory\n")

MINT_ALIASES = 'tessr mint global "<name>" [--alias <name>]…'
MINT_BARE = 'tessr mint global "<name>"'

GLOBAL_CASES = {
    "one-file-aliases": (
        GLOBAL_ONE,
        f"- Declare a name with `{MINT_ALIASES}`: it binds every name it is given to the next `NAME` number and writes "
        "their one row into `docs/names.md`.\n",
        "| `global` | `NAME` | Project names | `docs/names.md` |\n",
        f"- [Project names](docs/names.md): prefix `NAME`, registry `global`, global; declare a name with "
        f"`{MINT_ALIASES}`\n"),
    "three-files": (
        GLOBAL_THREE,
        f"- Declare a name with `{MINT_ALIASES}`: it binds every name it is given to the next `NAME` number and writes "
        "their one row into `docs/names.md`.\n",
        "| `global` | `NAME` | Project names | `docs/names.md`, `docs/b-names.md`, `docs/a-names.md` |\n",
        "- [Project names](docs/names.md): prefix `NAME`, registry `global`, global, also declared in "
        "[docs/b-names.md](docs/b-names.md), [docs/a-names.md](docs/a-names.md); declare a name with "
        f"`{MINT_ALIASES}`\n"),
    "no-aliases-column": (
        GLOBAL_NO_ALIASES,
        f"- Declare a name with `{MINT_BARE}`: it binds every name it is given to the next `NAME` number and writes "
        "their one row into `docs/names.md`.\n",
        "| `global` | `NAME` | Project names | `docs/names.md` |\n",
        f"- [Project names](docs/names.md): prefix `NAME`, registry `global`, global; declare a name with "
        f"`{MINT_BARE}`\n"),
    "no-global": ("", "", "", ""),
}
"""Per case: the `[global]` table appended to the registries, then the rule line, the table's last row and the
`llms.txt` line it must give, each empty when no global registry is declared."""


@pytest.mark.parametrize("case", sorted(GLOBAL_CASES))
def test_ac21_ac112_global_registry_named_last_with_its_mint_form(world, case):
    table, declare, row, line = GLOBAL_CASES[case]
    files = {"docs/glossary.md": "| Term | Meaning |\n|---|---|\n",
             **{f"docs/{name}": DECLARING for name in ("names.md", "b-names.md", "a-names.md") if name in table}}
    repo = world.clone(world.seeded_remote(REGISTRIES + table, files), "clone")
    written = agents(world, repo)
    assert written["AGENTS.md"] is True and written[SKILL_PATH] is True and written["llms.txt"] is True, written
    rules = INTRO + RULE_FIRST + declare + RULES_AFTER + "\n" + TABLE_HEAD + TABLE_ROWS + row
    titles = "Glossary, Design notes" + (", Project names" if table else "")
    section = (f"\n## Declare a name\n{declare}- `tessr mint global \"<name>\" --plan` lists every line the name would "
               "cite: read it before you declare the name.\n") if table else ""
    expected = {"AGENTS.md": f"{BEGIN}\n## Tessera registries\n\n{rules}{END}\n",
                SKILL_PATH: skill_head(titles) + SKILL_BODY + section + "\n" + TABLE_HEAD + TABLE_ROWS + row,
                "llms.txt": f"# atlas\n\n{LLMS_HEAD}{line}{END}\n"}
    found = {path: (repo / path).read_text("utf-8") for path in expected}
    for path, text in expected.items():
        assert found[path] == text, f"{case}, {path}:\nexpected:\n{text}\nfound:\n{found[path]}"
    assert agents(world, repo) == dict.fromkeys(written, False), "a second run changed a byte"


EARLIER_BEGIN = "<!-- tessera:begin (generated by tessr init --agents; edits inside are replaced) -->"
"""The line an earlier build opened its block with (AC-291), quoting a command that no longer exists."""


@pytest.mark.parametrize("name", ["AGENTS.md", "CLAUDE.md", "llms.txt"])
def test_ac291_a_block_an_earlier_build_wrote_is_replaced_never_duplicated(world, name):
    """The block opens with a line that names no command; a block an earlier build opened with its own line is found
    by the part both share, `<!-- tessera:begin`, and replaced, so the file then holds one block."""
    first, _ = clones(world)
    assert BEGIN == "<!-- tessera:begin (generated by tessr; edits inside are replaced) -->", BEGIN
    write_lf(first / name, f"# Atlas\n\n{EARLIER_BEGIN}\nstale text\n{END}\n\nKept after the block.\n")
    assert agents(world, first)[name] is True
    text = (first / name).read_text("utf-8")
    assert text.count("<!-- tessera:begin") == 1 and EARLIER_BEGIN not in text and "stale text" not in text, text
    assert text.startswith(f"# Atlas\n\n{BEGIN}\n") and text.endswith(f"{END}\n\nKept after the block.\n"), text


DECISIONS = """\
schema = 15

[project]
name = "atlas"

[registries.design-notes]
prefix = "DN"
title = "Design notes"
counter_start = 1

[registries.design-notes.storage]
kind = "directory"
path = "docs/design-notes"

[registries.adr]
prefix = "ADR"
title = "Architecture decision records"
counter_start = 1

[registries.adr.storage]
kind = "directory"
path = "docs/adr"
"""

LEXICON = """
[global]
key = "lexicon"
prefix = "TERM"
title = "Names"
files = ["docs/lexicon.md"]

[global.rows]
on = "table"
column = "Name"
"""


def description(repo) -> str:
    front = (repo / SKILL_PATH).read_text("utf-8").split("---\n")[1]
    return next(line for line in front.splitlines() if line.startswith("description: "))


def test_ac297_the_block_teaches_the_decisions_rules_and_the_skill_is_the_how_to(world):
    """The block holds the rules of ADR-26.2.12 and ADR-34.2.11.8 in order between the intro line and the table; the skill's
    description names the declared registries' titles in key order, its body is the decided how-to and repeats no
    rule of the block; `tessr check` then exits 0: nothing either file holds cites an id."""
    repo = world.clone(world.seeded_remote(DECISIONS), "decisions")
    agents(world, repo)
    rows = ("| `adr` | `ADR` | Architecture decision records | `docs/adr` |\n"
            "| `design-notes` | `DN` | Design notes | `docs/design-notes` |\n")
    rules = RULE_FIRST + RULES_AFTER
    block = (repo / "AGENTS.md").read_text("utf-8")
    assert block == f"{BEGIN}\n## Tessera registries\n\n{INTRO}{rules}\n{TABLE_HEAD}{rows}{END}\n", block
    assert len(rules.splitlines()) == 15, rules
    assert description(repo) == (
        "description: \"Create, cite and check this repository's numbered documents (Architecture decision records, "
        "Design notes) through tessr. Use whenever a new entry is needed, before citing an id, and when a tessr "
        "command refuses.\""), description(repo)
    skill = (repo / SKILL_PATH).read_text("utf-8")
    body = skill.split("---\n", 2)[2]
    assert body == "\n" + SKILL_BODY + "\n" + TABLE_HEAD + rows, body
    repeated = set(SKILL_BODY.splitlines()) & set(rules.splitlines())
    assert not repeated, f"the skill's body repeats the block's rules: {repeated}"
    assert world.tessr(repo, "setup", "converge").code == 0
    checked = world.tessr(repo, "check")
    assert checked.code == 0, checked.out + checked.err


def test_ac297_a_global_registry_closes_the_description_and_gets_its_section(world):
    files = {"docs/lexicon.md": "| Name | Meaning |\n|---|---|\n"}
    repo = world.clone(world.seeded_remote(DECISIONS + LEXICON, files), "lexicon")
    agents(world, repo)
    assert description(repo).startswith(
        "description: \"Create, cite and check this repository's numbered documents (Architecture decision records, "
        "Design notes, Names) through tessr."), description(repo)
    declare = ('- Declare a name with `tessr mint lexicon "<name>"`: it binds every name it is given to the next '
               "`TERM` number and writes their one row into `docs/lexicon.md`.\n")
    block = (repo / "AGENTS.md").read_text("utf-8")
    assert f"{INTRO}{RULE_FIRST}{declare}{RULES_AFTER}" in block, block
    skill = (repo / SKILL_PATH).read_text("utf-8")
    section = ('\n## Declare a name\n' + declare + '- `tessr mint lexicon "<name>" --plan` lists every line the name '
               "would cite: read it before you declare the name.\n\n")
    assert SKILL_BODY + section + TABLE_HEAD in skill, skill
    assert world.tessr(repo, "setup", "converge").code == 0
    checked = world.tessr(repo, "check")
    assert checked.code == 0, checked.out + checked.err


def test_ac297_sixty_registries_cut_the_description_at_1024_characters(world):
    """Sixty registries titled in 30 characters each: the description line stops at the last title that fits and
    ends `, …)`, at most 1 024 characters."""
    declared = "".join(
        f'\n[registries.r{index:02d}]\nprefix = "R{index:02d}"\ntitle = "Registry title number {index:02d} of 60"\n'
        f'counter_start = 1\n\n[registries.r{index:02d}.storage]\nkind = "directory"\npath = "docs/r{index:02d}"\n'
        for index in range(60))
    assert len("Registry title number 00 of 60") == 30
    repo = world.clone(world.seeded_remote(DECISIONS.split("\n[registries.design-notes]")[0] + declared), "sixty")
    agents(world, repo)
    line = description(repo)
    listed = line.split("numbered documents (", 1)[1].split(") through tessr.", 1)[0].split(", ")
    assert len(line) <= 1024 and listed[-1] == "…" and ", …) through tessr." in line, line
    fits = line.replace(", …)", ", Registry title number 99 of 60, …)")
    assert len(fits) > 1024, f"one more title would have fit: {len(fits)} characters"
    assert listed[:-1] == [f"Registry title number {index:02d} of 60" for index in range(len(listed) - 1)], listed


AWKWARD = 'Notes: drafts #1, the "quoted" one \\ and a backslash'
"""A title a plain YAML scalar cannot hold: `: ` would open a mapping, ` #` a comment, and a quote and a backslash
need escaping inside a quoted scalar."""


def test_ac297_the_skill_front_matter_parses_as_yaml_whatever_the_titles(world):
    """The description is a double-quoted YAML scalar: parsed by a YAML parser, the front matter holds the skill's
    name, licence and a description naming every title, `AWKWARD` byte for byte."""
    awkward = DECISIONS.replace('title = "Design notes"', "title = " + json.dumps(AWKWARD))
    repo = world.clone(world.seeded_remote(awkward), "awkward")
    agents(world, repo)
    front = (repo / SKILL_PATH).read_text("utf-8").split("---\n")[1]
    parsed = yaml.safe_load(front)
    assert parsed == {
        "name": "tessera", "license": "MIT-0",
        "description": "Create, cite and check this repository's numbered documents (Architecture decision records, "
                       f"{AWKWARD}) through tessr. Use whenever a new entry is needed, before citing an id, and when a "
                       "tessr command refuses."}, f"front matter:\n{front}\nparsed: {parsed!r}"


def test_the_mapping_skill_calls_a_key_permanent_and_a_prefix_taken_for_good() -> None:
    """ADR-26.2.19: the text `tessr setup agents` writes into a user's repository says of a prefix what the refusals
    say, taken for good, and never that it is permanent: a prefix can be changed."""
    assert "the key is permanent and the prefix is taken for good once the registry's ledger exists" in MAP_SKILL
    assert "both are permanent" not in MAP_SKILL


def test_the_lookup_skill_and_the_doors_brief_ask_for_the_short_brief_first():
    """An agent reads the bounded, short answer first. The plugin's lookup skill names the short brief, by
    the door's `brief` tool with `short` or by `tessr brief --short`, before any long brief, and names the door as the
    bounded way to read the rest; the door's `brief` tool and its instructions say to ask for the short brief first."""
    from tessr.doors.mcp import INSTRUCTIONS, TOOLS
    from tessr.registries.agents import PLUGIN_SKILL

    first = PLUGIN_SKILL.index("Ask for the short brief first")
    assert "`tessr brief <name or address> --short`" in PLUGIN_SKILL[first:], PLUGIN_SKILL
    unbounded = PLUGIN_SKILL.index("`tessr brief` in a shell prints the long brief whole")
    assert first < unbounded, "the skill names the unbounded long brief before the short one"
    assert "MCP door, which bounds every answer" in PLUGIN_SKILL, PLUGIN_SKILL
    [brief] = [tool for tool in TOOLS if tool["name"] == "brief"]
    first_asked = "The short brief (short true) is a map, not the answer: the outline of a document, or what a row " \
                  "cites, each with its path and lines. Ask for it first, then read the lines"
    assert first_asked in brief["description"], brief["description"]
    assert first_asked in INSTRUCTIONS, INSTRUCTIONS


# -- AC-291: the plugin's files, committed as this build writes them, its version without the local segment ---------

@pytest.mark.reads_repository
def test_ac291_the_committed_plugin_files_are_what_setup_agents_writes_at_the_commit_under_test():
    """Each file `tessr setup agents` writes under `.claude/plugins/tessera/` is committed at HEAD byte for byte as
    this build writes it: a manifest left behind by a version bump is red here, not after a release."""
    from support.world import REPO, run_bounded
    from tessr.registries.agents import PLUGIN_DIR, PLUGIN_HOOKS, PLUGIN_HOOKS_PATH, PLUGIN_MANIFEST_PATH, \
        PLUGIN_SKILL, PLUGIN_SKILL_PATH, plugin_manifest
    written = {PLUGIN_MANIFEST_PATH: plugin_manifest(), PLUGIN_SKILL_PATH: PLUGIN_SKILL, PLUGIN_HOOKS_PATH: PLUGIN_HOOKS}
    assert all(path.startswith(f"{PLUGIN_DIR}/") for path in written), sorted(written)
    for path, text in written.items():
        shown = run_bounded(["git", "show", f"HEAD:{path}"], cwd=REPO, capture_output=True)
        assert shown.returncode == 0, f"HEAD holds no {path}: {shown.stderr.decode('utf-8', 'replace')}"
        assert shown.stdout == text.encode("utf-8"), \
            f"{path} at HEAD is not what tessr setup agents writes; run it and commit:\n" \
            f"committed {shown.stdout.decode('utf-8', 'replace')!r}\nwritten   {text!r}"


@pytest.mark.parametrize("stated", ["0.1.0.dev1+unreleased", "0.1.0.dev1+desk.2"])
def test_ac291_the_manifest_states_the_version_without_its_local_segment(monkeypatch, stated):
    """A build stating `V+…` writes the manifest a build stating `V` writes, whose `version` is `V`."""
    from tessr.registries import agents
    monkeypatch.setattr(agents, "product_version", lambda: "0.1.0.dev1")
    released = agents.plugin_manifest()
    monkeypatch.setattr(agents, "product_version", lambda: stated)
    local = agents.plugin_manifest()
    assert json.loads(released)["version"] == "0.1.0.dev1", released
    assert local == released, f"stating {stated}:\n{local}\nstating 0.1.0.dev1:\n{released}"
