# Does the user guide work for a stranger on a clean machine?

**Yes for a new repository, with two serious traps outside that path.** The README quickstart and `UG-1` ran as printed.
The traps are switching between the published build and `main`, and running `init` over documents that already carry a prefix.

Tested on 2026-12-23, 14:13 to 14:24 UTC, on Linux with Python 3.13.18, git 2.43.0 and uv. `HOME` was empty, and every
trial used a throwaway repository, with a local bare remote except where the case is "no remote".
`main` was at `a679143` (`tessr 0.1.0.dev6+unreleased`); the published package was `0.1.0.dev6`. I read `README.md` and
`docs/user-guide`, plus `docs/user-guide-depth` by search only, to see whether an answer existed. I did not read `src/`
or `docs/adr`. Nothing was fixed.

## Time from nothing to the first number

These are machine times with a cold uv cache, two runs each. My terminal driver waits about 0.5 s at each of three prompts.

| Build | Install | `set-head` to `ADR-1` | Total |
|---|---|---|---|
| `main`, from git | 6.2 s, 5.8 s | 5.8 s, 5.4 s | **12.0 s, 11.1 s** |
| published | 0.4 s, 0.4 s | 5.3 s, 5.3 s | **5.8 s, 5.7 s** |

That is five printed command lines and three presses of Enter. A person's reading time is not in it, and I did not measure it.

## Frictions, worst first (verified, each reproduced in two separate repositories)

"Page:line" is the line in the source file.

| # | Page:line | Command | Expected | Actual | Smallest change |
|---|---|---|---|---|---|
| 1 | `README.md:40-41`, `001-start-here.md:253`, `015-configuration.md:134` | Upgrade from the published build to `main`, then `tessr check` | A documented path to the new schema | The `next:` lines form a loop (output A). The new build demands an `[identity] baseline` landed first, then refuses to commit it because the schema is still 14. Only the old build, or `--no-verify`, gets out | In `UG-1.6` and `UG-15.5`: "with the OLD `tessr`, land `[identity] baseline = "<sha>"`; then upgrade and land the bump". Say so in the `E-CHECK-BUMP` `next:` too |
| 2 | `001-start-here.md:58`, `:81` | `tessr init`, Enter at every prompt, with 20 files `docs/rfcs/RFC-1.md` to `RFC-20.md` | The folder is declared, as for `docs/decisions` | The default is `[judge]`: "nothing declared", exit 0, no file written (output B). Neither guide mentions this question. Answering `declare` works at once | Make `declare` the default when the files are numbered, or explain the three answers in `UG-2.1` |
| 3 | `README.md:31` | A colleague installs the published build in a repository set up by `main`, then `tessr check` | "Your `tessr` is too old, upgrade" | `next: set schema = 14`, which tells them to downgrade the team's file. The commit is then refused, so no harm lands | When the file's schema is newer than the tool, make `next:` "upgrade tessr" |
| 4 | `007-a-commit-refused.md:54` | `tessr check` with a new, not yet added `notes.md` citing an unknown id | A finding: the page says it judges "your whole working tree" | `✓ 0 findings`, with no mention of the file. The commit is then refused (output C) | Print "n untracked files not read", or say "tracked files" on the page |
| 5 | `001-start-here.md:9` | Write `DCE-1` for `DEC-1` in a document, then commit | A warning: the commit hook "refuses a commit whose Citation leads nowhere" | Silence, `✓ 0 findings`. `tessr brief DCE-1` does suggest `DEC-1`, but its `next:` is to declare a new Registry with prefix `DCE`, "taken for good" | Say in `UG-8.1` that an undeclared prefix is not checked. Put `did you mean` in `next:` |
| 6 | `015-configuration.md:49` | Save the "minimal file" as printed, then `tessr setup validate --worktree` | `valid (worktree)` | `schema = <schema>` gives "the TOML does not parse … found Invalid value". Line 72 defines `schema` as `<schema>`. Typing a wrong number, such as 1, is what reveals 15 | Print the number, or say `tessr init --plan` shows it |
| 7 | `004-brief.md:114` | "Run a `list:` line as printed", for a two-word name | The list of citers | It prints `tessr brief Knowledge base --list cited-by`, unquoted, which is refused: "base is no operand" | Quote the name in the `list:` line |
| 8 | `001-start-here.md:253` | Upgrade "the way you installed the first, with `@<commit>` added to the URL", after `uv tool install tessr` | The new commit is installed | There is no URL to add to. `uv tool install tessr@a679143` gives "Distribution not found" | Print the whole command: `uv tool install git+https://github.com/CodeRoasted/tessera@<commit>` |
| 9 | `README.md:35` against `001-start-here.md:116` | `tessr mint adr "…"` in a project whose Registry is `decisions` (the two pages use different keys) | "Did you mean `decisions`" | `next: declare one: tessr setup declare docs/lexicon.md --global`. Following it creates a glossary nobody asked for | Make `next:` list the Registry keys that exist |
| 10 | `012-names-and-glossaries.md:28` | Declare the glossary, skip its `next:`, and mint a name | "Declared here, not yet on `main`: land it", as a normal Registry gets | "this project declares no global registry", `next:` declare another at `docs/lexicon.md`. That is refused, and its `next:` returns to the same mint: a loop | Give the glossary the message a normal Registry has |
| 11 | `017-the-ledger.md:94` | Share a Local mode project as printed, then `git pull` a colleague's document | `git pull` brings the numbers (line 15) | It does not: the fetch lines were never written, as `init` ran without a remote. `check` calls the colleague's file unregistered. Its `next:` works | Add `tessr setup hooks` to the steps |
| 12 | `002-existing-documents-and-debt.md:173` | Commit new debt, then `tessr status` | "6 findings (+2 since adoption)" | "4 findings (+0 since adoption)". The page's `git push` is inside an HTML comment the reader never sees | Show the push |
| 13 | `002-existing-documents-and-debt.md:228` | Pay down a debt file with one old unnumbered file still in the folder, then commit | The commit passes | Refused for the unrelated file. An earlier commit passed; this one also changed the configuration, and the message does not say that is why | Add "the configuration changed, so every file is judged" |
| 14 | `002-existing-documents-and-debt.md:111` | `tessr adopt docs/specs --plan` before landing its declaration (prefix `SPEC`) | "Not landed yet" | `next: tessr setup declare docs/specs --key specs --prefix SPECS`, another prefix. Running it is refused, with the right `next:` | Detect the declaration in the working tree, as `mint` does |
| 15 | `012-names-and-glossaries.md:149` | Paste the `rulings` block | A valid Registry | Three findings: `prefix`, `title` and `counter_start` missing. The messages are clear | Print the whole block |
| 16 | `001-start-here.md:116` | `tessr mint adr two words`, quotes forgotten | "Quote the title" | "words is no operand of tessr mint", `next: tessr mint --help` | Say "quote a title of several words" |

### Outputs behind the first rows

**A**, friction 1, new build on a repository the published build made:

```
$ tessr check
tessr: error[E-CONFIG-SCHEMA]: .tessera/registries.toml#schema: unsupported value; expected 15, found 14.
  next: set schema = 15
$ git commit -m "Bump schema"            # after doing that
tessr: error[E-CHECK-BUMP]: … found a schema bump that is staged on a default branch that declares no identity baseline.
  next: declare [identity] baseline = 24ee80d0… and land it alone, then stage the bump on it
$ git commit -m "Declare identity baseline"   # after doing that, schema still 14
tessr: error[E-CONFIG-SCHEMA]: … expected 15, found 14.
  next: set schema = 15
```

The baseline value is also printed without quotes, and pasted as printed it is refused `E-CONFIG-SYNTAX`.
Committing the baseline with the published build, then the bump with `main`, worked both times.
`UGD-7.1` explains the baseline; neither `UG-1.6`, `UG-15.5` nor `tessr explain UC-1.16` does.

**B**, friction 2:

```
docs/rfcs: 20 numbered documents (RFC). Declare it, exclude it, or judge it as it stands? [judge]
nothing declared
next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>
```

**C**, friction 4, the same file before and after `git add -N`:

```
$ tessr check
✓ 0 findings
$ git add -N notes.md && tessr check
tessr: error[E-CITE-UNKNOWN]: notes.md:1:5: DEC-77 was never allocated, …
```

## Wrong sentences (verified)

| Page:line | It says | What happens |
|---|---|---|
| `015-configuration.md:134` | The schema bump is one commit of its own | It needs an identity baseline landed before it (friction 1) |
| `001-start-here.md:58`, `:81` | Enter keeps each default; `init` proposes a Registry for each folder it finds | For a prefixed folder it does not know, Enter declares nothing. In my twenty-document trial it never mentioned a folder of two unnumbered files, `docs/specs` |
| `007-a-commit-refused.md:54` | A plain `tessr check` judges the whole working tree | Untracked files outside a Registry's folder are not read |
| `007-a-commit-refused.md:72` | The hook fetches once before refusing an id above the view | Not when the commit holds another kind of finding too. `UG-1` and `UG-17` say this correctly |
| `007-a-commit-refused.md:94` | An ignore item is for a finding the Default branch already holds; the tool's `next:` says "only" such a finding | With the item landed first, a commit bringing the finding for the first time passed |
| `004-brief.md:215` | `find` matches words "whatever their case" | `cache` finds 2 passages, `Cache` finds 1: a capital makes it case-sensitive |
| `006-your-agent.md:173`, `:186` | `tools/list` lists `import` | In a normal clone it returned 9 tools, without `import` |
| `017-the-ledger.md:15` | Once `init` has run, `git fetch` brings the ledgers | Not when `init` ran before the remote existed (friction 11) |
| `README.md:27`, `001-start-here.md:37` | You need a remote holding at least one commit | An empty remote and no remote at all both worked. `README.md:59` covers the first; no README line covers the second |
| `008-citing.md:10` | An id never pads its number | `DEC-01` in prose is read as a Citation of `DEC-1` |

## Hard sentences (true, my judgement as a reader)

- `007-a-commit-refused.md:45-49`: seven rules for reading a `next:` line, told apart by `; `, `: ` and `then`. A line that needs a grammar would be better printed as one command per line.
- `015-configuration.md:134-144`: what a build does between two schemas, but not what the reader must do.
- `017-the-ledger.md:78`: eight attempts outlasting 30 seconds, and "the engine's clients". A user needs only "it retries".
- `001-start-here.md:40-42`: three facts about `set-head` before the reader knows why it matters.

## What worked well

1. The path from nothing to a number and a refused bad Citation is short, and matched the printed output apart from digests.
2. Numbers held: three clones minting at once got three different ones, and a Ledger deleted by `git push --mirror` came back with the one printed command.
3. Skipped or repeated steps were safe. `init` can be run again, and most refusals name the exact command to run.

## Where the published package differs

Verified:

- **Schema.** Published writes and reads 14, `main` 15. Neither reads the other's repository (frictions 1 and 3).
- **`see:` lines.** Published prints a full web link. `main` prints a path "in Tessera's source repository".
- **`tessr system engine status`.** `main` adds `kept` and `native`, as `UG-19` shows. Published lacks both.
- **Same in both:** `tessr help --all`, `tessr explain cases`, and the output of my citing, drafting and moving trials, digests aside.
- **Going back.** `uv tool install tessr` over a `main` build changes nothing; `--reinstall`, as the README prints, is needed.
- **This repository is affected.** `.mcp.json` pins `tessr==0.1.0.dev6` while its configuration is at schema 15, so the MCP door
  fails to start with `E-CONFIG-SCHEMA`. It failed in this session, and twice more in a throwaway clone.

## Coverage, page by page

| Page | Followed | Not reached |
|---|---|---|
| README | Quickstart on both builds; `pip` install from git in a virtual environment | GitHub Action, Windows, macOS |
| `UG-1` | All, protected `main` and hook removal included | `uv tool uninstall` |
| `UG-2` | All four answers offered (`exclude` was typed at the wrong prompt), debt, adoption | A real `exclude` answer, `--reused`, single-file detection |
| `UG-3` | All | A real pull request |
| `UG-4` | All | `--json` of `find`, paging |
| `UG-5` | Server start, hover, definition; the VS Code extension builds | Any editor on screen: `code` and `nvim` are absent |
| `UG-6` | `setup agents`, hint, door, close and open | The plugin inside Claude Code, a folder above clones for the hint |
| `UG-7`, `UG-8` | All commands, two repositories citing each other included | Hook managers, `fix confirm` |
| `UG-9` | All but the last step of undo | A completed `ledger restore` |
| `UG-10` | Three clones, a race, a single-branch clone | Worktrees, merge conflicts in a table |
| `UG-11` | Section 5, locally: exit 1 on a bad id | The Action, report mode, branch protection |
| `UG-12`, `UG-13` | All | The notice of an entry past `max_age` |
| `UG-14` | Detection, mint and refusal under a shape | Tightening, caps, `enforce = "new"` |
| `UG-15` | Validate, minimal file, `policy.draft` | `include`, `candidates`, `adopt_on_commit` |
| `UG-16` | Rename, prefix change, refused drop | A successful `registry migrate`, a completed drop |
| `UG-17` | All but two refusals | `E-ALLOC-PUBLISH`, `E-ALLOC-MARK` |
| `UG-18` | Plans of reset and horizon; purge refused; a full clear, then a return | An applied reset, purge or horizon |
| `UG-19`, `UG-20` | Engine status, index, `--json`, exits 0, 1 and 2, a folder above one clone | Environment variables, completion, several clones, exit 130 |
| `UG-21` | `engine.json` fields only | Speaking the protocol |

## Inferred, not verified

- Any repository made by today's `main` will meet friction 1 at the next schema change, as `init` writes no identity baseline.
- Friction 2 depends on the folder's name: `docs/decisions` and `docs/adr` were taken by default, `docs/rfcs` and `docs/spec` were not. I did not look for the full list.

## What I did not cover

- Windows, macOS, WSL, and the oldest supported Python and git.
- GitHub itself: the Action, forks, merge queues.
- `docs/user-guide-depth` as a guide to follow.
- Large repositories and slow or failing networks, beyond a missing remote.
- A real newcomer: I typed through a script, so hesitation and reading time are not measured.
