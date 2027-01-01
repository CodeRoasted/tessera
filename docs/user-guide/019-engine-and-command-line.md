# UG-19 — The engine, the command line and determinism

Every `tessr` command, the commit hook, your editor and the MCP door are served by one background process per clone,
the Tessera engine. A linked working tree (`git worktree`) has an engine of its own. You never start one. This chapter
says what you see of it, and what a script can rely on.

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

Each command is answered with its own environment, whichever commands the engine served before: its git, its settings,
its access to the remote. One thing is shared: what git says of an object. If two different `git` programs serve your
clone, the answer of the first can serve both.

Run `tessr` as the account that owns the clone. `sudo tessr` is refused `E-ENGINE-UNREACHABLE` in every clone and
knowledge folder, and so is `sudo git commit` by the commit hook: run the command without `sudo`.

As root, `tessr` needs a git that checks who owns a clone. Without that check, whoever can write in the folder that
holds a checkout, one of root's own included, can put theirs in its place and have root run their program. So `tessr`
refuses root `E-GIT-VERSION` there, and no option or setting changes that. Update git, or run `tessr` as the account
that owns the checkout. Git has the check since 2.34.4, 2.35.4, 2.36.2 and 2.37.1. Your system can have added it to an
older one: `tessr` tries that git, and serves root if it has the check.

`tessr` asks this when a command begins, not each time that it starts git. So change root's git only when no `tessr`
command of root's runs: let each one end, run `tessr system engine stop` in each clone where root used `tessr`, then
change git. With an unsafe git put in place under a command, root could run somebody else's program.

- In a container that runs as root, install the security updates of its image. `tessr` cannot try an older git where
  root may not give a file to another account: such a container needs one of the versions above.
- In an automated job that runs as root, update git in an earlier step. `git commit` is refused there too, by the commit
  hook.

A container, a CI job or a cron job can run as root on a checkout of yours. `tessr` refuses it `E-ENGINE-UNREACHABLE`,
and says to run it as the account that owns the checkout. That is the safe way. To have root served there instead,
root's git configuration must name the checkout. `tessr` never prints the command for it, since somebody can have put a
checkout of their own at that path:

1. Know what it grants. From then on, git and `tessr` run with root's rights any program that the checkout's git
   configuration names. So everyone who can write in the checkout, or put another in its place, gets those rights. They
   can also have root read and write files of its own, as told below.
2. See whose it is: `ls -ld <path> <path>/.git`. If the owner is not the one that you expect, stop there.
3. As root, run `git config --global --add safe.directory <path>`. `<path>` is the full path, in quotes where it holds a
   space. Do not use a value that ends in `/*`: it names every folder below, and an older git does not read it.
4. Do the same for each folder of `.git/tessera/scopes/` that another account owns.
5. Look at the remote, with `git remote -v`. Where it is a folder of this machine, a path or a `file://` address, root
   is refused at each command that contacts it, in a clone of root's own too, whoever owns the folder. At a push, git
   runs the programs of that repository with root's rights. If you trust everyone who can write there or put another
   folder in its place, take step 3 for the exact path that the refusal gives. A remote by https, http, ssh or git's own
   protocol (`git://`) needs no step. Any other is refused, with a safe git too, and no step changes that: `ftp`, and
   git's remote helpers, such as an address that starts with `ext::`. Give that remote an address of https or ssh.

Root's `tessr` starts no git in a submodule. So a submodule with changes that are not committed does not count among the
paths that differ, in the stamp that root reads. One that stands at another commit does.

As root, `tessr` itself follows no link in a checkout, and in yours it opens no file whose owner and mode keep it from
you. It refuses a checkout whose path holds a `:`. It leaves alone the hooks of a `core.hooksPath` that lies outside the
checkout, and prints the line to add there.

Git keeps no such promise, so trust in a checkout is whole. Whoever can write in its `.git/` can, besides having root
run a program:

- **Read lines of a file of root's.** `.git/packed-refs` or `.git/objects/info/alternates` becomes a link to it, and the
  error of root's own `git` quotes the file. `tessr` refuses such a link when it looks.
- **Have root write over a file.** `.git/FETCH_HEAD` or `.git/config` becomes a link to it, and root's own `git fetch`
  or `git config` writes there. `tessr` writes no `FETCH_HEAD`, and refuses a `config` that is a link when it looks.

And a folder of root's that is closed to others hides nothing in the checkout: `tessr` looks at the mode of each file,
not at that of its folder. Put no private file there.

Root needs the same trust for a knowledge folder that `tessr` finds by itself, a `.tessera/kb/` in the folder where root
works or above it. The path to trust is that of the folder that holds `.tessera/`. A folder that root names with
`TESSR_KB_DIR` or `--kb` is read as it is.

The entries that root's `tessr` writes in your checkout are yours. What it leaves in `.git/` is root's, and can stop
your own commands. Each way out below needs none of root's rights, and none deletes your work.

- **While root's engine runs, and where it leaves a file in `.git/tessera/` that you may not open or write**, your
  commands are refused `E-ENGINE-UNREACHABLE`. The `next:` line says to wait until that engine has ended. Where a file
  is in the way, it then copies what you may read of `.git/tessera/`, and puts the copy in its place. If the line does
  not name `high-water.json` or `doors.json` though the folder holds it, your clone loses that file (UGD-15.13).
- **Where root's git leaves a folder that you may not write in**, git says `insufficient permission for adding an object
  to repository database`, at one `git add` and not at another. `tessr mint`, `tessr system fetch` and the commit hook
  are refused `E-GIT`, and their `next:` line puts a copy of your own in the place of each such folder. Run it while no
  other git or `tessr` runs in the clone, your editor's included. It keeps your commits, branches and stashes. What it
  set aside stays beside, under a name that ends in `.1`: delete what you can of it when you like.
- **Where you may not even read a file that root's git left**, the `next:` line has you copy the whole clone, then work
  in the copy. It holds all that you may read: your commits, branches, tags and stashes, your uncommitted and ignored
  files, your hooks and settings. The line ties your linked worktrees to it. `cp` names each file that it may not read.
  Where one was an object of git's, the next command that needs it is `E-GIT`, and its `next:` line says how to get it
  back. `git restore` brings back a committed file.
- **Where a copy would hide a loss**, the `next:` line says to commit nothing. It names a file that says which branches
  or which numbers your clone holds. Only the account that owns it can give it back to you.

Work in the copy alone from then on. In a repository with no remote, the line also marks the old clone, in
`.git/tessera/left`: `tessr` grants no number there, and its `next:` line names the copy. If you give up the copy,
delete that file and run `git worktree repair` in the old clone. A `tessr` older than the mark does not read it, and
would grant the same numbers in both.

If one of these lines is stopped half-way, run your command again. A disk that is full stops it before it moves a folder
away. If it was killed between its two moves, a folder is missing, and `git` can say that there is no repository. Do
not run `git init`: `tessr` finds the copy, and its `next:` line gives the command that puts it in place.

When a code starts with `E-ENGINE-`, read what the line names, then do what its `next:` line says. Where it names a
file, an owner, a link or a remote, look at that: a new engine changes nothing there. Where it names none, your files
are not at fault. If that code comes back, run `tessr system engine status`, then `tessr system engine stop`: the next
command starts a new one. After an answer lost during a write, read `tessr status` before you send the command again.
`E-ENGINE-INTERNAL` is a defect of `tessr`: report it, with the engine's log where the line names `engine`.

If your agent runs commands in a sandbox, know that a command that can reach the engine can have it run a program outside
the sandbox. On Linux, Claude Code's sandbox gives each command a loopback of its own, so the engine is out of reach. On
macOS, leave its setting `allowLocalBinding` off, as it is by default. Or deny the reading of the file that leads to the
engine, in your own settings (`~/.claude/settings.json`); we have not tried this second way:

<!-- replay: not run: a setting of Claude Code, that no command of Tessera prints or writes -->
```json
{"sandbox": {"filesystem": {"denyRead": ["~/**/.git/tessera/engine.json"]}}}
```

That entry is for the clones below your home folder. For clones elsewhere, add one entry for each folder that holds them,
such as `/srv/clones/**/.git/tessera/engine.json`. Keep the `~/` or the `/` in front: without it, the entry is read below
`~/.claude` and protects no clone.

On Linux and macOS, a `.tessera/kb/` of another account is refused with such a code. If you trust that account, name the
folder in `TESSR_KB_DIR` (KBG-3.1).

Three environment variables, set per user:

| Variable | Default | Sets |
|---|---|---|
| `TESSR_ENGINE_IDLE_SECONDS` | `600` | the idle period after which the engine stops |
| `TESSR_MINT_RETRY_SECONDS` | `30` | how long a mint retries when other clones keep winning, at least eight attempts; `0` refuses at the eighth lost attempt |
| `TESSR_RECORD_CACHE_BYTES` | `67108864` | the memory the engine's cache of records may use |

Each command that writes a number, `tessr mint` or `tessr sync` for example, reads the second one itself. Run `tessr
system engine stop` after you change either of the others.

## 2. The cache

Each clone keeps a Derived index in `.git/tessera/index/`: a cache of what `tessr` computed from your documents and
their history. It is never committed and never pushed. Deleting it changes no answer, only how long the next one
takes:

```
$ tessr system index rebuild
derived index deleted; answers are recomputed on demand
```

The first check of a fresh clone is the expensive one, because it reads your history. A commit-graph does not make it
faster: Tessera reads none.

## 3. The same bytes everywhere

Two clones at the same commit, with the same ledger heads and the same `tessr` version, print the same bytes for a
script. Every answer carries a stamp that names those inputs, so when two outputs differ, compare the stamps first.
No model chooses any part of an answer: every byte Tessera serves is a document's own text, or derived from it
deterministically.

## 4. The command line

- `tessr help` lists the commands, `tessr help --all` every one, and `tessr <command> -h` describes one with its
  examples.
- Every command takes `--json`, which prints one object, except `explain`, `help` and these under `tessr system`: `lsp`,
  `mcp` with no action, `completion`, `complete`, `pre-commit`, `pre-merge-commit` and `post-merge`. `check`, `fix` and
  every refusal hold the exit code in the `exit` field. A refusal holds an `error` object, with `code`, `location`,
  `message`, `expected`, `found`, `next` and `suggestions`; `check` lists its findings under `errors` (UG-20).
- Most commands that write take `--plan`.
- `--verbose` on `check`, `brief`, `resolve` and `status <registry>` prints the stamp in full.
- A title that starts with `-` goes after `--`: `tessr mint decisions -- -Retry`.
- A command that writes refuses an argument that is still a blank, such as `"<title>"`: write what it stands for. `Use <T>
  in types` is a title like any other. A title that is `<T>` or `<=>` alone needs a word beside it.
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
