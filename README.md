# Tessera

**Tessera is not a requirements tool, a wiki, a memory an agent writes for itself, or a RAG index.** Tessera is a ledger and a gate for your repository's documents: it leaves your Markdown as it is and makes three things certain. A number is granted once, across every clone. A citation is the id as you already write it, in prose; a cited section keeps its identity across a move or a retitle, and a commit that cites nothing real is refused, in the commit hook and in CI. An agent reads the documents' own text, bounded and stamped with the tree it came from, and while it drafts it writes nothing shared until a person validates it. Every answer derives from the repository, the same bytes on every machine, with no model in the gate. Everything runs on your own machines: Tessera uses your own git remote, fetches from another repository only when you declare that repository's Scope, and sends nothing anywhere else.

Read it as referential integrity for your documents: an allocated id is a primary key, a Citation a foreign key,
`tessr check` the integrity check and `tessr fix` the migration. It works beside the tools that write decision records
(MADR, adr-tools, Log4brains) and adds the integrity layer they lack, so you keep the one you use. A repository cites
another's documents by its Scope, as in `tessera::ADR-3`, and each repository keeps its own numbers.

## See it in action

![tessr brief prints a decision record, what it cites and what cites it; a section put under a new heading makes the commit hook refuse two citations E-CITE-STALE; tessr fix rewrites them and the commit passes](docs/readme/tessera-cast.svg)

A real run in a small repository: `tessr brief` reads a decision with what it cites and what cites it, the commit hook
refuses a commit that moves a section two citations still name, and `tessr fix` rewrites them.

![In VS Code, pointing at a Citation shows the cited record's card, and a Citation of a number no clone took reads red](docs/readme/vscode-hover.gif)

In VS Code, every Citation is a link with a card, and one that leads nowhere is marked before you commit.

![In Claude Code, the Prompt hint names what a prompt mentions, and the agent reads it with tessr brief](docs/readme/claude-hint.png)

In Claude Code, the Prompt hint points the agent at what your prompt names, and the agent reads each with `tessr brief` before it answers.

## Quickstart

You need a git repository whose remote `origin` holds at least one commit on its Default branch (`main` below),
Python 3.12 or later and git 2.34.1 or later, on Linux, macOS or Windows (with Git for Windows):

```
uv tool install tessr
git remote set-head origin --auto
tessr init
git add .tessera/registries.toml && git commit -m "Declare Tessera registries" -- .tessera/registries.toml && git push origin main && tessr init
tessr mint adr "Use PostgreSQL"
tessr check
```

The second line records which branch the remote's HEAD names. A clone made with `git clone` already has it.
The newest build of `main`, ahead of the releases, is `uv tool install git+https://github.com/CodeRoasted/tessera`,
and moving from it to the releases is `uv tool install --reinstall tessr`.

The first `tessr init` asks what to declare, with each default in brackets; Enter keeps it. With no numbered
documents yet, it proposes a Registry of decision records in `docs/adr`: yes is the default in an empty repository,
and you answer `y` where your folders hold prose. It writes `.tessera/registries.toml`, installs the hooks that run
`tessr check` on every commit and merge, and ends with a `next:` line that says in words what the fourth line above
does: commit the file, push it, then run `tessr init` again. The second `init` asks whether to start the Registry's
numbers on `origin`: answer `y`, or no in a fork or a copy. It then creates the Registry's folder and numbers in
place the documents it found there. `mint` takes the next number and writes the file, and `check` judges the
working tree (your digests will differ):

```
$ tessr mint adr "Use PostgreSQL"
ADR-1	docs/adr/ADR-1.md
$ tessr check
✓ 0 findings (1 untracked file checked)
stamp: worktree 95530f0c8f6f, 1 path differs (70503471090a) · default branch 95530f0c8f6f · ledgers fffb796f67b6
```

If the remote holds no commit yet, skip the second line and run the `next:` line `init` prints instead of the
fourth. An agent with no terminal runs `tessr init --defaults` when the repository's owner chose every default, or
`tessr init --plan` to show the owner the proposal first. The owner runs the second `init`, at a terminal.

`tessr explain UC-1` covers the rest of installing: without `uv`, with a protected `main`, over documents you
already have. `tessr explain cases` lists the questions users ask, by situation; `tessr explain UC-3.3` prints one
answer.

## How it works

A Registry is a numbered set of documents: files named by a template (`ADR-1.md` by default), or the rows of one
file, such as the headings of a glossary. Documents you already have are adopted in place, unchanged, and
`tessr setup detect` reads their naming and form into the configuration for you to review.

- `tessr mint <registry> "<title>"` takes the next number and writes the entry's file.
- A Citation is an id written in plain prose, `ADR-1`, or `ADR-1.2` for a section. Ids inside markdown code are examples and cite nothing.
- `tessr check` refuses an id never allocated, a section that does not exist, and a cited section whose title changed since the line was written; `tessr fix` offers the repair. The commit hook runs it on what you commit.
- `tessr brief <id>` prints what the repository declares about an id or a declared name: its text, what it cites and what cites it.

**Determinism, not RAG.** Every byte Tessera serves is a document's own text, or derived from it
deterministically. Every answer through the MCP door is capped, by default at 100 items and 48 000 bytes, and says what it
cut and where to read on.

`tessr help` lists the commands, `tessr <command> -h` gives a command's arguments and its examples, and
`tessr explain <word>` defines a word or an error code from Tessera's output.

## What Tessera is not

| Not Tessera's job | Pair it with |
|---|---|
| Rendering a site | a static site generator |
| Checking external URLs | lychee |
| Prose style | Vale |
| Hosted context for third-party libraries | Context7 |
| Shared writes from an agent | none: agents write through the CLI, under review, and the MCP door is read-only |
| RST and MyST input | not supported |

## Editors and agents

`tessr system lsp` is a language server over stdio: hover on an id shows its card, go to definition opens it,
references lists its citers, completion offers numbers and sections, and `check`'s errors arrive as diagnostics.

- **VS Code**: [`editors/vscode/`](editors/vscode/README.md) holds a minimal extension, built from the folder with Node 22 or later.
- **Neovim** (0.11 or later):

  ```lua
  vim.lsp.config("tessera", { cmd = { "tessr", "system", "lsp" }, filetypes = { "markdown" }, root_markers = { ".tessera" } })
  vim.lsp.enable("tessera")
  ```

- **Claude Code**: `tessr setup agents` writes agent instructions, skills and a plugin that runs the language
  server and points the agent at the ids a prompt names. Load it with `claude --plugin-dir .claude/plugins/tessera`.
  `tessr system mcp` serves a read-only MCP door to any agent.

## CI

`action.yml` is a GitHub Action that runs `tessr check` on the tree the checkout produced. On a pull request
that is the merge commit, so a Citation broken by the merge fails even when neither side is broken alone. It
needs the full history:

```yaml
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  tessera:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      - uses: CodeRoasted/tessera@<commit sha>
```

Pin it by commit, never by a moving tag. Its inputs are `remote` (default `origin`), `tree` (default `HEAD`) and
`on-findings` (`fail`, the default, or `report`). It never pushes, so it runs on pull requests from forks.

## Status

Tessera is pre-alpha on every platform. Its development releases, `0.1.0.devN`, are published to PyPI as
[`tessr`](https://pypi.org/project/tessr/), and their commands, files and protocols may change between releases. It
runs as a Python package on Linux, macOS and Windows, where it needs Git for Windows, and its test suite runs on all
three. Its own User guide, user cases and
command examples are Tessera registries.

## Licence

The engine, the command line, the VS Code extension and the `tessera-citation-links` Claude Code plugin are under
the Business Source License 1.1 ([`LICENSE`](LICENSE)), explained in [`LICENSE-FAQ.md`](LICENSE-FAQ.md).
Production use is free for an individual (a freelancer's work for clients included), for an organisation whose
revenue plus equity funding, with its affiliates, is under US$1,000,000, and for an accredited school or
university's teaching and non-commercial research. A government entity, and any other organisation, needs a
commercial licence. Each version becomes Apache License 2.0 four years from the date it is first publicly
distributed.

What `tessr setup agents` writes into your repository (the instruction block, `llms.txt`, the skills, the
`tessera` plugin and its marketplace) and the module that writes it are MIT-0
([`LICENSES/MIT-0.txt`](LICENSES/MIT-0.txt)): your copy is yours. The Unicode tables in
`src/tessr/foundation/unicode15.py` are under the Unicode License v3 ([`LICENSES/Unicode-3.0.txt`](LICENSES/Unicode-3.0.txt)).
The files of `src/tessr/foundation/deal/` but its `__init__.py` are copied from a modified version of
[deal](https://github.com/life4/deal), under the MIT License
([`src/tessr/foundation/deal/LICENSE`](src/tessr/foundation/deal/LICENSE)).

## Contact

contact@coderoast.fr

## Credit

This README was edited with [Humanizer](https://github.com/blader/humanizer). Consider using Humanizer for
registries when the reader is human.
