# ADR-25 — The LSP door: one server per window, lanes, tokens, the preview and terminal links

## 1. Context

`tessr system lsp` serves an editor's window: VS Code's editor, its Markdown preview and its terminals, and the Claude Code
mod beside them. UG-5.1 states what the door does, and RUL-132 to RUL-135 rule on it. This
record states why the door is built as it is, where a choice was made between designs.

## 2. Decision

### 2.1. One server per window

- **One `tessr system lsp` process serves a window**, whatever its folders. The protocol carries the folders, and the
  server already maps a path to its clone. A server per folder would need `extension.js` to list the folders, test
  each one and start a client per folder: the same decision made twice, in two languages, and logic in the client.
- **A clone is served when it is a folder's own clone or lies below a folder**, and holds `.tessera/registries.toml`.
  A window opened on a directory of several repositories is a common layout, and each Tessera clone in it is served
  through its own engine, which its first document starts. A client per clone was rejected: the extension would find
  the clones, route each document to its client and keep one terminal link provider per client, the same decision
  made in the client again.
- **The folders bound what the window serves.** A Tessera clone outside every folder stays silent, including a file a
  definition opens there (ADR-33.2.5). Serving a document wherever it lies would start an engine in a clone the window
  never opened.
- **A clone nested in a served clone, a submodule included, is served as any clone below a folder**: through its own
  engine, as `tessr` run in its directory reads it. The outer clone's engine never reads a nested repository's files,
  so no answer about the outer clone changes. If this is wrong, a nested clone shows its own diagnostics and costs one
  engine until its idle exit.
- **The server never searches a folder for its clones.** A clone below a folder is known by a document or a directory
  of its own. Listing the clones would cost a walk of the tree with no bound, and a list that ages. So a read that
  names no clone (a terminal line with no directory, or `tessr.brief` of an Address) is read in the window's one
  candidate, the candidates being the folders' own served clones and the shown clones below a folder, and only when
  that one is a folder's own: the server cannot know that a clone below a folder is the only one (section 2.6).
  The agent doors, whose first read comes before any document is opened, search their folder to two levels under a
  bound of entries and keep no list (ADR-37.2.2); the language server keeps this rule.
- **The extension starts the server where its manifest's glob, `**/.tessera/registries.toml`, finds a file in a
  folder**; which documents are answered stays the server's. The start is wider than the serving: a file found at no
  clone's root starts a server that answers nothing.
- **Two searches read that glob.**
  - VS Code's runs at window open. It skips what `files.exclude`, `search.exclude` and the ignore files exclude, and
    gives up after a bound of its own.
  - The extension's runs at its activation and when a folder is added, and skips what `files.exclude` excludes. It
    finds a clone the first search missed, and the server then starts when the first Markdown document is parsed.
    **The extension's search has no cap.** A cap would leave a large folder on a slow disk with no server and no
    message, on one start and not on the next.
  - If this is wrong, a window holding no Tessera clone pays one walk of each folder, in VS Code's search process, at
    its first Markdown document; no answer changes.

### 2.2. Lanes: a gesture never waits behind other work

- **Requests run on three lanes, in priority order: editor, terminal, preview** (UG-5.1). Each lane runs one engine
  read at a time, so the engine serves at most three reads at once, beside diagnostics' `check`, each on its own
  connection, from a warm graph whose slot is safe for concurrent readers (AC-225).
- **A terminal line has a lane of its own.** With one lane in priority order, a terminal read already running when a
  hover arrives would hold it to its end, and a sweep's first read is running whenever a hover is sent mid-sweep, so a
  mid-sweep hover would spend most of its budget waiting. A thread per request would bound neither the engine's work
  nor the requests a sweep leaves running.
- **The server handles its input a burst at a time**: the messages one read of its input completes. Messages a
  client writes together are queued on their lanes before any starts, so a gesture written behind other work in the
  same write still runs first, and a cancellation written with its request costs no engine call.
- **A running read is never interrupted.** A read changes nothing, and stopping one would take a cancellation
  protocol in the engine's API and a checkpoint in every read, to save at most one read per lane.
- **Two lanes that both miss after an edit each build the graph**, and the slot keeps one. The cost is accepted.
- **A terminal read starts only while the editor lane is idle.** Two reads running together share the door's
  interpreter and the engine's, which slows the hover. The price is the line's: read behind an editor request, its
  time is that request's plus its own.
- **That wait has no cap.** Every editor request that keeps the lane busy comes from a gesture in the editor (a hover,
  a Ctrl sweep, typing), and the pointer cannot sweep a terminal and an editor at once. So the waiting line is one the
  pointer left, and the next line it enters replaces it. A cap would fire only under sustained editor work, and would
  put back the sharing the rule removes. If this is wrong, a link answers later, and never differently.
- **The rule holds while every editor request comes from a gesture.** A request sent repeatedly with no gesture,
  such as `tessr/previewSpans`, takes the preview lane, below the other two. Another such request (pull diagnostics,
  inlay hints, a code lens, none of which the server offers) would join that lane, or make a cap part of the design.
- **A terminal line's budget is its own, with the hover's numbers** (AC-226). It is its own because it times another
  read, so that changing one budget never moves the other silently. The numbers are the same because the gesture is:
  VS Code draws a terminal link once the provider answers, as it shows the editor's link cursor once definition
  answers. The budget is a line's alone. A budget on a line behind editor work would forbid the order that keeps the
  hover's budget.

### 2.3. The preview lane

- **A terminal line outranks a preview read**, since a terminal line is a gesture, the pointer waiting for its link,
  and a preview span is not.
- **A waiting preview read has no bound of its own**: it starts once no gesture's request waits or runs. Nothing
  waits on it, since the extension carries its kept spans through the edits meanwhile (section 2.4). If this is
  wrong, a colour reaches the preview later, and no answer changes.
- **The lane keeps the newest request per document, compared by its URI as written.** The one client writes every
  URI of a document with one converter and keeps its answers per document under that URI. Two spellings of one file
  would each keep a request: one read more, no answer changed. Comparing paths would cancel a request whose answer
  the client keeps under the other spelling. This holds because the extension asks once per version: asking twice
  for one version, the rule and the retry after ServerCancelled would cancel each other while the lane waits.
- **A change to the clone's buffers cancels a waiting read.** Its graph, built for buffers the extension has left,
  would replace the slot's warm one, and the next hover would pay a build for an answer the extension discards. It is
  the clone's buffers, not only the document's, because the graph's key reads every buffer of the clone.
- **A request reads the buffers as they stood when it was read**, not when it starts. Reading them at the start would
  make an answer's bytes depend on how the lanes interleave, which UG-5.1 refuses.
- **AC-230 gates one property: preview work never delays a gesture.** How fast the gesture is stays AC-225's.
  - **Its bound at the median is relative**: within 3 ms of the same run's hover alone. A hover's median drifts more
    between runs than within one, so an absolute bound fails rows the preview did not slow. 3 ms clears the
    within-run noise, and stays well below the smallest delay the property forbids, a hover waiting out one preview
    read.
  - **The 95th percentile stays absolute**, at AC-225's 50 ms: its spread within one run is wide, and 50 ms is a
    gesture's ceiling whatever the run.

### 2.4. The preview in the extension

- **One request in flight per document, asked once per version.** The extension keeps an answer under the text only
  when the answer's version equals the one it read with the text. Equal versions mean equal texts, because the
  language client sends every pending change before a request, the sync being full. A `null` answer is kept under no
  text: the document closed between the request and the answer. One request in flight keeps the extension's state of
  a document to one request, to which every answer it reads belongs. Asking per keystroke would queue superseded
  answers ahead of the last.
- **Kept spans are carried through an edit** as the editor carries its semantic tokens, so the next render keeps its
  colours until the answer replaces them.
- **The extension runs `markdown.preview.refresh` when an answer differs from the last render.** It is the only
  command that makes the preview parse again: VS Code caches a document's tokens by version, and its Markdown
  language server tokenizes a document as it opens, before any answer.
- **The preview's colours are the editor's defaults, one value in every theme, each read from a CSS variable first**
  (`--tessera-cite` and the others, UG-5.2), which a user sets in a `markdown.styles` stylesheet. A webview receives
  the workbench colours and the editor font, not token colours, so it cannot read the theme's Citation colour. A
  user's `editor.semanticTokenColorCustomizations` is not mirrored, since mirroring it would put VS Code's rule
  precedence in the client.
- **A link to another document follows VS Code's own setting, and the manifest keeps its default** (RUL-135).

### 2.5. Semantic tokens and their colours

- **A Citation is an `enumMember`.** A Registry is a declared enumeration of numbered members, and a standard type
  needs no contribution in any client, where a type of Tessera's own would need one in each. `keyword` and
  `namespace` would be false, and `keyword` is red in the 2026 themes.
- **No `textDocument/documentLink`.** It underlines at rest but gives no colour, and a token holding both a link and
  a definition navigates twice: Ctrl+Alt+click opens the target in two editor groups (VS Code 1.143.1). A link's
  line would travel as a URI fragment, and every edit would cost a second engine call.
- **A Citation takes the theme's enum-member colour, with no hex default**, since a hex value cannot follow light,
  dark and high-contrast themes. The underline is the VS Code manifest's.
- **A retired Citation is `deprecated`**, LSP 3.17's standard modifier for a symbol no longer to be used: a retired
  id stays valid, and is reused only once the Horizon has moved past it (ADR-6.2). It marks only a Citation that opens
  nothing. A Citation of a retired Entry whose file is still there opens and keeps its link, because a rule styles a
  modifier wherever it stands, and the colour says where a click leads.
- **A refused Citation is `refused`, a modifier of Tessera's own.** No standard modifier says that a reference leads
  nowhere, and reusing one would be false. The name is `check`'s word for its verdict, and is false of every Citation
  left without a token; `unresolved` would be true of some of them. A client that does not know the modifier keeps
  the type's colour.
- **The scope word of a token that is not judged is a `namespace`** (*amended* on 2026-12-09,
  RUL-202; decided, not built). In a token of a scope declared `judged = false` (ADR-33.2.3), the scope word
  carries the standard type `namespace` with no modifier, and the `::` and the id after it carry no token. It is no
  Citation, so it is no `enumMember`, and it carries no `refused`: nothing refuses it. No hover, definition,
  reference, completion or diagnostic stands at it, and the preview gives it no link. A scope no table declares
  gets no such token. Before a word with no dash, `adr::ADR012`, a mistyped scope is no token and shows as plain
  text beside a declared one; before a dashed id, `adr::NOTE-12`, it is a foreign Citation refused `E-CITE-SCOPE`,
  red as section 2.6.1 rules. How a theme of the workbench
  renders the type is read in the workbench before this is built. **What breaks if this is wrong:** typed
  `enumMember`, the token takes a Citation's colour and underline, which say a click leads somewhere; left with no
  token at all, a declared scope and a mistyped one look alike.
- **`refused` marks a Citation that leads nowhere, never one that leads to the wrong node.** Telling the wrong node
  would take the identity of cited sections (ADR-6) at every edit. A Citation that opens keeps its link whatever
  `check` says of it, and its diagnostic says why.
- **No name Citation carries `refused`.** The working tree drafts a retired name, as `check --tree worktree` does, so
  no diagnostic stands at it, and a token with no diagnostic at it would make two rules in one door.
- **The preview's spans and the editor's tokens are one classification** (AC-231). The engine classifies a
  document once per kept graph and serves both from it. No key of the text is added: the graph's key already
  digests every buffer's bytes and the disk's, a key of the text alone would serve stale spans, since a
  Citation's class reads other inputs, and a key of both would name one input twice.
- **A definition is `declaration`, not `definition`.** VS Code registers `declaration` among its standard modifiers
  and not `definition`, so a theme's or a user's rule for `*.declaration` styles it, and a rule matches only the
  modifier it names. The word is also UGD-8.2's for an Entry's declaration, and `textDocument/references`'s: one word
  for one thing.
- **The definition's span is its identity text, not its line.** Tokens never overlap, a node's line often holds
  citations, and a language server marks a declared name, not its statement.
- **The definition's purple is one value in every theme**, since a token colour rule takes a hex value and not a
  theme colour. A default under a theme name was rejected: it outranks a user's rule written without a theme name,
  so the user's colour would not apply in that theme.

### 2.6. Terminal links

- **The server decides which clone a line is read in when the terminal reports no directory**, as a terminal does
  when shell integration is not active. Which clones the window serves is the server's knowledge; the extension
  deciding would make the same decision twice, with logic in the client. Among two or more clones the server does
  not choose: a line read in the wrong clone can link an Address to that clone's Entry of the same number, a wrong
  file opened with confidence, where no link is only a missing one.
- **The directory travels as a URI, and the door converts it.** LSP writes every location as a URI,
  `shellIntegration.cwd` is one, and the door already turns a URI into a path, Windows' drive letter included. A path
  sent by the extension would put a second conversion in the client.
- **`TESSERA_TERMINAL_LINKS=editor` is set only once the server runs**, and cleared when it fails to start. The
  variable states that the extension links the terminal; set earlier, it would hand the ctrl-click to a provider whose
  every request fails.
- **The tooltip is one line of text** (RUL-133). `TerminalLink.tooltip` is a string that VS Code escapes as text, so
  the card's Markdown and line breaks cannot show, and no stable API puts a hover on a terminal. VS Code makes the
  tooltip's spaces non-breaking, so the door places its break points.
- **Under the extension, the mod draws each Address that opens as a Markdown link with an empty target, never a
  hyperlink** (RUL-133). xterm.js asks its OSC 8 provider before the extension's and drops a later link that
  overlaps, so a hyperlink would take the ctrl-click and the tooltip, and open its `file:` target on the window's
  local side, where Remote-WSL does not find it. VS Code gives an extension no way to style a terminal's text at rest,
  so the colour is the mod's or nobody's. There is no underline, since Claude Code draws its own links with none. The
  plain click is given up there: the mod's press needs an OSC 8 hyperlink, which would take the ctrl-click.
- **The engine answers every kind of Address, `refused` included, though nothing draws `refused`.** The engine
  answers what an Address is, and each consumer decides what to draw. Dropping `refused` would make the engine's
  answer a filter tuned to today's drawing, and AC-227's agreement of the links with the tokens on all three kinds is
  what proves that one routine classifies both. The price is a refusal classified that nothing shows.

### 2.6.1. Every red token says why

- **Diagnostics cover every open buffer, changed or not.** The server publishes, for each open buffer, the findings
  `check --tree worktree` locates in that buffer's path: the verdicts of a full check, restricted to the open
  paths and the changed ones, which `--changed` already proves equal to the full check's over that set (UG-7.5).
  A file opened as committed shows the `E-CITE-STALE` a colleague's rename gave it after a `git pull`, with its
  squiggle, its Problems entry and its message.
- **The cost is bounded by what is open.** The judgement of an unchanged open file reads the attribution of its own
  lines, which the Derived index keeps, and nothing of the files that are neither open nor changed. The server
  judges a clone's open buffers again, all of them, after any change of its working tree or of a buffer, once the
  buffers are quiet, in the diagnostics' lane (section 2.2), so a gesture never waits behind it. A change of a buffer
  is a `didOpen`, `didChange`, `didSave` or `didClose` of a document of that clone, or a change of the workspace
  folders; a change of the working tree is a `workspace/didChangeWatchedFiles` event for a path of that clone's
  working tree, a `git pull` with the citing file open, a checkout or a `tessr` verb in a terminal among them.
- **The editor's own watcher drives the diagnostics.** The engine tells no door of a change (ADR-15), and the door adds
  no watcher of its own: after `initialized`, the server registers `workspace/didChangeWatchedFiles` with the client
  (`client/registerCapability`), one watcher of `**/*`, every kind, so the editor that already watches its folders
  reports each change. The door holds no platform code (inotify, polling, `ReadDirectoryChangesW`), which is the cost
  ADR-15 takes for Linux alone. In a clone's git directory, an event counts only for the refs a judgement reads and only a
  fetch or a write of a Ledger moves: `refs/tessera/` and `packed-refs`, which hold the Ledger view, and `tessera/scopes/`, which holds each
  Scope's store. Every other path there is ignored: the engine and the door write there (`engine.json`, the logs, the
  Derived index) at every request, and judging on those writes would judge forever. An event for any path of the
  working tree outside the git directory counts, a file `.gitignore` excludes included, since the door
  judges no ignore rule (ADR-3.2); a build that writes many such files costs one judgement per quiet period. A client
  that declares no `workspace.didChangeWatchedFiles.dynamicRegistration` gets no registration, and its log's `client`
  line says the working tree is not watched: there, a change made outside the editor is judged at the next change of
  a buffer.
- **The door never fetches, and follows a fetch made elsewhere.** A diagnostic is judged at the Ledger view and at
  each Scope's store as they stand, and no request of the door fetches (ADR-33.2.3). A `tessr system fetch`, a
  `tessr sync`, a mint or a command-line `check`'s lazy fetch, run in a terminal, moves those refs; the editor reports
  the move as an event of the git directory's refs above, and the clone's open buffers are judged again, with the
  tokens refreshed after, as for a change of the working tree. So that the editor reports them wherever the git
  directory lies, a linked worktree's outside the window's folders included, and whatever its watcher excludes under
  `**/*`, the server registers with the `**/*` watcher, per served clone, watchers relative to the git directory that
  holds each path: `refs/tessera/**` and `packed-refs` relative to git's common directory, which holds the Ledger view
  of every worktree of the clone, and `tessera/scopes/**` relative to the worktree's own git directory, which holds its
  Scopes' stores (ADR-33.2.3), when the client declares `workspace.didChangeWatchedFiles.relativePatternSupport`. Both
  watchers may report one change; the quiet period makes it one judgement. A client that declares neither registration judges the move at the next change of a buffer.
  - **Why the door does not fetch instead.** The diagnostics' lane would wait on the network: up to the 60 s a lazy
    fetch is allowed, on each quiet period of a buffer holding a Citation the fetch did not bring, such as an id being
    typed. The door has no terminal to ask for a credential, and the editor, like the MCP door, is promised never to
    touch the network (UG-5.1).
  - **What breaks if this is wrong.** Ignoring those refs, the editor keeps a refusal that `tessr check` and the
    editor's own hover have stopped making, for as long as no buffer changes: a foreign Citation flagged as never
    allocated for days after its Scope granted it. Fetching in the door, a slow remote freezes the squiggles of every
    open buffer, and a keystroke can reach the network.
- **A token is `refused` exactly where a diagnostic stands.** `refused` marks a Citation that opens nothing and at which
  a diagnostic of the same judgement stands; an ignored finding stands as no diagnostic and paints no token `refused`. A
  token is painted from the tree as it stands when the editor asks for it, a diagnostic from the last judgement. After a
  buffer change the editor asks for the tokens itself; after a judgement a change of the working tree started, the
  server sends `workspace/semanticTokens/refresh` to a client that declares `workspace.semanticTokens.refreshSupport`,
  so the token turns red with its diagnostic and no gesture. Once the judgement that follows the last change is
  published, no token is red without its reason in the Problems list. A foreign Citation and a foreign name are under
  the same rule, whatever their Scope: `refused` where `check --tree worktree`, fetching nothing,
  refuses them at their store's coordinate, by the verdict `check` computes (ADR-33.2.4, ADR-33.2.11), never by a second
  rule of the door's; an unverified one, its Scope never fetched, carries none, as no diagnostic stands there. **What
  breaks if this is wrong:** a foreign Citation refused while its token stays plain reads as a link under a squiggle,
  and the colour no longer contradicts a stale key (section 2.10), so the second producer is blind to every foreign
  input; a verdict the door computes by its own rule paints red where no diagnostic stands, the failure this section
  exists to prevent.
- **The editor's diagnostic hover says why; the server's hover is the card.** A diagnostic stands at a Citation
  when its range is the Citation's, as every error located at a Citation covers it whole (section 2.7), so a client
  shows it from any character of the token with its own rendering of diagnostics: VS Code adds every diagnostic
  covering the pointer to the hover it shows (its marker hover, beside the providers' content), and Neovim opens
  them in a float on `<C-w>d`. The server's hover answers the card on a Citation that opens and `null` everywhere
  else, a definition included (RUL-130), and never repeats a diagnostic: repeated, VS Code would show each red
  token's message twice; LSP gives no capability by which a client says whether its hover shows diagnostics, and
  choosing by the client's name would put a client table in the door (ADR-3.2). The price is a client whose
  diagnostics show only in a list, where pointing at the token shows nothing.
- **What breaks if this is wrong.** Publishing for changed files only, a file opened as committed shows a red token
  with no squiggle, no Problems entry and no hover: the editor flags a problem and refuses to say what it is, after
  every pull that stales a Citation the reader did not touch. Publishing for the whole tree instead would cost a full
  check at every keystroke in a large repository, for files no one is reading. Watching no file, a pull made while
  the citing file is open would keep its old verdict until the reader touched a buffer. Driven by a watch in the engine
  instead, the diagnostics would follow the disk on Linux alone (ADR-15.2.4); counting the git directory's writes
  would judge in a loop.

### 2.7. A diagnostic's range

- **The engine computes a diagnostic's end, not the door.** The door holds no logic (ADR-3.2). Deriving the end in
  the door would take a second implementation of the token grammar, or a second engine call per file that reads the
  overlay at another moment, so a squiggle and a token could disagree. The end is known where `check` locates the
  error, in the same call.
- **`tessr check --json` gains no end.** Ranges are answered only to a request with `units`, which only this door
  sends. A location stays one point, `<path>:<line>:<col>`, in every door's message, in the ignore list and in the
  GitHub action's annotation; an end there would change every consumer's schema for a mark only an editor draws.

### 2.8. The log

- **A log that fails mid-session stays off for the rest of the process**, even if it becomes writable again: a log
  with a hole in it would read as a quiet session. One line on standard error says so. `tessr system mcp`'s log follows the
  same rule.

### 2.9. The clients' manifests

- **The Claude Code plugin claims `.md` only.** Claude Code gives each file extension one server, so claiming `.py`
  would displace a Python server.
- **The plugin declares its servers inline in its manifest**, since `claude plugin validate` checks an inline
  `lspServers` entry and does not read a separate `.lsp.json`.
- **The VS Code extension requires VS Code `^1.93.0`**, the first release whose stable API reports a terminal's
  directory (section 2.6).
- **It requires Node `>=22`, with `engine-strict`**, so an older Node is refused with the version named rather than
  crashing the packager.
- **It declares no `files` list**: `vsce`'s defaults keep the packages of `dependencies`, and a `files` list
  silently drops `node_modules`, which packages an extension that cannot load its language client.
- **The package is `tessera.vsix`, with no version in its name**, so the install steps do not change with the version.

### 2.10. The warm graph

The door's five reads, hover and definition, references, completion and semantic tokens, answer from one graph of the
overlaid working tree that the engine keeps between requests (AC-225). This section states the inputs its key covers
and how each enters it, then why it is built so; UG-19.2 says what a user sees of it.

**What the build reads, and how the key covers it.** The build is `Service._lenient_graph`: `checking.Reach` (C1's
configuration, the shallow test, the ledgers as last fetched, their projection), `briefing.Graph` (each Registry
judged, the Citation table, spans, documents), and what `navigation` reads from them, some of it lazily on a later
request. Each of its reads goes through git or through one of the files below, and each enters the key as its last
column says:

| The build reads | Through | In the key as |
|---|---|---|
| `HEAD` and every ref: the default branch, the ledgers and floors as last fetched, replace refs | `head_commit`, `load_desired`, `Allocator.local_view` and `floors` | the object id each resolves to: `git show-ref --head` |
| objects: commits, trees, blobs, Ledger files | `cat-file`, `log`, `rev-list`, `ls-tree`, blame | not themselves: an object never changes under its id, and the build reaches one only from a ref or `HEAD`; what makes an object read differently with no ref moving is a file named below |
| the index: each tracked path's mode and blob id at stage 0 | `WorktreeTree._index` (`ls-files -s`) and `modified` (`diff-files`) | the bytes of the index file (`git rev-parse --git-path index`, located once per engine), stat data included, so that an index refresh is a miss, never a stale answer |
| a tracked working-tree file `git diff-files` lists, its content changed or not (one whose stat data differs from its index entry: deleted, changed in type or only touched; an unmerged path; a submodule it reports), or an untracked file not ignored | `WorktreeTree.modified` (`diff-files`), `WorktreeTree._list` (`ls-files --others --exclude-standard`), `blobs` and `read_many` (`hash-object`, `committed_bytes`), `shown` | the build's own listing `git diff-files --name-only -z`, then the listing `git ls-files -z -o --exclude-standard`, then, for each path the two listings name, in their order: its bytes, its link's target, its absence, or the kind of anything else (a directory where a submodule stands) |
| a tracked file `diff-files` does not list | the index's blob, for every judgement; for `shown` text, the disk's bytes where they hash, unconverted, to that blob, else the blob (`read_many`) | the index, above: every answer the build gives of such a file is a function of its blob, so a write that git's stat check cannot see (same length, same modification and change times) is invisible to git, to `check` and to the build alike |
| which paths are ignored: the `.gitignore` files, `info/exclude`, `core.excludesFile` | `ls-files --others --exclude-standard` | by its effect: a path whose ignored state changes enters or leaves the listing |
| attributes: the `.gitattributes` files, `info/attributes`, the global and the system attributes files (filters, `text`, `eol`, `working-tree-encoding`) | `hash-object` and `committed_bytes` of a modified, untracked or buffered path | by their effect: `git check-attr -a -z --stdin` over every path whose bytes the key reads, listed or buffered; an unmodified tracked path is read from the index, where no attribute applies |
| git's configuration, every scope and every include (`core.autocrlf`, `core.symlinks`, `core.ignoreCase`, filter drivers, `blame.*`, …) | every git process | the configuration as git resolves it: `git config --list -z` |
| `shallow`, `info/grafts`, `objects/info/alternates` | `is_shallow` and every history read | the bytes of each, or its absence (located once per engine with `git rev-parse --git-path`) |
| the remote's HEAD record, in remote mode: the branch `refs/remotes/<remote>/HEAD` names | `config.recorded_head` (`symbolic-ref --quiet`) | for each remote git's configuration declares (a `remote.<name>.url` key of the listing above), in name order (UTF-8 bytes), the output of `git symbolic-ref --quiet refs/remotes/<name>/HEAD`: the branch it names, empty when the clone records none, and a record always names a ref, so an empty output means no record. The refs' row holds only the object id the record resolves to, the same for two branches at one commit |
| the moves file, whose `section` lines the identity of cited sections follows and whose `adopt` lines make a candidate a draft | the Judged tree's `.tessera/moves`, outside the Citation scope | its bytes, or its absence, or that it is a link or is reached through one that leads out of the clone (ADR-39.2.2) |
| the configuration file, as C1 opens it: a link at its name is refused, and one in the place of a folder above it that leads out of the clone (ADR-39.2.1, ADR-39.2.2) | `WorktreeTree`, from C1 (`config.worktree_files`) | its bytes, or its absence, or that it is refused, and no byte of a link's target |
| this clone's High-water marks, which a judgement reads a Ledger behind its mark at (ADR-2.2, rule 1) | `Allocator.marked`, `Runtime.high_water_read` | the bytes of `high-water.json`, or its absence |
| what the engine's last fetch of the ledgers answers for, which tells a Ledger that does not exist yet from one that a fetch could bring (ADR-22.2.5) | `Service._answered_view`, `Runtime.answers` | the engine's memory of that fetch: the remote's name, its URL and the commit of the default branch, or that it holds none. The remote, the URL and the commit it is compared with are in the rows of the configuration file, of git's configuration and of the refs |
| the editor buffers | `WorktreeTree.overlay`, which takes a buffer only where the disk holds a regular file | each buffer's path and bytes, in path order (UTF-8 bytes), and whether the disk holds a regular file at that path |
| each Scope's store (ADR-33.2.3), a bare repository under the worktree's own git directory: the foreign tip, Ledger heads, reset refs and floors as last fetched, which give a foreign name its extent and status and a foreign Citation its verdict | `scopes.opened` and `held_refs`, from `with_foreign_names` and the classification's verdicts (section 2.6.1) | the listing of `$GIT_DIR/tessera/scopes/`: each directory `<scope>.git`, in name order (UTF-8 bytes), with the bytes of its `HEAD` or its absence; then each store holding a `HEAD`, read as the clone's own git directory is read above: every ref with the object it resolves to (`git for-each-ref`, replace refs included), its configuration as git resolves it (`git config --list -z`, both run in the store), and the bytes of its `shallow`, `info/grafts` and `objects/info/alternates`, or their absence |

Each item enters the digest as a fixed tag, its length and its bytes, in the table's order, so that two different sets
of inputs never give one key. The key's first five git processes start together and their order of completion
changes nothing; each store's two git processes start with them. The `symbolic-ref` reads start
once the configuration's listing has named the remotes. No input leaves the key to save time.

**Fixed for an engine's lifetime**, so out of the key: the engine's code and version (a client restarts an engine
whose build digest differs from its own, UG-21.1); its environment, which every `Git` copies from the process and no
code changes (`HOME`, `XDG_CONFIG_HOME`, `GIT_CONFIG_*`, `GIT_ATTR_NOSYSTEM` decide which configuration and attributes
files git reads: a change inside those files is in the key, a change of which files they are cannot happen); the
clone's working tree and git directory, located once at the engine's start. **Outside every key**, as they are outside
every derived-index record: the git binary and the programs git runs for a read (a filter driver's command is
configuration, so in the key; the program it names is not). Replacing them while an engine runs is an installation
change, which stopping the engine covers.

**Not inputs**: the clock (no module the build runs reads one); the network (the
reads never fetch, and refs are read as last fetched); the Derived index and the record cache (keyed by content, so
deleting them changes no answer); every other file of `$GIT_DIR/tessera/` (`doors.json`, `engine.json`, `clone-id`, and
beside each store the record of its last failed fetch and of the tip it kept out, which `check`'s notice reads and no
verdict does), which the build does not read; and the system temporary directory, where the build reads
back only what it wrote there in the same call. `Git.committed_bytes` names the blob of each path it hashes (modified,
untracked or buffered) with `hash-object`, which writes no object; for a blob git converted (its id is not the id of the
bytes read) and the repository's store does not hold, it creates a scratch object directory there
(`tempfile.TemporaryDirectory`, prefix `tessr-objects-`): new, empty and private to the engine's user, it holds only the objects that call's own `hash-object -w` writes from bytes the key
covers (each path's bytes, under the attributes and the configuration in the key), which `cat-file --batch` reads back
by their ids (one the repository's store already holds is read from there, as any object), and it is deleted before the
call returns. So every byte read from it was written in the same call from inputs of the key, and no state survives from
one call to the next. Which directory it is (`TMPDIR`, `TEMP`, `TMP`) is the engine's environment, fixed for its
lifetime; Python's probe of it, once per process, writes and removes a randomly named file and reads nothing; the
fence's test makes that probe before its audit starts. Moving the scratch under `$GIT_DIR/tessera/` would change where
it lies, not what it is: it would still be written and read back within one call, and a killed engine would leave its
debris in the clone instead of where the system cleans.

- **One slot, under a key of every input, kept only when the build changed none.** The key is a digest of every
  input the build reads, enumerated in the table above. A request computes it first and answers from the kept graph
  when it matches; otherwise it builds, answers from its own graph, and keeps it only when the key computed again
  after the build equals the one computed before. An input that changes during a build can leave the build reading
  some files before the change and some after; the second key then differs, and that graph answers its own request
  and no other. Only a change made and undone within one build, about 130 ms on this repository, passes both keys,
  and the next change of any input ends it. The slot lives in the engine's memory only, never written and never
  shared. **Why:** measured on 2026-11-02 in a throwaway copy of this repository (Linux 6.6 under WSL2, AMD
  Ryzen 7 7800X3D, CPython 3.12.3, git 2.43.0), a hover or definition built afresh took 127 to 134 ms in process,
  about 95 % of it the build; with a prototype of the slot, 14 ms on `docs/lexicon.md` and 21 ms on
  `docs/acceptance-criteria.md`, each the median of 24 requests through `tessr lsp`.
- **The working tree is listed as the build lists it: by stat, with `diff-files`.** The key's tracked listing is the
  command `WorktreeTree.modified` runs (`trees.MODIFIED`, one argv for both), so the key reads the disk at every path
  the build reads it at, whatever git's configuration says of submodules or racy entries. Git's content judgement
  (`ls-files -m`) is not that set: it compares the bytes git would commit, so a rewrite that a clean conversion maps to
  the index's blob (an `ident` expansion of the same length, a clean filter) is unmodified to it while `shown` reads the
  new bytes. **What breaks if this is wrong:** keyed by `ls-files -m`, such a rewrite passes both keys, and the five
  reads show the old text until another input changes. **The cost:** a touch that changes no content is one miss, and
  so is a submodule whose working tree turns dirty or clean; a touched file then stays listed, its bytes read by every
  key, until a git command refreshes the index, whose new bytes are one more miss. An index stat-stale throughout (a clone
  copied or restored with new inodes or change times, never a fresh `git clone`) lists every tracked file: one miss,
  then every key reads the tracked files' bytes, as `ls-files -m` hashed each of them on every request. On a copy of
  rust-lang/rust (65 262 tracked files, git 2.56.1), the two listings started together take 82.4 ms (median of 24)
  where `ls-files -m -o --exclude-standard` takes 174.6 ms.
- **No lock is held across a build.** The slot holds one immutable tuple (key, graph, reach, coordinate), replaced
  whole in one assignment; a request reads it once and uses only what it read. Two requests that miss together each
  build and answer from their own graph, and whichever stores last stays. A lock across the build would queue a
  request behind a build for a key it may not share, and buys no correctness: a graph is a function of its key, so
  either stored graph answers every request whose key matches it. What a kept graph computes lazily for later
  requests (the Citation table's reverse map, spans, the history `resolve` reads) is a function of the key alone,
  published whole once complete and never filled in place, and computed at most once per graph, since a member
  recomputed per request would make a hit run git processes beyond the key's. **What breaks if this is wrong:**
  with a lock, the lanes of section 2.2 serialise on the slot, and a gesture waits behind work it does not need;
  without immutable publication, a reader on another lane reads a member half filled.
- **One slot, not one per editor.** The five reads of one editor send the same buffers, so they share a key until a
  buffer, the disk or a ref changes; an edit is a miss the next request pays, in practice the semantic tokens that
  follow every edit, and the hover after it hits. Two editors serving one clone with different buffers take the slot
  in turn, and each such miss costs what every request cost before the slot, plus its two keys. A second slot waits
  for a measurement of that case. One graph of this repository held 6.1 MB beyond the record cache (`tracemalloc`, in
  the same copy, 4 348 citations); the engine holds at most one graph more than its requests in flight, so no byte
  budget applies. **What breaks if this is wrong:** if two editors on one clone are common, each alternation pays a
  full build, and the answer is a second slot, measured first.
- **`check` never reads the slot, nor does any read whose answer is acted on.** Diagnostics, rename, `brief`,
  `resolve`, `list`, the Prompt hint and every read of the MCP door build their graph or their judgement afresh.
  Decided, not built: `find`, `brief` and the hint of the working tree answer from the kept state of ADR-15 instead.
  `check` is the tree gate (ADR-8), and its verdict must not depend on the completeness of a list of inputs. It is
  also the second producer: a token whose colour contradicts the diagnostics of an unchanged buffer is the mark of an
  input the key misses, and a gate that read the slot would contradict nothing. Rename's edits are applied by the
  editor and the MCP door's answers by agents, one request at a time, where a build delays no gesture. **What breaks
  if this is wrong:** a missed input would make the gate's verdict stale along with the colours, and nothing would
  show the miss. As built, a missed input lags the five reads (a title, a line, a list of citers, a colour) while
  the diagnostics stay current, until the next change of any input; no verb drops the slot alone, since a missed
  input is a defect of the key, fixed by adding it to the table and its test to AC-225.
- **A Scope's store is keyed as the clone's own git directory is**. The build reads each store
  through git, at the refs it holds: the tip gives a foreign name's declaration and a foreign Address's document, the
  Ledger heads its binding and its grant. So the store enters the key by the rows of the table that apply to a bare
  repository, refs, configuration and history files, and by no narrower summary. Every store on the disk is keyed, not
  only the declared Scopes': the key is computed before the build reads a configuration, and which configuration it
  reads (the working tree's, a buffer's, the default branch's) the build decides; a store of a Scope no configuration
  declares costs its two processes and a miss when it moves, never a wrong answer. Each process runs in the store at
  every key, never through `held_refs`' memory of the request: the key computed after the build must read the store
  again, or a fetch during the build would pass both keys. **What breaks if this is wrong:** with no store in the key, a
  `tessr system fetch` that moves only a store, the usual fetch of a Scope, leaves every editor read answering from the
  graph built before it: a foreign name's token keeps its old extent and a foreign Citation its old colour, while the
  diagnostics, which never read the slot, have moved, until any other input changes. With the tips alone, a Ledger act
  of the Scope that lands no commit on its default branch (a binding of a name declared earlier, a grant whose document
  landed first, a retirement) moves a verdict and no key. **The cost:** two git processes per store, started with the
  key's first five; this repository declares no Scope, so its published budget is unchanged.
- **The fence makes the enumeration checkable.** A derived-index record's key names exactly the bytes its value was
  computed from, by construction (ADR-6.2); the slot's key covers the inputs the table above lists, by enumeration, and
  an enumeration is complete only for the build as it stands. A test runs a cold build under an audit of its reads,
  every file the process opens and every git subcommand it spawns, and fails on one outside a declared set: the working
  tree, the Derived index, the package's own resources, the git subcommands the build runs, and in the system temporary
  directory only the scratch object directories `committed_bytes` creates, by their prefix `tessr-objects-`. That
  directory is declared by the prefix, never whole: a file opened there under another name, a configuration or a cache
  another program left, could carry an input. So a change that adds a read to the build fails the fence and reopens the
  table before it lands. A read the fence's clone does not exercise is not audited, so the clone exercises every kind of
  git directory the build reads: it cites a fetched Scope's Address and name, with the Scope's
  clone setting set, and the audit admits a git process in the clone or in one of its stores alone, each with its
  declared subcommands. **What breaks if this is wrong:** without the fence, a new read joins the build silently, and
  the first sign is a colour that lags its diagnostic in someone's editor.
- **It is no watcher**: nothing refreshes it between requests, not even the watch of ADR-15, and each request reads
  its key's inputs itself. Like the record cache, it is filled on demand by the request that needs it.


### 2.11. A completion item's detail says each fact once

Decided (RUL-167.2), built on 2026-11-26. After the mark of section 2.13, the `detail` of an id or of a section holds its
Address, then its title, followed by ` (retired)` when its Entry is retired: `Tessera · ADR-10 · <title> (retired)`. An
item with no title to give holds its state in the title's place, `retired`, `removed` or `pending`, never its state
twice, as the build writes `retired (retired)`. The deprecated tag still marks a retired item. **What breaks if this is
wrong:** a newcomer reading `retired (retired)` takes the doubled word for two facts, a retired Entry and a retired
title, and looks for the second.

### 2.12. A word's first letters complete to the declared names and the prefixes

Decided and built on 2026-11-26.

The build completes an id after a declared prefix and `-`, and a section after an Address and `.` (AC-85). A writer
who types the first letters of a declared name, or of a prefix, is answered nothing, and the editor shows its own
list of the document's words in the same place, which no mark tells from Tessera's.

- **What is answered.** At a word's first letters, `textDocument/completion` answers:
  - every name and alias that the working tree declares and whose binding in the Global registry's Ledger is
    `active`, each inserting itself as declared. A name no Ledger row binds cites nothing (ADR-23.2.1). A retired
    one is on its way out of the text: `tessr fix name` rewrites its citations, and a commit refuses it once the tree
    no longer declares it (ADR-23.2.4). So neither is answered;
  - every Registry's prefix as its stem, the prefix and its `-` (`ADR-`), the stem the shell completes to
    (ADR-31.2.6). The Global registry's prefix is never answered, since a name is cited by its name (ADR-23.2.10).
- **The typed text is read from every word start of the cursor's line.** A word start is a position with no word
  character before it (ADR-23.2.3, N2) and no space at it. The typed text is the line from a word start to the
  cursor, and an item matches when it begins with that text. So `the Global r` is read as `the Global r`, `Global r`
  and `r`, and the answer holds `Global registry`, replacing `Global r`, before `Registry`, replacing `r`. A space of
  a name matches one space of the line. **What breaks without it:** read from the last word alone, the list at
  `Global r` holds `Registry` and not `Global registry`, and accepting it writes `Global Registry`, a Citation of the
  shorter name where the house wording writes the longer (ADR-23.2.5.1). Answering the leftmost typed text alone
  would break the client instead: an answer under the cap is complete, so a client narrows it on the next letter
  without asking again, and the names of the shorter typed text must already be in it.
- **A list kept open across a space is the first word's.** A client that keeps its list open while the writer
  types on into a new word asks nothing new there, an answer marked `isIncomplete` included (VS Code 1.148.0). The
  list then holds the names that began at the earlier word start, `Global registry` at `Global r`, and the names
  of the new word come at the next request. Marking every answer incomplete would add a request at each letter and
  change nothing across the space, so an answer is `isIncomplete` at the cap alone.
- **Matching folds case, and an item inserts the declared spelling.** The typed text and the item are compared code
  point by code point after the pinned case folding (`foundation.slug`). `led` answers `Ledger`, and accepting it
  replaces `led` with `Ledger`. The letters typed are a question, and what is written is the name: a name cites only
  as declared (ADR-23.2.3, N5), so an item that kept the typed case would write a word that cites nothing. The
  editor folds where the shell compares byte for byte (ADR-31.2.4), because an editor's item replaces the typed text
  and a shell's continues it. **What breaks if this is wrong:** compared exactly, a writer who types in lowercase is
  answered nothing; and a client filters an answer ignoring case, so it would show at `Led` what the server refused
  at `led`, a list that depends on the letter at which the request left.
- **From the first letter, and never unasked.** One character of typed text is enough, and no letter is a trigger
  character: the trigger characters stay `-` and `.`. The server answers when the editor asks, at the writer's
  gesture or at each word where the writer's settings ask as they type, and it never opens a list itself.
  - **Why one letter.** A minimum of two would cost a second request for every word, and leave a gesture made at the
    first letter with the editor's words alone.
  - **Why no trigger letter.** A trigger character opens the list in every client, whatever the writer set for
    prose. In prose an open list takes Enter and Tab from the writer, at every word that begins like a name.
  - **The VS Code extension contributes no setting.** VS Code turns `editor.quickSuggestions` off for Markdown, so
    there the names come at Ctrl+Space. They come as the writer types once that setting is on, in the writer's own
    settings or in the clone's `.vscode/settings.json`. A `configurationDefaults` of the extension would turn it on
    in every window, a clone of Tessera's or not, where the extension must stay silent (AC-222).
  - **What breaks if this is wrong.** A writer who expects the list while typing sees nothing until the gesture, and
    takes the feature for missing. The other way round, every sentence of every Markdown file opens a list that
    takes the writer's Enter.
- **An item replaces the typed text, on the cursor's line.** Its `textEdit` runs from the word start to the cursor,
  its `newText` is the name as declared or the stem, and its `filterText` is that `newText`. The text after the cursor
  stays, as it does after an id. An item holds no `commitCharacters`, so a space or a full stop never accepts one. LSP
  holds an edit's range to one line: a name whose first words end the line above is completed from the words of the
  cursor's line alone, a stated limit.
- **After a stem, the ids come at the next request.** The `-` of an accepted stem is inserted, not typed, so it
  triggers nothing. A command telling the client to ask again would be one client's own, a client table in the door
  (ADR-3.2).
- **The order** is the typed text, the longest first, so that a name of several words comes before a name its last
  word begins. Within one typed text the prefix stems come first, then the names and aliases, each by their UTF-8
  bytes, the order of the shell's `term` kind (ADR-31.2.5). `sortText` carries the position.
- **The cap is the door's one cap**: 200 items, the first of the order, then `isIncomplete`, so the client asks again
  as the word grows.
- **What breaks if this section is wrong.** The writer keeps choosing between two lists with no mark: the editor's
  words, which insert `ledger` or a misspelling met once in the file, and nothing from Tessera. Every name written
  from the wrong list is a word that cites nothing, and no check refuses a word.

### 2.13. Every item says it is Tessera's

Decided and built on 2026-11-26. It holds for the items of section 2.12 and for the ids and sections the build answers.

- **The `kind` is the Citation's token type.** An id, a section, a name and an alias are `EnumMember` (20), since
  accepting one writes a Citation, and a Citation is an `enumMember` (section 2.5). A prefix stem is `Enum` (13), the
  Registry being the enumeration. No item is `Text` (1), LSP's kind for a plain word, so an editor that gives its
  own words that kind shows the two lists with two icons. `Reference` (18), the build's kind for ids and sections, is
  true of them and matches no token.
- **`labelDetails.description` is `Tessera` on every item.** A client that shows it writes it on the item's row,
  whether the item is selected or not. `labelDetails.detail`, shown after the label, is a space and the title for an
  id or a section, a space and the Registry's title for a stem, ` alias of <primary name>` for an alias, and absent
  for a primary name and for an item with no title.
- **`detail` begins with the mark and says each fact once** (section 2.11):

  | Item | `detail` |
  |---|---|
  | an id or a section | `Tessera · <Address> · <title>`, then ` (retired)`; with no title, `Tessera · <Address> · <state>` |
  | a primary name | `Tessera name · <its meaning's first sentence>` |
  | an alias | `Tessera name · alias of <primary name>` |
  | a prefix stem | `Tessera registry · <the Registry's title>` |

  A meaning's first sentence runs to its first full stop followed by a space, or to its end, as the shell's
  completion of `tessr explain` cuts it (ADR-31.2.5). A declaring row's meaning is a paragraph, and `detail` is one
  line. The strings are plain English with no capital on `registry`: they are shown in every repository the door
  serves, where the house wording does not apply (ADR-23.2.5.1).
- **`documentation` is the hover card, added by `completionItem/resolve`.** The server declares `resolveProvider`.
  A client sends the selected item back, and the answer is that item with `documentation`, in Markdown: the card
  hover shows on the Citation the item writes (UG-5.1). An item with no card, a stem or an id on which hover answers
  nothing, is answered unchanged, and a resolve never answers an error. Each item carries, in `data`, what its
  resolve reads.
  - **Why the card, not the brief.** Hover and the list then show one card for one node, from one routine. `brief`
    builds its graph afresh for every answer (section 2.10), which a gesture's budget does not hold; the card is read
    from the kept graph.
  - **Why at resolve.** A card in each of 200 items would be built and sent at every request, for the one the
    writer selects. Resolve bounds the work to one card per selected item, whatever the list's length. The price is a
    client that never resolves: it shows the `detail` and no card.
- **One answer for every client.** The marks are sent whatever the client's capabilities declare. A client that does
  not know `labelDetails` ignores it and shows `detail`, and the bytes of an answer never depend on the client.
- **What breaks if this is wrong.** With no mark, a Tessera item and a word of the document look the same in the
  list, and the writer cannot know which one inserts the declared spelling. With the mark in `detail` alone, most
  clients show it for the selected row only, and the rows below stay unmarked.
- **Rendered before it was decided.** In VS Code 1.148.0, its web build driven headless, a provider of VS Code's own
  API answered the items of section 2.12 and of this one in a Markdown file:
  - with the default settings no list opened while a line was typed, and Ctrl+Space listed the items; with
    `editor.quickSuggestions` on for Markdown in the folder's settings, the list opened at the first letter;
  - `Tessera` stood at the right of every row, selected or not, and `labelDetails.detail` after the label; the two
    kinds drew two icons, neither of them a snippet's;
  - the list held the items and Markdown's snippets, and no word of the document;
  - `led` listed `Ledger`, and accepting it wrote `Ledger`; at `the Global r`, `Global registry` came first, and
    accepting it wrote `the Global registry`;
  - after an accepted stem no request followed;
  - the selected item's `documentation` showed under its `detail`.

  The provider was no language client, so the build is rendered again at its landing, with the extension (AC-442).

### 2.14. Completion answers only where a Citation is read

Decided and built on 2026-11-26. It holds for every item, the ids and sections the build answers included.

- **An item is answered only where accepting it writes a Citation.** The door's other reads answer on what the scan
  read as a Citation (UG-8.1), and its diagnostics judge those citations alone. Completion follows the same scan,
  of the buffer as it stands:
  - **in a file outside the Citation scope**, nothing: a file `citations.exclude` matches, and in the working tree an
    untracked file that is no Registry's candidate. A history file and a debt file cite, so completion answers there;
  - **in markdown code**, nothing: a code span, a fenced or an indented code block, a raw HTML block. A backtick that
    nothing closes opens no code span, so a name typed after it is still completed;
  - **in a link's destination**, nothing, the destination being judged as a link and never as a Citation;
  - **a name only where the name scope reads one** (ADR-23.2.1, ADR-23.2.3): in a markdown file, outside its front
    matter and its block quotes, and not next to `/` or `\` (N4). In a file read whole, source code or YAML, and in
    front matter, the ids, the sections and the stems are answered, and no name;
  - **a stem only where an Address may start**: with no letter, digit, `_` or `-` before it (UG-8.1);
  - **after a Scope and its `::`, declared or not**, nothing: no Citation of this repository starts inside another
    repository's token (ADR-33.2.2), and a Scope's own names and ids are not completed, a stated limit;
  - **after the Global registry's prefix**, nothing, as built (AC-433).
- **Where it applies is decided by the text the item completes**: the typed text, the prefix and its digits, or the
  Address and its segment. That text is never empty, where the cursor alone can stand at the edge of a code span.
- **What breaks if this is wrong.** Completion in a code span or an excluded file writes a token the writer takes
  for a Citation, which nothing colours, nothing judges and no reference lists. The door would propose to write what
  it then ignores.
- **The price**: a new markdown file gets no completion until `git add` makes it a file of the scope, as it gets no
  colour and no diagnostic. The build completes ids there, and this rule ends that.

### 2.15. A word completion costs one read of the kept graph

Decided and built on 2026-11-26.

- **One engine request per completion, and one per resolve**, each on the editor lane (section 2.2), each a gesture.
- **Both answer from the kept graph** (section 2.10), which already holds the names the working tree declares, their
  bindings, the registries and the buffers. They add no input to its key and no read to its build, so the fence passes
  unchanged (AC-225). A name or a title edited in a buffer is a miss the next request pays, as for the other reads.
- **The budget is the hover's**: under 25 ms at the median and under 50 ms at the 95th percentile on the reference
  machine, published and not asserted (AC-444), since a test that read the clock would judge the desk it ran on.
- **The work is bounded by the answer.** A completion compares each declared name with the typed text of each word
  start within the longest name's length of the cursor, and writes at most 200 items. A resolve builds one card.
- **What breaks if this is wrong.** A completion that builds a graph costs about what a build does, at every letter
  of a word once the answer is incomplete, and the list lags the typing it is meant to save.

## 3. Why

- **A gesture is the door's unit of latency.** The lanes, their order and the budgets put every request a pointer or
  a keyboard waits for ahead of work nobody waits for, and the server bounds that work whatever a client does.
- **The client stays thin.** Each place the extension could decide (the clone of a line, a path's conversion, a
  server per folder, a diagnostic's end) is decided by the server or the engine, so one implementation decides it.
- **Standard protocol before Tessera's own.** A standard token type and modifier reach every client that implements
  semantic tokens with no configuration; a modifier of Tessera's own is used only where no standard one is true.

## 4. Consequences

- **A terminal line read behind editor work answers later**, by the time of that work.
- **A colour in the preview can lag while the user types or points**, and catches up at the first idle moment.
- **A request that is no gesture** joins the preview lane, or reopens section 2.2.
- **An input the warm graph's key misses lags the editor's five reads**, never the diagnostics, until the next change
  of any input; the fence stops a new read from joining the build unlisted (section 2.10).
- **The names come at the editor's request, never unasked**: in an editor that asks for no completion as the writer
  types Markdown, at the gesture alone (section 2.12).
- **A new markdown file gets no completion until it is a file of the Citation scope** (section 2.14).

## 5. Alternatives rejected

Each is stated beside the decision it lost to:

- a server per folder, and a client per clone below a folder (section 2.1);
- one lane in priority order, a thread per request, interrupting a running read, and a cap on a terminal line's wait
  (section 2.2);
- comparing a preview request's path rather than its URI, reading the buffers when a request starts, and an absolute
  bound at the median for AC-230 (section 2.3);
- mirroring the user's token colour rules in the preview (section 2.4);
- `textDocument/documentLink`, a hex default for a Citation, `definition` for a definition's modifier, a whole-line
  definition span and a default colour under a theme name (section 2.5);
- the extension deciding a line's clone, a path in place of a URI, and an OSC 8 hyperlink under the extension
  (section 2.6);
- a fetch in the door, and ignoring every path of the git directory (section 2.6.1);
- the end computed in the door, and an end in `tessr check --json` (section 2.7);
- a log that resumes once writable again (section 2.8);
- a plugin claiming more extensions than `.md`, a separate `.lsp.json`, and a `files` list (section 2.9).
- a lock held across a build, a slot per editor, `check` reading the slot, and a key with no fence (section 2.10);
- the last word alone as the typed text, the leftmost typed text alone, every answer marked incomplete, matching by
  exact case, a minimum of two letters, letters as trigger characters, a `configurationDefaults` of the extension,
  and a client's command after a stem (section 2.12);
- `Reference` as every item's kind, the mark in `detail` alone, the brief as an item's documentation, and a card in
  every item of the list (section 2.13);
- completion wherever a document is served, code and excluded files included (section 2.14).

## 6. Acceptance criteria

- AC-217 — Citations read as links
- AC-220 — Definitions read apart from citations
- AC-223 — Broken citations read red, retired ones grey
- AC-224 — A diagnostic at a Citation underlines the whole Citation
- AC-226 — Editor requests never wait behind terminal links
- AC-227 — A text's addresses are classified as the editor's tokens
- AC-228 — The VS Code extension links terminal lines
- AC-229 — Citations in a Claude Code reply
- AC-230 — Preview spans never delay a gesture
- AC-231 — Preview spans and semantic tokens share one classification
- AC-232 — The Markdown preview shows the editor's spans in VS Code's own HTML
- AC-83 — Conformance and thinness
- AC-84 — Rename
- AC-85 — Completion
- AC-86 — Diagnostics are `check`
- AC-87 — Agent plugin
- AC-218 — The VS Code extension installs as documented
- AC-222 — The editor stays silent outside a Tessera clone
- AC-225 — The warm graph answers as a fresh build would
- AC-441 — Completion offers declared names and Registry prefixes from a word's first letters
- AC-442 — Every completion item shows it is Tessera's, and resolves to the hover card
- AC-443 — Completion answers nothing where no Citation is read
- AC-444 — A word completion is answered from the warm graph
- AC-521 — The editor's diagnostics follow a fetch made outside it, and the editor never fetches
