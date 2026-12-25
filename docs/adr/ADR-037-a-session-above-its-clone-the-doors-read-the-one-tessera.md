# ADR-37 — A session above its clone: the doors read the one Tessera clone below the folder they start in

## 1. Context

An agent session is often opened at a folder that holds several repositories: a plain folder of clones, or a
repository whose own files are not Tessera's and whose children are (a superproject). Every door locates its clone the
same way, `git rev-parse --show-toplevel` from the folder it starts in, and from such a folder none finds one. Measured
on 2026-12-11 at build `65a135b4a2d4`, from a plain folder holding 13 public repositories, one of them a Tessera clone:

| Door | Answer at the folder |
|---|---|
| `tessr brief`, `tessr status`, `tessr system hint <text>` | `E-GIT`, exit 2 |
| the Prompt hint's hook | nothing, exit 0 |
| the MCP door | its `initialize` answered with JSON-RPC error -32000, `E-GIT`, and the process exits 1 |

From a superproject, a git repository that declares no registries and lists its children in its `.gitignore`, every
read is refused `E-CONFIG-SOURCE`, whose `next:` line reads "restore the file, or declare the registries again with
init": it tells the user to make the superproject a Tessera repository, when the clone is one folder down.

So a session opened one folder above its clone gets no pointer, and searching files is all it has. That search is
weaker there than inside the clone: in the same folder, a common declared name, `Address`, is matched in 1 110 files
against 125 in Tessera's repository alone, and in the superproject layout the parent's ignore file hides the
children's files from a search that honours it.

The language server already serves every Tessera clone below a window's folders (ADR-25.2.1). It learns each clone from
a document the editor opens, and it never searches a folder for its clones. An agent session has opened no document
when its first prompt is sent, and the Prompt hint answers that prompt.

## 2. Decision

Decided on 2026-12-11, built on 2026-12-12 (AC-552 to AC-557).

### 2.1. Which clone a door reads

A door's folder is the directory it starts in: the command line's working directory, the MCP door's, and the Prompt
hint hook's, which Claude Code starts in the session's folder.

1. **The folder's own clone, as today.** When the folder lies in a Tessera clone, that clone is read, and nothing below
   the folder is looked at. A clone nested in it stays its own (ADR-25.2.1).
2. **A clone whose configuration was deleted is not looked past.** When the folder lies in a git working tree whose
   root holds no `.tessera/registries.toml` while its `HEAD` commit does, the door refuses `E-CONFIG-SOURCE` as today,
   its `next:` line rewritten: "restore the file: git checkout HEAD -- .tessera/registries.toml", or, where a change of
   the file is staged, the words of ADR-26.2.24.2. Serving a clone found below would hide the damage.
3. **Otherwise, the Tessera clones below the folder** (section 2.2):
   - **one**: it is read as if the door had started in it, with the three differences of section 2.3;
   - **several**: none is chosen (section 2.4);
   - **none**: the door refuses as today, `E-GIT` in a folder that is no git working tree; in one that declares
     nothing, `E-CONFIG-SOURCE` with its `next:` line rewritten: "if the project has a clone elsewhere: run the
     command inside it; if this repository is the project: tessr init".

   The two rewritten lines replace today's one, "restore the file, or declare the registries again with init", by
   reading what the `HEAD` commit holds: the file deleted from a clone is restored, and a repository that never
   declared registries is never told to declare them "again".

`tessr init` and `tessr setup` act on the folder's own repository, which is what a user runs them for in a
superproject: they never look below the folder, and refuse as they do today.

### 2.2. Finding the clones below a folder

- **A candidate** is a directory 1 or 2 levels below the folder that is a Tessera clone: it holds
  `.tessera/registries.toml` as a regular file and `.git` as a directory or a file, so that a linked worktree and a
  submodule count.
- **Not read**: a name that begins with `.`; a symbolic link, never followed, so no walk loops and no clone is counted
  twice under two names; the inside of a candidate. No ignore file is read: the search reads directory entries and
  never a file's content, and a superproject's ignore file lists the very children it holds.
- **Bounded by count, not by time.** The folder's entries are read, then those of each directory at level 1 that is no
  candidate; each directory is read whole, its names in byte order. At most 10 000 entries are read in all. Past that
  bound the door refuses `E-ROOT-WIDE` and reads nothing: a clone found before the bound is not known to be the only
  one. A count gives the same answer on every run over the same folder; a time bound would give one answer on a warm
  disk and another on a cold one.
- **No list is kept.** Each command, each prompt the hint reads and each start of the MCP door searches again, so no
  list ages: a clone added during a session is found at the next prompt, and by the MCP door at its next start.
- **Its cost**, measured on 2026-12-11 (WSL2, ext4, 8 CPUs, 7 runs each): the 13-repository folder above, 257 entries
  read, 1 candidate, 0.4 ms warm and 14 ms on the first run; a folder of 280 entries holding 194 Tessera clones,
  worktrees of two repositories, 1.4 ms warm and 66 ms on the first run.

### 2.3. One clone below the folder

The clone is read as if the door had started in it. Three things differ.

- **Paths are the folder's.** Every path an answer writes that names a file or folder of the clone, in a field of its
  own or at the start of a location (`docs/doc/DOC-1.md:3`, `.tessera/registries.toml#project.name`), is written
  relative to the door's folder: `widget/docs/doc/DOC-1.md:3`. The door sends the clone's path from its folder,
  `widget`, with each request, and the engine writes every path from it, so the door holds no logic of an answer
  (ADR-12.2). Nothing else of the answer changes: no Address, title, count, bound or coordinate.
- **The answer names the clone.** A JSON answer holds one field more, `"clone": "widget"`, the clone's path from the
  folder with `/` between its parts; a text answer begins with the line `clone: widget, below this folder`. The field
  and the line are absent when the folder lies in the clone, so no answer read inside a clone changes.
  - **The Prompt hint's note** names it in its header, which begins "tessr system hint: declared addresses this prompt
    names, in the Tessera clone widget below this folder." and goes on as it reads in the clone. The notice the user
    sees does not change, and keeps its 96 bytes.
  - **The MCP door's `instructions`** gain one sentence after their first paragraph: "This session's folder is no
    Tessera clone: this door reads the one below it, widget, and every path in its answers is relative to this
    folder." The admission reads the clone's `[mcp]` table, and the kill switch is the clone's (ADR-12.2).
- **Reads only.** At the folder, a door serves `brief`, `resolve`, `status`, `check`, `system hint` and `system mcp`,
  and `find` once it is built (ADR-36). Every other command that needs a clone is refused `E-ROOT-WRITE`, and nothing
  is written; its `next:` line is the same command run in the clone, `cd widget && tessr <the same arguments>`, each
  operand quoted as every command a message writes is (UGD-20.1): `cd widget && tessr mint doc "Next step"`. A
  command that changes a clone changes the one its user chose, and starting a session one folder above a clone is no
  such choice. `explain`, `help` and the completion commands need no clone, as today.

### 2.4. Several clones below the folder

None is chosen. A read is refused `E-ROOT-CLONES`, exit 1. The refusal names the candidates by their path from the
folder, in byte order, at most 10, then `(+<k> more)`; its `next:` line reads "run the command inside the clone it is
about, one of: gadget, widget", with the same names. The MCP door answers its first request with that refusal, as it
answers `E-GIT` today. The Prompt hint prints nothing on a prompt, as it does today at such a folder; the session's
start says once what the folder holds (section 2.5).

A workspace that holds several worktrees of one repository is refused like any other: they are several clones, each
with its own working tree, and the door does not know which one the session is about.

### 2.5. The session's start says what the folder holds

At a folder above its clones, a prompt that names nothing gets nothing, as inside
a clone, and an agent could not tell that silence from a folder where there is no Tessera at all. So the `SessionStart`
hook (ADR-22.2), which prints nothing today, prints once, at the session's start, one note for the agent and one notice
for the user, when the folder is no Tessera clone and the search of section 2.2 finds something below it:

| Below the folder | The note, `additionalContext` | The notice, `systemMessage` |
|---|---|---|
| one clone | `tessr: this folder is no Tessera clone; tessr and its MCP door read the one below it, widget, and every path they print is relative to this folder.` | `tessr: reading the Tessera clone widget, below this folder` |
| several | `tessr: this folder is no Tessera clone, and 3 lie below it: gadget, group/gizmo, widget. tessr and its MCP door read none of them here: run tessr inside the one the task is about.` | `tessr: 3 Tessera clones below this folder, none read here` |
| past the bound | `tessr: this folder is no Tessera clone, and the search for one below it stopped at 10 000 entries. tessr and its MCP door read none here: run tessr inside the project's clone.` | `tessr: no Tessera clone read here, the folder is too wide` |

- **Bounded.** The names are those of `E-ROOT-CLONES`, in byte order, at most 10, then `(+<k> more)`; a name over 64
  bytes is cut at a code-point boundary and ends with `…`. The note holds at most 1 024 bytes. The notice holds at
  most 96: the one clone's name in it is cut further, the same way, until it fits.
- **Nothing else changes.** In a folder that lies in a clone, and in one with no Tessera clone below it, the session's
  start prints nothing, as today: silence at the start then means no Tessera clone here or below. *Amended* on
  2026-12-13: but the note and notice of the session's fetch, in or above a clone that never
  fetched its ledgers (ADR-22.2.5). A prompt is answered by section 2.3's rules or not at all; no prompt carries this
  note.
- **It never blocks.** The hook exits 0 in every case, under the hint's deadline of 1 000 ms, the search included; at
  the deadline or on any failure it prints nothing. It still requests the clone's engine start without waiting, where
  there is one clone. *Amended* on 2026-12-13: it then waits for that engine within the same
  deadline to ask for the session's fetch (ADR-22.2.5), and an engine that has not answered by the deadline leaves the
  note and notice of this section, alone.
- **Why once, at the start, and not on each prompt.** The note answers a question about the folder, which does not
  change within a session, not about a prompt. Printed on every prompt, it would add the same line to the agent's
  context at each turn, the noise the hint's "no match, no output" exists to avoid. **What breaks if this is wrong:** a
  clone added below the folder during the session is not announced, though the next prompt's hint and every command
  read it (section 2.2); and an agent that discards the start's context loses the note, and is where it is today.

### 2.6. Determinism and latency

- **Deterministic.** An answer read at the folder is a function of the inputs the same read has in the clone
  (ADR-12.2, ADR-22.2) and of the folder's directory entries to level 2. The same layout gives the same bytes.
- **The Prompt hint's budget holds at the folder.** Its latency measurement adds 20 prompts sent from a
  folder of at least 20 repositories, one of them this repository's Tessera clone, under the same budget: a 95th
  percentile under 500 ms. The deadline stays 1 000 ms counted from the door's start, the search included.

### 2.7. What breaks if this is wrong

- **The one clone is not the repository the prompt is about.** A prompt about another repository's "ADR 12", in a
  folder holding one Tessera clone and repositories that declare nothing, gets pointers into the clone. The note's
  header and every answer name the clone; the other repositories' documents are not Tessera's to point at.
- **A second clone below the folder ends every read** until the session moves into one: a workspace of worktrees gets
  refusals where it got refusals before, `E-ROOT-CLONES` in place of `E-GIT`, now naming where to go.
- **A clone 3 levels down is not found**, and the door refuses as it does today.
- **A path the engine writes without the clone's path** opens nothing from the folder, and the agent spends a call to
  find the file. The criterion's equality over every read, against the same read in the clone, finds such a path.

## 3. Why

- **One candidate is answered, several are not**, as the language server answers a read that names no clone only in
  its one candidate (ADR-25.2.1), and as the MCP door never guesses an id (ADR-12.2). A clone chosen among several
  by order or by nearness answers about the wrong repository with nothing to say so.
- **The agent doors search, the language server does not.** The language server learns its clones from the documents
  an editor opens, and refused a search with no bound and a list that ages (ADR-25.2.1). An agent's first prompt comes
  before any document is opened, and the Prompt hint answers that prompt or nothing. The search here has a bound, two
  levels and 10 000 entries, and keeps no list.
- **Paths from the folder**: an agent joins a path it reads to its session's folder before it opens the file. With
  paths relative to the clone, every open of a file named by an answer fails once from the folder, and succeeds once
  the agent adds the clone's path. With paths from the folder, a read there costs the calls it costs in the clone.
- **The engine writes the paths**: it writes every answer of every door, so a path rule held there is held once
  (ADR-3, ADR-12.2).
- **Reads only**: a read at the folder answers what the same read answers in the clone, and a write's target is the
  user's choice to make.

## 4. Consequences

- **The case of several clones belongs to the merge.** A Knowledge base of several repositories is the merge's
  decision record (ADR-30.4), not written. What it inherits from this record: the search of section 2.2, the paths
  of section 2.3, the `clone` field, and reads only at a folder. What it must decide that this record does not: what
  a bare Address means when two scopes hold it (ADR-33.2.1), how the Prompt hint matches a name that several of them
  declare within its 5 items, whether citers are counted across them, and which of several clones of one Scope, its
  worktrees, is read. It replaces `E-ROOT-CLONES` for the reads it can merge.
- **The language server does not change**: it serves the clones below a window's folders as ADR-25.2.1 decides.
- **Where the plugin loads is the host's.** A plugin installed in a clone loads in a session opened in that clone;
  a session at the folder above loads one installed for the user or for that folder, or given with `--plugin-dir`. This
  record makes such a plugin answer at the folder; it does not change what `tessr setup agents` writes.
- **Three error codes**, `E-ROOT-CLONES`, `E-ROOT-WIDE` and `E-ROOT-WRITE`, exit 1, each with its page among the
  errors by code.

## 5. Alternatives rejected

- **A workspace file declared at the folder**, listing its clones: one source of truth and no search, but a session
  at a folder nobody declared, the common case, stays without pointers, and the list ages as clones come and go.
- **A search with no depth bound, or a time bound**: the first walks the whole tree on every prompt, the second
  answers differently on a warm disk and a cold one.
- **Following symbolic links**: a link to a clone counts it twice, and a link to a parent loops.
- **Honouring ignore files**: a superproject's own ignore file lists the children the search is for.
- **A note on every prompt at a folder of several clones**: the same line at each turn, for a fact that does not
  change within a session (section 2.5).
- **Choosing among several clones** (the first by name, the nearest, the last used): each answers about a repository
  the session may not be about, and says nothing of it.
- **Paths relative to the clone, with the clone named once**: one failed open for every file the agent reads from
  an answer.
- **Writing the paths in the doors**: four doors holding one rule, and a door that knows an answer's fields.
- **Serving writes at the folder**: a mint or a draft lands in a clone the user did not choose.
- **MCP `roots`**: the MCP door ignores them (ADR-12.2), and the session's folder is the one root Claude Code sends.

## 6. Acceptance criteria

- AC-552 — A command run in a folder that is no Tessera clone reads the one Tessera clone below it
- AC-553 — Read from the folder above its clone, every answer is the clone's own, its paths written from the folder
- AC-554 — The Prompt hint and the MCP door at the folder above their clone name the clone they read
- AC-555 — With several Tessera clones below the folder, or more entries than the search reads, no clone is read
- AC-556 — A command that changes a clone is refused at the folder above it, and its next line runs it inside
- AC-557 — E-CONFIG-SOURCE's next line says what the HEAD commit holds
