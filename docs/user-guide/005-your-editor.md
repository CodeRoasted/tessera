# UG-5 — Your editor: links, cards and colours

With Tessera's language server, your editor reads each Citation as a link. Pointing at an id shows what it cites, F12
opens it, and a broken one reads red before you commit. The server is `tessr system lsp`, a process your editor
starts.

In depth: UGD-5 (the server's log, the request behind each gesture, each editor, a plugin's needs).

## 1. What you see

The keys below are VS Code's defaults, and each editor maps its own.

| Gesture | Answer |
|---|---|
| Point at a Citation | a card: the Address and title, the Registry, the file and line, the state, and the lead paragraph. A declared name's card shows its meaning |
| F12 or Ctrl-click | opens the line where the cited document or section is declared |
| Shift+F12 | lists every Citation of the Address |
| F2 on a declared label or an Anchor | renames it and rewrites every Citation of it, in one edit. An id is refused: a document keeps its id for good |
| Ctrl+Space | after `DEC-`, the Registry's numbers with their titles. After `DEC-3.`, its sections. At a word's first letters, the declared names |

The card on `DEC-4`:

<!-- replay: not run: a card an editor draws, which no command of the replay prints -->

```
**DEC-4** · Storage

`decisions` (Decisions) · docs/decisions/DEC-004-storage.md:1 · bound

*Lead paragraph:*

Each record is one file under data/, named by its id.
```

The errors `tessr check` would report on your working tree arrive as diagnostics while you type, in the Problems
panel and as squiggles. Debt findings (UG-2) show at severity Information.

With the VS Code extension, the colours are:

| Text | Style |
|---|---|
| a Citation that opens | underlined, in the theme's colour for enum members |
| a definition, the place where an Address is declared | purple and bold |
| a broken Citation | red |
| a Citation of a retired document whose file is gone | grey and italic |

Purple, red and grey are the same in every theme. To change a style, add a rule to
`editor.semanticTokenColorCustomizations`; the rule names are `enumMember:markdown`,
`enumMember.declaration:markdown`, `enumMember.refused:markdown` and `enumMember.deprecated:markdown`.

The editor never fetches. An id someone else just took, or one another repository took after your last fetch of
its Scope, stays marked until you run `tessr system fetch`. The mark then clears with no keystroke in an editor that
watches files, VS Code among them, and at your next edit in another. An id written
as code, or in a file Tessera does not read, is never marked.

## 2. Setting it up

In every editor, open the root of your clone as the folder, and make sure the editor finds `tessr` on its `PATH`. In
VS Code, a folder above your clones works too, such as a directory that holds several repositories: each Tessera clone
below it is served from its own engine, and the other repositories get nothing.

### 2.1. VS Code

VS Code needs an extension to start a language server. Tessera's lives in its source repository, in
`editors/vscode/`, and is published to no marketplace. From a clone of that repository, with VS Code 1.93 or later,
Node 22 or later and `code` on the `PATH`:

<!-- replay: not run: the build of the VS Code extension, which needs Node and a clone of Tessera's source repository -->

```
cd editors/vscode
npm ci
npm run package
code --install-extension tessera.vsix --force
```

VS Code offers no completion while you type in markdown. Press Ctrl+Space, or turn it on:

<!-- replay: not run: a setting the reader writes in VS Code -->

```
{"[markdown]": {"editor.quickSuggestions": {"other": "on"}}}
```

### 2.2. Claude Code

Run `tessr setup agents`, commit what it wrote, and load the plugin (UG-6). The agent then receives `check`'s errors
after each edit of a markdown file.

### 2.3. Neovim

For Neovim 0.11.5 or later:

<!-- replay: not run: a configuration the reader writes in Neovim -->

```lua
vim.lsp.config('tessr', {
  cmd = function(dispatchers, config)
    return vim.lsp.rpc.start({ 'tessr', 'system', 'lsp' }, dispatchers, { cwd = config.root_dir })
  end,
  filetypes = { 'markdown' },
  root_markers = { '.tessera' },
  workspace_required = true,
})
vim.lsp.enable('tessr')
```

### 2.4. Any other editor

Any client of the Language Server Protocol starts the server from five settings:

| Setting | Value |
|---|---|
| command | `tessr system lsp`, with no option and no argument |
| transport | stdio |
| file types | markdown; any other text file Tessera reads is served too |
| root marker | the `.tessera` directory |
| working directory | the clone's root |

Helix, Zed, Emacs (eglot) and Sublime Text (its LSP package) take these in their own configuration. The colours need
a client that draws semantic tokens.

## 3. When the editor shows nothing

Check that the folder you opened is the root of your clone, or in VS Code a folder above it, that the editor finds
`tessr`, and that `tessr status` runs in your clone. After an upgrade of `tessr`, the server of the old build answers its next request `E-CLIENT-STALE`, naming the
version it runs and the version installed, and exits.
VS Code restarts it; in another editor, restart the server.

If the Addresses in Claude Code's replies are plain text after an upgrade of `tessr`, its mod is older than `tessr`, and
says nothing of it: update the source clone that you load it from, then start the session again (UGD-5.2).

## 4. Colour in the terminal

On a terminal, `tessr` colours what to read first and what to type: the verdict of `check` is green for a pass and red
otherwise, a notice's label is yellow, an error's label is red, the text after `next:` is bold, and command names in a
help are cyan. A pipe, a file and a CI log get none. `--color never`, or `NO_COLOR` set, turns it off; `--color
always` forces it.

More: `tessr help system lsp`, `tessr explain UC-5`.
