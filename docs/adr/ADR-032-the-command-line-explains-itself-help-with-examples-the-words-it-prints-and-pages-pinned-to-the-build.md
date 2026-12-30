# ADR-32 — The command line explains itself: help with examples, the words it prints, and pages pinned to the build

Built: the design of RUL-167.6, "the command line explains itself". Built on 2026-11-18: `check`'s
summary and filters (section 2.10), the configuration said where a user meets it, for a Registry key (section 2.11),
`tessr setup declare <file> --global` (section 2.12), the arms and the witnesses by label and word, and `ledger
purge`'s "no longer declared" (section 2.8), and the operand of `tessr mint -h` (section 2.2). The rest, the help's
examples and its `see:` line, the examples Registry and its replay, and `tessr explain`, is built on 2026-11-20. Its
three open questions are decided
by RUL-169: the examples the help prints are read from the installed package (RUL-169.4), the help writes `examples:`
and `see:` in lowercase (RUL-169.5), and the Global registry is declared with `tessr setup declare <file> --global`
(RUL-169.6). The other rules of RUL-167 (every `next:` runs, a plan is inert, a held file is asked for) and RUL-168's
four outcomes are decided apart; this record names where it meets them. Section 2.5, the User cases, with its part
of section 2.7 (RUL-181), is built on 2026-11-28: the cases ship in the package, and `tessr explain` prints them.
Section 2.6's release train is built on 2026-12-16: the local version every other commit states, the gate on the
default branch, and the release check of a tagged commit; the release workflow publishes the package.

## 1. Context

A newcomer given the binary and no guide learned `tessr` from its help and its refusals (RUL-167). It reported about
thirty words the output uses and never defines: stamp, coordinate, digest, ledger head, epoch, floor, the witnesses W1
to W5, durable, bound, pending, unbound, removed, released, retired against withdrawn, grandfathered, drafting,
"judge it as it stands", record against exclude, form, label, shape, door, the global registry against the title
"Names", the checks C2 to C6, `E-CITE-IDENTITY` and `E-CITE-HISTORY`, "land", outside-policy and coverage; and help
texts that cite UG-5.1 and UG-6.4, a guide the user may not have. Its first suggestions: say up front that the
configuration is read from the default branch; a `tessr explain <term|code>`; a `check` summed up by code and by
folder, with filters; a real way to set up `[global]`; a help that names the Global registry's key.

What the build held on 2026-11-18:

- **The help** is rendered from the command table of `src/tessr/doors/cli.py`: a one-line description for every
  command, a paragraph for `system engine`, `system mcp` and `system lsp` alone, and no example. Two of those
  paragraphs name UG-5.1 and UG-6.4.
- **The error codes**: `src/tessr/foundation/errors.py` maps 148 codes to their exit; what each means is written only
  in UG-20.1 and UG-20.3, in the guide.
- **The words**: the Lexicon, `docs/lexicon.md`, declares 54 active names of Tessera's Global registry. `tessr brief
  <name>` reads the Global registry of the repository it runs in, so in a user's repository it defines the user's
  words, never the words `tessr` prints. `tessr brief E-CITE-IDENTITY` is refused `E-BRIEF-TERM`, its `next:` `tessr
  mint lexicon "E-CITE-IDENTITY"`: it offers to declare an error code as a name of the user's project. Many of the
  Lexicon's meanings cite a section of the guide by its Address.
- **`check`** prints every finding, then its notices and its stamp; nothing sums them up. With hundreds of findings,
  the verdict line has scrolled away, and nothing at the bottom says where they are.
- **The configuration's source** is said on the `configuration:` line that ends the output of the commands that read
  it, `default branch at <commit>; your working tree differs (.tessera/registries.toml), read once on origin/main`,
  and nowhere a newcomer reads first.
- **`[global]`** is written by hand from UG-12.1; `E-MINT-REGISTRY`'s `next:` says `declare [global] in
  .tessera/registries.toml on the default branch`.
- **The version** is `0.1.0`, written once in `pyproject.toml` (ADR-3.2); no tag exists, and the repository is
  private.

The direction (RUL-167): a command line in the manner of kubectl, a proper explanation in the help, and a
link to examples held in a Registry of Tessera's own repository, which an agent can fetch once the repository is
public.

## 2. Decision

### 2.1. What the binary ships, each text with one source

Everything `tessr` prints to explain itself is in the installed package (RUL-169.4), and each text has one source:

| Text | Its one source | Read by |
|---|---|---|
| A command's one-line description and its description paragraph | the command table of `src/tessr/doors/cli.py` | the help |
| A command's examples | the entries of the Registry `examples`, in `src/tessr/manual/examples/` (section 2.3) | the help, the replay (section 2.4) |
| The words the output uses | the shipped declaring file of the Global registry, `src/tessr/manual/words.md` (section 2.9) | `tessr explain` (section 2.7) |
| An error code: its exit, its meaning, the guide's section that details it | the code catalog of `src/tessr/foundation/errors.py` (section 2.7) | every refusal, `tessr explain` |
| What Tessera offers in a situation, and where its detail is | the entries of the Registry `cases`, in `src/tessr/manual/cases/` (section 2.5) | `tessr explain` (section 2.7) |
| A pointer to a longer text of Tessera's | a relative markdown link in a shipped file, or a repository path in the code catalog | the `see:` line (section 2.6) |

- **The shipped files sit inside the package directory**, `src/tessr/manual/`, so the wheel carries them with no
  build step, an editable install reads the same files, and the build digest (ADR-3.2) covers them: two builds that
  print different help are different builds.
- **A shipped file is a document of Tessera's repository like any other**: in the Citation scope, judged by `tessr
  check`, written under the writing rules (ADR-24.2) and the house wording (ADR-23.2.5.1). A capital in a shipped
  text is a declared name, which `tessr explain` defines.
- **A shipped file cites only what ships.** It writes no Address of a Registry that does not ship: no ADR, UG, AC,
  RUL, MEAS, AUD, BASE or TASK. A pointer to the guide, to an `examples` entry or to a case (section 2.5) is a
  relative markdown link, which `check` judges (C5) and the `see:` line turns into a page (section 2.6). A name of the
  Global registry written in its case cites its Entry, as everywhere.

### 2.2. A command's help: what it does, examples, and where to read more

- **Every help page of a command** (`tessr <command> -h`, and `tessr help <command>`, which prints the same bytes)
  prints, in this order: its usage; its one-line description; its description paragraph; its operands, options and
  actions, as today; then `examples:`; then `see:`.
- **The description paragraph** is written in the command table, for every command. It says what the command reads
  (which tree, which configuration), what it writes, and what it never does, in at most eight lines. A command that
  reads the configuration says that it reads the default branch's. A command that writes the configuration says that
  the change takes effect once it lands (section 2.11).
- **The examples section** is the heading `examples:`, then one block per example, the blocks separated by one blank
  line, each two lines: two spaces, `# `, the example's title; two spaces, its command. It shows the first three
  examples of the command's `examples` entry, in their order, or all of them when the entry holds fewer. Every line
  is at most 79 characters, as every help line is (ADR-26.2.2).

  ```
  examples:
    # Number a new decision record
    tessr mint adr "Use Postgres for the ledger"

    # Declare a name, with an alias
    tessr mint lexicon "Ledger" --alias "Allocation ledger"

  see: https://github.com/CodeRoasted/tessera/blob/v0.2.0/src/tessr/manual/examples/EX-007-tessr-mint.md
  ```

- **The `see:` line** is the help's last line: `see: ` and the page of the command's `examples` entry (section 2.6).
  It may pass 79 characters, since the address of a page does not wrap; so may the three loading lines `tessr system
  completion -h` prints (ADR-31.2.9), each a command printed whole so that it pastes, and no other line of a help
  (built on 2026-11-19).
- **The headings stay lowercase**, `examples:` and `see:`, as `options:`, `actions:` and `next:` are (RUL-169.5).
- **A group's own help** (`tessr setup`, `tessr system`, `tessr system engine`, and every word ADR-26.2.2 lists as
  printing its subcommands) prints neither section: it lists commands, each with its own help.
- **No help, message or `next:` names an Address of Tessera's own documents.** The two paragraphs that name UG-5.1
  and UG-6.4 end with their command's `see:` line instead, whose `examples` entry links the chapter.
- **The operand that names a Registry says which keys it takes** (built on 2026-11-18). `tessr mint -h` describes `registry` as `a
  registry's key, or the global registry's key to declare a name; tessr status lists both`. A help reads no
  repository, so it names where the key is listed, not the key.

### 2.3. The examples Registry

- **The declaration**, in Tessera's configuration: key `examples`, prefix `EX`, title `Command examples`, `names =
  ["Command examples"]`; a directory Registry at `src/tessr/manual/examples`, file names `{PREFIX}-{n:03}-{title}.md`;
  its document form numbers its headings, `syntax = "{label}. "`, `required = true`, as the ADR Registry's does.
- **One entry per help page.** Its title is the command as typed: `tessr mint`, `tessr setup declare`, `tessr system
  mcp`. Every help page of a command has exactly one entry, and every entry's title is such a command. A command is
  every path whose help is a command's, not a group's: each top-level command, `fix` alone, each subcommand, and each
  action that has a help page of its own (`tessr system engine status`).
- **The shape of an entry**:
  - `## 1. Setup`: one fenced block whose info string is `sh`, the commands that make, from an empty folder, the
    repository the entry's first example starts from. Local mode where no remote is needed; a bare repository made
    beside it, `git init --bare ../remote.git`, where one is.
  - `## 2.` and each later section: one example. Its title is the example's one line, what it does, at most 75
    characters. Its body holds, in order: at most one paragraph, saying when to use it, which may link a case or a
    chapter of the guide; at most one `sh` block, the steps this example takes before its command; exactly one
    `console` block; at most one `stderr` block.
  - **The `console` block's first line** is `$ ` then the command, which starts with the entry's title: `$ tessr mint
    adr "Use Postgres for the ledger"`. A command that exits other than 0 ends that line with two spaces and `#
    exits <n>`. Every other line of the block is the command's standard output, exactly. The `stderr` block is its
    standard error, exactly, present when it is not empty.
  - The help prints the title and the command, without `$ ` and without the `# exits` comment, and the command is
    at most 77 characters.
- **Three placeholders, and only three**, stand in an expected output for what differs between two machines that run
  the same build: `<root>` for the absolute path of the folder the replay runs in, `<version>` for the build's
  version, `<build>` for its 12-digit build digest. No other part of an output may differ. An example whose output
  depends on anything else, a process id, an uptime, the wall clock, git's own wording, is no example: it is replaced
  by one that does not.
- **Plain English, house wording.** An entry is Tessera's documentation of itself (section 2.1). It cites the Global
  registry's names, and links other entries, cases and the guide by relative links; it writes no other Address.

### 2.4. Every example runs, as the replay on a real documentation repository runs its corpus

- **The replay** runs every example of every entry, against the build under test, on every change to `src/tessr/`,
  in CI. Where it lives and how it is scheduled are the test suite's to settle; this section is its contract.
- **An entry's examples run in the order the page shows them, on one state.** In a new empty folder `<root>/work`: the entry's Setup, then, for each example in turn, its
  `sh` block, each line of both under `sh -e`, then its `console` block's command, each example starting from the
  state every step before it left, exactly as a person typing the page from the top would. The help's first three
  examples are the start of that sequence, so they run as the help shows them.
- **Every output is the execution's, never written by hand.** Each `console` block's lines after
  the first, and each `stderr` block, are what that execution prints, byte for byte, the three placeholders aside.
  The replay is their one source: run to write (`python3 tools/manual_replay.py --write`), it writes each block
  from the execution; run to check, which CI does, it fails on any difference. An output reasoned out instead of run, a number guessed from what an earlier
  example ought to have left, is the defect this rule removes: the entry of `tessr mint` once showed `would mint
  DEC-2` right after an example that granted `DEC-2`.
- **The environment is fixed**: `HOME=<root>/home`, `GIT_CONFIG_NOSYSTEM=1`, the author's and the committer's name,
  e-mail and date set to fixed values, `TZ=UTC`, `LC_ALL=C.UTF-8`, no terminal on any of the three streams (so no
  colour and no terminal-only notice), and `PATH` naming the build's `tessr` and the system's `git`. The entry's
  engine is stopped when its last example ends.
- **A replay answers one question, with `y`**: the one a new Ledger asks (ADR-2.2; AC-400, AC-440). The person who types
  a page is asked it at a terminal, so the harness answers in their place, on every system and with no terminal, in an
  entry's steps and in a chapter's hidden steps alike. The product has no switch for it. Where the command that asks is
  the one an example shows, the question and its `y` stand in the page's `stderr` block.
- **The verdict of an example**: the Setup's and the `sh` block's lines exit 0; the command exits as the block states;
  its standard output equals the `console` block's lines and its standard error the `stderr` block, byte for byte,
  once the three placeholders are put in place of their values. Any other difference fails the replay. A failure is
  either a stale example or a defect of `tessr`'s determinism; the replay never masks it.
- **What breaks if this is wrong:** an example in the help that does not run is the one line an agent copies. A help
  that shows a refused flag sends the agent into a loop of `E-CLI-USAGE`, and nothing in the build notices.

### 2.5. User cases: the map from a situation to what Tessera offers

- **A case answers "I did this, what do I do?"** (ruled, RUL-181). The User guide is the complete guide, and
  the Command examples are the help, command by command. A reader who is lost knows neither the chapter nor the
  command that holds their answer. A case names what Tessera offers in one situation and sends the reader to the
  section of the guide, or the `examples` entry, that holds the detail. It restates neither.
- **A Registry of its own**: key `cases`, prefix `UC`, title `User cases`, `names = ["User cases"]`; a directory
  Registry at `src/tessr/manual/cases`, file names `{PREFIX}-{n:03}-{title}.md`; its Document form numbers its
  headings, `syntax = "{label}. "`, `required = true`, as the examples Registry's does.
- **One Entry per theme, one section per question.** An Entry's title is the situation its reader is in: "Installing",
  "A commit refused". Each `## <k>. ` section is one question, so `UC-<n>.<k>` addresses one question with its
  answer. A few entries hold the whole Registry: a question joins the Entry a reader in that situation would open,
  and an Entry is minted only when no theme fits.
- **The shape of an Entry**, in order:
  - below its title, at most one paragraph, saying who meets this theme;
  - `## <k>. ` and the question, as its reader would say it, in the first person: a question ("How do I install
    tessr?") or what happened ("I retired the wrong document"), at most 100 characters. An error code is the
    reader's word once a refusal showed it to them, and is written as code;
  - the answer: at most 80 words of prose, in one paragraph, or in one paragraph and one list. It opens with what
    the reader can do, or with "No" where the build offers nothing;
  - at most one `sh` block, holding one command line, as the reader types it, a value of theirs written
    `<in angle brackets>`. No other block: no output, no file content;
  - the section's last paragraph, the pointers: `See: `, then one to four relative links separated by `, `, then a
    full stop. Each leads to an `examples` entry, to a chapter of the guide, at the section that holds the answer
    when one section does, or to a question of another case. Its text says what the reader finds there;
  - no heading below level 2, no table, no image.
- **Every command a case writes is a command of the build.** Each code span and each `sh` line that starts with
  `tessr ` names a command the parser holds, with only options that command takes. A case names no command, option
  or behaviour that is decided and not built: the day a way back is built, its question is rewritten.
- **Where the build has no good answer, the case says so, and the gap is a task.** An answer never hides a limit
  behind a workaround. A question whose answer is "no", or a sequence of five commands, or a red button for a
  common mistake, is a finding about the product: it goes to scope and priority as a task, which the case, being
  shipped, does not cite.
- **The cases ship, in the package** (RUL-181.2). The Registry's folder is in
  `src/tessr/manual/`, so section 2.1 holds for it:
  - the wheel carries the cases with no build step, and the build digest covers them;
  - a case writes no Address of a Registry that does not ship, so it points by relative links alone, which `check`
    judges, anchor included (C5);
  - a capital in a case is a name of the shipped words, which `tessr explain` defines.
- **`tessr explain` prints them** (RUL-181.3; section 2.7): `tessr explain cases` lists every
  question, `tessr explain UC-<n>` prints one Entry and `tessr explain UC-<n>.<k>` one question with its answer.
  It is the only door: no help prints a case, and neither the MCP door nor the language server serves one.
- **What may follow, each on a stated need:**
  - a line in the block `tessr setup agents` writes, sending an agent to `tessr explain cases`;
  - `tessr explain <CODE>` and a refusal's `next:` naming the question that answers the code;
  - `E-EXPLAIN-UNKNOWN` suggesting the questions whose title holds the word asked;
  - a tool of the MCP door.
- **It is declared with its first entries.** A Registry declared with no Entry would be plumbing no one runs.
- **What breaks if this is wrong.**
  - *A case that repeats the guide* is a third description of one behaviour, kept in step by hand: the first
    change of a default makes it false, and the reader it was written for is the one least able to notice.
  - *A case that names a command the build lacks* is the line an agent copies: the same loop of `E-CLI-USAGE` as
    an example that does not run (section 2.4).
  - *Cases that do not ship* reach a reader only through a page, which a build that is no release cannot name
    (section 2.6): the reader who holds the binary and nothing else, the one a map is for, has none.
  - *Cases shipped behind no door* are files in a folder of the installation that no command names.

### 2.6. The `see:` line points at the build's own version

- **A page** is `<repository>/blob/v<version>/<path>`: `<repository>` the published repository's address, a constant
  of the package; `v<version>` the tag of the build's version; `<path>` the file's path in Tessera's repository, the
  path inside the package prefixed with `src/tessr/`, or the path the code catalog names.
- **The page is printed only for a release build of a published repository**: the constant is set, and the version
  carries no local segment (`+…`), a development release `0.1.0.dev1` included, since the release train below makes
  every such version a tagged commit. Otherwise the `see:` line prints the path alone, `see:
  src/tessr/manual/examples/EX-007-tessr-mint.md in Tessera's source repository`, which is true at the commit the build
  was made from.
- **The constant is empty until the Founder publishes the repository**; setting it is part of that act. Before then,
  every `see:` line is a path.
- **The release train** (AC-402, AC-588). Tessera is released to PyPI
  as `tessr`, in the development series `0.1.0.devN` until a release states another series:
  - **One source.** The version is the static `[project] version` of `pyproject.toml` (ADR-3.2). A release pull
    request writes it; the tag names it and never supplies it, and no build reads git.
  - **Every commit but a release commit states a local version**, `<B>+unreleased`: `B` is the version of the last
    release tag on its history, or `0.1.0.dev0` before the first release. PyPI refuses a local version, so no build
    of an untagged commit carries the number of a published one; PEP 440 orders it after `B` and before the next
    release, the order of the code.
  - **A release is one commit, tagged and published before it merges.** The release pull request holds two commits
    on the default branch's tip: the release commit, stating `V` with no local segment, with the cloud plugin's
    `version` and its server's `--from tessr==V` moved to `V` with it; then its child, the same tree stating
    `V+unreleased`. The release commit is tagged `v<V>`; the release workflow checks it (`ci/release_version.py
    --release v<V>`) and publishes it, once a whole run of the tests is green on Linux with every process started for
    real, on Windows and on macOS, each on the child, whose code is the tagged commit's; only then does the pull request
    merge, by a merge commit, so the tagged commit stays on the default branch's history and the plugin on the default
    branch never pins a version PyPI lacks. In
    the development series, `V` is `0.1.0.devN` with `N` one more than `B`'s; a number is never used twice, since PyPI
    takes a version once.
  - **The cloud plugin pins the last release.** Its `version` and its `--from tessr==<version>` are the stated version
    without its local segment; before the first release they are `0.1.0.dev0` and
    `git+https://github.com/CodeRoasted/tessera@main`. `==` on a development release installs it with no pre-release
    flag (PEP 440; measured with uv 0.13.16 and pip 24.0 on 2026-12-16: an index holding only `tessr-0.1.0.dev1`
    installs it under `tessr==0.1.0.dev1`, and under a bare `tessr`).
  - *Amended* on 2026-12-16 (AC-291): **the local plugin states the version without its local
    segment too.** The manifest `tessr setup agents` writes, `.claude/plugins/tessera/.claude-plugin/plugin.json`
    and its copy committed in Tessera's source repository, states the product's version with `+` and what follows
    dropped: the release commit's copy states `V`, and its child, stating `V+unreleased`, leaves it unchanged, so the
    child still changes `pyproject.toml` alone and the release workflow is unchanged. `pyproject.toml` stays the one
    source; the manifest's version is derived from it. Not chosen: the child also writing the manifest's version, which
    would widen what the release workflow admits in the child to a second file; nor a manifest with no version, which
    `claude plugin validate --strict` refuses (Claude Code 2.1.345: "No version specified"). What breaks if this is
    wrong: between two releases the local plugin names the last release while `tessr --version` names
    `V+unreleased`, and a reader of the manifest alone learns only which release the code came after.
  - **The gate** on the default branch refuses a commit that states a version with no local segment unless the tag
    `v<version>` marks that commit, and names the version to state, `<B>+unreleased` (AC-402).
- **What breaks if this is wrong:** a page at `main` shows the examples of another commit. An older binary then reads
  a flag it refuses, a newer one misses a flag it has, and an agent that fetches the page runs commands of a build it
  does not hold. A build from the default branch after a release that still stated the release's version would point
  at the release's page and be that newer binary: the gate closes that window. Of the train:
  - **A version read from git** gives the Action's install, a download with no `.git`, no version or a fallback
    number, a second source (ADR-3.2); and one tree two versions, so two build digests, by how it was checked out.
  - **A pin merged before its upload** fails every cloud session's MCP door at its start until the upload lands, or
    until a revert if it never does.
  - **A public number on an untagged commit** makes a git install report the number of a published wheel that holds
    other code; `pip install tessr==<it>` in that environment then changes nothing.

### 2.7. `tessr explain`: what a word or a code means

- **`tessr explain <word>`** prints what a word or an error code of `tessr`'s output means. It reads the package
  alone: no repository, no engine, no network, as `tessr --version` does (ADR-26.2.16). It takes no option but `-h`:
  it prints text, the same bytes for the same build and argument.
- **What it looks up, in this order:**
  1. an error code, `E-` and the rest, compared without case: the code catalog;
  2. a name or an alias of the shipped words, compared by slug, which folds case (UG-8.2): the shipped declaring file.
     The slug is `foundation`'s (ADR-19.2), the one `check` and `brief` fold a name with, so the command line reads
     it without importing a domain above `foundation`;
  3. a word that exactly one name of the shipped words holds as a whole word, compared by slug: that name's entry,
     printed as if the name were typed. `epoch` gives `Registry epoch` and `released` gives
     `Released number`: the aliases `Epoch` and `Released` were released when those names took their longer form, and
     a released name is never declared again (ADR-23.2), so no alias can answer either word. An alias is declared only
     where this step cannot answer, since every alias makes the capital word cite wherever a document writes it. A word that several names
     hold, as `form` is, stays refused, below.

  Before these three (section 2.5): the word `cases`, the key of the cases Registry, and an
  Address of that Registry, `UC-<n>` or `UC-<n>.<k>`, the prefix compared without case. No name or alias of the
  shipped words has the slug `cases`. The answer is the build's, read from the package: a repository that declares
  a prefix `UC` of its own is not read, and `tessr brief UC-<n>` there answers with its Entry, as for a word
  (section 3).
- **A word** prints:

  ```
  $ tessr explain stamp
  Coordinate stamp (also: Stamp)
  The line that ends an answer and says what it describes: its Coordinate, the
  default branch's commit, and the Digest of the Ledger heads it read.
  used by: tessr brief, tessr check, tessr resolve, tessr status
  see also: Coordinate, Digest, Ledger head
  see: docs/user-guide/004-brief.md in Tessera's source repository
  ```

  - the first line: the primary name, then ` (also: `, its aliases `, `-separated, and `)` when it has any;
  - the meaning, each link written as its text, wrapped at 79 characters;
  - `used by:` the commands whose help (one-line description, paragraph, operands and options) or whose examples'
    expected output write the name or an alias, compared by slug as whole words, in the order of `tessr help --all`;
  - `see also:` the declared names the meaning itself writes, in the order they appear;
  - one `see:` line per link of the meaning (section 2.6).

  A line with nothing to list is left out. A continued line is indented two spaces.
- **A code** prints its exit, its meaning and its section of the guide:

  ```
  $ tessr explain E-CITE-IDENTITY
  E-CITE-IDENTITY, exit 1
  A Citation of a section whose line of descent breaks: the section changed
  since the line was written, and no confirmation or recorded move says the
  Citation still means it.
  see: docs/user-guide/008-citing.md in Tessera's source repository
  ```

  The code catalog holds, for each code, its exit, its meaning in one to three sentences, and the path, with its
  anchor when the detail is a section, of the guide's text that details it. It replaces the bare map of codes to
  exits. Every code a refusal can carry is in it.
- **A case** prints what the Entry holds, each link written as its text:

  ```
  $ tessr explain UC-6.2
  UC-6.2 I minted a number by mistake
  Retire it, and delete its file. The number stays spent: the Registry keeps a
  gap, which harms nothing. Once its file is on your Default branch, the
  retirement asks for `--force`. Each number is retired by its own command.
    tessr retire <id> --reason "<why>"
  see: tessr retire -h
  see: docs/user-guide/009-moving-replacing-ending.md#3-replacing-a-document in Tessera's source repository
  ```

  - `tessr explain UC-<n>.<k>` prints one question: its Address and its title on the first line, its answer wrapped
    at 79 characters, its command line indented two spaces when it has one, then one `see:` line per link of its
    `See:` paragraph, in order;
  - a link to an `examples` entry prints `see: tessr <command> -h`, the help that shows that entry's first examples
    and ends with the entry's own page; a link to another case prints `see: tessr explain UC-<n>.<k>`, or `UC-<n>`
    when it names no question. Every other link prints its page (section 2.6). Each prints what a reader holding
    the package alone can open, where the package holds it, and a line two links name alike is printed once;
  - `tessr explain UC-<n>` prints the Entry: its id and its title, its opening paragraph, then each question as
    `tessr explain UC-<n>.<k>` prints it, a blank line between two;
  - `tessr explain cases` prints the index: each Entry's id and title in id order, and under it, indented two spaces,
    each of its questions, its Address then its title.
- **Nothing found** is refused `E-EXPLAIN-UNKNOWN`, exit 1, with at most five `did you mean:` lines, one command a line
  (ADR-26.2.24.8), in this order: `tessr help <word>` when the word is a command; `tessr explain "<name>"` for each name that holds the
  word as a whole word, when several do (`form` gives `Registry form`, `Document form`, `Row form`); for each name
  whose meaning writes it (`W3` gives `Reset witness`); for each name within an edit distance of 2. Its `next:` is
  `list every word and code tessr explains: tessr explain`. A suggestion names a command to run, never an answer.
- **`tessr explain` alone** prints every word it defines, one primary name a line in slug order, then every code in
  code order, then each case Entry's id and title, in id order, and exits 0.
- **An Address of the cases Registry that names no Entry or no question** is refused `E-EXPLAIN-UNKNOWN`, with
  `did you mean: tessr explain UC-<n>` when the Entry exists and the question does not, and `did you mean: tessr
  explain cases` otherwise.
- **`brief` hands over to `explain`.** `E-BRIEF-TERM` for an argument that is an error code, or a word `tessr
  explain` defines and the repository's Global registry does not, has the `next:` `tessr explain <argument>`, never
  the declaration of the argument as a name.
- **The surface**: a top-level word of ADR-26.2.1, listed in the short help under "Every day", after `status`:
  `explain    what a word or an error code in tessr's output means`. Its operand completes from the same shipped
  words and codes, read with no engine (ADR-31), and from the word `cases` and each case
  Entry's id.
- **The short help names the cases**. Its last line, `tessr help --all lists every command;
  tessr <command> -h describes one.`, is followed by two more: `tessr explain cases lists the questions users ask, by
  situation;` and `tessr explain UC-3.3 prints one answer.` It is where a reader who is lost looks first, and the one
  place that tells an agent the cases exist. *Amended* on 2026-12-04, from a newcomer's run: the line read `tessr
  explain cases answers "I did this, what do I do?".`, which was read as a command that takes the reader's situation;
  and "Every day" listed eleven commands, now the six a day uses, `mint`, `check`, `fix`, `brief`, `status` and
  `explain`, the rest under "Now and then".

### 2.8. Where each word the newcomer met is defined

Every word of the newcomer's list is answered by `tessr explain`, or leaves the output. A name below that is not
declared yet is declared with this meaning, in the shipped words file; an alias is added to its row.

| Word as printed | Its home | Its meaning, for a name declared here |
|---|---|---|
| stamp | alias `Stamp` of `Coordinate stamp`, whose meaning becomes the one of section 2.7 | |
| coordinate | new name `Coordinate` | What an answer describes: one commit, the staged content, or the working tree on top of `HEAD`. Its stamp names it; two answers with equal stamps are equal. |
| digest | new name `Digest` | Hexadecimal digits that name bytes: the start of a commit's id or of a SHA-256. Twelve digits, but for the digest of a plan, which has sixteen: the one `tessr ledger reset`, `tessr ledger purge` and `tessr setup clear` print and `--digest` confirms. A stamp's `ledgers` digest names every Ledger head an answer read; a working tree's digest names its paths that differ from `HEAD`; the build is the digest of the installed package. |
| ledger head | new name `Ledger head` | The commit at the tip of a Registry's Ledger ref, `refs/tessera/alloc/<key>`, as this clone last read it. `--verbose` prints each one. |
| epoch | `Registry epoch`, found as the one name that holds the word (section 2.7, step 3); `Epoch` is a released name | |
| floor | `Reset floor`, found as the one name that holds the word (section 2.7, step 3); an alias `Floor` would make five capitals of this repository cite it that mean another floor | |
| witnesses W1 to W5 | `Reset witness`, whose meaning gains the five, each by its label and its words: W1 histories, W2 high-water mark, W3 reset refs, W4 branch tips, W5 the `--floor` given; `ledger reset` prints each label with its words | |
| durable | new name `Durable registry`, alias `Durable` | A Registry that is not a Temporary registry: its entries end only by retirement, and each number stays its Entry's for good. |
| bound | new name `Bound` | An Entry state: the file or row its Ledger row records is in the Judged tree. A Citation of it resolves. |
| pending | new name `Pending` | An Entry state: the file its Ledger row records was never in the Judged tree's history, since it was minted or adopted on a branch not merged here. A Citation of it is refused until that branch lands. |
| unbound | new name `Unbound` | An Entry state: its recorded file is gone and no move explains it. It stays red until the file is restored, the Entry retired, or the file relinked. |
| followed, relinked | new names `Followed` and `Relinked` | An Entry state: its recorded file moved, and git proves the move (`Followed`), or the tree's moves file names the new place (`Relinked`). A Citation of it resolves at the new place. |
| removed | new name `Removed` | An Entry state the Ledger records: the Entry's document was deleted from the history, a Temporary registry's finished Entry, or a number a folder's history held before its adoption. |
| released | `Released number`, found as the one name that holds the word (section 2.7, step 3); `Released` is a released name | |
| retired, withdrawn | new name `Retired`, alias `Withdrawn` | An Entry state the Ledger records: the Entry ended for good, its number never reused. It is superseded when a successor is recorded (`tessr retire --by`), withdrawn when none is (`tessr retire --force`). |
| draft | new name `Draft` | An Entry written under a Provisional id, before `tessr sync` grants its number; its state in the tree that holds it. |
| drafting | new name `Drafting` | A finding the working tree allows while you write and the staged tree and every commit refuse: an unregistered file, an unbound name, a shape defect, a Citation outside its policy. `check` prints it as a notice. |
| grandfathered | new name `Grandfathered` | An Entry is grandfathered when the Registry held it, by its number, or by a text or a place its Ledger recorded for it, in the commit before the one that set an Entry shape's `enforce = "new"`: until `enforce = "all"`, the shape judges the Entry by its caps alone, where a heading's own text over `section_max_bytes` passes only while it is as it was in that commit, and every other cap is raised to the Entry's size there when that is larger. A document unchanged since that commit is never refused by the shape. `tessr status` counts those the whole shape would refuse. |
| judge it as it stands; record against exclude | new names `Folder outcome` and `Debt`, under the contract of RUL-168 and RUL-169: `init`'s question offers the four outcomes by their words, and "record" and "judge it as it stands" leave the output | `Folder outcome`: what Tessera does with a file, as the user decides for each folder: exclude (not read), history (read into the graph, never judged), debt (judged and counted, never blocking a commit), normal (judged, blocking). `Debt`: a file whose findings are reported and counted and never block a commit, counted from the commit that first made it debt; a commit that adds to it says so. |
| form, forms | `Registry form`, `Document form`, `Row form`; the bare word is answered by `did you mean:` | |
| label | new name `Label` | The part of a heading a Document form reads as the section's Address segment: `## 2.3. Title` gives the section `<id>.2.3`. |
| shape | `Entry shape`, found as the one name that holds the word (section 2.7, step 3); an alias `Shape` would make three capitals cite it that mean a label's shape | |
| door | new name `MCP door`, the one shipped name that holds the word, so `tessr explain door` finds it (section 2.7, step 3); `Door` was released and is never declared again (built on 2026-11-20) | The engine's door for agents: `tessr system mcp`, a read-only MCP server an agent starts. A door is a client that reaches this clone's engine: the command line, the commit hook, the MCP door, the LSP door for editors. A door is thin: the engine answers, and every door gets the same answer. |
| global registry, "Names" | `Global registry`; every output that names it writes its key beside its title, and the help names where its key is listed (section 2.2) | |
| checks C2 to C6 | new name `Check arm`; the output writes each label with its word, `not run: C2 entries, C3 unregistered` | One of the six judgements `tessr check` makes: C1 configuration, C2 entries, C3 unregistered, C4 citations, C5 links, C6 shapes. An output that skips an arm says so. |
| `E-CITE-IDENTITY`, `E-CITE-HISTORY`, every code | the code catalog (section 2.7) | |
| land | new name `Land` | To bring a change onto the default branch, by a push or a merged pull request. The configuration takes effect, and `tessr sync` records the moves, once the change has landed. |
| default branch | new name `Default branch` | The branch the team remote's `HEAD` names, or `project.default_branch` in Local mode. Tessera reads its configuration, the Desired state, from it. |
| outside-policy | alias `Outside policy` of `Cite-from policy`, whose meaning gains: `tessr brief` lists such citations as outside policy | |
| coverage | new name `Coverage` | The part of a brief beyond its one hop, as counts: the addresses its neighbours cite, the citers of its neighbours, the nodes of an equal title, the files outside the Citation scope. `tessr brief --list` reads each list. |
| UG-5.1, UG-6.4 | leave the output: a `see:` line (section 2.2) | |

- **A word means one thing.** "withdrawn" for a Registry no longer declared becomes "no longer declared" in every
  output, not in `ledger purge`'s alone: `setup converge`'s messages, the choices `check` and `resolve` offer for a
  token of a former Registry, `status`'s line for such a Ledger, and the block `tessr setup agents` writes; `status
  --json` names that Ledger's `status` `undeclared`, the word its undeclared refs already use (built for `ledger
  purge`'s messages on 2026-11-18, the rest on 2026-11-20). "withdrawn" keeps one
  meaning, the alias of `Retired`. The User guide's prose follows in the build that changes the output. "removed"
  names the state above and nothing else. The newcomer's report of "removed" printed for numbers that never had a file
  is a lead to reproduce, not a fact established here.
- **An alias is written with its capital.** A lowercase alias would make the common word cite, against the house
  wording; `tessr explain` compares by slug, so the user types the word as the output prints it.
- **The labels W1 to W5 and C1 to C6 are no aliases.** Other documents of Tessera's repository use them for other things
  (the Windows port survey's blockers, a baseline's corpora): an alias would make each one cite the wrong Entry.
  `tessr explain W3` finds `Reset witness` through its meaning.

### 2.9. The shipped words: one Global registry, two declaring files

- **`[global].files`** in Tessera's configuration becomes `["docs/lexicon.md", "src/tessr/manual/words.md"]`. One
  Global registry, one counter, one collision rule across both files (UG-12.1).
- **`src/tessr/manual/words.md` holds every name the command line uses**: every row of the Lexicon but the names of
  other products and techniques (RAG, ubCode, Sphinx-Needs, Doorstop, StrictDoc, adr-tools, adrs, Graphify,
  Vale, lychee, Mintlify), which stay in `docs/lexicon.md`, and every name section 2.8 declares. The rows move in the
  three commits a declaring file's move takes (ADR-23.2.2), each Entry keeping its number.
- **A shipped meaning cites no Address** of a Registry that does not ship (section 2.1). The meanings that cite a
  section of the guide are rewritten to read whole without it, and link the chapter where a reader needs more.
- **The guard**: every declared name a help text or an example's expected output writes, in its case, is a name or
  an alias of the shipped file. A name the command line starts printing reaches `tessr explain` before it ships.

### 2.10. `check`: a summary, and filters that never change the verdict

Built on 2026-11-18.

- **The summary.** A text `check` with two findings or more prints, on standard output, after its `ignored[…]` lines
  and before its stamp:

  ```
  by code:
    812  E-CITE-UNKNOWN
    140  E-ENTRY-UNREGISTERED
      2  E-FORM-LABEL
  by folder:
    600  docs/adr
    354  docs/specs
  ```

  Each line: two spaces, the count right-aligned to the widest count of its block, two spaces, the code or the
  folder. Codes by count, descending, then by code; every code is listed. Folders: the folder that holds the
  finding's path, `.` for the root, `(no file)` for a finding located in no file of the Judged tree; by count,
  descending, then by path; at most ten lines, then `  and <k> more folders, <n> findings`. The summary counts the
  findings the verdict counts. Each finding is still printed, on standard error, in its shape of UG-20.1, unchanged:
  a script that reads those lines reads the same lines.
- **`--code <code>`** and **`--path <path>`** select which findings are printed. `--code` takes a code, or a family
  written `E-CITE-*`; `--path` a file or a folder, read as `tessr`'s other path operands are, matching each finding
  located in it or under it. Each is repeatable: a finding is printed when it matches one value of each option
  given.
- **The verdict, the summary and the exit stay the whole judgement's.** The verdict line adds `, <k> shown`: `954
  findings in 312 files, 812 shown`. `check` is the only tree gate (ADR-8): `tessr check --path docs/adr && git push`
  must never pass a tree that holds a finding elsewhere.
- **`--json` takes no filter.** One judgement is one answer at one stamp: `--code` or `--path` with `--json` is
  refused `E-CLI-USAGE`, its `next:` the command without them. An unknown code given to `--code` is refused
  `E-CLI-USAGE`, naming the codes within an edit distance of 2.
- **Debt.** RUL-168's debt, once built, is listed apart from errors by its own contract; the summary counts what the
  verdict counts.

### 2.11. The configuration is the default branch's: said where a user meets it

- **The short help says it once** (built on 2026-11-18), in its opening paragraph (ADR-26.2.2), every line at most 79 characters:

  ```
  Tessera keeps numbered, cross-referenced documents coherent, for people and
  agents: no two branches get the same id, and tessr check refuses a citation
  that leads nowhere. It reads its configuration, .tessera/registries.toml,
  from the default branch: a change to it takes effect once it lands there.
  ```

- **A command that writes the configuration says it in its help** (section 2.2) and in its last `next:`: `setup
  declare`, `setup detect`, `init`, `registry move`, `registry migrate`.
- **The `configuration:` line says it in plain words** (built on 2026-11-18) when the working tree's file differs: `your working tree's
  .tessera/registries.toml differs, and takes effect once it lands on origin/main`, in place of `read once on
  origin/main`.
  - **A verb that prints no configuration line says it once the file differs** (decided and built on 2026-11-29, from
    the second quickstart run, where `tessr setup validate` answered `valid (default)` just after a `file_name` edit,
    which read as the edit validated). `tessr setup validate`, of the Default branch, and a `tessr sync` that fetched
    nothing, as in Local mode, print the same `configuration:` line after their own, only while the working tree's
    `.tessera/registries.toml` differs from the Default branch's. With the file equal they print nothing more, so the
    rule below holds.
- **A refusal caused by a change that has not landed says so** (built on 2026-11-18 for a Registry key, not for a prefix
  or a name). A Registry key, a prefix or a name that the working tree's configuration declares and the default branch's
  does not is refused with the message `<key> is declared in your working tree and not yet on <default ref>`, `<key>`
  the key, the prefix or the name as typed, and its `next:` is the landing of ADR-26.2.19's table, then the command
  again. A final mint, and its `--plan`, would be refused there for want of a Ledger, so `tessr setup converge` stands
  right before it, except in a tree that drafts (ADR-2.2). Each is met where it is typed: a key by `mint`, `status`,
  `adopt` and the other commands that take one; a prefix by an Address given to `resolve`, `brief` or `retire`; a name,
  one a Registry's `names` lists, by `brief`. A name a declaring row of the working tree writes is no part of the
  configuration: it is `E-NAME-UNREGISTERED`'s, as before.
- **No notice on every command.** A line printed on every run, whether or not anything differs, is a line a user
  learns to skip.

### 2.12. `tessr setup declare <file> --global`: the Global registry, declared by a command

Built on 2026-11-18.

- **`tessr setup declare <file> --global [--key <key>] [--prefix <PREFIX>] [--title <title>] [--column <header>]
  [--plan]`** (RUL-169.6) writes the `[global]` table and its `[global.rows]` table: `files = ["<file>"]`, `on = "table"`,
  `column` the header cell `--column` names, or else the first table's cell `Name`, or else `Term`; `aliases` its
  cell `Aliases` when the table holds one. The defaults are `--key lexicon`, `--prefix TERM`, `--title Lexicon`.
- **A file that does not exist** is created with the table `| Name | Aliases | Meaning |` and its separator row.
- **Refused, writing nothing**: a file whose tables hold no declaring column, `E-DECLARE-PATH`, its `next:` the
  header to add or `--column`; a Global registry already declared, on the default branch or in the working tree, or
  a key or a prefix taken, `E-DECLARE-TAKEN`.
- **`--plan`** prints the tables it would write and writes nothing (ADR-26.2.9).
- **With no configuration, it is refused, and drafts none** (built on 2026-11-20). When neither the default branch,
  as last fetched, nor the working tree holds `.tessera/registries.toml`, `--global` writes nothing, `--plan`
  included, and refuses `E-CONFIG-SOURCE`, exit 1, located at the file it names: `<file>: a Global registry is
  declared into a configuration that declares a Registry, and none exists here; expected .tessera/registries.toml
  declaring a Registry, on the default branch or in your working tree, found none.`, its `next:` `declare your
  registries first, then the Global registry: tessr init, then tessr setup declare <file> --global`, the second
  command repeating the options given. Once `init`'s draft is in the working tree, that command adds the Global
  registry to it, as a second declaration adds to a draft (ADR-26.2.23).
  *Amended* on 2026-12-04, from a newcomer's run: `tessr init`, in a repository of prose folders, declared nothing
  and sent the reader back here. The `next:` is now `declare a registry first: tessr setup declare <folder> --prefix
  <PREFIX>; then the global registry: tessr setup declare <file> --global`, the declaration that writes `[project]`
  and `[allocator]` where no configuration exists (ADR-26.2.21), whichever folders the repository holds.
  - **Why no draft around it.** A configuration declares at least one Registry (UG-15.3): names cite the entries of
    a project's registries and the documents that define them. A draft holding the Global registry alone is a
    configuration the schema refuses, and opening it would be a change of shape for a project of names alone, a use
    no one has stated. `tessr init` is where the project, its scope and its horizon are decided, with the user
    (RUL-164), and `--global` asks nothing about them.
  - **What breaks if this is wrong.** A draft built here would decide the project's name, scope and horizon with no
    question, the decisions `init` exists to ask, or write a configuration the next command refuses.
- **Its `next:`** is ADR-26.2.19's route, each command running as printed (RUL-167.2): land the configuration, then,
  where the file's table holds a row, `tessr setup converge`, which starts the Ledger and binds the names. No adoption
  follows: with every name bound, it would be refused `E-ADOPT-KNOWN`. With no row, nothing waits to be bound, and in a
  tree that drafts, the first validation of a drafted name binds the rows that landed (ADR-34.2.11.4), so there the line
  names no convergence. In a clone with no hook, `tessr init` ends the line in its place, and asks for the same word.
- **Every refusal that needs a Global registry the project lacks** names it: `E-MINT-REGISTRY`'s `next:` becomes
  `declare one: tessr setup declare docs/lexicon.md --global`, for any key no Registry declares, since a project with
  no Global registry has no other place a name can go, and for `--alias`, which only a name takes. A key within edit
  distance 2 of a declared key, or a declared prefix written as a key, is a typo first: its `did you mean:` and its
  `next:` name the command with the declared key, and the declaration is not offered.

### 2.13. The cost: offline, deterministic, never needing the page

- **A help page reads the command table and one `examples` entry**; `tessr explain` reads the shipped words file, the
  code catalog, and, for `used by:`, the help texts and every `examples` entry. Neither starts an engine, reads a
  repository or opens a connection.
- **The same build prints the same bytes**, at any terminal width, in any locale, inside or outside a repository.
- **The page is a pointer.** A help and an explanation read whole without it: the description says what the command
  does, the examples show it, and the page adds their outputs and more examples.

## 3. Why

- **The examples are the replayed entries, and the help prints them.** An example written in code and checked
  against the Registry is two texts and a comparison; the replay proves only one of them. With one text, a help
  example that does not run is a failing replay. *What breaks if this is wrong*: the help shows a line no test ran.
- **The examples ship in the package, not on a server** (RUL-169.4). The help must stay offline and deterministic; a fetched
  example is neither. *What breaks if this is wrong*: a help that differs with the network, and an agent offline with
  no example.
- **A page at the build's tag, a path otherwise, never `main`.** An example matches the build that ran it. *What
  breaks if this is wrong*: section 2.6.
- **`explain` beside `brief`, not inside it.** `brief` answers what the repository declares at a stamp; `explain`
  answers what the build means, with no repository. A project that declares its own `Ledger` would get two answers
  to one `brief`. *What breaks if this is wrong*: the answer to "what is a Ledger" depends on the folder the user
  stands in.
- **`explain`, not `help <word>`.** `ledger`, `check`, `fix` and `sync` are both commands and words of the output;
  `help ledger` prints the command group, never the word.
- **The words in the Global registry, not in a glossary of their own.** One Lexicon, one numbering, one collision
  rule: a second glossary would hold a second definition of `Ledger`, and the two would drift.
- **Pointers as relative links, not as addresses.** A user cannot resolve UG-6.4, and resolving it in the binary
  would mean shipping Tessera's ledgers. A link is a path, which `check` keeps true and the `see:` line turns into a
  page.
- **The summary by default, every finding still printed.** RUL-167.3 forbids a finding hidden behind another; a
  summary that replaced the lines would hide all of them. The summary closes the output, where the reader's eye is
  after hundreds of lines.
- **Filters select lines; they never change the exit.** *What breaks if this is wrong*: a filtered run used as a
  gate passes a broken tree.
- **`--global` on `setup declare`, not a new subcommand** (RUL-169.6). It is the same act, declaring a Registry over files that
  exist, with the same route to land and bind; only the table it writes differs.

## 4. Consequences

### 4.1. What a user sees change

- Every help page of a command grows by its examples and its `see:` line, 6 to 10 lines.
- The short help gains three lines: two for the configuration's source, one for `explain`.
- `check` with two findings or more ends with its summary, before the stamp.
- The `configuration:` line, the arms `check` skips, the witnesses of `ledger reset`, `ledger purge`'s "withdrawn",
  `E-BRIEF-TERM`'s `next:` and the refusals of an unlanded declaration are worded as sections 2.7, 2.8 and 2.11 say.

### 4.2. The change set

- **ADR-26**, rewritten in place when this record is built: section 2.1 (the word `explain`), section 2.2 (the short
  help's bytes, and every command's help), section 2.13 (the verdict's `, <k> shown`), section 2.19 (`--global`).
  The fixed help texts of UG-19.4 quote each help up to its `examples:` heading; the examples are proved by the
  replay, not quoted twice.
- **The code catalog** replaces the map of codes to exits in `src/tessr/foundation/errors.py`; UG-20.3 gains
  `E-EXPLAIN-UNKNOWN`, and its tables list the same codes with the same exits as the catalog.
- **Tessera's configuration** declares `examples` and adds the shipped file to `[global].files`; `cases` is
  declared with its first entries (section 2.5).
- **The cases** (section 2.5): `tessr explain` reads `src/tessr/manual/cases/` and gains its three forms; the short
  help gains its line, in ADR-26.2.2 and in the fixed help texts of UG-19.4; the test that lists the manual's files
  admits the folder; UG-1.5 names the cases beside the manual and the glossary.
- **The Lexicon**: the rows that ship move; their meanings lose their addresses; section 2.8's names and aliases are
  declared.
- **The release train** gains its rules (section 2.6), and the package its published-repository constant, empty.
- **ADR-31**: `explain`'s operand completes from the shipped words and codes, with no engine.

### 4.3. The cost

- **The writing**: one `examples` entry per help page, about forty; a description paragraph per command; a meaning
  per code, 148; about twenty new names. The documentation pass of ADR-24.2.6.
- **The build**: the help's two sections and its `see:` line; `tessr explain` and its refusal; the code catalog;
  `check`'s summary and filters; `setup declare --global`; the reworded lines.
- **The replay**: one git repository and one engine per example, about a hundred examples, on every change to
  `src/tessr/`. Its time is measured before deciding whether it runs in the suite, in CI alone, or both.

## 5. Alternatives rejected

- **The examples written in code and checked against the Registry.** Two texts of one example; the check compares
  strings, the replay runs one of them.
- **The examples generated into a committed file of the package.** A second copy, kept equal by a test, of what the
  entries already are.
- **The examples, words and codes fetched at run time.** Neither offline nor deterministic.
- **The Registry under `docs/`, copied into the wheel by a build hook.** An editable install and the tests would read
  another place than the wheel, and the build digest would not cover what the help prints.
- **One Registry for examples and cases.** An Entry shape belongs to a Registry, and the two have two shapes; the
  help needs one entry per command, and a case spans several commands.
- **A Registry of walkthroughs replayed end to end**, one Entry per situation with its `console` blocks. A sequence
  of commands with its outputs is what a chapter of the guide opens with (ADR-24.2.2), and the guide's blocks replay
  (AC-440): it would be a second guide, and its reader, who is lost, would still have to find the right one.
- **The cases under `docs/`, outside the package.** A reader who holds the binary and no clone could not read them,
  and a page fetched at another commit names commands the build does not hold (section 2.6).
- **A case that points by Address**, `UG-1.2`. In a reader's repository that Address resolves to nothing, or to a
  document of theirs (section 3).
- **The cases printed by `tessr help cases`.** `help <word>` is `<word> -h` (ADR-26.2.2): a word after `help` is a
  command, and `cases` is none.
- **A new top-level word, `tessr cases`.** The daily vocabulary stays short (ADR-26.2.1), and `explain` already
  reads the package alone and turns a link into a `see:` line.
- **A Setup that types `--new-ledger`.** An agent copies what a page types, and on a copy of a numbered repository that
  option starts a second numbering (ADR-2.2).
- **An example per situation, linked from several commands.** A help page needs one page to point at.
- **A page at `main` for an unreleased build.** It shows another commit's examples (section 2.6).
- **The version from the tag** (hatch-vcs, or `N` read from `v0.1.0.devN` at build time). The version becomes a
  function of the checkout, not of the tree: the Action's download and a `git archive` hold no `.git`, and a shallow
  clone no tag (section 2.6). A build then needs a fallback number, the second source ADR-3.2 refuses.
- **A release pull request of one commit, tagged after it merges.** Its plugin pin reaches the default branch before
  the upload, and every commit after it states a published number until a bump lands (section 2.6).
- **The default branch stating the next release's number, unlabelled.** Every build between two releases would carry
  the number the next upload takes, from another commit.
- **`===` in the plugin's pin.** It would refuse a local build that `==` admits, but PyPI holds no local version, and
  PEP 440 keeps `===` for versions it cannot parse.
- **`tessr brief` for Tessera's words**, and **`tessr help <word>`**: section 3.
- **`explain` of configuration keys, as kubectl's `explain` reads fields.** The schema's descriptions are another
  surface; `setup declare --global` removes the one hunt the newcomer met. It is designed when a use states the need.
- **The summary alone, the findings behind a flag.** RUL-167.3.
- **Filters that change the exit.** Section 3.
- **The labels W1 to W5 and C1 to C6 as aliases.** Section 2.8.
- **`Examples:` and `See:` with capitals, as kubectl writes them.** `tessr`'s headings and `next:` are lowercase; one
  help, one style (RUL-169.5).
- **A notice on every command that the configuration is the default branch's.** Section 2.11.

## 6. Acceptance criteria

- AC-397 — Every help page of a command ends with an examples section of one to three examples, then a see line, after a description paragraph
- AC-398 — A command's help shows the first three examples of the examples entry titled with that command, as the entry writes them, read from the package
- AC-399 — Every help page of a command has exactly one examples entry, every examples entry is titled with such a command, and each entry has the shape the help and the replay read
- AC-400 — Every example replays: from an empty folder, its setup and its own steps exit 0, its command exits as stated, and its outputs equal the expected ones but for three placeholders and the values a run draws afresh, each held to its shape
- AC-401 — The see line names the page at the build's version tag for a release build of a published repository, and the file's path in Tessera's repository otherwise
- AC-402 — The default branch's gate refuses a commit that states a release version whose tag v<version> points at another commit
- AC-588 — A release publishes the version its tagged commit states, every other commit states a local version, and the cloud plugin pins the last release
- AC-403 — A command's help and tessr explain read no repository, start no engine and open no connection, and print the same bytes for one build at any width and locale
- AC-404 — tessr explain of a declared word prints its name and aliases, its meaning, the commands that use it, the names its meaning writes, and its pointers
- AC-405 — tessr explain prints, for every code a refusal can carry, its exit, its meaning and the guide's text that details it
- AC-406 — tessr explain of a word it does not define is refused, naming the help of a command of that name and the words that hold it, define it or are spelled near it
- AC-407 — tessr explain answers each word a newcomer met in tessr's output, typed as tessr prints it
- AC-408 — Every declared name a help page or an example's expected output writes is a name or an alias of the shipped words file
- AC-409 — No help page, expected output, shipped file or code meaning of tessr writes an address of Tessera's own documents
- AC-410 — check with two findings or more prints a summary by code and by folder before its stamp, and prints each finding's lines unchanged
- AC-411 — check --code and --path print only the findings they select, while the verdict, the summary and the exit stay those of the whole judgement
- AC-412 — check --code or --path with --json, and --code with a code tessr does not raise, are refused E-CLI-USAGE before any judgement
- AC-413 — The short help says the configuration is read from the default branch and lists explain, and a changed configuration's line says it takes effect once it lands
- AC-414 — A refusal of a registry that the working tree declares and the default branch does not says so, and its next line lands the change, then runs the command again
- AC-415 — tessr setup declare <file> --global writes the global registry's tables for that file, creating the file when it is absent, and --plan writes nothing
- AC-416 — setup declare --global refuses a file holding no declaring column, and a global registry already declared or a taken key or prefix, writing nothing
- AC-417 — A command that needs a global registry the project lacks names setup declare --global as its next line
- AC-418 — Every output that names the global registry writes its key, and tessr mint's help says that its operand is a registry's key or the global registry's key, which status lists
- AC-419 — tessr brief of an error code, or of a word tessr explain defines and the repository does not declare, names tessr explain as its next line
- AC-420 — check's skipped arms and reset's witnesses are printed by label and word, and ledger purge never calls a registry withdrawn
- AC-440 — The User guide's examples and the output blocks it shows replay against the build
- AC-586 — The guide names the schema this build reads by a placeholder the replay fills, and states no schema number of its own
- AC-457 — Every Entry of the cases Registry has the shape tessr explain reads: numbered questions, each an answer of at most 80 words that ends with one to four links that resolve
- AC-458 — Every command a case writes is a command of the build, with only options that command takes
- AC-459 — tessr explain cases lists every question, tessr explain of a case's address prints that Entry or that question with its links as see: lines, and the short help names it
