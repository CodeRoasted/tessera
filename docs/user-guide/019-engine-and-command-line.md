# UG-19 — The engine, the command line and determinism

Every `tessr` command, the commit hook, your editor and the MCP door are served by one background process per clone,
the Tessera engine. You never start it. This chapter says what you see of it, and what a script can rely on.

In depth: UGD-19 (the Derived index, the record cache, what is byte-identical).

## 1. The engine

The first command that needs the engine starts it, and it stops itself after 10 minutes with no request.

<!-- replay
git init -q --bare -b main acme.git
mkdir acme && cd acme && git init -q -b main
mkdir -p docs/decisions
printf '# DEC-1 — Use Postgres\n' > docs/decisions/DEC-1.md
git add . && git commit -q -m "Decisions"
git remote add origin ../acme.git && git push -q origin main && git remote set-head origin --auto > /dev/null
tessr init --defaults > /dev/null
git add . && git commit -q -m "Declare Tessera registries" && git push -q origin main
tessr init > /dev/null
tessr status > /dev/null
-->
<!-- replay: in acme -->

```
$ tessr system engine status
engine running for <root>/work/acme
  pid       <pid>
  version   <version>, API 1, build <build>
  started   <started>, up 0 s
  stops     after 10 min with no request; the next command starts it again
  log       <root>/work/acme/.git/tessera/engine.log
  kept      nothing asked yet
  native    none; in Python: command (no native build for this platform), search (no native build for this platform), hint (no native build for this platform)
```

`kept` says what proved the answer to your last `tessr find`, `tessr brief` or Prompt hint. `native` lists the parts of
`tessr` that run as native programs, then those that run in Python, each with the reason. Neither changes an answer.

Each working tree has its own engine, lock and log. After an upgrade, the first command stops the engine of the old
build and starts one of the new.

When a code starts with `E-ENGINE-`, your files are not at fault. Do what its `next:` line says. If the code comes
back, run `tessr system engine status`, then `tessr system engine stop`: the next command starts a new one. After an
answer lost during a write, read `tessr status` before you send the command again. `E-ENGINE-INTERNAL` is a defect of
`tessr`: report it with the engine's log.

These environment variables, set per user, are read when the engine starts:

| Variable | Default | Sets |
|---|---|---|
| `TESSR_ENGINE_IDLE_SECONDS` | `600` | the idle period after which the engine stops |
| `TESSR_MINT_RETRY_SECONDS` | `30` | how long a mint retries when other clones keep winning, at least eight attempts; `0` refuses at the eighth lost attempt |
| `TESSR_RECORD_CACHE_BYTES` | `67108864` | the memory the engine's cache of records may use |
| `TESSR_NATIVE` | `command,search,hint` | the parts of `tessr` that may run as native programs; `0` runs all of them in Python |

Run `tessr system engine stop` after changing one. Each command also reads `TESSR_NATIVE` for its own part, `command`.

On Linux x86-64, a `tessr` installed from its wheel runs `tessr find`, `tessr brief` and the Prompt hint as a native
program, so a warm answer does not wait for Python to start. Every other command runs in Python, and so does every
command on another platform or installed from source.

A native answer is the Python one, with three exceptions:

- With no `git` on your `PATH`, the native program still answers while an engine runs. Python refuses `E-GIT`.
- If you install a second `tessr` that takes the first one's place in the same Python, the native program may answer as
  the first one until the next other `tessr` command that you start, `tessr status` for example.
- If your prompt reaches the hook late and no hint comes, the native program may print no line (UGD-6.8.4).

One engine serves the native program of one install. If two installs of `tessr` work in one clone, the second one's
commands run in Python, and `tessr system engine status` says `another install's engine serves this clone`. Run
`tessr system engine stop`, then a command of the install you want served.

## 2. The cache

Each clone keeps a Derived index in `.git/tessera/index/`: a cache of what `tessr` computed from your documents and
their history. It is never committed and never pushed. Deleting it changes no answer, only how long the next one
takes:

```
$ tessr system index rebuild
derived index deleted; answers are recomputed on demand
```

The first check of a fresh clone is the expensive one, because it reads your history. A repository with a
commit-graph that holds Bloom filters builds it faster: `git commit-graph write --reachable --changed-paths`. Tessera
never writes one itself.

## 3. The same bytes everywhere

Two clones at the same commit, with the same ledger heads and the same `tessr` version, print the same bytes for a
script. Every answer carries a stamp that names those inputs, so when two outputs differ, compare the stamps first.
No model chooses any part of an answer: every byte Tessera serves is a document's own text, or derived from it
deterministically.

## 4. The command line

- `tessr help` lists the commands, `tessr help --all` every one, and `tessr <command> -h` describes one with its
  examples.
- Every command takes `--json`, which prints one object. The `exit` field holds the exit code. A refusal holds an
  `error` object, with `code`, `location`, `message`, `expected`, `found`, `next` and `suggestions`; `check` lists its
  findings under `errors` (UG-20).
- Most commands that write take `--plan`.
- `--verbose` on `check`, `brief`, `resolve` and `status <registry>` prints the stamp in full.
- A title that starts with `-` goes after `--`: `tessr mint decisions -- -Retry`.
- `tessr --version` prints the version and the build, and needs no repository.
- `tessr system completion -h` gives the line that turns on Tab completion in bash, zsh and fish.
- `tessr system graph --json` exports your documents, their citations and your declared names as one JSON document.

Colour on a terminal is described in UG-5.

More: `tessr help system engine status`, `tessr explain UC-3.23`, `tessr explain UC-5.14`, `tessr explain UC-6.26`.

## 5. A folder above your clones

A command reads the Tessera clone its folder lies in. Run in a folder that is no Tessera clone, such as a folder of
several repositories, it looks for the Tessera clones 1 or 2 levels below it:

- **One is found:** the command reads it as if you had run it there. Every path it prints is written from your folder,
  `widget/docs/decisions/DEC-1.md`; its first line, `clone: widget, below this folder`, names the clone, and with
  `--json` the field `clone` does. From there `tessr` only reads: `brief`, `resolve`, `status`, `check` and `system
  hint`, and the MCP door. Any other command is refused `E-ROOT-WRITE`, its `next:` the same command run inside the
  clone, `cd widget && tessr mint decisions "Use Postgres"`.
- **Several are found:** none is chosen. `E-ROOT-CLONES` names them, at most 10; run the command inside the one it is
  about.
- **The folder is too wide:** the search reads at most 10 000 directory entries, and past them it reads no clone,
  `E-ROOT-WIDE`.

The search never enters a name that begins with `.`, a symbolic link or a clone, and reads no ignore file. A clone
whose `.tessera/registries.toml` was deleted is refused `E-CONFIG-SOURCE`, never looked past. `tessr init` and `tessr
setup` act on the repository their folder lies in, and never look below it.
