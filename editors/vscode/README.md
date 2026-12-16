# Tessera for VS Code (not published)

A minimal extension that starts `tessr system lsp` for markdown files in a window holding a Tessera clone (UG-5.2), opened
at its root or from a folder above it. It
holds no Tessera logic: hover, go to definition, references, rename, completion, the semantic tokens of citations and
definitions, and diagnostics are the language server's answers, and the server is a thin client of the clone's engine. It is not
published to a marketplace before distribution (RUL-48).

It starts when a folder of the window holds `.tessera/registries.toml`, at its root or below it, when the window opens
or the folder is added; a window of other projects starts no server, whatever Markdown it opens. So a window opened
on a directory of several repositories serves each of them that is a Tessera clone. A folder opened below a clone's
root (its `docs/`, say) does not start it on its own, and a `.tessera/registries.toml` created in an open window
(`tessr init`) starts it at the next reload of the window. One server serves the whole window: it answers for each
document whose clone holds `.tessera/registries.toml` and is a folder's own clone or lies below a folder, from that
clone's own engine, started at its first document and reused for every other one, and stays silent for every other
document, with no diagnostic and no message (UG-5.1).

After `tessr` is upgraded or reinstalled under a running window, the server's next request shows `E-CLIENT-STALE`,
naming the version and build it runs and those installed, and the server exits; VS Code's language client starts it
again, of the installed build, whose engine answers from then on, with no fetch and no reload. The client restarts a
server at most four times in three minutes; past that, `Developer: Reload Window` starts it.

## In the editor

A citation that opens is underlined
at rest, in the theme's enum-member colour (blue in the default themes; UG-5.2 has the table, and the setting for an
exact colour), and Ctrl-click opens it. Where a node is defined, its definition (a row key in its own row, an
entry's own id in its heading, a declared label or an anchor) reads purple and bold, not underlined; a heading's text
never does. A citation that opens nothing is not underlined and is no link: it reads red when `tessr check` refuses
it where it stands (`ADR-999`, an id never allocated; its diagnostic's squiggle is under it), and grey and italic when
it cites a retired entry whose file is gone (RUL-131); pointing at either shows no Tessera card. UG-5.2 has the
settings that change each style. Keys: point to hover,
F12 or Ctrl-click for the definition, Shift+F12 for references, F2 to rename a declared label or anchor,
Ctrl+Space to complete after `ADR-` or `ADR-3.`. The command "Tessera: Brief of the address or term under the
cursor" opens the long brief beside the editor.

## In the Markdown preview

VS Code's own Markdown preview (Ctrl+Shift+V, or Open Preview to the Side, Ctrl+K V) shows the editor's colours: a
citation that opens is underlined in the theme's link colour and is a link to its definition, a definition reads
purple and bold, a citation `tessr check` refuses red, and one of a retired entry whose file is gone grey and italic.
The extension contributes a markdown-it plugin and a stylesheet; the plugin places the spans the server classified
(`tessr/previewSpans`) in the exact text they were computed for and parses no address (UG-5.2, the Markdown preview).
A span is shown in its place or not at all: the preview's HTML, less the plugin's elements, is VS Code's own, so a
failure is a missing colour, never a changed document. Each heading and each table row carries a line anchor
(`id="L<n>"`), the target of a definition's link.

The spans are asked once per document version, right after the editor's own tokens for that version, or when a
preview renders a text no answer is kept for; until the answer, the spans kept for the previous version are carried
through the edit, and the answer, when it differs, refreshes the preview (`markdown.preview.refresh`). A document
just opened renders plain first and colours on that refresh.

A link to a definition in the same document scrolls the preview to its line. A link to another document follows
`markdown.preview.openMarkdownLinks`: with VS Code's default, `inPreview`, it opens that document's preview at its
top, since the preview ignores the line its language server returns; with `inEditor` it opens the document in the
editor at the definition's exact line. The extension keeps VS Code's default.

Each colour reads a CSS variable first (`--tessera-cite`, `--tessera-declaration`, `--tessera-refused`,
`--tessera-retired`), which a stylesheet of `markdown.styles` sets; `editor.semanticTokenColorCustomizations` reaches
the editor only.

Known gaps, each a missing colour: a citation in a reference link's label, in a bare URL that the preview turns into
a link, in an inline HTML tag's attribute, or in an image's alt text keeps no colour, and neither does any citation
of a text holding a character of the Private Use Area that the plugin uses as its markers (U+E000, U+E001, U+E100
to U+E4FF). The plugin does not reach VS Code's separate WYSIWYG Markdown editor.

The Markdown extension activates every extension that contributes a markdown-it plugin, in any window: the extension
starts its server only where a folder holds a file its `workspaceContains:` glob matches, searched with the
workspace's `files.exclude`, at activation or when such a folder is added, and elsewhere renders the preview
unchanged.

## Terminal links

In every terminal of the window, a registry address that a program prints (`git log`, `tessr check`, `grep`, Claude
Code inline or fullscreen) opens at its definition on a ctrl-click (cmd-click on macOS, alt-click when
`editor.multiCursorModifier` is `ctrlCmd`), in a normal tab of the workspace's side, Remote-WSL included.
Pointing at one shows a one-line tooltip: address, title, registry, path:line and state. The extension finds no
address: VS Code hands it the line under the pointer, it sends the line and the terminal's directory to `tessr system lsp`
(`tessr/terminalLinks`), and the server answers the spans, tooltips and locations from the engine (UG-5.2, terminal
links). The terminal's directory is the one shell integration reports, else the one the terminal was created in.
A terminal with neither (shell integration not active, a default profile) sends its lines without a directory, and
the server reads them in the window's only Tessera clone that is a folder's own, when no other folder's clone is
served and no clone below a folder holds an open document or a diagnostic. Otherwise such a terminal has no links:
the server never guesses which clone a line was printed in. The directory judges every line of the terminal, scrollback included: a line
printed before a `cd` into another clone is read in the clone the shell is in now. A request that fails (not one
VS Code cancels because the pointer moved on) is written to the Tessera output channel (`Output` panel, `Tessera`).

Once its server runs, the extension sets `TESSERA_TERMINAL_LINKS=editor` in the environment of its window's terminals,
and Claude Code's Tessera mod (`editors/claude-code`) reads it and colours the addresses of a reply there without
making them hyperlinks, since its hyperlink would take the ctrl-click and open on the window's local side, where a
Remote-WSL file is not found. Other programs' output (`git log`, `grep`) shows an address as plain text until the
pointer reaches it: VS Code gives an extension no way to style a terminal's text at rest. A process reads
its environment when it starts, so a terminal opened before the extension first started in this workspace lacks the
variable until it is relaunched: VS Code relaunches a terminal not yet used on its own
(`terminal.integrated.environmentChangesRelaunch`), and marks one in use with an indicator on its tab whose hover
offers "Relaunch terminal". Kill and reopen such a terminal, or relaunch it from that hover, before starting Claude
Code in it. From then on VS Code applies the variable to the workspace's new terminals as it creates them.

The extension needs VS Code 1.93 or later, the first whose stable API reports a terminal's directory
(`shellIntegration`).

## Package and install

Install, from a clean clone, with Node 22 or later and `code` on the `PATH`:

```
cd editors/vscode
npm ci
npm run package
code --install-extension tessera.vsix --force
```

An older Node is refused by `npm ci` (`EBADENGINE`, naming the required version), since the packager does not run
on one. These steps leave `git status` empty. `npm run package` writes `tessera.vsix` beside `package.json`; the
last step installs it into the VS Code whose `code` is on the `PATH`, the user's own to run, and the window is then
reloaded (`Developer: Reload Window`). The version VS Code lists for the extension is `package.json`'s. `tessr` must
be in an absolute directory of VS Code's `PATH` (`tessr.exe` on Windows), or the user setting `tessera.command` must
name its absolute path; a workspace cannot set it. The extension does not run in Restricted Mode.

## Dependencies

`markdown-it` is a devDependency, pinned to the exact version VS Code's own Markdown extension locks, since the
tests compare the preview plugin's HTML byte for byte with a replica of VS Code's preview engine; the package never
ships, as the plugin runs inside VS Code's markdown-it. The pin follows VS Code's lock when it moves, and only then:
read the version of `markdown-it` that the importer `extensions/markdown-language-features` resolves to in VS Code's
root `pnpm-lock.yaml` (before 2026-11-02, that extension's own `package-lock.json`) at the tag of the release the
replica follows, and change in one commit `package.json`, `package-lock.json`, the version the tests assert and
the replica's commit in `tests/system/test_install.py`. An advisory against the pinned version is judged, not
bumped past VS Code: on 2026-11-04, at extension 0.6.0, the advisories against markdown-it and minimatch were
judged not reachable from what the extension ships or from what its tests parse, and no pin changed.
