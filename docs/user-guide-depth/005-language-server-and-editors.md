# UGD-5 — The language server and editors

In depth for UG-5: what the language server prints and logs, the request behind each gesture, the rules of a definition,
a colour and a completion, the VS Code extension's preview and terminal links, the Claude Code mod, and what a plugin
for another editor needs.

## 1. Starting the server by hand

`tessr system lsp` speaks the Language Server Protocol (3.17) over stdio. It answers every request through the
clone's Tessera engine (UG-19.1).

It serves the text files in the Citation scope (UGD-8.2) of a Tessera clone's working tree, so a file `tessr mint` just
wrote shows its diagnostics before `git add`. It answers only for the files the editor hands it. An open buffer's
unsaved text is judged in place of the file on disk. A file that was never saved is ignored until it is saved.

An editor starts the server:

- `tessr system lsp` takes no option and no operand. Its standard output belongs to the protocol, so `--json` and
  `--color` are refused `E-CLI-USAGE`, as text on standard error.
- It holds the terminal until its editor disconnects.
- `tessr help system lsp` prints its help text.

When its standard input is a terminal, it writes three lines to standard error before it reads its first message:

<!-- replay: not run: the lines a terminal shows while the server waits for an editor, which the replay's terminal never ends -->

```
tessr system lsp: the language server an editor starts. It is waiting for an editor's
LSP messages on standard input: there is nothing to type. Ctrl-C stops it.
log: /home/me/src/notes/.git/tessera/lsp.log
```

- The third line is the log's absolute path, written with `/`.
- With no log, the third line reads `log: none, <directory> is in no git working tree`, or
  `log: none, <path> cannot be written (<reason>)`.
- The server keeps serving after these lines, so test messages you paste or pipe by hand are answered.
- When standard input is not a terminal, which is the editor's case, it writes none of the three lines.

Ctrl-C prints `^C` and stops the server at once, with status 130 and no traceback, and its log gets an exit line.
Closing its input (Ctrl-D on POSIX) ends it too.

## 2. The server's log

Every `tessr system lsp` process appends to `lsp.log` in `$GIT_DIR/tessera/`, beside the engine log (UG-21.3). In a
plain clone that is `.git/tessera/lsp.log`. In a linked worktree it is the worktree's own git directory.

- The clone is the one of the directory the process starts in. A process started outside every git working tree has
  no log.
- One process writes one log, whichever clones it serves. Each line about a clone names it.
- Once the log reaches 1 MiB, it becomes `lsp.log.1`, and a new `lsp.log` starts.

When the log cannot be written, the process says so once on standard error and serves without it:

- At start, the line is the `log: none, <path> cannot be written (<reason>)` of section 1, on a terminal or not.
- When the log fails mid-session, the process writes one line,
  `log: none, <path> cannot be written (<reason>), from now on`. The log then receives no further line, even if it
  becomes writable again.

### 2.1. Reading a line

- A line starts with the time (UTC, to the millisecond, then `Z`), a space, `tessr lsp `, the process's pid and `: `.
  The event follows.
- A line ends at a line feed and nowhere else.
- The client's own words, such as its name, its version or a folder it sends, are always JSON strings.
- A path or a method from the client's message is written as it reads. It is written as a JSON string only when it
  holds a control character (U+0000 to U+001F, or U+007F), so nothing a client sends can start a line of its own.
- An event of several lines, such as a refusal with its `next:` line or a traceback, writes each line with the same
  time and pid.

### 2.2. The events

| Event | Written | What it says |
|---|---|---|
| `start` | when the process starts | the package's version, the first 12 characters of its build, whether standard input is a terminal or a pipe, and the working directory |
| `client` | at `initialize` | the name and version the editor reports, or `unnamed`, and `working tree not watched` when it offers no dynamic registration of `workspace/didChangeWatchedFiles` |
| `folder` | at `initialize`, and at each change of the workspace folders | one line per folder, on its own clone: served, or not served and why (no git working tree, or no `.tessera/registries.toml`). A Tessera clone below a folder is served whatever that folder's line says |
| `engine` | when a clone's engine is reached | connected to the engine or started it, with the engine's pid |
| `request` | for a request refused, failed, or answered in 1,000 ms or more | the method, the clone, `<path>:<line>:<column>`, the outcome and the duration |
| `check` | for a diagnostics run that failed or took 1,000 ms or more | its finding count and its duration |
| `error` | for a failure of the server or of an engine | see section 2.3 |
| `exit` | when the process ends | the exit status, its cause, and the count of requests served, by outcome |

In a `request` line, line and column count from 1. The column counts UTF-16 code units, unless the editor offered
another encoding.

A request's outcome is one of:

- `answered`;
- `cancelled`;
- `refused <CODE>`, for a refusal by Tessera's rules;
- `refused jsonrpc:<code>`, for a refusal by the protocol, such as `-32601` for a method the server does not serve;
- `failed <CODE>`.

An exit's cause is one of:

| Cause | Status |
|---|---|
| `the editor sent shutdown and exit` | 0 |
| `the editor sent exit without shutdown` | 1 |
| `the input ended without shutdown and exit` | 1 |
| `the input lost its framing` | 1 |
| `a stale server: no engine it can start is of its build` | 2 |
| `an interrupt` | 130 |
| `an exception the server did not expect` | 1, a defect of the server, logged with its traceback |

A request answered without a refusal in under 1,000 ms writes no line. No line holds a buffer's text.

### 2.3. Errors

An error is a failure of the server or of an engine it uses:

- an engine that cannot be reached, is lost, or is of another build it cannot replace;
- a stale server, whose package changed on disk after it started (section 6.5);
- a message the server cannot read;
- an exception the server did not expect, with its traceback.

A request that Tessera's rules refuse, such as a rename refused `E-LSP-RENAME`, is logged as a `request` line. It is
no error.

Each error line also goes to standard error, the same bytes, and an editor shows it in its output panel. Standard
error carries nothing else, apart from the three lines on a terminal and the log's own failure. Neither stream is
coloured.

Two kinds of message cannot be read:

- A message whose framing is lost ends the server. The log gets `error the input lost its framing: <what>`, and an
  editor such as VS Code may then start another server.
- A message that is no JSON, or no JSON-RPC 2.0 message, is answered with an error (`-32700` or `-32600`). The log
  gets `error a message the server cannot read: <what>`, and the server serves on.

### 2.4. A log with no exit line

A process killed by a signal other than an interrupt writes no exit line: its last line is the last event it logged.
An editor that quits without waiting for its server to exit, such as Neovim by default, leaves the same trace.

### 2.5. One session's log

This is the log of one session of a scripted client, `lsp-probe`, in a window of two folders of which one is a
Tessera clone. It opened `DEC-005-cache.md`, read its citations, and was refused one rename:

<!-- replay: not run: the log of a scripted client's session, whose times, pids and durations are its own -->

```
2026-11-18T11:54:41.883Z tessr lsp 2189538: start tessr 0.1.0, build 4a87c0ec6766, stdin a pipe, cwd /home/me/src/notes
2026-11-18T11:54:41.884Z tessr lsp 2189538: client "lsp-probe" "1"
2026-11-18T11:54:41.886Z tessr lsp 2189538: folder "/home/me/src/notes": served, clone /home/me/src/notes
2026-11-18T11:54:41.887Z tessr lsp 2189538: folder "/home/me/src/scratch": not served, no .tessera/registries.toml
2026-11-18T11:54:42.436Z tessr lsp 2189538: engine /home/me/src/notes: started, pid 2189766
2026-11-18T11:54:42.540Z tessr lsp 2189538: request textDocument/rename /home/me/src/notes docs/decisions/DEC-005-cache.md:1:4: refused E-LSP-RENAME, 25 ms
2026-11-18T11:54:42.546Z tessr lsp 2189538: exit 0, the editor sent shutdown and exit; 10 requests: 9 answered, 1 refused
```

## 3. What each gesture answers

The keys are VS Code's defaults, and each editor maps its own.

| Gesture (VS Code's key) | Answer |
|---|---|
| Point at a Citation | On a Citation that opens: a card with the Address and title, the Registry, `path:line`, the state, and the node's lead paragraph. A table row's card shows its fields instead, and a declared name's card, headed by the name, shows the meaning its row writes, as `tessr explain` prints it. Nothing anywhere else, a definition and a red Citation included: a client shows a diagnostic itself. |
| F12 or Ctrl-click | On a Citation that opens: the line where the cited node is declared (section 3.3). On a Citation of a retired Entry whose file or row is still there: that Entry's line. Nothing on a definition. |
| Shift+F12 | On a Citation, or on the line where a node is declared: every Citation of the Address and of every Address under it (UGD-4), by path then line. With `includeDeclaration`, the node comes first. |
| F2 | On a declared label or an Anchor (UG-8.3, UGD-8.1): one edit of its declaration and of every Citation of every Address it changes. The editor applies the edit; the server writes nothing. |
| Ctrl+Space | At a word's first letters, in any case: the declared names and aliases that begin with them, and the Registry prefixes, each written as declared (section 3.6). After a declared prefix and `-`: the Registry's numbers with their titles, ascending, retired ones marked. After a resolving Address and `.`: the segments of its children. Every item is marked `Tessera`, and the selected one shows the card you get by pointing at it. At most 200 items. The shell's completion lists the same ids and sections, each as its whole Address (UG-19.4). |
| none: the colours follow your typing | One token per Citation that opens, per definition, and per retired or refused Citation (sections 3.4 and 3.5). |
| none: the diagnostics follow your typing | The errors `check --tree worktree` finds located in every open buffer, changed or not, and in every changed file, one diagnostic each, of severity Error, with the error's code and its message (UG-20.1). An error at a Citation covers the whole Citation. Unregistered files are allowed while you draft. Judged again after any change of the clone's working tree or of a buffer: an open, edit, save or close of a document of the clone, a change of the workspace folders, or a change of a file the editor reports, such as a `git pull` while the citing file is open. |
| the command `Tessera: Brief of the address or term under the cursor`, shown beside the editor | The long brief of the name or Address under the cursor, as text, as `tessr brief` prints it, its stamp's line first (UGD-4). The editor never fetches, so that line never ends `(fetched by this run)`. |

### 3.1. The request behind each gesture

| Gesture | Request |
|---|---|
| Point at a Citation | `textDocument/hover` |
| F12 or Ctrl-click | `textDocument/definition` |
| Shift+F12 | `textDocument/references` |
| F2 | `textDocument/prepareRename`, `textDocument/rename` |
| Ctrl+Space | `textDocument/completion`, `completionItem/resolve` |
| none: the colours follow your typing | `textDocument/semanticTokens/full` |
| none: the diagnostics follow your typing | `textDocument/publishDiagnostics` |
| the command `Tessera: Brief of the address or term under the cursor`, shown beside the editor | `workspace/executeCommand` `tessr.brief`, its arguments the cursor, `[<document uri>, <position>]`, or `[{"address": <address or name>}]`, the argument the MCP door's `brief` tool takes (UGD-6); any other is refused InvalidRequest |

### 3.2. When a rename is refused

Rename is refused with `E-LSP-RENAME` on:

- an Entry id, since an id never changes;
- a Citation by a declared name, since a name changes only through the Ledger (UG-12.4). On the row that declares the
  name, rename answers nothing;
- a default-form slug segment: edit the heading instead, then rewrite its citations with `tessr fix renumber --plan
  <old address>=<new address>`, as its `next:` says (UG-8.4);
- a new name that breaks the label's shape or collides with another.

### 3.3. Where a node is declared

Definition opens on this line:

- for an Entry document, its title heading line, or line 1 when it has no title heading;
- for a heading row or a section, its heading line;
- for a table row, its line;
- for a list item, its marker line.

On that line, references list the node's citers, and hover and definition are silent. The card's `path:line` is
where the node's text starts (UG-4.4).

### 3.4. What reads purple

A definition is the text its node's identity is read from. Editing it changes or breaks an Address.

| Node | Its definition |
|---|---|
| an Entry document | its id, on its title heading line (UGD-8.2) |
| a heading row (UGD-12) | its id, on its heading line; nothing when the heading states no id |
| a table row (UGD-12) | its key cell: a text-keyed row's text, an id-keyed row's id |
| a section or item with a declared label (UGD-8.1) or an Anchor (UG-8.3) | the label, or the Anchor's value: what F2 renames |
| a section or list item of the Default form with no Anchor | nothing: a heading's text is never a definition |

### 3.5. What reads grey or red

A Citation on which definition answers nothing reads as no link. Exactly one of these is true of it:

| The Citation | Reads |
|---|---|
| it cites a retired Entry whose file or row is gone, or it writes a retired name the working tree no longer declares (UG-12.4) | grey |
| `check --tree worktree` refuses it where it stands (UGD-7.1), or it is a zero-padded lookalike (`E-CITE-PADDED`, `E-CITE-WIDTH`) | red, under its diagnostic |
| any other: a Provisional id (a draft's id before `tessr sync` numbers it, UGD-3), a Citation of an unbound Entry or beyond a shallow boundary, a record's Citation (UGD-8.2), a refusal the ignore list ignores (UGD-7.3) | as plain text |

A Citation that opens keeps its link whatever `check` says of it. One refused `E-CITE-STALE` still reads as a link
while its Address names a node, and its diagnostic says why. A token in markdown code is not a Citation.

### 3.6. What completes

Completion writes citations, so it answers only where a Citation is read (UGD-8.2).

Names complete as follows:

- Type its first letters, in any case, and choose it: `led` becomes `Ledger`, the name as declared.
- An alias is completed too, and says which name it stands for.
- A name of several words is completed from its first word on: at `Global r`, `Global registry` comes first, and at
  `regis` it is not offered.
- A retired name is not offered, nor a name that no Ledger row binds.

A prefix's first letters offer the prefix and its hyphen, such as `DEC-`. Ask again, and the Registry's numbers
follow. The Global registry's prefix is never offered, since a name is cited by its name.

An editor that shows a label's description writes `Tessera` on every row:

| Item | After its label | Its detail |
|---|---|---|
| an id or a section | its title | `Tessera · DEC-1 · Use Postgres`, ending ` (retired)` for a retired Entry; `Tessera · DEC-6 · retired` when the retired Entry's file is gone |
| a name | nothing | `Tessera name · ` and the first sentence of its meaning |
| an alias | `alias of <name>` | `Tessera name · alias of <name>` |
| a prefix | its Registry's title | `Tessera registry · Decisions` |

Nothing is offered:

- in markdown code, and in a link's destination;
- in a file `citations.exclude` matches, and in an untracked file that is no Registry's candidate: `git add` it;
- after another repository's `::`.

A name is offered in markdown prose alone. It is not offered in front matter, in a block quote, next to the `/` or
`\` of a path, or in a file other than markdown. Ids and prefixes are still offered in front matter, in a block quote
and in such a file.

The list never opens by itself. The server answers when your editor asks, and section 4.1 says when VS Code asks.

### 3.7. Where the server answers

The server answers for the documents of a Tessera clone.

- Each workspace folder in a Tessera clone is served through that clone's own Tessera engine. A window of several
  folders serves every Tessera clone among them.
- Each Tessera clone below a workspace folder is served too, through its own engine, which its first document starts
  and every later request reuses. A folder that holds several repositories, opened whole, serves each of them that is
  a Tessera clone. A clone nested in a served clone, a Git submodule included, is served from its own engine when it
  is a Tessera clone.
- A document of a repository nested in a Tessera clone is not that clone's.
- A Tessera clone outside every workspace folder is not served.
- Anywhere else, the server is silent. Every request answers `null`, and no diagnostic or message is shown.

In a Tessera clone:

- The diagnostics show its configuration errors as `check` does (UGD-7.1).
- While your working tree's `.tessera/registries.toml` is unreadable, refused `E-CONFIG-SYNTAX`, `E-CONFIG-SCHEMA`,
  `E-CONFIG-SEMANTIC` or `E-CONFIG-SOURCE`, hover, definition, references, completion and colours keep
  answering, in two steps:
  1. the server finds the remote, and in Local mode the Default branch, in that file or, when it cannot name them, in
     the `.tessera/registries.toml` that `HEAD` commits;
  2. it reads the configuration on that Default branch, and the card carries the line
     `configuration: default branch (the working tree's .tessera/ is unreadable)`.

  When neither file names them, or your clone records no HEAD for the remote and the remote, asked, does not answer,
  it answers nothing, and its diagnostics show the error.
- Hover, definition, references, completion and colours never answer an error: on a Citation that does not resolve
  they answer `null`, and its refusal is the diagnostic.
- When the engine cannot be started or reached, those reads answer `null`. The server shows the failure once, and
  again only once a request has succeeded or the failure has changed.
- Rename and `tessr.brief`, which you run one at a time, answer a refusal or a failure as an error.

A terminal link or a preview colour (section 4) may wait while you type or point in the editor. Its answer, when it
comes, is the one it would have given without the wait.

## 4. VS Code in detail

UG-5.2 gives the four install commands. They assume a clean clone of Tessera's source repository, VS Code 1.93 or
later, Node 22 or later and `code` on the `PATH`.

- An older Node is refused by `npm ci` with `EBADENGINE`.
- The install steps leave `git status` empty.
- `tessr` must be in an absolute directory of VS Code's `PATH` (`tessr.exe` on Windows), or the user setting
  `tessera.command` must name its absolute path. A workspace cannot set it.
- The extension does not run in Restricted Mode, the window of a workspace VS Code does not trust.

### 4.1. Styles, and completion while you type

| Text | Default style | Its rule |
|---|---|---|
| a Citation that opens | underlined, in the theme's enum-member colour | `enumMember:markdown` |
| a definition | purple, `#A05EE0`, bold, not underlined | `enumMember.declaration:markdown` |
| a broken Citation | red, `#CC5867`, not underlined | `enumMember.refused:markdown` |
| a Citation of a retired Entry whose file is gone | grey, `#7F7F7F`, italic, not underlined | `enumMember.deprecated:markdown` |

Purple, red and grey are the same in every theme. A Citation's colour is the theme's colour for enum members, so it
changes with the theme. In some themes it equals Markdown code's colour, or a definition's purple. There the
underline marks a Citation, and bold without an underline marks a definition.

To change a style, add a rule to `editor.semanticTokenColorCustomizations` in your settings. Each rule changes only
its own kind of text, and keeps the rest of its default style. This makes citations blue, definitions green and
broken citations bright red:

<!-- replay: not run: a setting the reader writes in VS Code -->

```json
"editor.semanticTokenColorCustomizations": {"rules": {
  "enumMember:markdown": {"foreground": "#0000FF"},
  "enumMember.declaration:markdown": {"foreground": "#00AA00"},
  "enumMember.refused:markdown": {"foreground": "#FF0000"}
}}
```

A rule also takes `bold`, `italic`, `underline` and `strikethrough`.

VS Code asks for no completion while you type in a Markdown file, since its own default turns
`editor.quickSuggestions` off for Markdown. Press Ctrl+Space. To get the list as you type, turn the setting on, in
your settings or in the clone's `.vscode/settings.json`, with the line UG-5.2 gives.

### 4.2. Where the extension starts

The extension searches every folder of a window, when the window opens and when a folder is added. Where a folder
holds `.tessera/registries.toml`, at its root or below it, it starts `tessr system lsp` for the window's Markdown
files.

- A folder above your clones, such as a directory that holds several repositories, starts it when one of them is a
  Tessera clone. The search skips what `files.exclude` excludes.
- A folder opened below a clone's root, such as its `docs/`, does not start it. Once another folder has started the
  server, the server serves it too.
- A `.tessera/registries.toml` created in an open window (`tessr init`) starts it at the window's next reload.
- In any other window the extension runs with no server. The Markdown preview renders unchanged, and
  `Tessera: Brief of the address or term under the cursor` does nothing.
- The extension serves Markdown only, so a Citation in a Python file gets no colour and no hover.

### 4.3. The Markdown preview

VS Code's own Markdown preview shows the editor's colours. A Citation that opens is a link to its definition's line.

- The colours update once per version of the document, after the editor's own.
- A Citation inside emphasis, a link's text, a table cell, a list item, a blockquote or a heading is coloured. One in
  code, a link reference label, a bare URL, an HTML tag's attribute or a math span is not.
- VS Code's separate WYSIWYG Markdown editor shows no colour.
- A link to the same document scrolls to the definition's line.
- A link to another document follows the setting `markdown.preview.openMarkdownLinks`. The default, `inPreview`,
  opens the target's preview at its top. Set `inEditor` to open the target in the editor at the definition's line.
- The editor's style rules do not reach the preview. In the preview, a Citation is underlined in the theme's link
  colour. To change a colour, set a CSS variable in a stylesheet of `markdown.styles`: `--tessera-cite`,
  `--tessera-declaration`, `--tessera-refused` or `--tessera-retired`.

### 4.4. Terminal links

In a VS Code terminal, an Address that any program prints opens at its definition on Ctrl-click. The gesture is
Cmd-click on macOS, and Alt-click when `editor.multiCursorModifier` is `ctrlCmd`. The tooltip is one line: the
Address, its title, its Registry's key, its path and line, and its state. For `DEC-4`, the server answers:

<!-- replay: not run: a tooltip VS Code draws, which no command of the replay prints -->

```
DEC-4 · Storage · decisions · docs/decisions/DEC-004-storage.md:1 · bound
```

- The terminal's current directory decides the clone, for every line, scrollback included. A line printed before a
  `cd` is read in the clone the shell is in now.
- The current directory is the one shell integration reports, else the one the terminal was created in. With neither,
  the line is read in the window's only Tessera clone that is a folder's own, when no other folder's clone is served
  and no clone below a folder holds an open document or a diagnostic. Otherwise no line links: the server never
  guesses which clone the line was printed in.
- Only an Address that opens gets a link. A line longer than 2,000 UTF-16 code units gets none.
- `terminal.integrated.enableFileLinks` does not turn the links off.
- In a remote window (WSL, SSH, a container), the location opens on the remote side, with no setting.
- A line whose request fails gets no link. The failure is written to the `Tessera` output channel.

## 5. Claude Code, Neovim and other editors

### 5.1. Claude Code: the plugin

1. Run `tessr setup agents` in the clone, then commit and push what it wrote, as its `next:` line says (UG-6).
2. Load the plugin for one session with `claude --plugin-dir .claude/plugins/tessera`. To keep it instead, run
   `claude plugin marketplace add ./.claude/plugins`, then `claude plugin install tessera@tessera-<name>`, where
   `<name>` is `project.name` in `.tessera/registries.toml`. `claude plugin list` then shows it `Status: ✔ enabled`.
3. The plugin starts `tessr system lsp` for `.md` files only, and `tessr system mcp --client claude-code`. That MCP
   door serves once the `[mcp]` table `setup agents` wrote has landed on your Default branch (UG-6.4).
4. To back out of an install, run `claude plugin uninstall tessera@tessera-<name>`, then
   `claude plugin marketplace remove tessera-<name>`. A session loaded with `--plugin-dir` alone leaves nothing to
   remove.

### 5.2. Claude Code: the mod

The mod draws each Address in a Claude Code reply as a link. It is optional: without it, an Address in a reply is
plain text.

- The mod lives in Tessera's source repository, in `editors/claude-code/`, and is not installed. Load it for a
  session with `claude --plugin-dir <source clone>/editors/claude-code`.
- `--plugin-dir` can be repeated, so one session loads the plugin and the mod:
  `claude --plugin-dir .claude/plugins/tessera --plugin-dir <source clone>/editors/claude-code`.
- After an upgrade of `tessr`, run `git pull` in the source clone, then start the session again. The engine refuses a
  mod that does not send its environment (UGD-21.4.3). The mod shows no refusal: each Address in a reply is then plain
  text.
- An engine that another account started in your clone, root for example, is not asked: each Address in a reply stays
  plain text until your own account's engine serves the clone.

In a VS Code terminal, the mod works beside the extension's terminal links:

- Once its server runs, the extension sets `TESSERA_TERMINAL_LINKS=editor` in its window's terminals.
- In such a terminal, the mod draws each Address that opens as a Markdown link with an empty target, `[DEC-4]()`, in
  Claude Code's link colour. The pointer, the tooltip and the Ctrl-click are the extension's. The mod's plain click
  (`openWith`) is not available there.
- A terminal opened before the extension first started lacks the variable, and keeps the mod's hyperlinks until
  relaunched. VS Code relaunches an unused terminal on its own, and offers "Relaunch terminal" on the tab of one in
  use.
- Outside VS Code (Windows Terminal, iTerm2, a Linux terminal), the mod draws hyperlinks, and its plain click works.
- In a reply, the mod draws a retired Address in italics, `*DEC-2*`, unless its option `markRetired` is off, and a
  refused Address as plain text.

### 5.3. Neovim

UG-5.2 gives the configuration for Neovim 0.11.5 or later. For Neovim 0.10.4 or later:

<!-- replay: not run: a configuration the reader writes in Neovim -->

```lua
vim.api.nvim_create_autocmd('FileType', {
  pattern = 'markdown',
  callback = function(args)
    local root = vim.fs.root(args.buf, '.tessera')
    if root then
      vim.lsp.start({ name = 'tessr', cmd = { 'tessr', 'system', 'lsp' }, cmd_cwd = root, root_dir = root })
    end
  end,
})
```

- `tessr` must be on Neovim's `PATH`, or the configuration names its absolute path.
- `workspace_required` (0.11) and the `if root` test (0.10) keep the server off Markdown outside a Tessera clone.

### 5.4. Other editors

Any LSP client starts the server from five settings:

| Setting | Value |
|---|---|
| command | `tessr system lsp`, with no option and no argument |
| transport | stdio: the client writes the protocol to the server's standard input and reads its standard output |
| file types | the client's choice. Its `markdown` language (files ending in `.md`) covers Tessera's documents. Any other text file of the Citation scope (UGD-8.2) is served too. |
| root marker | the `.tessera` directory, at the root of a Tessera clone |
| working directory | the clone's root, the directory the marker finds. The server keeps its log in the clone it starts in. |

With these settings, a client's hover, go to definition, references, rename, completion and diagnostics answer on
the citations of the clone's documents. A client that draws semantic tokens colours citations in its own theme's
styles (section 6 gives the legend). Helix, Zed, Emacs (eglot) and Sublime Text (its LSP package) take these five
settings in their own language-server configuration. To back out, remove them and restart the editor.

### 5.5. The licences

What `tessr setup agents` writes, the Claude Code plugin included, is under MIT-0. The Tessera engine, the command
line and the VS Code extension are under the Business Source License 1.1, in the root `LICENSE` of Tessera's source
repository.

## 6. What a plugin for another editor needs

For anything this section does not state, the server's code is the reference.

### 6.1. Capabilities

`initialize` declares:

- hover, definition and references;
- rename with `prepareProvider`;
- completion with the trigger characters `-` and `.` and with `resolveProvider`;
- semantic tokens (`full` only);
- the command `tessr.brief`;
- workspace folders with change notifications.

Text sync is full. `textDocument/documentLink` is not offered.

### 6.2. Completion items

- `kind` is 20 (EnumMember) for an id, a section, a name and an alias, and 13 (Enum) for a prefix.
- Every item holds `labelDetails`, `detail`, `sortText`, `filterText` and a `textEdit` on the cursor's line, and no
  `commitCharacters`. The same bytes are sent whatever the client's capabilities.
- Send the selected item to `completionItem/resolve` as it was answered, its `data` included. The answer is the
  item with `documentation`, the hover card in Markdown, or the item unchanged when it has no card.
- No letter is a trigger character: ask at the writer's gesture, or at each word when the writer's settings say so.

### 6.3. Watched files and open buffers

After `initialized`, when the client declares `workspace.didChangeWatchedFiles.dynamicRegistration`, the server
registers `workspace/didChangeWatchedFiles` with one watcher, `**/*`, every kind. It judges the clone again on an
event for a path of its working tree. In the clone's git directory, it judges again only on an event below
`refs/tessera/` or `tessera/scopes/`, or at `packed-refs`: there a fetch, a sync or a mint moves the ledgers and the
Scopes' stores. It ignores every other path there, which the engine writes at each request. When the client also
declares `workspace.didChangeWatchedFiles.relativePatternSupport`, the registration holds, per served clone, watchers
of `refs/tessera/**` and `packed-refs` relative to git's common directory, which holds the Ledger view, and of
`tessera/scopes/**` relative to the worktree's own git directory, which holds the Scopes' stores. The two are one
directory except in a linked worktree.

The server keeps the text of every open buffer, and judges the working tree with it. A buffer equal to the disk
changes no answer.

### 6.4. Tokens and positions

The token legend is `{"tokenTypes": ["enumMember"], "tokenModifiers": ["declaration", "deprecated", "refused"]}`.

- A Citation that opens has no modifier, a definition `declaration`, a grey Citation `deprecated`, and a red one
  `refused` (sections 3.4 and 3.5).
- A client that does not know `refused` keeps the type's colour.
- A client asks again after an edit. After a change of the working tree is judged, the server sends
  `workspace/semanticTokens/refresh` when the client declares `workspace.semanticTokens.refreshSupport`.

The position encoding is `utf-32` when the client offers it in `general.positionEncodings`, else `utf-16`.

### 6.5. Diagnostics and failures

Diagnostics are pushed with `textDocument/publishDiagnostics`, and hover carries none: a client shows them itself,
Neovim in a float on `<C-w>d`. LSP 3.17 gives them no capability, so `initialize` names them under
`experimental.tessrDiagnostics`. An error located in no file is shown with `window/showMessage`.

Hover, definition, references, completion and semantic tokens answer `null` on a failure, and show it once with
`window/showMessage`. Rename and `tessr.brief` answer a `ResponseError` carrying the error's code and message.

A stale server exits. A server is stale when its package changed on disk after it started, as after an upgrade of
`tessr`. The engine it used refuses it, since that engine's package changed too, and no engine it can start is of its
build, so it starts none. It answers the request that met it as a failure,
`E-CLIENT-STALE`, naming the version and build it runs and those installed, then exits with status 2. A client
restarts it: VS Code does so on its own, and in another editor
you restart the server. `tessr explain E-CLIENT-STALE` prints the code.

### 6.6. Order and cancellation

- An editor request never waits behind a terminal link or a preview colour, which run on lanes of their own.
- A client cancels a request with `$/cancelRequest`, answered RequestCancelled (`-32800`).
- The server answers ServerCancelled (`-32802`) to a terminal line or a preview request that a newer one replaced.
- Every request gets exactly one response. A session that sends each request after reading the previous answer gets
  the same bytes in the same order.

### 6.7. Tessera's own requests

Only the VS Code extension sends these two requests, and the server may cancel either. Offsets are in UTF-16 code
units.

| Request | Parameters | Answer |
|---|---|---|
| `tessr/terminalLinks` | `{"text", "cwd"?}` | `{"links": [{"start", "end", "tooltip", "location"}]}` |
| `tessr/previewSpans` | `{"textDocument": {"uri"}}` | `{"version", "ranges": [{"line", "start", "end", "declaration"?, "retired"?, "refused"?, "definition"?}]}` |

`cwd` is the terminal directory's `file:` URI. The tooltip holds invisible characters: a zero-width space after each
` · ` and after each space of the title, where it may wrap, and a word joiner after each hyphen and slash of the
path, where it may not.

The requests the server sends to the Tessera engine are `/v1/locate`, `/v1/citers`, `/v1/complete`, `/v1/citations`,
`/v1/rename`, `/v1/check`, `/v1/brief` and `/v1/text-links`. UGD-21 describes each.
