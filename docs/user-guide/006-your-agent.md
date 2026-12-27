# UG-6 — Your agent: the Prompt hint, the plugin and the MCP door

With Tessera, a coding agent reads a document by its Address, in a bounded answer, where it would otherwise grep. The
commit hook checks what it writes as it checks you.

One command gives your agent the registries. Here the repository holds two decision records and a glossary:

<!-- replay
cat > build-acme.sh <<'SCRIPT'
git init -q --bare -b main "$1.git"
mkdir "$1" && cd "$1" && git init -q -b main
mkdir -p .tessera docs
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "acme"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n}-{title}.md"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Lexicon"' 'files = ["docs/glossary.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' 'aliases = "Aliases"' > .tessera/registries.toml
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n' > docs/glossary.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin "../$1.git" && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
SCRIPT
cat > write-acme.sh <<'SCRIPT'
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Cache |  | The read cache that DEC-2 decides. |\n' > docs/glossary.md
printf '# DEC-1 — Use Postgres\n\n## Decision\n\nStore jobs in Postgres.\n' > docs/decisions/DEC-1-use-postgres.md
printf '# DEC-2 — Cache reads\n\n## Decision\n\nReads go through a Cache in front of the database DEC-1.decision chose.\n' > docs/decisions/DEC-2-cache-reads.md
mkdir -p src && printf '# The read cache of DEC-2.\n# Cache entries expire after 30 seconds.\nCACHE_SECONDS = 30\n' > src/cache.py
git add docs src && git commit -q -m "Cache reads" && git push -q origin main
SCRIPT
sh -e build-acme.sh acme
cd acme
tessr setup hooks > /dev/null
tessr mint decisions "Use Postgres" > /dev/null
tessr mint decisions "Cache reads" > /dev/null
tessr mint lexicon "Cache" > /dev/null
sh -e ../write-acme.sh
-->
<!-- replay: in acme -->

```
$ tessr setup agents
wrote AGENTS.md
wrote CLAUDE.md
wrote llms.txt
wrote .claude/skills/tessera/SKILL.md
wrote .claude/skills/tessera-map/SKILL.md
wrote .claude/plugins/tessera/.claude-plugin/plugin.json
wrote .claude/plugins/tessera/skills/tessera-lookup/SKILL.md
wrote .claude/plugins/tessera/hooks/hooks.json
wrote .claude/plugins/.claude-plugin/marketplace.json
wrote .tessera/registries.toml
load the Claude Code plugin for one session:
  claude --plugin-dir .claude/plugins/tessera
or install it, to keep it:
  claude plugin marketplace add ./.claude/plugins
  claude plugin install tessera@tessera-acme
[mcp] admits claude-code once this commit lands on main
an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on main makes every branch draft
next: git add AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md .claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json .tessera/registries.toml && git commit -m "Set up Tessera for agents" -- AGENTS.md CLAUDE.md llms.txt .claude/skills/tessera/SKILL.md .claude/skills/tessera-map/SKILL.md .claude/plugins/tessera/.claude-plugin/plugin.json .claude/plugins/tessera/skills/tessera-lookup/SKILL.md .claude/plugins/tessera/hooks/hooks.json .claude/plugins/.claude-plugin/marketplace.json .tessera/registries.toml && git push origin main
```

Run its `next:` line, which commits what it wrote and lands it on your Default branch. It writes:

- an instruction block in `AGENTS.md`, or in `CLAUDE.md` when your project holds that file alone, and the registries in
  `llms.txt`. It asks before it adds its block to a file your project already holds. When it writes its
  block into `AGENTS.md` for the first time and the repository holds no `CLAUDE.md`, it also creates one, whose one line,
  `@AGENTS.md`, makes Claude Code load the block;
- two skills in `.claude/skills/`: `tessera` (how to create, cite and check) and `tessera-map` (how to survey an
  existing repository, UG-2);
- the Claude Code plugin in `.claude/plugins/tessera`;
- the `[mcp]` table of your configuration, which admits Claude Code to the MCP door.

Where `.claude/skills` is a link to another folder of the clone, the files go there, and the `git add` line names them
there. When `CLAUDE.md` is a link to `AGENTS.md`, it stays one. Any other link in the place of a file that `tessr`
writes here is refused, and nothing is read or written: put the text in `AGENTS.md`, and make `CLAUDE.md`, and any name
of your own, a link to it.

Run it again whenever you change the registries, and after you upgrade `tessr`. It writes the skills and the plugin
again whole, without asking: an edit of yours in them is lost if you have not committed it. Your own text around the
blocks in `AGENTS.md`, `CLAUDE.md` and `llms.txt` stays. Everything it writes is under the MIT-0 licence: your copy is
yours.

In depth: UGD-6 (each tool's input and answer, bounds, eras, the rate limit, the hint's matching).

## 1. What the instructions tell an agent

Any agent that reads `AGENTS.md` gets the rules, whatever its host: never choose an id, take numbers with `tessr mint`
only, read `tessr brief <id>` before citing it, run `tessr check` before committing, and do what a `next:` line says.
It is told to ask you before it retires, resets or purges anything, to draft unless you told it not to, and never to
validate a draft (UG-3).

The check refuses an invented id or a file numbered by hand, at the commit and in CI, as it would for you.

If the agent will take numbers or end documents, put it on a drafting branch first (UG-3).

## 2. The Claude Code plugin

Claude Code does not load a plugin from a project's folder by itself. For one session:

<!-- replay: not run: Claude Code, which the replay does not run -->

```
claude --plugin-dir .claude/plugins/tessera
```

To keep it: `claude plugin marketplace add ./.claude/plugins`, then `claude plugin install
tessera@tessera-<project.name>`. Each collaborator runs both in their own clone.

The plugin gives the agent four things: `check`'s errors after each edit of a markdown file, the MCP door, a lookup
skill that tells it to ask for the short brief first, and the Prompt hint.

## 3. The Prompt hint

The Prompt hint reads each prompt you send to Claude Code. When the prompt names something your repository declares,
an Address, a declared name or most of a document's title, the agent gets a short note of pointers and you see one
line under your prompt. For the prompt `how do cache reads expire?`:

<!-- replay: not run: the line Claude Code shows under a prompt, from the hook's JSON answer, which the replay does not show -->

```
tessr: 2 relevant: "cache"; DEC-2 "Cache reads"
```

The note the agent reads is what `tessr system hint` prints for the prompt:

<!-- replay
git add . && git commit -q -m "Set up Tessera for agents" && git push -q origin main
-->

```
$ tessr system hint "how do cache reads expire?"
tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or name> shows where each is written; read those lines before you answer.
- "Cache" (name "cache")
- DEC-2 "Cache reads" (title words "cache reads")
```

A pointer is never an answer: the agent briefs the node before it relies on it. A prompt that names nothing gets
nothing. A mistyped id gets the near miss:

```
$ tessr system hint "what does DEC-20 say?"
tessr system hint: declared addresses this prompt names. Pointers, not answers: tessr brief <address or name> shows where each is written; read those lines before you answer.
- DEC-2 "Cache reads" (did you mean, for "DEC-20")
```

What to know about it:

- An Address and a declared name always match, whatever the case, and a name also in its plural. A title matches only
  when the prompt holds a run of its words that includes its least-used ones. To be sure, write the Address.
- A word one letter from a declared name, of at least 6 letters and with its first, that none of your documents writes
  in prose, gets the name as a near miss: `the adress` gives `"Address" (did you mean, for "adress")`. A word your
  documents only write in code or between double quotes is not their prose. Words in your prompt's code never get
  one. A quoted or backticked span gets a name only when it is that name misspelt, so `"Ledgr"` gets Ledger and a
  quoted `"thanks"` gets nothing.
- A prompt in another language matches names and never an English title. Declare an alias in that language and it
  matches too.
- Your project's own name, as `project.name` declares it, names nothing even when your glossary declares it: it is in
  nearly every prompt. Write its Address to point at it.
- It never blocks a prompt, gives up after one second, and changes nothing. Your prompt goes to the local engine
  only, and is written nowhere.
- A hint that is not the whole answer says so on its last line, and your notice ends with it. In a clone that never
  fetched its ledgers it names no Address, and its line names `tessr system fetch`. While tessr is still reading the
  tree's documents, after a fresh clone or a large edit, matches by name or title may be missing. When no hint comes,
  one line says why: the engine is starting, it did not answer within one second, it cannot be reached, or it
  refused the prompt (UGD-6.8.4).
- In a clone that never fetched its ledgers, the session's start fetches them once from the clone's own remote, in the
  background and with no credential prompt, and says so; until it ends, the hint answers `unfetched` (UGD-6.8.5).
- The note holds at most 5 items and 1,024 bytes.
- Started in a folder above your clone, with one Tessera clone 1 or 2 levels below it, it reads that clone and its
  note's header names it. At the session's start you see once what the folder holds: the clone read, the clones it
  does not choose between, or a folder too wide to search (UG-19.5, UGD-6.8.3).
- It has no switch of its own. To turn it off, disable the plugin or Claude Code's hooks.

Try it by hand with `tessr system hint "<a sentence naming something you declared>"`.

## 4. The MCP door

Through the MCP door, `tessr system mcp`, an agent reads what `tessr system hint`, `tessr resolve`, `tessr brief` and
`tessr check` answer.
The door never writes and never takes a number. In a clone that never fetched its ledgers, its first read waits while
Tessera fetches them from your clone's own remote. Started in a folder above your clone, it reads the one
clone below and says so in its instructions; that clone's Default branch admits the host (UGD-6.1).

Its tools, in the order `tools/list` lists them:

| Tool | Answers |
|---|---|
| `hint` | the Prompt hint for the user's message: the declared addresses and names it mentions, with their titles, never a document's text; for a host that runs no hook |
| `resolve` | the file and lines of one Address |
| `cites` | what an Address cites |
| `citers` | what cites an Address |
| `brief` | everything declared about an Address or a name, one hop each way; with `short`, as counts, a row's cites as the lines to read |
| `check` | the verdict on a tree; with `changed`, on the agent's own edits |
| `list` | every number of one Registry, with its title and state |
| `kinds` | the declared registries |
| `find` | the passages of one Registry that hold the words asked for, each in its Entry (UG-4.5) |
| `import` | over a knowledge folder only, where it takes the place of `check`: adds one knowledge base file to what the door answers from (UGD-6.9) |

Every answer is bounded, by default at 100 items and 48,000 bytes. An answer that was cut says so and gives the offset
at which to go on.

Your Default branch admits each host by name, in the `[mcp]` table:

<!-- replay: shows grep -A1 '^\[mcp\]' .tessera/registries.toml -->

```toml
$ grep -A1 '^\[mcp\]' .tessera/registries.toml
[mcp]
clients = ["claude-code"]
```

Once the table has landed, run `git fetch` and restart Claude Code. `/mcp` then lists `tessera` as connected, with its
tools. An agent host other than Claude Code is admitted by adding its name to `clients` and starting the door under
that name.

The list is a policy, reviewed in your history. It is no authentication: any program you run can claim a name, and
can run `tessr` itself.

## 5. Cutting an agent's access

```
$ tessr system mcp close
closed
```

Every request through the door is refused from that moment, in this working tree. Each worktree has its own switch.
Closing the door does not stop an agent that has a shell. `tessr system mcp open` opens it again:

```
$ tessr system mcp open
open
```

More: `tessr help setup agents`, `tessr help system hint`, `tessr help system mcp`, `tessr explain UC-5`.
