# UGD-6 — The MCP door and the Prompt hint

In depth for UG-6: what the MCP door prints and logs, the input and answer of each of its tools, how an answer is
bounded and paged, the two protocol eras, the launch name, the rate limit, what the author of an agent host must know,
and which words of a prompt the Prompt hint matches.

## 1. Starting the door by hand

`tessr system mcp` speaks MCP over stdio. The agent host starts it as a subprocess and exchanges newline-delimited
JSON-RPC 2.0 messages on its standard input and output. It serves the protocol revision `2026-07-28`, and the
handshake revisions `2025-11-25` and `2025-06-18` beside it (section 6).

- The door is a thin client of the Tessera engine. It finds or starts the clone's engine, as the language server does
  (UGD-5), maps each tool call to one engine request, and returns the engine's answer.
- It serves one clone: the git working tree that holds its working directory at start, or, started in a folder that
  is no Tessera clone, the one Tessera clone 1 or 2 levels below it (UG-19.5). It reads no other path, and ignores MCP
  `roots`. Below such a folder, the clone's own Default branch admits the host and closes the door, and every path in
  an answer is written from the folder.
- `initialize` advertises `tools` only: no resources, prompts, sampling, logging or completion. `serverInfo` is
  `{"name": "tessera", "version": <tessr version>}`.
- `instructions` is a fixed text for a build. It begins by telling the agent to call `hint` with the user's message
  first, then `brief` on the addresses it needs, and never to guess an id. It says what the tools answer, that every
  answer is stamped with
  a coordinate, that a non-empty `bounds.truncated` means the answer is incomplete, and that a refusal's
  `did you mean:` suggestion is never an answer (UGD-4). Started in a folder above its clone, it gains a second
  paragraph naming the clone: `This session's folder is no Tessera clone: this door reads the one below it, widget,
  and every path in its answers is relative to this folder.`

An agent starts the door:

- Serving, `tessr system mcp --client <name>` with no action, takes no other option. Its standard output belongs to
  the protocol, so `--json` and `--color` are refused `E-CLI-USAGE`.
- The actions `close`, `open` and `status` are ordinary commands, and take both options.
- With no `--client`, it is refused `E-MCP-LAUNCH`. On a terminal it exits 1 before it reads anything, so it holds
  no terminal. On a pipe it answers every request with that refusal and exits 1 (section 6.4).
- Served, it holds the terminal until its agent disconnects, and its help says so. `tessr help system mcp` prints the
  text.

It follows the language server's rules for a terminal, for Ctrl-C and for its log (UGD-5), with three differences.

On a terminal, its three lines on standard error are:

<!-- replay: not run: the lines a terminal shows while the door waits for an agent, which the replay's terminal never ends -->

```
tessr system mcp: the MCP door an agent starts. It is waiting for an agent's MCP
messages on standard input: there is nothing to type. Ctrl-C stops it.
log: /home/me/src/notes/.git/tessera/mcp.log
```

Closing its input (Ctrl-D on POSIX) ends the session with exit status 0, as a host closing it does. An interrupt
exits 130.

The log is `mcp.log` in the `$GIT_DIR/tessera/` of the clone it serves, and each line reads `tessr mcp <pid>: `. It
is opened before the launch name is checked, so an `E-MCP-LAUNCH` refusal is logged too.

### 1.1. Talking to the door from a script

Any program can speak MCP to the door, one JSON line per message.

<!-- replay
git init -q --bare -b main notes.git
mkdir notes && cd notes && git init -q -b main
mkdir -p .tessera docs/decisions
printf '%s\n' 'schema = <schema>' '' '[project]' 'name = "notes"' '' '[allocator]' 'remote = "origin"' '' '[registries.decisions]' 'prefix = "DEC"' 'title = "Decisions"' 'counter_start = 1' '' '[registries.decisions.storage]' 'kind = "directory"' 'path = "docs/decisions"' 'file_name = "{PREFIX}-{n:03}-{title}.md"' '' '[global]' 'key = "lexicon"' 'prefix = "TERM"' 'title = "Lexicon"' 'files = ["docs/glossary.md"]' '' '[global.rows]' 'on = "table"' 'column = "Name"' 'aliases = "Aliases"' '' '[mcp]' 'clients = ["claude-code"]' > .tessera/registries.toml
printf '# Glossary\n\n| Name | Aliases | Meaning |\n|---|---|---|\n| Runbook |  | The steps an operator follows. |\n' > docs/glossary.md
printf '# DEC-1 — Use Postgres\n\nStore jobs in Postgres, as the Runbook says.\n' > docs/decisions/DEC-001-use-postgres.md
printf '# DEC-2 — Queue jobs\n\nQueue jobs; the Runbook restarts them.\n' > docs/decisions/DEC-002-queue-jobs.md
printf '# DEC-3 — Keep backups\n\nKeep nightly backups, as the RUNBOOK says.\n' > docs/decisions/DEC-003-keep-backups.md
printf '# DEC-4 — Storage\n\nFiles live in object storage; the RunBook says where.\n' > docs/decisions/DEC-004-storage.md
printf '# DEC-5 — Cache\n\nCache reads in front of DEC-1, DEC-2 and DEC-3, as the runBook says.\n\n## Retention {#keep}\n\nKeep entries for 30 seconds.\n' > docs/decisions/DEC-005-cache.md
git add . && git commit -q -m "Declare Tessera registries"
git remote add origin ../notes.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr setup converge > /dev/null
tessr setup hooks > /dev/null
git add .gitattributes && git commit -q -m "Merge registry rows by union" && git push -q origin main
cat > ../door.sh <<'SCRIPT'
# One tools/call to the MCP door, in the modern era: the tool, then its arguments as JSON. Prints the text of the result.
printf '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"%s","arguments":%s,"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}\n' "$1" "$2" |
  tessr system mcp --client claude-code |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["result"]["content"][0]["text"])'
SCRIPT
-->
<!-- replay: in notes -->

1. In the clone, send one modern request on standard input. A modern request carries its protocol version in each
   request. A legacy one opens a session with `initialize` (section 6). The door prints one line, the result, and
   exits 0 when its input ends:

   ```
   $ printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"resolve","arguments":{"address":"DEC-4"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}' | tessr system mcp --client claude-code
   {"id":1,"jsonrpc":"2.0","result":{"_meta":{"io.modelcontextprotocol/serverInfo":{"name":"tessera","version":"<version>"}},"content":[{"text":"{\"address\":\"DEC-4\",\"bounds\":{\"max_bytes\":48000,\"max_results\":100,\"truncated\":[]},\"bytes\":[0,75],\"configuration\":{\"branch\":\"origin/main\",\"commit\":\"bec8ad2d23103496a0dcafe67f4b0ff35aaed846\",\"source\":\"default\",\"worktree_differs\":[]},\"coordinate\":\"bec8ad2d23103496a0dcafe67f4b0ff35aaed846\",\"engine_version\":\"<version>\",\"fetched\":null,\"id\":\"DEC-4\",\"kind\":\"root\",\"ledger_digest\":\"6c1fb28c0f64\",\"lines\":[1,3],\"path\":\"docs/decisions/DEC-004-storage.md\",\"registry\":\"decisions\",\"state\":\"bound\",\"tree\":\"worktree\"}","type":"text"}],"resultType":"complete"}}
   ```

2. The door writes nothing, so there is nothing to back out. Its log records the session.

## 2. The door's log

The log, `.git/tessera/mcp.log`, records each session, and stays quiet while all is well. Here a session's `resolve`
of `DEC-40`, a number never allocated, was refused:

<!-- replay: not run: the log of a session, whose times, pids and durations are its own -->

```
2026-11-18T11:54:53.764Z tessr mcp 2192697: start tessr 0.1.0, build 4a87c0ec6766, stdin a pipe, clone /home/me/src/notes
2026-11-18T11:54:53.782Z tessr mcp 2192697: client claude-code: admitted, era 2025-11-25, reports "mcp-probe" "1"
2026-11-18T11:54:53.863Z tessr mcp 2192697: request tools/call resolve: refused E-RESOLVE-UNKNOWN, 29 ms
2026-11-18T11:54:53.890Z tessr mcp 2192697: exit 0, the input ended; 6 requests: 5 answered, 1 refused
```

| Event | Written | What it says |
|---|---|---|
| `start` | when the process starts | the package's version, the first 12 characters of its build, whether standard input is a terminal or a pipe, and the source that answers: the clone, or, for a door started in a clone with `--kb`, `knowledge folder <path>`, the folder's path with every link resolved |
| `client` | once, at the session's first admission: a handshake's `initialize`, or a modern session's first `tools/list` or `tools/call` | the launch name, then admitted or the refusal's code, the protocol era written as its protocol version (`era 2025-11-25`, a legacy session; section 6), and the name and version the client reports, when it reports one, as JSON strings |
| `request` | for a request refused or failed, or answered in 1,000 ms or more | its method, the tool for a `tools/call`, the outcome and the duration; never an argument or an answer |
| `error` | for a failure of the door or of its engine | `error tessr: error[<CODE>]: …`, with no source, since the `start` line names it |
| `exit` | when the process ends | the exit status, its cause (the input ended, the door closed, the client removed, the admission or the launch refused, an interrupt), and the count of requests served, by outcome |

- The reported client name is logged for a person, and never read for admission.
- A modern session that only calls `server/discover` or an unversioned `ping` writes no `client` line, since nothing
  was admitted. Its `exit` line still counts its requests.
- The outcomes, the rule for writing a method the client sent, and a log that fails in the middle of a session are as
  in UGD-5.
- A tool call that Tessera's rules refuse, such as a Citation refused `E-RESOLVE-UNKNOWN`, is a `request` line, and
  goes to no other stream.
- A line of input that is no JSON, or no JSON-RPC 2.0 message, is answered `-32700` or `-32600` with `id` null, and
  logged `error a message the door cannot read: <what>`. The door then reads the next line.
- Standard output stays the protocol's alone, so a session's transcript is the same bytes with or without the log.

### 2.1. The call log

When the environment variable `TESSR_MCP_CALL_LOG` names a file, the door appends one canonical JSON line to it for
each `tools/list` and `tools/call` it serves. It is off by default.

| Field | Value |
|---|---|
| `t_ns` | the monotonic time the door took the request |
| `session` | a random id per process |
| `era` | `legacy`, `modern`, or null when the request fixed none |
| `kind` | `list` or `call` |
| `tool` | the tool's name; null for `tools/list` and for an unknown tool |
| `outcome` | `ok`; the engine's codes, comma-joined, for a refusal or a schema failure; `jsonrpc:<code>` for any other JSON-RPC error |
| `bytes` | the reply line's size, newline included; null when the host cancelled it |

The call log never holds an argument or an answer, and changes no byte of the door's output. A path the door cannot
open is refused `E-MCP-LAUNCH`, located at `TESSR_MCP_CALL_LOG`, exit 1, nothing written.

## 3. The tools

A typical path for an agent:

1. `hint` the user's message: the declared addresses and names it mentions, with their titles.
2. `brief` the name or Address the prompt gives: its text, what it cites and what cites it, in one call.
3. With nothing to start from, `kinds` lists the registries, then `list` the entries of one, or `find` the passages
   of one that hold a word.
4. `resolve` an Address before citing it: an Address that does not resolve is refused.
5. `check` with `changed: true` verifies the agent's own edits.
6. To create an Entry, the agent runs `tessr mint` in its shell, since the door is read-only (UG-6.1).

`hint`'s description tells the agent to call it first and to brief what it returns. The plugin's `tessera-lookup`
skill tells the agent the same where the `tessera` tools are present, and to brief or resolve an Address or a name before it cites one, and
never to invent an id (UG-6.2).

### 3.1. What each tool takes

`tools/list` lists the tools in the order below, nine of them: in a clone every tool but `import`, and over a
knowledge folder every tool but `check` (section 9). A tool both lists hold is the same bytes in both. Each has a
fixed description and a JSON Schema for its input,
which refuses unknown properties. Each carries the annotations `readOnlyHint: true`, `destructiveHint: false`,
`idempotentHint: true` and `openWorldHint: false`.

| Tool | Input | Engine request |
|---|---|---|
| `hint` | `text` (string, required, at least one character: the user's message) | `POST /v1/hint` with `{"text"}`, judging the working tree |
| `resolve` | `address` (string, required); `tree` (`"default"`, `"worktree"`, `"staged"` or a revision; default `"worktree"`) | `POST /v1/resolve` |
| `cites` | `address` (required); `offset` (integer ≥ 0) | `POST /v1/cites` |
| `citers` | `address` (required); `offset` | `POST /v1/citers` with `{"address", "units": "utf-32"}` |
| `brief` | `address` (required: an Address, or a declared name of the Global registry, UG-12); `tree`; `short` (boolean, default false: the short brief, UG-4.2); `list` (one of `"coverage.case_variants"`, `"coverage.equal_titles"`, `"cites"`, `"cited_by"`, `"outside_policy"`, `"across.citers"`, `"across.bindings"`: that one list, read from `offset`); `offset` (with `list` only) | `POST /v1/brief`, `address` as its `term`, with `"short": true` when `short` is true, and `"list"` and `"offset"` when `list` is given |
| `check` | `tree` (default `"worktree"`); `changed` (boolean, default false); `offset` | `POST /v1/check` |
| `list` | `registry` (required, a declared key); `tree`; `offset` | `POST /v1/list` |
| `kinds` | none | `GET /v1/kinds` |
| `find` | `registry` (a declared key or prefix); `n`, `title`, `heading`, `depth`, `regex` (strings); `section`, `kind`, `where` (arrays of strings); `words` (an array of strings, or one string split as a shell splits words); `any`, `plan`, `list` (booleans); `order` (`"rank"` or `"address"`); `tree`; `offset`; `max_results` (1 to 100) | `POST /v1/find`, the input as its body |
| `import` | `path` (string, required: a knowledge base file) | `POST /v1/kb/import` |

- `cites` and `citers` judge the working tree, as the language server does.
- `citers` lists the citations by Address and by name (UGD-12), as `brief` lists its citers. Each item carries
  `kind`, `"address"` or `"name"`, and its `range` is the language server's. A name item carries its `span` as
  written, and a name split across a line ending carries `end_line`. A name item's `address` is the Entry it cites,
  which the text at its range does not hold.
- A `cites` item stays one cited Entry, deduplicated by Address, as `brief`'s cites are, with no `kind`.
- `brief` with `short: true` answers exactly as `brief --short --json`: it counts the neighbours per Registry, where
  `brief` without `short` lists them, and lists a row's cites with the lines to read (UGD-4.7.1).
- `hint` answers exactly as `tessr system hint --json` (section 8): at most 5 items, which bound it, with no `bounds`
  object. An `unfetched` answer has two fields more, `found` and `next` (section 3.3). It has no deadline and prints no
  notice. A partial answer carries `"partial": true`, its `partial_reason` and the classes `missing` (section 8.4).
- `find` takes what `tessr find` takes and answers the bytes `tessr find --json` prints (UGD-4.8). With `words` or
  `regex` and no `registry`, it searches every Registry, as `tessr find --every-registry` does. With `plan: true` and
  no `registry`, it answers what every Registry declares.
- Every request but `hint`'s and `import`'s carries the bounds the admission returned (UG-6.4).
- `import` answers only over a knowledge folder (UGD-6.9). A door that serves a clone does not list it, and refuses a
  call of it `E-KB-IN-CLONE`.

### 3.2. What a call answers

- A tool call that the engine answers is a `tools/call` result whose `content` is exactly one text item: the engine's
  bounded response, canonical JSON (UGD-21), byte for byte.
- A refusal by the engine (any `E-…` code) is a result with `isError: true`, whose one text item is the diagnostic in
  the one message shape (UG-20.1), its `next:` line included.
- An input failing its tool's schema is a result with `isError: true` too, `E-CLI-USAGE` located at
  `<tool>.<property>`, in both eras of MCP the door serves (section 6). The door refuses it before any gate, and it
  reaches no engine.
- An unknown tool is JSON-RPC error `-32602`.
- Messages are written as canonical JSON, so a session replayed against the same tree writes the same bytes.

The examples below send each call through `../door.sh`, a script beside the clone that sends one modern `tools/call`
and prints the text of its result:

<!-- replay: shows cat ../door.sh -->

```sh
$ cat ../door.sh
# One tools/call to the MCP door, in the modern era: the tool, then its arguments as JSON. Prints the text of the result.
printf '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"%s","arguments":%s,"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}\n' "$1" "$2" |
  tessr system mcp --client claude-code |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["result"]["content"][0]["text"])'
```

An agent calls `resolve` with `{"address": "DEC-5.retention"}`. It guessed the heading's slug, where the heading
declares the Anchor `keep`. The answer is a tool result marked `isError: true`, whose text is the refusal
`tessr resolve` prints:

<!-- replay: shows sh ../door.sh resolve '{"address": "DEC-5.retention"}' -->

```
$ sh ../door.sh resolve '{"address": "DEC-5.retention"}'
tessr: error[E-RESOLVE-SECTION]: DEC-5.retention: DEC-5 resolves, its section does not; expected an address of DEC-5 (2 addressable nodes in docs/decisions/DEC-005-cache.md), found DEC-5.retention.
  did you mean: resolve DEC-5.keep
                "Retention"
  next: correct the address, reading the entry first: tessr brief DEC-5
```

A refusal's `did you mean:` names the tool to call. Its `next:` keeps the command line's words, and an agent calls
the tool of the same name, here `brief` with `{"address": "DEC-5"}`.

### 3.3. The door reads the ledgers as last fetched

The door never writes (UG-6.4). No tool maps to a side-effecting endpoint.

In a clone that cannot read its ledgers, a question first waits for the session's fetch (UGD-6.8.5), 20 s at most. It
is answered as soon as the ledgers are there. What you see depends on the remote:

| Case | First question | The next ones |
|---|---|---|
| The fetch is fast | answered once it ends | answered |
| The remote or your machine is slow | answered once the fetch ends; past 20 s, refused: the fetch goes on | wait for the same fetch, then answered |
| The remote fails at once | refused at once, with git's own line | refused at once; each starts a new fetch when none is running, and the first one after a fetch that succeeds is answered |
| You are offline and nothing answers | refused after 20 s at most | wait for the end of that fetch at most, then refused at once |
| You declared a Registry and have not started it | answered, saying that it holds no number yet | the same |
| A ledger was deleted or replaced on the remote | refused once the fetch ends, with the repair | refused at once, whatever they ask; the first one after a fetch that brings the repaired ledger is answered |

A lost ledger stops the questions about the other registries too, since an answer also gives the entries around the one
you asked for. The refusal says so and names the way out.

A Registry you declared and have not started stops nothing. Each answer then holds `"waiting"`, a list of `{"registry",
"note"}`, whose note is `holds no number yet: its owner has not started its ledger`:

- The numbers its files state are answered as `tessr check` reads them (UGD-7.2).
- Where its files do not decide its numbers, or your clone is shallow, its item also holds the `found` and the `next` of
  `tessr check`. It then has no entry. `resolve` of one of its addresses is refused `E-CHECK-LEDGER`, or
  `E-RESOLVE-SHALLOW` in a shallow clone. A brief that lists such an address gives it that code.
- Once one of its numbers has landed on the Default branch, a missing ledger counts as lost: a question fetches first,
  then is answered or refused.

The refusal is one `E-CHECK-LEDGER`, the same for `brief`, `resolve`, `cites`, `citers`, `check`, `list` and `find`:

```
tessr: error[E-CHECK-LEDGER]: refs/tessera/alloc: this clone has never fetched its ledgers; expected the ledgers of origin, found a fetch running for 20 s, still receiving.
  next: ask again: the fetch goes on
```

Its `found` and its `next:` say what happened to the fetch. While it runs, `<n>` counts the seconds since it was asked
for:

| `found` | `next:` |
|---|---|
| `a fetch asked for <n> s ago that git has not started` | `ask again: the fetch goes on` |
| `a fetch running for <n> s, with no answer from <remote> yet` | `ask again` |
| `a fetch running for <n> s, still receiving` | `ask again: the fetch goes on` |
| `a fetch that failed: <reason>` | `to see what fails: git ls-remote <remote>; once it answers, ask again` |
| `a fetch that failed: <remote> sent nothing for <n> s` | `check the network, then ask again; if <remote> is only slow: tessr system fetch, which waits longer` |
| `a working tree that fetches from <another remote>` | `check out a tree that names <remote>, then ask again` |
| `a fetch that found no ledger of <key> on <remote>, though <id> landed at <12 hex>` | `the owner of these numbers brings that ledger back or starts it: tessr explain E-ALLOC-ABSENT says how; then ask again` |
| `a fetch that found no ledger on <remote>` | `if nobody has numbered this repository yet, its owner starts the first ledger at a terminal; if its numbers are taken on another remote: git remote rename <remote> fork && git remote add <remote> <the URL of the repository you forked> && git fetch <remote> && git remote set-head <remote> --auto; then ask again` |

- Offline, the first question reads `with no answer from <remote> yet` or `sent nothing for 20 s`. The door starts its
  fetch before you ask, so the fetch may end before your question has waited 20 s.
- `sent nothing` also covers git's own work after the last byte: a disk or a git hook that holds git for 20 s reads the
  same, with a network that works.
- `<reason>` is git's first line of error with its credentials removed.
- `found` ends with `; another is running` when your question started a new fetch after one that failed. Ask again once
  the remote answers: the question after that fetch is answered.
- A refusal of tessr's own keeps its code and its `next:`. One is `E-ALLOC-REGRESSION`, for a ledger your clone saw and
  the remote deleted or replaced: its `next:` repairs that ledger, and your remote stays as it is (UG-17.5). Each
  question then starts a fetch, so once the ledger is repaired, the question after that fetch is answered. If that
  fetch fails, `found` and `next:` are the failure's until a fetch reaches the remote again.
- A refusal for one ledger among several is at `refs/tessera/alloc/<key>`, and says `no question is answered without
  this ledger, whatever registry it is about`.
- A host's fork, or a copy made by `git clone --bare`, holds no ledger. Ask the repository's owner which remote gives
  the numbers. The command makes it your `origin` and keeps the fork as the remote `fork`, where you push your branches.
  An agent never starts a first ledger on its own: on a copy, it would give the same numbers a second time.
- From a folder above the clone, each command begins with `cd <clone> && `.

`hint` waits too. Without the ledgers it answers `"partial_reason": "unfetched"`, with the same `found` and `next` as
two fields. For a refusal of tessr's own, `found` is its code, then the rest of its first line. `kinds` never waits: it
lists the declared registries. A Registry whose ledger your clone does not hold has its `counter` and its `counts`
`null`, and no Registry has a `highest` while questions are refused.

`check`, `brief` and `resolve` read the ledgers as last fetched (UGD-7.2), where the same command would fetch them once
(UGD-7.1). So the two can answer differently for a number above your clone's Ledger view. The command line fetches,
then judges. Once your clone holds its ledgers, the door judges the view as it stands, and its refusal of such a number
keeps the `next:` that names the fetch.

The JSON says which answer you hold:

- the door's answer carries `"fetched": null`, and `brief` and `resolve` carry `ledger_digest`, the digest of the
  ledger heads they read (UGD-4);
- a command line answer that fetched says `"fetched": "run"`, and its stamp's line ends `(fetched by this run)`.

After `tessr system fetch`, the door answers as the command line does.

## 4. How an answer is bounded

An answer may be cut. A non-empty `bounds.truncated` says what was cut, and `next_offset` says where to read on
(section 4.4). An agent pages this way and does not run `tessr brief <term>` in a shell, whose output is not bounded.

A request with `"bounds": {"max_results": R, "max_bytes": B}` receives a bounded response. R and B must be within the
ranges of `mcp.max_results` and `mcp.max_bytes` (UGD-15), else the request is refused `E-CLI-USAGE`. The MCP door
always sends the bounds the admission returned, which are the Desired state's `mcp.max_results` and `mcp.max_bytes`.
The command line, the hook and the language server send none.

### 4.1. Which fields are bounded

The bounded fields of each endpoint, in their fill order:

| Endpoint | Bounded fields, in fill order |
|---|---|
| `resolve` | none (a fixed-size answer) |
| `cites` | `cites` |
| `citers` | `citers` |
| `check` | `errors` |
| `list` | `entries` |
| `kinds` | none (one item per declared Registry) |
| `find` | `hits`, cut first by the query's own bounds (UGD-4.8.5) |
| `brief` | `cites`; the citers of `cited_by`, as one list in the brief's order (group by group); `coverage.equal_titles`; `node.text`, by line, except a table row's; `coverage.case_variants` |

### 4.2. The count

Each bounded list is cut to the items at positions `offset` to `offset + R - 1` of its canonical order, the order the
unbounded answer has. `offset` is an integer ≥ 0, default 0.

- For `cites`, `citers`, `check` and `list`, it applies to the endpoint's one list.
- `brief` takes it only with `list`, which names one of its lists:
  - `coverage.case_variants` or `coverage.equal_titles`, which no other tool returns;
  - `cites`;
  - `cited_by`, the citers within the cited Entry's Cite-from policy;
  - `outside_policy`, the other citers.

  The citers are flat in the brief's order, each carrying `cited`, the Address it cites, and its `registry`.
- That answer holds the brief's coordinate and node line and that one list, with its own Truncation record (section
  4.4). For `cites`, `cited_by` and `outside_policy`, it is the page `tessr brief <address> --list` prints, where the
  block is written `cites`, `cited-by` and `outside-policy` (UG-4.2). The two coverage lists have no page on the
  command line: `tessr brief --json` prints them whole.
- `offset` without `list`, or `list` with `short` true, is refused `E-CLI-USAGE` at `brief.offset` or `brief.list`.

With `max_results = 1`, a declared name written in another case in three files answers its first case variant, with
this record, after the one of its citers:

<!-- replay
printf 'max_results = 1\n' >> .tessera/registries.toml
git commit -q -a -m "Bound the door's answers at one item"
git push -q origin main
-->

<!-- replay: shows sh ../door.sh brief '{"address": "Runbook"}' | sed 's/.*\("bounds":{[^]]*\]}\).*/\1/' -->

```json
$ sh ../door.sh brief '{"address": "Runbook"}' | sed 's/.*\("bounds":{[^]]*\]}\).*/\1/'
"bounds":{"max_bytes":48000,"max_results":1,"truncated":[{"field":"cited_by","next_offset":1,"offset":0,"returned":1,"total":2},{"field":"coverage.case_variants","next_offset":1,"offset":0,"returned":1,"total":3}]}
```

`brief` with `"list": "coverage.case_variants", "offset": 1` answers the next one, its record ending
`"next_offset":2,"offset":1,"returned":1,"total":3}]`. `offset` alone is refused:

<!-- replay: shows sh ../door.sh brief '{"address": "Runbook", "offset": 1}' -->

```
$ sh ../door.sh brief '{"address": "Runbook", "offset": 1}'
tessr: error[E-CLI-USAGE]: brief.offset: offset reads the one list that list names; expected offset together with list, found offset without list.
  next: call brief with list, one of coverage.case_variants, coverage.equal_titles, cites, cited_by, outside_policy, across.citers, across.bindings, or without offset
```

### 4.3. The size

B bounds an answer's content: its canonical JSON less its stamp, measured as ADR-12.2 states. The stamp is
`coordinate`, `fetched`, `knowledge_base`, `across` and `clone`. Every source measures the content in one form:

- Each Address of a part counts as its part's own Scope writes it, `<scope>::<Address>`, whether the answer writes it
  bare or scoped, and whatever name the trust file gives the part. The argument `resolved` echoes counts the same
  way.
- In an item of `cites` for a foreign Citation, the cited node's `path`, `line`, `title`, `state` and `registry`
  count as `null`.
- A repository that declares no Scope counts its Addresses bare.

So a clone, a knowledge base file, a merged folder and a folder above a clone cut the same content at the same unit.
The bytes served can differ from the bytes measured: a clone writes its own Addresses bare, and a part renamed
longer by the trust file writes each of its Addresses longer.

A unit is a list item, or one line of `node.text`, its LF included.

- The units that survived the count cut are added one by one, in fill order, while the content, `bounds` object
  included, stays at most B bytes.
- The first unit that does not fit stops its field, and every later field holds no unit. Nothing is skipped to fit a
  later unit.
- Unbounded fields are always present: addresses, titles, counts, the stamp, and every `node` field but the
  `node.text` of a node that is no table row.
- If the content with every bounded field emptied exceeds B, the request is refused `E-MCP-BOUND`, which names the
  size reached. The stamp never causes this refusal.

After the cut, a clone fills the cited node's fields of each foreign item in `cites`, item by item in fill order,
while the whole answer, its records included, stays at most 50 000 bytes. The first item that does not fit stops
the fill: it and every item after it keep those fields `null`. The record `cites.cited` in `truncated` then says how
many were filled (section 4.4).

A table row is not bounded. A table row, a declaring row of the Global registry included, is one line. That line
(`node.text`), under its table's header and delimiter rows (`node.table_header`, UGD-4), is its definition. A row
whose unbounded fields exceed B is refused `E-MCP-BOUND`, naming its size. The agent then reads the row from
`node.path` and `node.lines`.

The stamp has the 50 000 − B bytes the content leaves: 2 000 at the default B of 48 000.

- `coordinate`, `fetched`, `knowledge_base` and `clone` are never cut.
- The lists of `across`, `across.citers` then `across.bindings`, come after them. They are cut by R and by bytes, unit
  by unit as the content is, so that the stamp stays within its share. Their record is `across.truncated` (section
  4.4).
- Every bounded answer cuts `across` this way, a `brief` that reads one list through `list` included. When `list`
  names a list of `across`, that list is read from `offset` within the stamp's share.
- An answer is at most 50 000 bytes while its uncut stamp fits that share. Each part an answer reads adds its entry
  to `knowledge_base`: an answer that reads many parts can pass 50 000 bytes by what its uncut stamp passes the share.
- If B is 50 000 or more, the stamp has no share, and R alone cuts `across`.

B measures the Tessera engine's response body, which is the text item's content. The JSON-RPC envelope around it is
not counted.

### 4.4. The Truncation record

Every bounded response carries one. With `max_results = 1`, `cites` of `DEC-5`, which cites three entries, answers:

<!-- replay: shows sh ../door.sh cites '{"address": "DEC-5"}' | sed 's/.*\("bounds":{[^]]*\]}\).*/\1/' -->

```json
$ sh ../door.sh cites '{"address": "DEC-5"}' | sed 's/.*\("bounds":{[^]]*\]}\).*/\1/'
"bounds":{"max_bytes":48000,"max_results":1,"truncated":[{"field":"cites","next_offset":1,"offset":0,"returned":1,"total":3}]}
```

The same call with `"offset": 1` answers the next item, its record ending
`"next_offset":2,"offset":1,"returned":1,"total":3}]`.

- `truncated` lists, in fill order, every bounded field of the content that does not hold all of its units.
  `across.truncated` does the same for the lists of `across`.
- A list is recorded with `total` (items in the full list), `offset`, `returned`, and `next_offset` (`offset +
  returned`, or `null` when no item follows).
- `node.text` is recorded with `total_bytes` and `returned_bytes` (UTF-8).
- `cites.cited` is recorded with `total` (the foreign items of `cites` the answer holds) and `returned` (how many,
  from the first, have their cited node's fields filled). The items after them hold those fields `null`
  (section 4.3). Only a clone writes it.
- An empty `truncated` list states that nothing of the content was cut, and an empty `across.truncated` that
  nothing of `across` was.
- A field is listed when it was cut by either bound. A list read from an `offset` past its first item but holding
  every item to its end is not listed.

To read the rest of a list, a client calls again with the record's `next_offset`, at the coordinate the first answer
stated.

A bounded response is a function of the unbounded response, R, B and `offset`. Two clones at the same coordinate,
ledger heads and tree answer the same bytes (UGD-7.2).

## 5. The launch name and the rate limit

### 5.1. The launch name

- The door admits on the launch name (UG-6.4): on `initialize` in the legacy era, and on every gated request in the
  modern one.
- `--client` takes 1 to 64 characters of `[A-Za-z0-9._-]`, the rule of `mcp.clients`. A door launched without
  `--client`, or with a value breaking that rule, is refused `E-MCP-LAUNCH` (`tessr explain E-MCP-LAUNCH`). On a pipe
  its output holds only the refused start's errors (section 6.4).
- `tessr setup agents` writes the argument into the plugin's MCP server declaration, which starts
  `tessr system mcp --client claude-code` (UG-6.2).

### 5.2. The rate limit

An agent exploring a large graph can reach the limit.

- `mcp.max_calls_per_minute` (UGD-15, default 130) bounds the `tools/call` requests one `tessr system mcp` process
  serves in any 60 s window, counted on a monotonic clock in the door.
- `server/discover`, `tools/list`, `initialize` and notifications do not count. Neither does a call refused by the
  limit, by its input schema or by a gate.
- A call over the limit is refused before it reaches the tool's endpoint, with a tool result, `isError: true`,
  `E-MCP-RATE`. The refusal names the limit and the whole seconds, rounded up, after which the oldest counted call
  leaves the window. The process keeps serving.
- The limit is the door's. The command line, the hook and the language server are never limited.
- In the legacy era the limit is the `initialize` admission's. In the modern era it is each call's own admission's.
- The limit is checked after the gates, so a closed door or a withdrawn client gets its own refusal, never a "retry
  after".
- The limit reads a clock. A transcript is byte-deterministic for any session that stays under the limit.

With `max_calls_per_minute = 2`, the third call reads as below. `found` counts the calls already served in the
window, which reached the limit:

<!-- replay: not run: the limit reads a clock, so the seconds to wait are the run's own -->

```
tessr: error[E-MCP-RATE]: mcp.max_calls_per_minute: the door has served its limit of tool calls; expected at most 2 tool calls in any 60 s, found 2 tool calls in the last 60 s.
  next: retry after 60 s, or raise mcp.max_calls_per_minute on the default branch
```

## 6. The two protocol eras

| Era | Revisions | How a request says so |
|---|---|---|
| modern | `2026-07-28` | its `params._meta` holds `io.modelcontextprotocol/protocolVersion`; no handshake, no session |
| legacy | `2025-11-25`, `2025-06-18`, with one behaviour | an `initialize` handshake, then a session |

### 6.1. Telling the eras apart

The door tells the era per message, and fixes it once per process.

1. A request whose `params._meta` holds `io.modelcontextprotocol/protocolVersion` is modern. Its version must be
   `2026-07-28`, else `-32022` with `data.supported = ["2026-07-28", "2025-11-25", "2025-06-18"]` and
   `data.requested`. A modern request missing `…/clientCapabilities` is `-32602`.
2. An `initialize` request is legacy. The door answers with the client's requested revision if it is `2025-11-25` or
   `2025-06-18`, else `2025-11-25`, and serves the process as a legacy session from then on.
3. The first request the door serves fixes the era of the process. A request of the other era afterwards, and a
   request with no per-request version before any `initialize`, is `-32600` (Invalid Request).
4. A request refused `-32022` or `-32602` serves nothing, and so fixes no era. A host that probed a version the door
   does not speak can still fall back to `initialize`.
5. An unversioned `ping`, in a process whose era is unfixed or legacy, is answered with an empty result and fixes no
   era. A `ping` carrying the per-request version is a modern request, and gets `-32601`: the modern revision has no
   `ping`.

A request for an unsupported version, as run:

```
$ printf '%s\n' '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"resolve","arguments":{"address":"DEC-4"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2030-01-01","io.modelcontextprotocol/clientCapabilities":{}}}}' | tessr system mcp --client claude-code
{"error":{"code":-32022,"data":{"requested":"2030-01-01","supported":["2026-07-28","2025-11-25","2025-06-18"]},"message":"unsupported protocol version 2030-01-01"},"id":3,"jsonrpc":"2.0"}
```

### 6.2. Modern requests

- `server/discover` is gated at a session's start. The first one sends one admission, as a legacy `initialize`
  does; a refused one refuses the start (section 6.4). Admitted, and every later one, it answers
  `resultType: "complete"`, `supportedVersions` as above, `capabilities: {"tools": {}}` (no `listChanged`), the fixed
  `instructions` of section 1, and `_meta["io.modelcontextprotocol/serverInfo"] = {"name": "tessera", "version":
  <tessr version>}`. It carries no `ttlMs` or `cacheScope`, and no repository data.
- `tools/list` and `tools/call` are gated per request, by the Tessera engine, in this order: kill switch, read-only,
  allowlist. Each is admitted on its own, with its own bounds, and nothing rests on an earlier request. Every result
  carries `resultType: "complete"` and the `serverInfo` `_meta` key, constant for a build.
- A modern `tools/list` result carries `"ttlMs": 3600000` and `"cacheScope": "private"`, both constant for a build.
- A gated refusal of `tools/call` is a tool result, `isError: true`, the diagnostic as its one text item. A gated
  refusal of `tools/list` is JSON-RPC error `-31000`, `message` the rendered diagnostic, `data.error` the engine's
  error object.
- After an `E-MCP-CLOSED` or `E-MCP-CLIENT` refusal of a call, the door closes its output and exits 0, in both eras.
  A modern door started at a closed door refuses its start: `server/discover` and the request after it answer
  `-32000`, and the door exits 1 (section 6.4).
- For a `notifications/cancelled` of a request in flight, the reply is never written. `subscriptions/listen` and
  every other method are `-32601`.

### 6.3. Legacy requests

`initialize` sends one admission and answers `capabilities` `{"tools": {"listChanged": false}}`, the `serverInfo` and
the `instructions`. A refused `initialize` refuses the start (section 6.4), and the door exits 1. After an admitted
`initialize`, every tool call uses that one admission's bounds.

### 6.4. A refused start

A start is refused when the launch is (`E-MCP-LAUNCH`, or no clone and no knowledge folder to serve), or when the
session's first admission is, at `initialize` or at the first `server/discover`: the door closed, the client not
admitted, a folder above several clones, an engine that failed, a stale build.

- The door never completes a handshake and never lists a tool. It answers every request, `ping` included, with
  JSON-RPC error `-32000`. Its `message` is `tessr: error[<CODE>] next: <next> (<message>)`, the code and the `next:`
  line first, and its `data.error` is the engine's error object, whole. Notifications are read and ignored.
- It keeps reading after `server/discover`, since a host that gets no discovery falls back to `initialize`. It exits 1
  once it has answered an `initialize`, a `tools/list` or a `tools/call`, or when its input ends.
- The verdict holds for the process. It sends no request for data, and stays refused when the cause clears, as after
  `tessr system mcp open`: only the host starting the door again reads the state anew.
- The door's log says why in its `exit` line: `the launch refused` or `the admission refused`.

## 7. For the author of an agent host

1. A door started while closed refuses its start, `server/discover` or `initialize`, and exits 1 (section 6.4): the
   host sees a server that failed to start.
2. A tool call answered `E-MCP-CLIENT`, the name removed from `clients` on the Default branch, ends the session with
   exit 0, as `E-MCP-CLOSED` does. A host must not retry a door the project closed to it.
3. A refused start is JSON-RPC error `-32000` (section 6.4). A host shows its `message`, which begins with the code
   and the `next:` line, and a program reads its `data.error`.
4. `citers` carries the tree's Coordinate stamp when the request carries `X-Tessera-Door: mcp` (UGD-21).
5. An `X-Tessera-Door` value other than `mcp` or `hint` is refused `E-CLI-USAGE`.
6. The gate order is the kill switch, then read-only, then the allowlist, and `door/admit` checks the client its body
   names. No data and no Desired-state read follows a closed door.
7. `POST /v1/door` runs outside the Tessera engine's serial queue: "at once" (section 7.1) never waits behind a mint
   or an adoption.
8. A door meeting an engine of another build replaces it, as every client does (UGD-21). No tool maps to the engine's
   `shutdown`, so an agent cannot stop the engine through the door, and the kill switch survives the restart
   (section 7.1).
9. A stale door stays up. A door whose package changed on disk after it started, by an upgrade, a checkout or an
   edit, starts no engine, since no engine it can start is of its build. It answers every tool call that needs one
   with `E-CLIENT-STALE`, a result with `isError: true`, whose `next` is to start the door again, so the agent reads
   the reason. It answers so until its session restarts. `tessr explain E-CLIENT-STALE` prints the code.

### 7.1. What closing the door does

UG-6.5 gives `tessr system mcp close` and `tessr system mcp open`. A third command, `tessr system mcp status`, reads
the switch. Each of the three prints the state, `open` or `closed`, and exits 0. `tessr system mcp status --json` prints
`{"coordinate":"<commit>","engine_version":"<version>","mcp":"open"}`.

- The state lives in the clone's runtime state, `$GIT_DIR/tessera/doors.json` (UGD-15). A closed door stays closed
  across Tessera engine restarts, upgrades and reboots, until `tessr system mcp open`. With no file, the door is open.
- The door closes at once. From the moment `tessr system mcp close` returns exit 0, the engine refuses every request
  from the door with `E-MCP-CLOSED`, a request already running included. No MCP response carrying data leaves the
  engine after the command returns.
- The session ends. The door answers the call with `isError: true` and that diagnostic, then closes its output and
  exits 0. A `tessr system mcp` started while the door is closed refuses its start, then exits 1. Exit 0
  ends a session that was served, and exit 1 a server that never served. Reopening needs the host to start the server
  again.
- The engine keeps serving every other door. The command line, the commit hook and the language server are never
  refused by the switch, and the engine process does not restart.
- Closing and opening take no confirmation and no `--plan`.
- The switch is per working tree, like the engine (UG-19.1): a linked worktree has a switch of its own. Close the
  door in each worktree an agent uses.

## 8. Which words of a prompt the Prompt hint matches

The hint reads the prompt's first 32,768 bytes. It splits text into tokens as "did you mean" does (UGD-4). The
tokens are the parts of the text's slug, made as a heading's slug is under the project's `project.slugs` (UGD-16.1), so
`Engine per clone` and `engine-per-clone` are the same three tokens.

Four classes match, in this order:

| Class | Matches when | Shown as |
|---|---|---|
| address | the prompt holds an Address of a declared prefix, the Global registry's included (UG-12), markdown code included | `DEC-3 "One engine per clone, thin doors"`; a retired one with its successor (UG-9.3) |
| name | a name or an alias of a bound Entry of the Global registry (UG-12), its tokens contiguous and in order in the prompt, each as written or in its plural | `"Ledger" (name "ledger")`: a Global entry is shown by its primary name, with no Address |
| title | an Entry's title of at least 2 tokens that no other Entry shares, when the prompt holds a run of at least max(2, ⌈n/2⌉) of its n tokens, contiguous in both, that holds the title's least-used tokens (its key tokens: the tokens fewest documents hold, then fewest titles); or the title of a bound Entry's section, of at least 3 tokens, whose set of tokens no other bound title has, when the prompt holds every one of its tokens, each as written or in its plural, in any order. A title the prompt holds whole comes first | `DEC-3 "One engine per clone, thin doors" (title words "one engine per clone, thin doors")`; `DEC-4.2 "Export without a key" (section title "Export without a key")`, its `entry` `DEC-4` |
| near | "did you mean" (UGD-4) for an address-shaped span that does not resolve; a span between backticks or double quotes of at most 64 bytes that misspells a name (section 8.1) and matched nothing above; then a name the prompt misspells in prose (section 8.1) | `DEC-2 "Keep a file per record" (did you mean, for "DEC-22")` |

A section's title matches only held whole, and only when no other bound title has its tokens: entries repeat short
headings (*Decision*, *Why*), which never match, and a section of 2 tokens never matches either. A retired Entry's
titles, its sections' included, neither match nor keep another title from matching: a retired Entry is reached by
its Address, which names its successor.
A word is matched by distance only as a misspelling of a declared name (section 8.1), never of a title.

### 8.1. How a name matches

- Case does not matter. `the ledger` names the Entry of "Ledger".
- The longest name wins. Reading from the left, the hint takes the longest declared name that matches at each place.
  `the global registry` names the Entry of "Global registry" alone, never also the Entry of "Registry".
- A name inside a path never matches. A name with `/` or `\` just before or after it, or followed by a dot and a
  letter, digit or `_`, is part of a path or a file name. `docs/tasks.md` and `tasks/stuff` name nothing. A sentence
  ending in `the tasks.` still names the Entry of "Tasks".
- Every name of a Global entry matches: each name and alias its row declares and its Ledger binds.
- A plural matches. Each token of a name also matches with `s` after it and, when it has at least 4 code points, with
  `es` after it, or `ies` in place of a final `y`. `how do ledgers work` and `list the entries` name the Entries of
  "Ledger" and "Entry". `the ledgered rows` names nothing, and `rages` does not name "RAG".
- A misspelling in prose is a near item. A prompt word is read as a misspelling of a name when it has at least 6 code
  points, is one edit from a token of the name (a code point added, removed, replaced, or two adjacent ones swapped)
  that also has at least 6 code points and starts with the same one, the name's other tokens are written around it as
  in the name, and no document of the repository writes the word in prose. `or the adress is resolved automatically?`
  gives `"Address" (did you mean, for "adress")`. A word in markdown code, a code block or a code span, is never one.
  A document's prose is its text outside markdown code (a code span, a fenced or indented code block) and outside
  double quotes, from one `"` to the next within a paragraph, across its line breaks; a heading and a table's row are
  each a paragraph. A word your documents only quote or show as code, such as an example or a misspelling they
  discuss, is still read as a misspelling.
  Misspellings come after the class's other items, in prompt order, and need every document's words, so an answer
  whose `partial` is true holds none.
- A quoted or code span is a near item only when it is a name, misspelt. A span of at most 64 bytes between backticks
  or double quotes is offered a name when its words are the name's words, each as written or in its plural, but one: a
  word one edit from the name's word, with its first letter, of at least 5 code points, the name's word of at least 6,
  that no document of the repository writes in prose. `` `adress` ``, `"Ledgr"` and `"derived colum"` get Address,
  Ledger and Derived column. `"thanks"` gets nothing, though Tasks is declared, and nor do `"the adress"`, a word of a
  name quoted alone, or a title. An address-shaped span, quoted or not, is read by "did you mean" (UGD-4) as anywhere
  else, and `tessr brief <word>` still suggests every near name when it refuses.
- The project's own name names nothing. A Global entry one of whose names or aliases has the slug of the
  `project.name` your configuration declares is never an item of the name or near classes, by any of its names, nor a
  near suggestion: that name is in nearly every prompt. Its Address, written in the prompt, is still an item. A longer
  name that holds the project's, such as `Acme engine` in a project named `acme`, is another Entry and still matches.
- A match is a pointer and cites nothing, a plural and a misspelling included. UGD-12 gives a Citation's own rules.

### 8.2. The order of the items

An Address is one item, of the first class that found it. Within a class, the order is:

- addresses in prompt order;
- names with more tokens first;
- titles with the longer run first;
- then by position in the prompt, and ties by Address in UTF-8 byte order.

### 8.3. At a folder above its clone

Started in a folder that is no Tessera clone, the hint reads the one Tessera clone 1 or 2 levels below it (UG-19.5).
Its note's header then names that clone, `declared addresses this prompt names, in the Tessera clone widget below
this folder.`, and every path in its answers is written from the folder. Where several clones lie below, or the
search stops at 10,000 entries, a prompt gets nothing.

The `SessionStart` hook, `tessr system hint --hook claude-code --session`, says once what such a folder holds: one
JSON object, its `systemMessage` for you and its `hookSpecificOutput.additionalContext` for the agent.

| The folder holds | `systemMessage` | `additionalContext` |
|---|---|---|
| one clone below | `tessr: reading the Tessera clone widget, below this folder` | `tessr: this folder is no Tessera clone; tessr and its MCP door read the one below it, widget, and every path they print is relative to this folder.` |
| several clones below | `tessr: 3 Tessera clones below this folder, none read here` | `tessr: this folder is no Tessera clone, and 3 lie below it: gadget, group/gizmo, widget. tessr and its MCP door read none of them here: run tessr inside the one the task is about.` |
| more than the search reads | `tessr: no Tessera clone read here, the folder is too wide` | `tessr: this folder is no Tessera clone, and the search for one below it stopped at 10 000 entries. tessr and its MCP door read none here: run tessr inside the project's clone.` |

A clone's name is cut at 64 bytes, and at most 10 are named, then `(+<k> more)`. The notice holds at most 96 bytes:
a long name is cut further until it fits. With one clone, the hook also requests its engine's start without waiting.
Inside a clone, and in a folder with no Tessera clone here or below, it prints nothing.

### 8.4. When the hint is not the whole answer

A hint is whole, partial or absent, and only the whole answer is silent about itself: a whole answer that names
nothing prints nothing.

A partial answer's items are some of the whole answer's, with the same fields and in the same order, and never one the
whole answer would not hold. Its note ends with its reason's line, and its notice with its reason's part; with no item,
the note is the header and that line, and the notice that part alone.

| Reason | When | Note's last line | Notice's last part |
|---|---|---|---|
| `unfetched` | the clone has a remote and no declared Registry's Ledger: its ledgers were never fetched | `- partial: this clone has never fetched its ledgers, so no address is read here: tessr system fetch` | `partial, ledgers never fetched` |
| `reading` | the engine has not yet read every document of the tree: the title table, or, where the Global registry has no Ledger, its creation | `- partial: tessr is still reading this tree's documents, so matches by name or title may be missing` | `partial, still reading` |

An `unfetched` answer holds no item. A `reading` one holds the address and name classes while the title table is
built, and the address class alone, without the Global registry's Addresses, while its creation is read. The engine
builds both in the background, the creation first, and the prompts after it get the whole answer. `tessr brief`, on
the command line or through the MCP door, has no deadline.

`tessr system hint --json` carries `"partial"`, `"partial_reason"`, the reason or `null`, and `"missing"`, the classes
the answer lacks in class order: `["address", "name", "title", "near", "unresolved"]` under `unfetched`, `["title",
"near", "unresolved"]` while the title table is built, `["name", "title", "near", "unresolved"]` while the Global
registry's creation is read, and `[]` when whole.

The deadline of 1,000 ms counts from the hook process's creation, as the system reports it, or from the hook's first
line where the system reports none. With no engine running, the hook starts one and waits for it within that
deadline. A hook that reaches its first line past the deadline requests an engine start, when none runs, without
waiting for it. Claude Code gives the hook 3 s before it stops it. At a Tessera clone or a knowledge folder (section
9), when no answer comes, the hook prints one JSON object of one note line and one notice. Each note line ends with
`Ask the MCP door's hint tool for it, which has no deadline.`:

| Case | `additionalContext` | `systemMessage` |
|---|---|---|
| no engine served before the deadline | `tessr system hint: no hint for this prompt: tessr's engine for this clone is starting.` | `tessr: no hint, engine starting` |
| the engine did not answer by the deadline | `tessr system hint: no hint for this prompt: tessr's engine did not answer within 1 000 ms.` | `tessr: no hint, engine too slow` |
| the hook reached its first line past the deadline | `tessr system hint: no hint for this prompt: tessr took more than 1 000 ms to start on this machine.` | `tessr: no hint, slow start` |
| the engine refused the prompt | `tessr system hint: no hint for this prompt: tessr refused it with <code>.` | `tessr: no hint, <code>` |
| no request could reach an engine: the OS refused its start, no socket could be created, a directory stood in place of `engine.json`, or the engine that answered did not prove its key | `tessr system hint: no hint for this prompt: tessr's engine for this clone cannot be reached.` | `tessr: no hint, engine unreachable` |
| over a knowledge folder, no engine served before the deadline | `tessr system hint: no hint for this prompt: tessr's engine for this knowledge folder is starting.` | `tessr: no hint, engine starting` |
| over a knowledge folder, no request could reach an engine | `tessr system hint: no hint for this prompt: tessr's engine for this knowledge folder cannot be reached.` | `tessr: no hint, engine unreachable` |

It prints nothing for standard input that is not the hook's JSON, a prompt that is not a string, and a folder that is
no Tessera clone and reads no knowledge folder (section 9).

### 8.5. The session's fetch

A fresh `git clone` holds no Ledger, so its hint answers `unfetched`. The session's start, `tessr system hint --hook
claude-code --session`, fetches the ledgers of such a clone once, in the background, so the first prompts get the
`reading` answer, then the whole one.

- **When.** The hook waits for the clone's engine within its deadline of 1 000 ms, counted as a prompt's is, and asks
  it with `POST /v1/session`. An engine the hook starts queues the fetch itself once it serves, by the same rules,
  whether or not the hook still waits.
  The engine starts the fetch only in remote mode, when no declared Registry's Ledger is in the clone, and when the
  configuration's `[allocator] remote` names a remote of the clone's own git configuration. In Local mode, and in a
  clone whose ledgers were fetched, it starts nothing. A question through the MCP door also starts it when a ledger your
  clone saw was deleted or replaced (UGD-6.3.3). One runs at a time.
- **What it fetches.** The ledgers, the reset refs and the floors of that remote, in one atomic fetch into the clone's
  view, as a command's lazy fetch does: never a branch, a tag or a foreign Scope. It writes refs under
  `refs/tessera/`, and under `refs/worktree/tessera/` while it runs.
- **Who waits.** The hook and your commands never wait for it. A question through the MCP door waits 20 s at most
  (UGD-6.3.3).
- **When it ends.** When the ledgers are there, when git fails, or when the remote has sent nothing for 20 s. Each
  fetch that ends in silence gives the next one twice as long, up to 80 s. A remote slower than that needs `tessr
  system fetch`, which sets no such limit. A slow remote that still sends is never cut off, and the engine does not
  stop as idle meanwhile. A fetch that fails starts the lazy fetch's pause (UGD-7.1): for 60 s no command runs a lazy
  fetch. The session's fetch itself has no pause: the next session start, or the next question through the MCP door,
  starts another.
- **What the log says.** The engine's log gains one line when git starts and one when the fetch ends, each with the
  seconds since the fetch was asked for, and the second with its outcome. `tessr system engine status` prints the log's
  path.
- **Nothing interactive.** The fetch never asks for a credential: git's terminal prompt and askpass are off, and Git
  Credential Manager runs with `GCM_INTERACTIVE=never`. A credential a helper gives silently is used; one that needs
  you fails the fetch, and the hint's `unfetched` line still names `tessr system fetch`.
- **Who asks.** `tessr system hint --session`; the MCP door's first admission, which asks as `POST /v1/session` does and
  answers without waiting; and each question through that door while the ledgers are not there. The prompt's hook and
  the language server never ask.
- **The cold build beside it.** With the fetch, the engine starts the work the first read would otherwise do, and
  waits for none of it: the citation scan of the working tree, the row keys of every version of each file Registry's
  file, and the name matcher of the names the working tree declares; once the fetch ends, the address table of every
  entry. A read that needs one of them waits for it, and nothing is derived twice. The scan runs in a pool of worker
  processes, one per engine worker. A worker the system refuses to start fails the read `E-ENGINE-EXHAUSTED`; one that
  dies during a read fails it `E-ENGINE-INTERNAL`, naming the files already scanned, and the next read scans the rest.

When the fetch is queued, the session prints one note and one notice; `<remote>` is the remote's name, cut at 32 bytes,
never its URL:

| | `additionalContext` | `systemMessage` |
|---|---|---|
| in the clone | `tessr: this clone has never fetched its ledgers; tessr is fetching them from its remote <remote> in the background. Until that ends, the prompt hint names no address and says so.` | `tessr: fetching this clone's ledgers from <remote>` |
| at a folder above it (UGD-6.8.3) | the folder's note, one space, then the note above | `tessr: reading the Tessera clone <clone>, below this folder; fetching its ledgers from <remote>` |

The notice above the clone holds at most 96 bytes: the remote's name is cut first, down to `…`, then the clone's. When
nothing is queued, or the engine has not answered by the deadline, the session prints what it prints without the fetch.

## 9. Over an imported knowledge base

Outside a clone, the door answers from a knowledge folder: the folder `--kb <folder>` names, else the one
`TESSR_KB_DIR` names, else `.tessera/kb/` in the session's folder or a folder above it. `--kb` serves its folder
inside a clone too; `TESSR_KB_DIR` is not read there.

The folder holds knowledge base files, `<name>.kb.zip`, each beside its signature, `<name>.kb.manifest.json.sig`, and
one `trust.toml`. The engine reads a file whole, then admits it when a key the trust file pins verifies its signature,
or when the trust file marks it trusted. A file it refuses is left out, and every answer names it, with its code, in
`knowledge_base.refused`. The engine never writes the folder: its cache and its `engine.json` stand under the user's
cache directory, in `tessera/kb/`.

| Tool | Over an import |
|---|---|
| `hint`, `resolve`, `cites`, `citers`, `brief`, `list`, `kinds`, `find` | answer from the file, as in a clone at the file's commit |
| `check` | not listed, and a call of it refused `E-KB-READONLY`: each part was judged when it was exported |
| `import` | adds the file at `path` under the trust file's rule, until the engine stops, and writes no file |

- Every answer holds `coordinate`, the part's commit, `fetched`, `null`, and `knowledge_base`, which names each part
  with its scope, its content identity, its commit and date, its publisher and `withholds`.
- `tree` may be omitted, `"default"`, the part's commit or its content identity. Any other value is refused
  `E-KB-TREE`, which names the commit.
- An Address or a name the file does not hold is refused `E-KB-ABSENT`, with the same words whether its repository
  never allocated it or the file's view does not show it. For an Address, the reason adds `; the highest <prefix> it
  holds is <Address>` once for each part the argument may name that shows an Entry of the Registry of its prefix,
  the Address `kinds` gives as `highest`; a name gets no such clause. Its `next:` sends the agent to search for the
  topic with `find`, by words, and to offer no number near it in its place. `hint` names such an Address as an
  `unresolved` item whose `why` is that refusal's reason and whose `highest` is the Address the clause names.
- A Registry the file shows nothing of, named to `list` or `find`, is refused `E-KB-ABSENT` too, with the same words
  whether its repository never declared it or the view withholds all of it; the `next:` names the registries the
  file shows. A word that is no path the file shows is no path: `find` refuses it this way, where a clone says that
  it is a path and names grep.
- `hint` reads a span in a former prefix, and a padded one under the cite policy `strict`, as the clone reads it, by
  the prefixes and the cite policy the file declares; when the Address it reads as is not in the file, the span is an
  `unresolved` item with `E-KB-ABSENT`'s reason, and gets no near item. Any other span shaped as an Address gets the
  near items a clone gives, drawn from the nodes the file shows, and that reason when none remains: no answer over an
  import says that no registry has a prefix.
- A card is an Entry the file names and holds no text of: one a shown text cites, kept under `dangling = "allow"`, or
  a retired or removed one under a view without history. `resolve` of a card holds `path` `null` and `text_absent`,
  `its text is not in this knowledge base`; `brief` holds `node.text` `null` and the same `node.text_absent`, and
  `tessr brief` prints that sentence in place of the text. `citers` of a card lists the citations of it in shown
  text. No other answer holds `text_absent`, and no answer of a clone does.
- `hint` names a foreign Address, `<scope>::<Address>`, only when a root the file shows cites it and that Citation was
  verified when the file was exported.
- Outside a clone, the hook `tessr system hint --hook claude-code` reads the same folder and the part's commit, and
  prints what it prints in a clone; when no answer comes, its line names the folder's engine (section 8.4).
- A path or a line range in an answer names a file of the repository the file was exported from, which is not here:
  read the text `brief` returns.
- A `find` hit in a document the file's view cut names its file and no line, as `resolve` names no line range there.
- With two files or more admitted, the engine serves none of them and names each `E-KB-MERGE`.
- A folder that holds no `trust.toml` is refused `E-KB-TRUST` at that file's path, and nothing is served.
- A folder that serves no part, because it holds no file or every file was refused, is refused `E-KB-EMPTY`, which
  names each refused file with its code. `tessr status` still answers, and lists them.
- The instructions are one fixed text over every knowledge folder: they say that every answer's `knowledge_base`
  names the parts it read, and what a part's `withholds` and `newer_tessera` mean. The door answers `initialize`,
  `server/discover` and `tools/list` at once, while the engine imports the folder; a tool call waits for the import.
