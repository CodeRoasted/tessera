# ADR-31 — Shell completion: tessr completes its own command line, from the parser that parses it and one engine read

Built on 2026-11-19: the design of RUL-160, which orders it built after the replay on a real documentation repository
and before the repository goes public. The bash script is proved in bash 5.2; the zsh and fish scripts are not run yet,
on a machine holding neither shell. Its three choices were decided on 2026-11-17: the script is printed under `system`,
the first Tab after an idle engine completes no id, and `tessr init` does not name it.

## 1. Context

A user types `tessr brief ` and must know the Address by heart: the shell offers file names, and no Address is
one. Everything `tessr` takes completes in the shell (RUL-160),
from the first letters of a group (`tessr sys` proposes `system`) to every allocated id with its title, on kubectl's
model: the program prints its own completion script, the user loads it once, and at each Tab the script asks the
program what completes.

Two pieces exist. The command table and the parser built from it (ADR-26.2.1, `src/tessr/doors/cli.py`) know every
group, command, option and operand. The language server's completion (UG-5.1) answers, from the engine, "after a
declared prefix and `-`, the allocated numbers with their titles; after a resolving Address and `.`, its sections",
at a position in a file. Neither answers a shell: the table is read only to parse, and the engine's completion takes
a file, a line and a column.

## 2. Decision

### 2.1. The surface

Two subcommands of `system`, which holds what a program runs (ADR-26.2.6): here the user's shell.

- **`tessr system completion <shell>`** prints the completion script of `<shell>`, one of `bash`, `zsh` and `fish`,
  on standard output, and exits 0. It reads no repository and starts no engine, so it answers outside a git working
  tree, as `tessr --version` does (ADR-26.2.16). Any other shell is refused `E-CLI-USAGE` by the parser's choices.
  When standard output is a terminal, it prints after the script, on standard error, `tessr: notice[completion]:
  load it in every new shell, and in this one:` then `  next: <the line of section 2.9 for that shell>`; in a pipe or
  a file it prints the script alone, so `source <(tessr system completion bash)` reads nothing else.
- **`tessr system complete -- <word>…`** is the callback the script runs at each Tab: the words of the command line
  after `tessr`, the last one the word under the cursor, empty when the cursor follows a space. It answers in the
  format of section 2.3. After `--` it never refuses: it exits 0 and writes nothing on standard error, whatever the
  words. Without `--`, the parser reads its words as it reads any command's, so `tessr system complete -h` prints its
  help.
- **Both are listed**, last under `system` in the command table, `completion` first, and so in `tessr system -h` and
  `tessr help --all`, never hidden:
  `completion  print the script your shell loads to complete tessr` and `complete    the words that complete a
  command line, for that script`. A hidden command needs a flag the table does not have, and `system` already
  lists `pre-commit`, which only the hook runs. Neither takes `--json` nor `--color`: each prints a fixed format.
- **The short help's line of `system`** becomes `system     what editors, agents, shells, the commit hook and CI
  run`, 69 characters with its indent: the one place a reader of `tessr help` learns that completion exists.

### 2.2. The script, and the shells

- **At launch: bash 4.4 or later, zsh 5.1 or later, fish 3.1 or later.** These hold the means the script needs: a
  candidate list kept in the callback's order (bash `complete -o nosort`, zsh `compadd -V`, fish `complete
  --keep-order`), and a candidate inserted with no space after it (bash `compopt -o nospace`, zsh `compadd -S ''`,
  fish's own rule for a candidate ending in `-` or `.`).
- **The script holds no candidate.** It registers one function for the command `tessr`; that function runs `tessr
  system complete -- <words>` with standard error discarded and hands the answer to the shell. Every word a Tab can
  offer comes from the callback, so a script printed by one build completes every later build's commands.
- **It depends on no completion framework** (bash-completion is not assumed). zsh's needs `compinit` loaded first,
  as every zsh completion does: when `compdef` is undefined, the script registers nothing and prints one line on
  standard error, `tessr: completion needs compinit: autoload -U compinit && compinit`. A bash older than 4.4
  registers nothing and prints `tessr: completion needs bash 4.4 or later; this is <version>`. These are the only
  lines a script prints, once, when it is loaded, never at a Tab.
- **The words reach the callback as the shell would pass them to `tessr`**: split on unquoted blanks only, `=` and
  `:` never splitting a word (bash's `COMP_WORDBREAKS` holds both), quotes removed and escapes resolved, the word
  under the cursor included.
- **A candidate is inserted as one word**: one holding a blank or a character the shell treats specially (a declared
  name such as `Desired state`) is escaped or quoted by the shell's own means, so that `tessr` receives it whole.
- **A failure prints nothing in the line.** A `tessr` missing from `PATH`, a non-zero exit, an answer whose first line
  the script does not know: the Tab offers nothing, and the line is unchanged.
- **PowerShell comes with the Windows port, after the repository goes public.** `tessr system completion powershell`
  is refused until then, as any unknown shell. It will need: a script that registers
  `Register-ArgumentCompleter -Native -CommandName tessr` and is loaded from `$PROFILE` (`tessr system completion
  powershell | Out-String | Invoke-Expression`); words rebuilt from `$commandAst.CommandElements` up to
  `$cursorPosition`, with an empty last word when the cursor follows a blank, passed as `'""'` because Windows
  PowerShell 5.1 drops an empty argument to a native command; each candidate returned as
  `[System.Management.Automation.CompletionResult]::new(<word>, <word>, 'ParameterValue', <description>)`, the
  description shown as the tooltip of `MenuComplete`, a word holding a blank quoted with `'`; nothing returned for
  `files` and `folders`, which leaves PowerShell's own path completion in place; and the engine and its client
  running on Windows, which the Windows port decides, not this record.

### 2.3. The callback's format

- **The first line is the mode**, one of four:
  - `words`: the candidates follow, one per line;
  - `files`: the shell completes a file or folder name with its own completion; nothing follows;
  - `folders`: the shell completes a folder name; nothing follows;
  - `unanswered`: the candidates needed the engine and it did not answer within the deadline (section 2.7); nothing
    follows, and the shell offers nothing.

  A `words` answer read from the engine carries, after a blank, the coordinate the engine stamped it with: its
  `coordinate` as one word, `<tree>:<commit>`, then `:<digest>` when paths differ from that commit, `none` for the
  commit of a branch with none yet; then, after a blank, its `ledger_digest`. A script reads the first word alone;
  the rest makes two answers at one stamp comparable byte for byte. A `words` answer from the command table carries
  nothing more: it is a function of the build.
- **A candidate line** is the candidate, a tab, `word` or `stem`, a tab, and its description, which may be empty.
  A `word` is a whole operand, after which the shell puts a space; a `stem` is the start of one (`ADR-`, `ADR-26.`,
  `AC-1` standing for more than it shows, section 2.6), after which it puts none. A tab, a line break and every
  other character that acts on a terminal (ADR-26.2.15) is written as one space in a description.
- **A stem that can be the only candidate ends in `-` or `.`** (`ADR-`, `ADR-6.`): a continuation (section 2.6) is
  never alone, so a shell that decides the space by the last character inserts none after a stem.
- **A script treats a first line it does not know as no answer**, so a later mode never prints garbage in an earlier
  script.

### 2.4. What each position completes

The callback walks the words before the cursor through the parser that parses them, from the root:

1. A word naming a subcommand of the current command moves to it. At the root, `help` moves to a level whose words
   are the root's commands, then theirs, whose one option is `--all`, offered at its first word, and which completes
   no operand: `tessr help sys` proposes `system`.
2. A word starting with `-` is an option of the current command. It takes the next word as its value when it takes a
   value, unless written `--option=<value>`. An option the current command does not declare ends the walk: the answer
   is `words` with no candidate.
3. Any other word is the next operand, counted against the current command's operands in their order, a repeatable
   operand (`adopt <path>…`) taking every word that follows.
4. A word that names no subcommand, at a command that takes no operand, ends the walk: the answer is `words` with no
   candidate.

The word under the cursor then completes by the first of these rules that applies:

- after `-h` or `--help`: nothing;
- after an option that takes a value, or written `--option=`: that option's completion kind (section 2.5), each
  candidate written `--option=<candidate>` in the second form;
- starting with `-`: the options of the current command, each by its long form (`--help`, never `-h`), an option
  already given left out unless it repeats (`--alias`, `--include`), `--version` and `--help` at the
  root;
- at a command that holds subcommands, before any operand: its subcommands, in the command table's order; at the
  root, the top-level commands in the short help's order, then `help`;
- at a command with an operand left to take: that operand's completion kind;
- at a command with nothing left to take: its options, as if `-` were typed (`tessr check ` proposes `--changed`,
  `--color`, …), so that every position offers what it accepts.

A word's candidates are those that begin with it, byte for byte: no fuzzy match, no case folding, as the editor's
completion of an id and of a section (UG-5.1). The editor's completion of a name folds case, since its item replaces
the typed text (ADR-25.2.12).

### 2.5. The completion kinds

Every operand and every option that takes a value declares one kind, where the parser declares it. The kinds are a
closed catalog; an operand added later declares one of them, or adds a kind to this section with the operand that
needs it.

| Kind | Candidates | Description | Read from |
|---|---|---|---|
| `none` | nothing (`words`, no line) | | the declaration |
| `choice` | the parser's `choices`, in their declared order; a command's actions (`system mcp close\|open\|status`) | an action's one line; else empty | the parser |
| `files` | the shell's file and folder names (mode `files`) | | the shell |
| `folders` | the shell's folder names (mode `folders`) | | the shell |
| `registry` | every Registry key, in the order `tessr status` lists them, the Global registry's last | the Registry's title | the engine |
| `entry` | the ids of section 2.6, no section | the Entry's title | the engine |
| `address` | the ids and the sections of section 2.6 | the node's title | the engine |
| `code` | every code of the build's code catalog that begins with the word, in code order; no family (`E-CITE-*`), whose `*` a shell would expand | the first sentence of the code's meaning in the catalog (ADR-32.2.7) | the build |
| `term` | `address`'s candidates, then every declared name and alias | a name's meaning as its Lexicon row writes it; `alias of <name>` for an alias | the engine |
| `name` | every declared name and alias | as for `term` | the engine |
| `pair` | before `=`, `address`'s candidates, each a `stem` so that `=` follows; after `=`, `<from>=` before each of `address`'s candidates, then `<from>=-` | as for `address`; `-`: `a section dropped on purpose` | the engine |
| `tree` | `default`, `worktree`, `staged`, then `HEAD`, the local branches and the tags, each group in byte order | `the default branch's tip`, `the working tree`, `the index: what a commit holds`; `HEAD`; `branch`; `tag` | the engine |
| `explained` | the words `tessr explain` defines: each primary name and alias of the shipped words file that begins with the word, compared after case folding as `explain` compares (ADR-32.2.7), in slug order, then each code of the catalog that begins with the word uppercased, in code order | the first sentence of the name's or the code's meaning | the build |
| `revision` | `tree`'s candidates less the three named trees: `HEAD`, then the local branches and the tags, each group in byte order | as for `tree` | the engine |

The operands of the build at this record's base, kind by kind:

- `choice`: `init --preset`, `system completion <shell>`, `system mcp <action>`, `system hint --hook`, `ledger reset
  --unknown`, `brief --list` (`cites`, `cited-by`, `outside-policy`, ADR-10's order), `find --kind` and
  `find --order` (ADR-36.2.3), every `--color`;
- `files`: `adopt <path>…`, `relink <id> <path>`'s path, `check --propose`, `check --path` (ADR-32.2.10), `mint
  --in`, `registry move --path`, `setup agents --edit` and `--leave` (ADR-26.2.24.4), `kb export --policy` and
  `--out`, `kb text <file>` (ADR-30.2.8), `kb import <file>` (ADR-30.2.7; amended on 2026-12-14), `kb merge --out`
  (ADR-38.2.1; amended on 2026-12-14);
- `code`: `check --code` (ADR-32.2.10);
- `explained`: `explain <word>` (ADR-32.2.7). It is the one kind that folds case, against section 2.4's byte-for-byte
  rule, because the command it completes compares by slug: `tessr explain stam` proposes `Stamp`, the alias
  `tessr explain stamp` answers by;
- `folders`: `setup declare <path>`, `--kb` on `system mcp` and `kb import` (ADR-30.2.7; amended on 2026-12-14), and
  `kb merge <folder>` (ADR-38.2.1; amended on 2026-12-14);
- `files`, too: `setup declare --debt`, `--fix`, `--history` and `--exclude` (ADR-26.2.25.3; built on 2026-11-20), each
  naming a folder or a file the declaration brings findings into, or a pattern written from one, so the shell
  completes the path and the user types any `**`; no engine read, since the folders that need an answer are known only
  once the debt is computed;
- `registry`: `status <registry>`, `mint <registry>`, `setup detect <registry>…`, `registry move|migrate
  <registry>`, `ledger reset <registry>`, `setup converge --new-ledger` (ADR-2.2), `find <registry>`;
- `entry`: `retire <id>`, `relink <id>`, `ledger restore <id>`;
- `address`: `resolve <address>`, `fix confirm <address>…`;
- `term`: `brief <term>`, `retire --by`;
- `name`: `retire --name`, `fix name <old> <new>`, `ledger restore --name`;
- `pair`: `fix renumber <from>=<to>…`;
- `tree`: every `--tree`;
- `none`: every other operand and value: a title, a reason, a template, a new key, prefix or alias, a number, a
  digest, a commit of a Ledger, a client name, the text of `system hint`, `system complete`'s words, a view's name
  (`kb export <view>`); and every typed
  confirmation of a red button, `ledger reset|purge|restore --confirm`, `--digest`, and `ledger purge <registry>`,
  the key of a Registry no longer declared. A typed key exists so that a red button is applied by a person who typed
  what it destroys (ADR-26.2.9); a Tab would type it for them.

- `revision`: `setup horizon <commit>` (ADR-26.2.22), the revisions of `tree` alone: `HEAD`, the local branches and
  the tags.

### 2.6. Ids, sections and continuations

- **One rule, two doors.** The ids and sections a shell completes are those the editor's completion lists for the
  same text (UG-5.1), computed by one function of the text before the cursor: after a declared prefix and `-`, the
  Registry's allocated numbers, ascending, retired ones described `retired: <title>`, released ones left out; after
  an Address that resolves and `.`, the nodes directly under it, in document order. The shell's candidate is the whole
  Address (`ADR-26.2`), where the editor inserts its last segment.
- **A word with no `-` yet** completes, for `entry`, `address`, `term` and `pair`, to the declared prefixes, each a
  stem ending in `-` (`ADR-`), in byte order, described by its Registry's title.
- **The Global registry's prefix is never proposed, and nothing after it**. A name is cited by
  its name, never by its number (RUL-172, ADR-23.2.10), and the editor proposes nothing after that prefix (AC-433):
  its stem is in no answer, and a word that starts with it answers `words` with no candidate. A name completes as
  itself, through `term` and `name`.
- **One Address with nodes under it**, for `address`, `term` and `pair`, is answered with its stem: `tessr brief
  ADR-6` with no other id starting so answers `ADR-6` and `ADR-6.`, the stem described `<n> more`, the number of nodes
  directly under it; the shell inserts nothing more and lists both, and a `.` descends.
- **More than 200 candidates** (the editor's cap) answer their continuations, never a truncated list: with `L` the
  longest prefix all candidates share, each candidate's first `len(L) + 1` characters, or the candidate itself when
  it is `L`, each kept once, in byte order. A continuation that is itself a candidate keeps its description; any
  other is a `stem` described `<n> more`, the number of candidates it stands for. The answer then holds at least
  two lines, so the shell inserts `L` and lists them: `tessr brief AC-` in a Registry of 355 ids lists `AC-1` to
  `AC-9`, and one more digit narrows it.

### 2.7. Cost and failure

- **The static positions need no engine**: groups, commands, options, `choice`, `files`, `folders`, `none`. They read
  the parser alone and no repository.
- **A position of an engine kind costs one engine request**, `POST /v1/complete` with `{"kind", "word"}` in place of
  the editor's `{"path", "line", "character"}`, read on the working tree. It never fetches (the lazy fetch of
  ADR-26.2.8 is not run), and writes no file of the tree, no Ledger and no ref; it reads the warm graph the editor
  reads (ADR-25.2.10).
- **The deadline is 1 000 ms, counted from the callback's start**, the same bound and the same primitive as the
  Prompt hint's (ADR-22): the request is sent without waiting for an engine, and an answer read after the deadline is
  dropped. The answer is then `unanswered`. The engine finishes the read it was sent and keeps the graph it built, so
  the next Tab is answered warm.
- **The deadline is one instant, and no part of the read waits past it**. The instant is the
  callback's start plus 1 000 ms on the monotonic clock. Each socket operation of the read waits at most the time left
  to that instant when it begins, so a go-ahead or a part of an answer received before the instant does not extend the
  wait. The build of 2026-12-02 gave each operation the time that was left when the request began: on Linux, the
  door called in one process against a test engine returned after 1 453 ms where the go-ahead came 700 ms after the
  request and the answer 700 ms after that, and after 10 421 ms where an answer of 27 bytes came one byte every 400 ms:
  a Tab frozen past the second this section promises. The Prompt hint reads through the same primitive (ADR-22). *What breaks
  if this is wrong*: an engine that is slow and not silent, the case of a loaded machine, holds the terminal for as long
  as it keeps sending.
- **The start the deadline counts from is the door's, not the spawn's**. The door counts
  from its first instruction: the interpreter's start and exit are the OS's, and no clock of the door's covers them.
  Counted from the spawn, the wait left for the engine would shrink by the interpreter's start, the more the more loaded
  the machine, and nothing would be left to give where that start alone passes the deadline. So AC-363 proves the
  deadline by order and by the door's own clock, on any machine at any load, with no upper bound on a time counted from
  the spawn: the callback has exited while the engine still holds its request, it exits no sooner than its deadline, and
  a door whose start is 1 000 ms old sends nothing. *What breaks if this is wrong*: a bound of 1 500 ms from the spawn
  in a suite run by 16 workers measures the desk; and a test that expects candidates under the 1 000 ms deadline fails
  whenever the desk is slow, which is what the completion tests did under 16 workers on Windows (the failure records of
  the Windows run of 2026-12-02: `unanswered` where `words` was expected, and the bound from the spawn in no failure).
- **The whole callback's time, which is what a Tab costs, is published and not asserted** (decided, not built): from
  spawn to exit, on an idle machine, the runs in series, on the Linux reference machine and on the Windows one, as the
  Prompt hint's latency is (ADR-22). Against an engine that holds its answer, the 95th percentile is under 1 500 ms; at
  or above it, the deadline's value is reopened here, and no test fails. *What breaks if this is wrong*: with no
  published time, a slower start of the interpreter or of the command line's imports lengthens every Tab and no gate
  sees it, since the suite no longer bounds the spawn.
- **No engine running**: the callback requests a start, does not wait for it, and answers `unanswered`. The Tab after
  the engine is ready completes in full.
- **Outside a Tessera working tree** (no git working tree, or one whose `.tessera/registries.toml` does not exist),
  an engine kind answers `words` with no candidate, and no engine is started: a Tab in an unrelated repository never
  starts a background process. The test reads the working tree's file because it needs no engine; a branch checked
  out without the configuration completes no id.
- **No configuration can be read** (the engine's `unanswered` of UG-5.1): `words` with no candidate.

### 2.8. Determinism

- **The same words at the same coordinate print the same bytes.** A static answer is a function of the build and the
  words. An engine answer is a function of the words and its stamp: two answers that carry the same `coordinate` and
  `ledger_digest` on their first line are identical. `unanswered` is the one answer that depends on timing, and it
  says so: it is never a list that happens to be short.
- **The order is fixed by this record**, never by a hash or a file system: subcommands in the command table's order,
  options in byte order of their long forms, `choice` in its declared order, the kinds as their table says, ids in
  ascending number, sections in document order, prefixes and names in byte order. The scripts keep it (section 2.2).

### 2.9. Installation

- **`tessr init` and `tessr setup agents` do not offer it.** Completion is the user's, set once per shell on a
  machine, and `init` runs once per repository: its last line, and the `next` of `init --json`, mean "this
  repository is set up" (ADR-26.2.3), and a completion line would break that meaning for every user who already has
  it. `setup agents` writes for agents, who type no Tab.
- **The line that loads it**, printed by the terminal notice of section 2.1 and by `tessr system completion -h`, each
  runs as printed (AC-39) and twice harmlessly:
  - bash: `grep -qxF 'source <(tessr system completion bash)' ~/.bashrc || echo 'source <(tessr system completion
    bash)' >> ~/.bashrc && source <(tessr system completion bash)`;
  - zsh: the same with `~/.zshrc` and `zsh`;
  - fish: `mkdir -p ~/.config/fish/completions && tessr system completion fish >
    ~/.config/fish/completions/tessr.fish`, which fish loads at the next Tab.

  bash and zsh regenerate the script at each new shell, so it always belongs to the build installed; fish keeps a
  file, which section 2.2's rule (no candidate in the script, an unknown mode is no answer) keeps correct across
  builds.
- **The user guide's chapter on the command line** (UG-19.4) gains a section, "Completion in your shell", with these
  three lines.

### 2.10. Staying correct

- **No second list.** Every static candidate is read from the parser `tessr` parses with, which is built from the
  command table: groups, commands and subcommands from the table, options and their `choices` from the parser, the
  actions from `Command.actions`, the descriptions from the lines the help prints, `help` and `--version` from the
  constants the door reads before the parser. A command added to the table completes with no other edit.
- **A kind is declared where the operand is.** The parser's build refuses an operand, or an option that takes a
  value, declared with no completion kind, as the table's build refuses a line too long for the help: an operand
  cannot reach a build without saying what completes it.

## 3. Why

- **The program answers, not a generated script.** A static script would hold a second copy of the command table,
  stale at the next verb, and could not know an id. *What breaks if this is wrong*: a script that offers a removed
  word (ADR-26.2.11 removed nineteen) and never an id.
- **`system`, not `setup` and not a top-level word.** `setup` holds the acts that install Tessera into a repository
  (ADR-26.2.22); completion is the user's, belongs to no repository, and its script is run by the shell, which is a
  program. A top-level `completion` would be a seventeenth top-level word for an act done once per machine, the reason
  ADR-26.2.22 rejected a top-level `clear`. *What breaks if this is wrong*: a user who types `tessr completion bash`
  out of habit from kubectl is refused; the refusal lists `system`, whose short-help line names shells.
- **A deadline, not a wait.** Measured on this repository on 2026-11-17 (8
  cores, WSL2, Python 3.12): the callback's static path, a process that imports the command line and builds its
  parser, takes 50 ms median over 11 runs; a fresh process that reads `POST /v1/complete` from a warm engine, 184 ms
  median and 221 ms at most over 21 runs; the same read after a change of the warm graph's key, 730 ms; an engine's
  cold start under `tessr status`, 6 457 ms. A deadline of 1 000 ms answers every warm Tab and the first Tab after an
  edit, and never freezes the line longer than a second; waiting for a cold start would freeze it six seconds. *What
  breaks if this is wrong*: too short, the first Tab after every edit offers nothing; too long, a Tab after an idle
  period freezes the terminal.
- **`unanswered` is a mode, not an empty list.** Determinism is a property of an answer at its coordinate; an answer
  the deadline cut is no answer, and must not be readable as one. *What breaks if this is wrong*: a test, or a user,
  reading "no candidate" as "no such id".
- **Continuations past 200.** A truncated list makes the shell insert the prefix the kept candidates share, which the
  dropped ones may not: `tessr brief AC-1` could become an id that does not exist. *What breaks if this is wrong*: a
  Tab that types a wrong Address.
- **One function for the shell and the editor.** *What breaks if this is wrong*: `ADR-6.` lists in the terminal
  sections the editor does not, or retired ids one door hides.

## 4. Consequences

- **Rewritten in place when this record is built:** ADR-26.2.1 (the row of `system` gains `completion` and
  `complete`), ADR-26.2.2 (the line of `system`), ADR-26.2.6 (the list of what `system` holds); AC-283, whose short
  help and `help --all` bytes change by those lines; UG-5.1, whose completion row states that the shell's
  completion lists the same ids; UG-19.4, the new section.
- **The engine's `POST /v1/complete` takes a second body**, `{"kind", "word"}`, and the editor's position body is
  unchanged; one function serves both.
- **The parser declares a kind on every operand and valued option**, a field each `add_argument` of `_parser()` gains.
- **The tests need zsh 5.1 and fish 3.1 beside bash 4.4** on the CI runners: each script is proved in its own shell,
  bash through its completion variables, zsh through `zpty`, fish through `complete -C`.
- **The cost**, estimated: one slice for the callback, its kinds and the engine body; one for the three scripts and
  their tests in each shell.

## 5. Alternatives rejected

- **A script generated with the static words in it**, Cobra's first generation: a second list, and no live names.
- **`tessr setup completion <shell>`**: `setup` acts on a repository; and its short-help line, `declare, detect,
  validate, converge, hooks, agents, history, clear` once ADR-26.2.22 is built, is 79 characters already.
- **A hidden callback, Cobra's `__complete`.** A flag on the table that only one command uses, to hide a word from a
  group that is plumbing by definition.
- **Titles in bash**, Cobra's trick of padding each candidate with its description while a list is shown: the
  inserted prefix is then computed on padded strings, a source of wrong insertions; bash shows words, and `tessr
  brief` shows the title.
- **Waiting for a cold engine.** Section 3.
- **The first 200 candidates and a mark of truncation.** Section 3; no shell has a channel for the mark.
- **A second engine row, `/v1/words`.** Two rows would be two functions, and the editor and the shell would drift.
- **The door reading the Ledger refs itself, with no engine.** Ids with no title, retired and released ones guessed
  again outside the rules that state them, and a second reader of the Ledgers beside ADR-3's one engine per clone.
- **Completing `--confirm` and the other typed keys.** Section 2.5.
- **`tessr init` naming the completion line.** Section 2.9.
- **PowerShell at launch.** Its script is small (section 2.2), but it belongs to the Windows port, which comes after
  the repository goes public, and on Linux and macOS its users are few.

## 6. Acceptance criteria

- AC-356 — tessr system lists completion and complete, and the short help's system line names shells
- AC-357 — tessr system completion prints a script for bash, zsh or fish with no repository and no engine, and on a terminal names the line that loads it
- AC-358 — tessr system complete answers the words after -- in one fixed format, exits 0 and writes nothing on standard error, whatever the words
- AC-359 — Every group, command, subcommand and option completes by prefix from the parser that parses them, and an operand with no completion kind fails the build
- AC-360 — A closed set of values completes from the parser, a path is left to the shell's own completion, and no other position falls back to file names
- AC-361 — Registry keys, ids with their titles, sections, declared names and revisions complete from one engine read, the ids and sections as the editor's completion lists them
- AC-362 — More than 200 candidates answer their continuations, never a truncated list
- AC-363 — A completion that needs the engine waits at most 1 000 ms, starts no engine outside a Tessera working tree, never waits for a start, never fetches and never writes
- AC-364 — The same words at the same coordinate print the same bytes, in the order the contract fixes
- AC-365 — In bash, zsh and fish a Tab inserts what the callback answered, a name with blanks as one word, and nothing when tessr fails
