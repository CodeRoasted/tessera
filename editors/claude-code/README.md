# Tessera citation links in Claude Code

A Claude Code mod (a plugin whose hooks are a TypeScript module, `hooks/register.tsx`) that draws each
registry address a reply cites as a link to its file and the line of its definition, the address itself being the
link (RUL-132). The stored reply and what the model sees are untouched: only the drawing changes.

In a terminal of VS Code where Tessera's extension runs, the mod colours each address as a link without making it
one, and the extension links the terminal (UG-5.2, terminal links; below). An address whose retired entry's file or
row is gone is put in italics, as the editor draws it grey (AC-223), unless the option `markRetired` is off; one that
`check` refuses stays plain text.

It lives here, beside the VS Code extension in `editors/vscode`, because it is an editor integration
built by hand. `.claude/plugins/tessera` is not the place: `tessr setup agents` writes that folder
byte for byte, and a file added there by hand would be overwritten or reported as drift.

## What it does

- **The engine finds and places the addresses.** The mod parses none: it sends the engine's
  `/v1/text-links` the reply's lines, outside fenced blocks, with code spans and the model's links blanked
  to spaces of their width, and draws a link at each span the engine answers, opening at the definition's
  line. The lines of one drawing go in one request, joined by newlines, up to the 32 768 bytes the engine
  reads of a text; a longer drawing takes more requests.
- **While the reply is written.** Claude Code draws a streaming reply in batches of completed lines,
  through the `MessageDisplay` event, and raises no `ui.render` for it. The mod reads the reply's text
  as it streams (`turn.step`, every chunk passed on unchanged) and asks the engine for a line the
  moment it is complete. The `MessageDisplay` hook then draws the batch with its links, waiting at most
  250 ms for an answer still out.
- **Once the reply ends.** The reply is an `AssistantMessage` row, drawn again on every redraw,
  scrolling included. That hook never waits for the engine: it links what the session holds and asks
  for the rest in the background; each answer redraws exactly the rows that cited it. Its text already
  carries the links the streamed lines were drawn with; the mod takes those back (a link whose target is
  a file of this clone at a line is read as its label, and linked afresh when the engine answers one span
  over the whole label), so the ended reply is the mod's own drawing, at the line as it stands now.
- **Retired and refused addresses.** The engine answers each address with its `kind`, classified by the routine
  that gives the editor its semantic tokens, the reply being no file of the tree: `opens`; `retired` where its
  retired entry's file or row is gone, drawn in italics, `*ADDR*` (`_ADDR_` beside a `*`), which Claude Code
  2.1.317 draws as `ESC[3m`; `refused` where `check --tree worktree` refuses it (never allocated, pending,
  released, removed, a section that names no node, a zero-padded lookalike), drawn as plain text. An ignore entry
  names a file, and a reply is none, so none applies to it; nor does a record file's exemption. A word the reply
  already holds in italics (`*x*`, `_x_`, the model's or the streamed drawing's) is read as its word and kept: an
  address in italics is not put in italics twice, and the ended reply's line is the line its streamed drawing
  asked for (where the model's italics stand around the mod's link, that line is asked once more). Beside both `*`
  and `_` an address is not put in italics, so the marks never fuse with the model's own (`**ADDR**` becomes
  `**_ADDR_**`, bold and italic).
- **Left as written.** Addresses in code spans, fenced blocks and links the model wrote, and addresses
  the engine classifies not at all (a provisional id, an unbound entry's, a section of an entry whose document
  holds a form error).
- **The engine.** Found on every request, from `<git dir>/tessera/engine.json`, never once per
  session: an engine stopped or restarted mid-session (on another port) is found at the next drawing.
  The mod never starts one; the Tessera plugin's `SessionStart` and `UserPromptSubmit` hooks
  (`tessr system hint`) request that start. While no engine answers, the mod asks again at most every 2 s,
  and the drawing stays as Claude Code drew it.
- **The engine proves itself** (UG-21.1, the client authenticates its engine). An `engine.json` left by an engine
  that died names a port another process may now hold, so the mod takes nothing from a peer that does not prove the
  key the file names. For each request it first sends `GET /v1/door`, which has no body, and sends the lines to
  `/v1/text-links`, on a new connection, only once that answer carries the engine's proof; it draws a link only from
  an answer that carries it too, and takes any other answer as no engine answering. Each request carries the mod's
  own proof of the key, an HMAC-SHA256 (RFC 2104, over a SHA-256 of the mod's own) for a nonce drawn for that
  request and for this clone, its clone id, read from `<git dir>/tessera/clone-id` as the engine left it, and its
  `$GIT_DIR` as git prints it, sent in `X-Tessera-Git-Dir`, which the engine admits only when it names the directory
  the engine started in, by device and inode (ADR-3.2): the engine of another clone, a copied clone's original whose
  `engine.json` the copy carries, refuses the request unproven, and is taken as no engine answering. What stays exposed: the lines of one request, should the engine die and its port be taken
  in the instant between its two connections; that answer is still not drawn.
- **The session's environment** (ADR-3.2.2). The engine runs git in the environment of whoever asks, so each
  `/v1/text-links` request carries the clone's root and the variables by which git finds its programs and its
  configuration: `PATH`, `HOME`, `XDG_CONFIG_HOME` and `GIT_CONFIG_GLOBAL`, and on Windows `USERPROFILE`, `HOMEDRIVE`,
  `HOMEPATH`, `PROGRAMDATA`, `SYSTEMROOT` and `TEMP`. The host gives a variable by its name alone, so no other is sent.
- **Another account's engine** (ADR-3.2.2). An engine whose `engine.json` belongs to another account than the session's,
  root's for example, is taken as no engine: the mod does not contact it, sends it no variable and draws no link. The
  host names no owner of a file, so on Linux and macOS the mod runs `test -O <engine.json>`, once for each engine, with
  the `test` found in an absolute directory of the `PATH`; where there is none, it draws no link. On Windows it runs
  nothing: an engine writes its `engine.json` readable by its own account alone, so that the session can read the file
  is all it can tell.
- **Freshness.** A line's answer stands until a batch of tool calls ends or a turn starts, either of
  which may have moved a definition; a stale answer is drawn while it is asked again.
- **Outside a Tessera clone** (no `.tessera/registries.toml` at the git toplevel) the mod does
  nothing and contacts nothing.

## Where a ctrl-click opens, and VS Code

Each citation is a terminal hyperlink (OSC 8) whose target, `file://<path>#<line>`, a ctrl-click hands to the
terminal, for a terminal on the machine that holds the files: Linux, macOS, Windows, or a WSL terminal outside VS
Code. The line is written `#<line>`: VS Code's terminal reads a line from that fragment (`getLinkSuffix` in its
`terminalLinkParsing.ts`), not from `#L<line>`.

In VS Code that target does not serve: VS Code opens a hyperlink's `file:` target on the window's local side, so
under Remote-WSL `/home/...` is not found there (microsoft/vscode issue 211443). Tessera's VS Code extension
(`editors/vscode`) links every terminal of its window itself, through `tessr system lsp`, and opens a link on the
workspace's side, Remote-WSL included. It declares that by setting `TESSERA_TERMINAL_LINKS=editor` in its terminals,
and a Claude Code session started with that value still asks the engine, streamed and ended, but draws each address
that opens as a Markdown link with an empty target, `[AC-226]()`: Claude Code draws it in its link colour (`ESC[94m`)
and writes no OSC 8 hyperlink, so the address reads as a link at rest while the pointer and the ctrl-click stay the
extension's (UG-5.2, terminal links). A hyperlink would take them. Claude Code draws its own links in that colour
with no underline, and no Markdown a reply can hold draws an underline without a link, so there is none. Inside VS
Code the ctrl-click is the extension's and `openWith`'s plain click is gone; outside VS Code the mod keeps both. A
terminal opened before the extension first started in the workspace lacks the variable until it is relaunched, and
keeps the mod's hyperlinks.

## Option: mark retired citations (`markRetired`)

`markRetired`, shown in `/config` as "Mark retired citations (italic)", on by default. Off, a retired address is
drawn as plain text; an address that opens is a link either way, and one `check` refuses is plain either way. A
reply's Markdown carries a link's colour, bold, italic, strikethrough and code, and no colour of its own, so the
editor's red and grey cannot be drawn in a reply. A refused address is not struck: Claude Code 2.1.317 shows
`~~x~~` as written, tildes and all, with no `ESC[9m` in the bytes it writes (read in tmux), as it shows `~x~`,
`<del>x</del>` and `<s>x</s>`; a combining long stroke (U+0336) after each character does draw a strike, but
travels with any copy of the text. Refused plain and retired in italics, the italics an option, is the Founder's
decision (RUL-134); UG-5.2 (terminal links) holds the design, AC-229 the criterion.

## Option: open a clicked citation with a command (`openWith`)

`openWith`, shown in `/config` as "Open a clicked citation with". Empty, a click is the terminal's. Set to a
command, for instance `code -g`, the mod draws the ended reply itself as a Markdown whose links it answers: a
plain click in the fullscreen layout runs `<command> <path>:<line>` on the host; a ctrl-click stays the
terminal's (above). The command's program is an absolute path, or a name the mod finds in an absolute directory
of the `PATH`, as `<name>.exe` on Windows, where a `.cmd` such as VS Code's `code` is not run; a relative path runs
nothing and says so in a toast. While the reply is still written its links are Claude Code's own, so the
command answers a click once the reply has ended. That drawing puts back Claude Code's bullet (`●`, `⏺` on
macOS) before a block that opens a reply, in a two-cell gutter (a block that does not open one has none, as in
Claude Code's own drawing), so the reply keeps its cells when the mod's
drawing takes over. No hook can take the bullet away instead: Claude Code draws it while the reply streams,
and a streamed reply raises no `ui.render` (a rewrite with `isFirstOfReply: false` drops it from the ended
reply alone, which then shifts two columns left). The value is stored in the user's settings under
`pluginConfigs."tessera-citation-links@inline".options` when the mod is loaded with `--plugin-dir`.

## Try it

Outside VS Code (Windows Terminal, iTerm2, a Linux terminal), in a clone whose engine runs:

```bash
cd <your clone of tessr>
tessr status
claude --plugin-dir editors/claude-code
```

Ask for a reply that cites addresses (say, "list the last three rulings by address"): each address is drawn as a
link as the line holding it is drawn, and a ctrl-click opens the file at the definition's line. Nothing is installed: the mod
lives in that session alone. Quit it to remove it.

In a terminal of VS Code where Tessera's extension runs (`echo $TESSERA_TERMINAL_LINKS` prints `editor` there), the
same command starts a session in which each address is in the link colour at rest, and pointing at it or a ctrl-click
is the extension's: a one-line tooltip, and the file opened at the definition's line on the workspace's side.

Ask for a reply naming an address never allocated: it is plain text, in VS Code and outside it alike, with no link,
no tooltip and no ctrl-click. A retired address whose file is gone is in italics; `/config` (or `claude --plugin-dir
<this folder> plugin configure tessera-citation-links@inline`) turns `markRetired` off, the mod reloads with its new
value, and the next drawing is plain.

## Check it

```bash
claude plugin validate editors/claude-code
claude plugin test editors/claude-code
tsc -p editors/claude-code
```

`tsc` reads the types Claude Code lays in `.claude-plugin/types/` the first time it loads the mod
(that folder ignores itself in git); before any load, type-check against the types file the
plugin-authoring skill names.
