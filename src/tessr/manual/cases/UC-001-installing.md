# UC-1 — Installing

For whoever puts `tessr` on a machine, or sets Tessera up in a repository, for the first time.

## 1. How do I install tessr, and what does it need?

Install it with `uv`, from Tessera's repository. It needs Python 3.12 or later and git 2.34.1 or later, on Linux, macOS or Windows. The first hour of the guide gives the command, and the way to install without `uv`.

See: [the first hour, step 1](../../../../docs/user-guide/001-start-here.md).

## 2. Does it run on Windows?

Yes. Install it as on Linux, with Git for Windows as your git. Inside WSL, it runs as on Linux, in a clone that lives in the WSL file system.

See: [what the first hour needs](../../../../docs/user-guide/001-start-here.md).

## 3. Which version do I have?

Ask the program. It prints its version and the digest of its build, and needs no repository.

```sh
tessr --version
```

See: [the command line and its help](../../../../docs/user-guide/019-engine-and-command-line.md#4-the-command-line).

## 4. My first command is refused with `E-CONFIG-SOURCE`

Do what its `next:` line says. Most often your clone does not know which branch is your remote's default, as happens in a repository made with `git init`: tell git once, then run your command again.

```sh
git remote set-head origin --auto
```

See: [the first hour, step 2](../../../../docs/user-guide/001-start-here.md), [which version of the configuration counts](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises).

## 5. How do I set Tessera up in my repository?

Run `tessr init` twice. The first run asks what to declare, writes the configuration and installs the commit hooks. You commit and push that file. The second run asks whether to start the numbers on your remote, then creates each Registry's folder and its Ledger. In a fork or a copy, answer no. An agent asks its user. Each run ends with the command to run next.

```sh
tessr init
```

See: [the first hour, steps 3 and 4](../../../../docs/user-guide/001-start-here.md), [setting up with init](../examples/EX-001-tessr-init.md), [what init writes and what it refuses](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes).

## 6. My Default branch is protected, and the push that init asks for is refused

Land the configuration through a pull request instead. Once it is merged, fetch, and run `tessr init` again: it goes on from there.

See: [the first hour, step 4](../../../../docs/user-guide/001-start-here.md), [which version of the configuration counts](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises).

## 7. My repository has no remote, or I work alone and offline

You can use Tessera with no remote, in Local mode: the numbers are then kept in your clone alone. You can publish them to a remote later. With a remote you cannot reach for a while, take a Provisional id, which becomes a final number once you are back.

See: [Local mode, and publishing to a remote later](../../../../docs/user-guide/017-the-ledger.md#4-working-with-no-remote), [drafting with provisional ids](../../../../docs/user-guide/003-drafts-and-agents.md).

## 8. My repository already holds numbered documents

Tessera takes them where they are: no file is renamed or edited. `tessr init` proposes a Registry for each folder of documents it recognises, and its second run gives each file the number its name already states. For a folder it does not recognise, it prints the command that declares it; records at the repository root are taken where they stand too. See the whole proposal first.

```sh
tessr init --plan
```

See: [the folders init recognises](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [which existing files a new Ledger adopts](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [the verbs for documents you already have](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [writing the configuration from the folders already there](../examples/EX-001-tessr-init.md#2-write-the-draft-configuration-from-the-folders-already-there).

## 9. My documents follow a numbering of their own, or none

Declare the folder as it is. `tessr setup declare` proposes the naming that fits your files, and lists those with no number. Once the declaration is on your Default branch, `tessr adopt` numbers the rest, in place. An agent can survey a large repository with the mapping skill, and show you each choice.

```sh
tessr setup declare <folder> --prefix <PREFIX> --plan
```

See: [what setup declare takes, prints and refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [what adopt numbers and what it refuses](../../../../docs/user-guide/002-existing-documents-and-debt.md#1-adopting-what-is-there), [what the mapping skill has an agent do](../../../../docs/user-guide/002-existing-documents-and-debt.md#4-what-debt-does-not-cover), [declaring a Registry over a folder](../examples/EX-002-tessr-setup-declare.md#2-declare-a-registry-over-a-folder-of-notes-already-there).

## 10. Does Tessera need a server or an account?

No. It uses your own git remote, where the numbers live beside your branches, and fetches from another repository only when you declare that repository's Scope. The guide lists everything that leaves your machine.

See: [what leaves the machine](../../../../docs/user-guide/017-the-ledger.md#3-what-leaves-your-machine), [where numbers live](../../../../docs/user-guide/017-the-ledger.md#1-where-numbers-live).

## 11. What does init write into my repository and my clone?

It writes one configuration file that you commit, and the four hooks that check each commit, each merge and each rebase in your clone. The second run adds each Registry's folder, and its Ledger on your remote. The guide lists every file, and what your clone keeps to itself.

See: [what init writes](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md), [what stays when you remove Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 12. I want to see what a command would do before it changes anything

Add `--plan`. A plan writes nothing, and prints what the command would do. Most commands that write take it, the setup ones included.

```sh
tessr init --plan
```

See: [plan before you change many files](../../../../docs/user-guide/001-start-here.md#4-the-rule-behind-most-surprises), [seeing what init would write](../examples/EX-001-tessr-init.md#4-see-what-a-run-would-write-writing-nothing).

## 13. I am an agent with no terminal, and init refuses with `E-INIT-ASK`

`tessr init` asks its questions at a terminal. Without one, its refusal names the two ways through: when the repository's owner takes every default, `--defaults` drafts the configuration with no question; otherwise print its proposal with `--plan`, show it to the owner, and save it, answered, as `.tessera/registries.toml`.

```sh
tessr init --defaults
```

See: [what init writes and what it refuses](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [setting up with init](../examples/EX-001-tessr-init.md).

## 14. A colleague set Tessera up, and I have just cloned the repository

Install `tessr`: its commands work at once in your clone. Then install the hooks, which git never copies: until you do, your commits are not checked, and a notice says so. With Claude Code, also load the plugin the repository holds.

```sh
tessr setup hooks
```

See: [installing the hooks in a new clone](../examples/EX-006-tessr-setup-hooks.md#2-install-the-hooks-that-check-every-commit-in-a-new-clone), [the commit hook, and a clone with no hook](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [loading the Claude Code plugin](../../../../docs/user-guide/006-your-agent.md#2-the-claude-code-plugin).

## 15. How do I get Tab completion in my shell?

Ask `tessr` for the script your shell loads. It completes commands and your Registry keys. The help of the command gives the line to add for bash, zsh and fish.

```sh
tessr system completion -h
```

See: [the completion script](../examples/EX-037-tessr-system-completion.md), [the command line and its help](../../../../docs/user-guide/019-engine-and-command-line.md#4-the-command-line).

## 16. I upgraded tessr. What do I do in my repositories?

`tessr` has no command that upgrades it: install the new commit over the one you have, with the line the guide gives for `uv` or for `pip`. Then, in each repository, run `tessr setup agents` again and commit what it changes; in each clone, run `tessr setup hooks`, which rewrites a hook another version wrote; and move your CI's pin to the same commit. Keep one version across a team, or two people rewrite each other's files.

See: [upgrading tessr](../../../../docs/user-guide/001-start-here.md#6-upgrading-and-uninstalling), [one tessr version across your team](../../../../docs/user-guide/006-your-agent.md#2-the-claude-code-plugin), [pinning the Action](../../../../docs/user-guide/011-ci.md#1-adding-the-check), [the commit hook](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).

## 17. The commit is refused `E-HOOK-TESSR`, or says `tessr: not found`

The hook runs `tessr`, and the program that made your commit did not find it. That happens in a git client started outside your shell, or once `tessr` is uninstalled. The hook refuses the commit with `E-HOOK-TESSR`, and its `next:` installs `tessr`; a hook an earlier build wrote leaves the shell to say `tessr: not found`. Put the folder that holds `tessr` on that program's path, or remove the hooks from this clone.

See: [the commit hook: what it runs](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks), [uninstalling tessr](../../../../docs/user-guide/001-start-here.md#6-upgrading-and-uninstalling), [the first hour, to back out](../../../../docs/user-guide/001-start-here.md).

## 18. My documents are in several folders, or my repository holds several projects

One configuration at the root serves the whole repository. Each folder of documents is a Registry of its own, wherever it sits, with a prefix no other Registry uses. Declare each one over its folder.

```sh
tessr setup declare <folder> --key <key> --prefix <PREFIX>
```

See: [one configuration per repository](../../../../docs/user-guide/015-configuration.md), [storage keys](../../../../docs/user-guide/015-configuration.md#3-the-keys-you-set-most), [declaring a Registry over a folder](../examples/EX-002-tessr-setup-declare.md#2-declare-a-registry-over-a-folder-of-notes-already-there), [the folders init recognises](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes).

## 19. Does it work with a git host other than GitHub?

Yes. Tessera needs only git and a remote that accepts its refs beside your branches. Only the ready-made pull request check is GitHub's: on another CI, you run the same few commands yourself.

See: [what leaves the machine](../../../../docs/user-guide/017-the-ledger.md#3-what-leaves-your-machine), [what the Action does not do, and another CI](../../../../docs/user-guide/011-ci.md#5-on-another-ci-system).

## 20. I don't know Tessera well and I'm afraid of breaking things

Work on a branch in drafting mode. While you draft, nothing you run takes a number, binds a name or ends a document for anyone else: Tessera refuses whatever would, and your pull request stays red. Review `tessr draft stop --plan`, which lists what the validation gives and what lands with your branch, then run `tessr draft stop`, commit what it wrote, push, and merge. To drop the draft instead, delete the branch.

```sh
git switch -c my-work && tessr draft start && git add .tessera && git commit -m "Draft every act"
```

See: [drafting every act of a branch](../../../../docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch), [a branch from start to landing](../examples/EX-040-tessr-draft-start.md).

## 21. Will init overwrite my existing commit hook?

No. `tessr init` and `tessr setup hooks` never overwrite a hook they did not write, whether husky, lefthook or a `core.hooksPath` folder holds it: they keep it, write the other hook, and name the one line to add to it, or to the tool's configuration when the tool generates the hook. Until that line is there, commits in this clone are not checked.

See: [a hook Tessera did not write](../../../../docs/user-guide-depth/007-check-and-the-commit-hook.md#312-a-hook-tessera-did-not-write), [the hooks](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).
