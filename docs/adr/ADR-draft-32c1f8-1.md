# ADR-draft-32c1f8-1 — No file that Tessera names itself is read or written through a link out of the clone

## 1. Context

Whoever opens a pull request chooses the bytes of every file in it, and can put a link in the place of any of them. A
reviewer, an agent and a CI job then run `tessr` on that tree. Two things went wrong, measured on 2026-12-24:

| What the link did | An example | What came of it |
|---|---|---|
| it showed a text | `.tessera/registries.toml` replaced by a link to a file outside | `check` printed the name of a key of that file |
| it copied a text in | `AGENTS.md` replaced by a link to a file outside | `tessr setup agents --edit AGENTS.md` wrote that text into the tree, and its `next:` line commits and pushes it |

## 2. Decision

### 2.1. No link leads a file that Tessera names itself out of the clone

These rules hold in the working tree. A staged tree and a commit hold a link as the text of its target, which is all
that is read there.

- **What leads out.** A path of the working tree leads out when its links, those of the folders above it and its own,
  end outside the working tree or in a git directory. So `AGENTS.md`, a link to `.git/config`, leads out: that file can
  hold a token. The rule looks at where the path ends, never at what stands there, nor whether anything does.
- **A file that Tessera names itself is neither read nor written where its path leads out.** These are the files whose
  names come from `tessr`, and neither from git's list of the tree nor from the person who types the command:
  `.tessera/registries.toml`, `.tessera/ignore.toml`, `.tessera/moves`, `.tessera/.gitattributes`, `.gitattributes`,
  `views.toml` where the command names no other, and each file that `tessr setup agents` manages, `llms.txt` among them.
  So are a hook where `core.hooksPath` names a folder of the working tree, and `.tessera/kb` with its `trust.toml` in a
  git working tree where no option and no variable names the knowledge folder. The command that needs one is refused, and
  each door gives the refusal. So no byte of the target is in an answer, a message, a plan, a log, a record or a file
  that `tessr` writes. A key that the target holds would otherwise be named in the log of a CI job.
- **The refusal** is `E-ENGINE-UNREACHABLE`, `found` naming the path, the link on it and the text of that link, which the
  tree itself holds. Its `next` is `make <link> a file of the clone, not a link, then run the command again`, or `a folder
  of the clone`. It comes before a file is written and before a number is taken.
- **For root, every link counts as one that leads out**, and `tessr` looks at nothing that it names (ADR-3.2.2). The
  rules of this section hold for root with that reading.
- **`tessr status` does not need the files of `setup agents`.** Where one of them leads out and the command manages
  another, `notice[agents]` names it, unread.
- **A link inside the clone is followed** when its file is read. When the file is written, the link is replaced and never
  followed (ADR-3), but for the next rule.
- **A file that `setup agents` manages and that is a link to another such file is left alone, always.** `CLAUDE.md`, a
  link to `AGENTS.md`, is one text under two names. The block goes into the one that is a file, no question is asked of
  the other, and neither `--edit` nor a later run turns the link into a copy.
- **A hooks folder outside the clone** stays the account's own choice, where its own `core.hooksPath` names one: no pull
  request makes that choice.

## 3. Why

- **Why the rule stops at the edge of the clone.** Some repositories keep `.claude/skills` as a link to a folder that
  several agents share. Refusing every link would end a use that harms nobody.
- **Why a link that leads out is refused, and not read as absent.** Read as absent, a configuration is one with nothing
  declared, and an ignore list one with no item. The verdict would then be of another tree, with nothing said.

**What breaks if this is wrong.** A read left out of section 2.1 puts a secret of the machine in a public log.

## 4. Consequences

- A clone whose configuration is a link to a file outside it is refused by every command that reads its working tree.
- A project that shares its `AGENTS.md` between clones by a link to a file outside them is refused by `tessr setup
  agents` until that file is one of the clone.

## 5. Alternatives rejected

- **Reading a file through a link and marking the text as foreign.** The text would still be in a commit.

## 6. Acceptance criteria

- AC-draft-32c1f8-12 — No file Tessera names itself is read through a link out of the clone, and nothing of its text is shown
