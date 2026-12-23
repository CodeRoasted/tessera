# ADR-12 — The MCP door

## 1. Context

Agents are Tessera's main users, and they reach tools through the Model Context Protocol. An agent
door must answer exactly what the CLI and the editor answer, must not flood an agent's context,
must never change shared state, and must be closable at once without stopping the human's own tools.

## 2. Decision

- **A thin client of the engine.** `tessr system mcp` maps each tool call to one engine request and returns
  the engine's answer verbatim, as one text item of canonical JSON; it holds no resolution, parsing,
  Citation, bounding or policy logic and imports only what the CLI and the language server import.
  It serves one clone, the working tree it started in, and ignores MCP `roots`.
  *Amended* on 2026-12-11 (built on 2026-12-12): started in a folder that is no Tessera clone, it serves the one
  Tessera clone 1 or 2 levels below it, every path of its answers written from that folder, and serves none where there
  are several (ADR-37.2.1).
- **Eight read-only tools**: `hint`, `resolve`, `cites`, `citers`, `brief`, `check`, `list` and `kinds` (RUL-113;
  `hint` by RUL-157, built on 2026-12-14), listed in that order, annotated read-only and idempotent; `kinds` lists every
  declared Registry and the Address forms it serves, `list` every allocated number of one Registry with its title and
  state, so an agent navigates by Address and never needs a path. A refusal is a tool result with `isError: true`
  carrying the diagnostic in the one message shape. `brief` takes `short`, the short brief (ADR-10). `hint` takes
  `text`, the user's message, and maps to `POST /v1/hint` with `{"text", "tree": "worktree"}`: it answers the Prompt
  hint's JSON (ADR-22.2), pointers with their titles and never a node's text, bounded by the hint's own 5 items, with
  no deadline of the hook's; the endpoint table opens `POST /v1/hint` to the MCP door beside the Prompt hint (AC-321).
  *Amended* on 2026-12-14 (decided): the request is `{"text"}` alone, with no `tree`. The engine then reads the tree
  its source serves: a clone's working tree, as `"tree": "worktree"` did, and an imported knowledge base's one
  commit, where `worktree` is refused `E-KB-TREE` (ADR-30.2.6). With `"tree": "worktree"`, the door's `hint` would be
  refused over every knowledge folder it serves.
  *Amended* on 2026-12-06 (RUL-198; decided, built on 2026-12-14 in a clone): a ninth tool, `find`, listed after
  `kinds`. It maps to `POST /v1/find` and answers what `tessr find --json` prints, with the command's inputs as its
  properties (ADR-36.2.10). The bounds below stay the outer ones. The closing sentence of the three carriers below
  names it among the tools whose addresses may be cited: "that hint, find, list or brief returned".
  *Amended* on 2026-12-13 (RUL-212; decided, built on 2026-12-14): a tenth tool, `import`, listed after `find`. It
  maps to `POST /v1/kb/import` with `{"path"}` and is refused `E-KB-IN-CLONE` in a clone. Outside a clone the door
  serves a knowledge folder, and `hint` and `find` are built in the same stage. Each source lists the nine tools it
  serves, `check` left out over a knowledge folder and `import` in a clone (ADR-30.2.6, ADR-30.2.7).
- **The pointer-first habit** (RUL-157; built on 2026-12-14), carried where each client reads it, since none reads
  every carrier (AC-322):
  - **`hint`'s description**, which every MCP client shows its agent, fixed text: "Call this first, with the user's
    message as text. It returns the declared addresses and names the message mentions, each with its title and why
    it matched: pointers, never a document's text. Then call brief on the addresses you need, and read them before
    relying on them. Never guess an id: cite or offer only an address that hint, find, list or brief returned, or
    that resolve accepted."
  - **the plugin's skill**, `tessera-lookup`, which `tessr setup agents` writes and which loads in claude.ai chat,
    Cowork and Claude Code alike, where the plugin's hook, language server and stdio server do not all run: with the
    `tessera` tools present, call `hint` with the user's message first, then `brief` the addresses it returns; in a
    shell, `tessr brief` and `tessr resolve` as today; never invent an id;
  - **the server's `instructions`**, at `initialize` and at `server/discover`, a bonus where a client reads them,
    beginning: "Call hint with the user's message first: it returns the declared addresses and names the message
    mentions, with titles, never content. Then call brief on the addresses you need, and read them before relying on
    them. Never guess an id: cite or offer only an address that hint, find, list or brief returned, or that resolve
    accepted." The sentences after it are the door's today, `hint` added to the list of what each tool answers.
    *Amended* (decided on 2026-12-02, built; RUL-189): they end with the sentences on drafting that ADR-34.2.11.8
    fixes, for an agent that also holds a shell.
  - **Why "cite or offer".** A number offered as a suggestion is not a citation, and a sentence about citing alone
    does not reach it. In a two-repository run of AC-576, two answers about an Address never allocated offered the
    reader a number that no tool had returned. The skill's "never invent an id" covers both.
- **An answer writes every Address a reader may need to cite.** A reader told never to guess an id cites only what
  an answer wrote, so an answer writes the Addresses an honest reply to it needs, each scoped as every Address field
  is (ADR-38.2.4) and measured as one under the bounds below:
  - **A node's Entry stands beside it.** Every item, hit and node that names a node by `address` carries `entry`,
    the Address of that node's Entry, equal to `address` when the node is an Entry: `brief`'s `node`; the items of
    its `cites`, `cited_by` and `outside_policy`, and of `across.citers` and `across.bindings` (ADR-38.2.5); the
    items of the `cites` and `citers` tools; every item of `hint`; and every hit of `find` (ADR-36.2.6). `entry` is
    `null` where the item's other fields of the node are, as for a foreign Citation whose node no served part holds.
    `resolve` names it as `id`, and an item of `list` is an Entry.
  - **A count of numbers stands beside the Address it ends at.** Each Registry `kinds` lists, and each Registry a
    plan of `find` lists, carries `highest`: the Address of the highest-numbered Entry that `list` of that Registry
    gives in that source, `null` where it gives none. An Address the source does not hold names it as well
    (ADR-30.2.6).
  - **Why.** In a two-repository run of AC-576, five answers cited an Address no tool had returned, each true. Three
    cited the Entry of a section the door had returned as a citer, which had carried the section alone. Two wrote
    the Address a Registry's counter numbers ("the ADR registry stops at `ADR-38`"), the door having given the number
    and not the Address. A reader who derives an Address from another, by cutting a section's labels or by writing a
    counter beside a prefix, guesses, which the door's own sentence forbids. The guesses were right in that run; a
    counter's is not in general, since it numbers the last Address the Ledger granted, which the tree may not hold.
  - **What it costs.** Each item of a citer list grows by its `entry`, about 30 bytes, so a bound cuts a long list at
    fewer items, and `kinds` grows by about 30 bytes a Registry. **What breaks if this is wrong:** if an `entry`
    named another Entry than the node's, every answer citing it would cite a document that does not hold the passage
    read, and the error would pass every check that an Address was returned.
- **A brief is where to read, not what to answer** (decided and built on 2026-12-11). The door's instructions, the
  `brief` tool's description and its `short` property, and the plugin's skill said to ask for the short brief first
  "then only what it does not answer". An agent read a declared name's row as answering, and answered from it without
  reading the section the row cites. All three now say that the short brief is a map, a document's outline or what a
  row cites (ADR-10.2), each with its path and lines, and that the answer comes from reading the lines that hold what
  was asked. The texts are fixed in the criterion below. **What breaks if this is wrong:** on questions an address or a
  title answers, the agent may read in two calls what it reads in one today, and cost rises with no gain in
  correctness; a measurement of the same bench with and without this wording separates its effect from the short
  brief's.
- **Read-only, enforced in the engine**: a request carrying `X-Tessera-Door: mcp` to any
  side-effecting endpoint is refused `E-MCP-READONLY` before it is queued. Agents mint and adopt
  through the CLI, under the human's review of the commit. The door has no write tool: the clone-local
  cache writes once decided here were retired with the knowledge cache.
  - **In a clone that never fetched its ledgers, a read waits for the session's fetch** (AC-560), 20 s at most, then
    is answered or says what happened to the fetch. So does a read of a Ledger the clone cannot read (ADR-22.2.5.1; the 20 s, those words and the instructions below are
    decided, not built). The door's one write is the clone's view of its own remote's ledgers under `refs/tessera/`,
    as a read row's may be; every side-effecting row stays refused. The instructions say: `The door is read-only: it
    never writes; in a clone that never fetched its ledgers, a question waits, 20 s at most, while the engine fetches
    them from the clone's own remote.`
- **stdio only** (RUL-61); a network transport, its authentication and the public door's limits are
  designed with the public door.
- **Both protocol eras** (RUL-74): the current revision, `2026-07-28` (no handshake, a version on
  every request, `server/discover`), and the handshake revisions `2025-11-25` and `2025-06-18`. The
  first request fixes the era of the process; a request of the other era afterwards is `-32600`.
- **A refused start fails, and says why** (*amended* on 2026-12-16). A start is refused when the
  launch is (`E-MCP-LAUNCH`, or no clone and no knowledge folder to serve) or when the session's first admission is (a
  closed door, a client not admitted, a folder above several clones, an engine that failed or a stale build). Such a
  process never completes a handshake and never lists a tool.
  - On a pipe, it reads its input and answers every request with one JSON-RPC error, `-32000`. Its `message` is
    `tessr: error[<CODE>] next: <next> (<message>)`, the code and the `next:` line before anything else, and its
    `data.error` is the engine's error object, whole. In the modern era `server/discover` runs the admission, as a
    handshake's `initialize` does, so a refused admission is its error; the door then keeps reading, since a host
    that gets no discovery falls back to `initialize`, and reads its error there. The door exits 1 once it has
    answered an `initialize`, a `tools/list` or a `tools/call`, or when its input ends. On a terminal, a refused
    launch prints the diagnostic on standard error and exits 1 at once, as before.
  - The verdict holds for the process. A refused door sends no request for data, to any source, and stays refused
    when the cause clears: only the host starting it again reads the state anew, as after a close (section 4).
  - **Why.** Measured with Claude Code 2.1.345 on 2026-12-16: a door that exits before reading its input reaches
    the agent as `Connection closed` and nothing else; a refused `initialize` reaches it as its `message`, cut near
    200 characters, with the server shown failed. Claude Code speaks the modern revision, and a refused `tools/list`
    reaches its agent as "listing their tools failed", with no code, beside the door's usual instructions, which
    tell it to call `hint`. So the reason must travel in the handshake's own error, its code and `next:` first.
  - **Not chosen: completing the handshake, the refusal in the instructions, every tool call refused.** Measured the
    same day with a door shaped so: Claude Code showed the server connected, and its agent named the listed tools as
    tools it held. The person's one signal, a failed server, would read as a working one, and a client that ignores
    instructions would learn the reason only by a wasted call. It is also
    the session kept alive refusing calls that section 5 rejects. **Not chosen either: the same with no tool
    listed:** the server still shows connected, and a refusal reads as a server with no tools.
  - **What breaks if this is wrong.** A host that shows a handshake's error neither to its agent nor to its person
    leaves the agent as blind as before, the server marked failed. `server/discover` waits for the admission,
    the engine's start included, as `initialize` already does: on a one-file clone, a process answering
    `initialize` took 0.38 s with the engine stopped and 0.12 to 0.14 s with it running, against 0.09 to 0.13 s for
    today's `server/discover`, the process's own start included.
- **The allowlist** (RUL-57, RUL-58, RUL-75): a client is admitted only when the MCP door is open and
  the Desired state's `mcp.clients` holds its name exactly; the name is the `tessr system mcp --client
  <name>` launch argument the project's plugin file sets, in both eras, never the self-reported
  `clientInfo`. With no `[mcp]` table no client is admitted. The engine re-applies the rule to every
  request, so removing a name closes its sessions at their next call once fetched.
- **Bounds** (RUL-59): `mcp.max_results` (default 100) and `mcp.max_bytes` (default 48 000) bound
  every answer. The byte default sits under 50 000 because Claude Code shows a tool result inline up
  to 50,000 characters, and an answer never holds more characters than bytes. Each bounded list is cut by count at an `offset`, then filled greedily in a fixed
  order (neighbours before the node's text) while the encoding fits; a Truncation record states what
  was cut and the `next_offset`. An answer that cannot fit even emptied is refused `E-MCP-BOUND`. A
  table row's cells are never cut.
  - *Amended* (decided on 2026-12-18; built on 2026-12-18):
    **`max_bytes` bounds the content, and the stamp has the rest.**
    The bytes counted are the answer's content: the response less its stamp, `coordinate`, `fetched`,
    `knowledge_base`, `across` and `clone`. Those are the fields a clone and an import, or a part alone and the same
    part merged, write differently (AC-333, ADR-38.2.5, ADR-37.2.3). So every source cuts one answer at the same unit,
    and a long answer stays equal to its clone's where the equality matters most. The stamp is bounded on its own,
    in the `50 000 - max_bytes` bytes the default leaves: `coordinate`, `fetched`, `clone` and `knowledge_base` are
    never cut, and `across`, filled after them, is cut by bytes as well as by count, with its own Truncation records.
    - **What the 50,000-character guarantee becomes.** It holds by construction while the uncut stamp fits in those
      2 000 bytes: a clone's answer (its stamp was 108 bytes on 2026-12-18, `coordinate` 104 of them and `fetched`
      `null`), and an answer that reads at most two parts, each part in `knowledge_base` taking about 580 bytes. The
      first answer after a session's start fetch carries `fetched` as an object (AC-560), whose size was not
      measured. An answer that reads more parts can exceed it by about 580 bytes for each one more, and the client
      then stores the result instead of showing it inline.
    - **The default stays 48 000.** Lowered to 44 000, it would hold the guarantee up to about 10 parts, but it
      would cut every clone's answer about 8% sooner, and no folder of more than two parts has been measured.
    - *Amended* (decided on 2026-12-18; built on 2026-12-18): **the content is measured in one form, whatever the source.**
      The stamp is not the only thing a source writes differently. Over a merged folder every Address of a part is
      scoped, so the same content is longer: at `max_bytes` 4 096, a brief keeps 3 171 bytes alone and in its
      clone, and 3 104 merged. And a foreign Citation's `cites` item holds its cited node's fields in a clone and `null` over an
      import (ADR-30.2.6). Measured as served, each source cuts at another unit: 77 differences of AC-576's step 4
      on Tessera's two repositories, every one the cut of a long `node.text`. So `max_bytes` bounds the content in
      its measured form, which every source computes alike:
      - **Each Address of a part, and each `find` hit's `registry`, is counted as its part's own Scope writes it**,
        `<scope>::<Address>` and `<scope>::<key>`, the Scope its repository declares and its file's `stamp.scope`
        holds, `resolved.argument` included when it is an Address, whether the source writes it bare or scoped, and
        whatever name a trust file gives the part in a merge. A repository that declares no Scope counts its
        Addresses and keys bare, and only ever serves them alone, unscoped (ADR-38.2.2). A hit's `registry` is no
        Address, but a merged answer scopes it as it scopes the hit's `address` (ADR-36.2.1), so it is measured the
        same way: counted bare, a merged answer would carry bytes the fit never saw.
      - **The cited node's `path`, `line`, `title`, `state` and `registry` in a foreign Citation's item are counted
        `null`**, which is what an import holds. After the cut, a clone fills them, item by item in fill order,
        while its answer, the record below included, stays at most 50 000 bytes. The first item that does not fit
        stops the fill, and every later item keeps them `null`, as a cut stops its field. *Amended* on 2026-12-18:
        the record is a Truncation record of the usual form, `{"field": "cites.cited", "total": <foreign items>,
        "returned": <items filled>}`, set aside with the fields it names (AC-333). Its size does not grow with the
        items, so it fits the fill's account. A list of the unfilled items would grow past any share left for it.
      - **What it costs.** A clone's content is cut sooner by `len(scope) + 2` bytes for each Address it keeps: 909
        of 47 819 bytes on the brief of ADR-12 (101 Addresses, Scope `tessera`). An answer served as measured, over
        a merged folder with no rename, is at most `max_bytes`, so the 50 000-byte guarantee holds as decided
        above. A clone serves fewer bytes than it measures. A part renamed longer by its trust file serves
        `len(new) - len(own)` bytes more for each Address than it measures.
      - **Not chosen: cutting the bare form and scoping after the cut.** Equality holds as well, but the scoping
        then adds bytes the stamp's share must absorb: 909 bytes on that same brief, beside two parts' 1 160 bytes
        of `knowledge_base`, past 2 000. The longest answers, the ones the bound exists for, would break the
        guarantee.
      - **`max_bytes` of 50 000 or more** leaves the stamp no share: the answer passes 50 000 bytes by choice. `across`
        is then cut by `max_results` alone, never emptied for want of bytes.
      - *Amended* on 2026-12-18: **the guarantee is stated for any `max_bytes` whose share holds the uncut stamp**,
        not for the default alone. `coordinate`, `fetched`, `clone` and `knowledge_base` are never cut, whatever
        `max_bytes` is. A `max_bytes` that leaves them less than they take, 49 990 leaving 10 bytes to a clone's
        108, passes 50 000 bytes by what they exceed the share, as one of 50 000 or more does, and fills no foreign
        item. Cutting the stamp instead would drop the coordinate an answer is judged at. At the default
        `max_bytes`, the share holds a clone's stamp and two parts' with room to spare, so the default path keeps
        the guarantee.
    - **What breaks if this is wrong.** Counted whole, as before, the stamp of an import, about 580 bytes for each
      part, moves every cut of a long answer: a brief of 47 784 bytes in its clone is cut over a folder of one part,
      its text at 17 960 of 18 475 bytes, and no equality can hold for the answers that are long enough to be cut.
- **The kill switch** (RUL-60): `tessr system mcp close | open | status`, per clone, persisted in the runtime
  state across restarts. From the moment `close` returns, every MCP request is refused
  `E-MCP-CLOSED`, a request already running included; open sessions end at their next call. The
  CLI, the hook and the language server are never affected, and the engine does not restart.
- **A rate limit** (RUL-76): one door process serves at most `mcp.max_calls_per_minute` tool calls
  in any 60 s window, on a monotonic clock; a call over the limit answers `E-MCP-RATE` with the
  seconds to wait, and the process keeps serving. Its default, 130, was fixed by measuring agents
  doing their ordinary work through the door (RUL-79): twice the largest 60 s count observed.
- **Agents' setup**: `tessr setup agents` writes the plugin's MCP server declaration with
  `--client`, and the `[mcp]` table admitting it where the project has written none and the
  configuration file is the default branch's (ADR-26.2.12). The door admits the plugin once the
  commit holding that table lands on the default branch: `[mcp]` is read from the Desired state
  alone.
  - *Amended* (on 2026-12-17): **a hosted session starts the door from the project's server
    file, beside the plugin.** A cloud session started the server a repository's committed root `.mcp.json`
    declares. It did not start the plugin's: measured on 2026-12-17, `claude mcp list` said `folder not trusted`.
    So a repository that wants its hosted sessions served commits a root `.mcp.json` declaring `tessera`, run as the
    cloud plugin runs it (`uvx --from tessr==<release> tessr system mcp --client claude-code`). Its pin is the cloud
    plugin's, moved by the same release step (ADR-32). The plugin stays the desktop path, since it alone carries
    the hooks, the hint and the skill. The file is beside the plugin, not instead of it. Tessera's own repository
    commits it. `tessr setup agents` does not write it into other repositories (decided on 2026-12-17). A hosted
    session starts no MCP server of an account's plugin: measured on 2026-12-17, with no `.mcp.json` committed, the
    session's start record shows the plugin synced and no MCP connection, and no tool after a minute. That is the
    platform's behaviour, against its own documentation, and a user expects the plugin to serve there. So the plugin
    stays the path a user installs, and the committed file is a workaround, kept to Tessera's own repository and to
    AC-576's knowledge-folder repository. Written by `tessr setup agents`, it would put a workaround for a platform's
    defect into every user's repository, each copy to be removed once the platform starts the plugin's server.
    - **What breaks if this is wrong.** Instead of the plugin, a desktop session would lose the hooks and the hint.
      Without the file, a hosted session has no door at all. Beside it, a desktop session that also approves the
      project's server holds two sets of the same tools, the plugin's under its own namespace. Both reach one engine
      per clone, so their answers never differ, but an agent sees each tool twice.

## 3. Why

- A thin door cannot disagree with the CLI or the editor: every answer is the engine's.
- The Prompt hint reaches an agent only through Claude Code's `UserPromptSubmit` hook. Any other MCP client, and
  claude.ai chat, which ignores a plugin's hooks, reaches the same pointers by a tool call, and the habit of making
  it first by the tool's description, the one carrier every client shows its agent (RUL-157).
- Bounds protect an agent's context and the engine's time; neighbours first, because a long
  document pushing out its neighbours loses what no file read recovers.
- The launch argument lives in a file the project reviews; `clientInfo` is optional in the current
  revision, which advises servers not to base security on it.
- Both eras, because a modern-only server fails every handshake client (Claude Code's v1 runtime
  and `MCP_PROTOCOL_NEGOTIATION=legacy` among them) and a handshake-only server fails modern-only
  clients; "we need to be up to date" made the current revision a requirement.
- The current revision makes servers rate-limit tool calls; a per-process limit costs nothing to
  the human's own tools.
- Deny by default costs one reviewed line; an open default would let any agent host the user
  installs read the Knowledge base through a door nobody chose.

## 4. Consequences

- **The allowlist is not authentication**: on stdio the server runs as the user, and any program the
  user runs can launch the door with any name, or run `tessr` directly. It is a policy guard against
  hosts the project did not intend.
- **The kill switch is not a sandbox** for an agent that also has a shell; it guarantees the door
  stops answering, at once.
- **Reopening needs the host to start the server again**, deliberately.
- **Bounds that cut too often** make the door chatty; the default was checked against the measured
  distribution of response sizes before it was built.
- **The rate limit reads a clock**, which no replay logic does; a transcript stays byte-deterministic
  for any session under the limit.
- **Non-goals**: MCP prompts or sampling; any write tool, and any tool that pushes or publishes.
  *Amended* on 2026-12-06 (RUL-179; decided, not built): MCP resources stood first in this list. The door exposes
  every bound Entry and every declared name as a resource, and a read of one attaches the short brief.

## 5. Alternatives rejected

- **Per-client tokens on stdio.** A secret in configuration files and a leak surface, protecting
  nothing a same-user process cannot read.
- **Admit every client until a table restricts them.**
- **A per-user kill switch** (every clone at once): it needs state outside every clone.
- **Keep sessions alive refusing calls** after a close: it invites a host to retry in a loop.
- **An HTTP transport now**: an open network listener before its authentication is designed.
- **A single pinned revision** (`2025-06-18`): a defect to remove, not a stated limit.
- **Defer the rate limit to the public door.**

## 6. Acceptance criteria

- AC-93 — Thin door
- AC-94 — The engine's answer, verbatim
- AC-95 — The count bound
- AC-96 — The size bound
- AC-97 — Bounds configuration
- AC-98 — The allowlist
- AC-99 — The kill switch
- AC-100 — Read-only
- AC-101 — Determinism
- AC-102 — Errors
- AC-112 — Agents
- AC-120 — The door's two protocol eras
- AC-121 — The door's rate limit
- AC-169 — The list and kinds reads
- AC-321 — The MCP door's hint tool answers the Prompt hint's JSON for the text it is given, and never a node's text
- AC-322 — The MCP door's hint description, its instructions and the plugin's skill each tell the agent to call hint with the user's message first, to brief what it returns, and never to guess an id
- AC-548 — The hint's header, the MCP door's instructions and brief description and the lookup skill say that a brief is where to read, not what to answer
