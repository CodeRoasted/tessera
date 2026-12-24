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
- **The refusal** is `E-ENGINE-UNREACHABLE`, `found` naming the path, the link on it and the text of that link, which
  the tree itself holds. Where the link is a folder above the file, its `next` is `make <link> a folder of the clone,
  not a link, then run the command again`; section 2.2 gives the other. It comes before a file is written and before a
  number is taken.
- **`tessr status` does not need the files of `setup agents`.** Where one of them is refused, by this section or the
  next, and the command manages another, `status` goes on and exits 0, and `notice[agents]` names that file, unread.
- **A link in the place of a folder above the file** is followed inside the clone. Section 2.2 rules a link at the
  file's own name.
- **`AGENTS.md` and `CLAUDE.md` may be a link to each other**, and that link is left alone, always: it is one text under
  two names. The block goes into the one that is a file, no question is asked of the other, and neither `--edit` nor a
  later run turns the link into a copy.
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

### 2.2. A file that Tessera names itself is no link, wherever the link leads

A pull request can link such a file to a secret inside the clone: an ignored `.env`, or the credential file that a CI
job writes there. So where one of the files of section 2.1 is itself a link that ends inside the clone, the command that
needs it is refused too, before the target is opened.

- **Nothing else is asked**: neither whether git tracks the link or its target, nor whether git ignores it, nor who made
  the link. The file is opened with no link followed at its name.
- **One exception: `AGENTS.md` and `CLAUDE.md` to each other** (section 2.1). The link leads straight to the other name,
  and what stands there is no link. A link that goes through a third name is refused, and so are both files where each
  is a link to the other. No other file has an exception: neither `llms.txt` nor a skill may be a link to either. `tessr
  setup agents` itself writes no link.
- **A link in the place of a folder above the file** is followed inside the clone. The file at its end still bears the
  name that Tessera gave, which a secret does not.
- **The refusal** is `E-ENGINE-UNREACHABLE`, exit 2. It names the file, says that it is a link, and gives the text of
  the link. Its `next` is the same wherever the link leads, out of the clone too, and has two ways out, since the
  command cannot know who made the link: `if you made this link, put the text in <file> itself, then run the command
  again (another name may be a link to <file>); if someone else's change brought the link, remove it, and copy nothing
  from where it leads`. With the first alone, an agent would copy a secret into a file that it then commits.
- **What it does not hold off.** A CI job that writes a secret over a file that the pull request carries has given it to
  that pull request, with no link at all.

## 3. Why

- **Why the rule stops at the edge of the clone.** Some repositories keep `.claude/skills` as a link to a folder that
  several agents share. Refusing every link would end a use that harms nobody.
- **Why a link that leads out is refused, and not read as absent.** Read as absent, a configuration is one with nothing
  declared, and an ignore list one with no item. The verdict would then be of another tree, with nothing said.

- **Why no link at the file's own name, and not one to a tracked file.** Git can track a file in cipher that a filter
  puts in clear on the disk, and `setup agents` then copied the clear text into a file that `git add` takes. A question
  about the link alone fails too: after `git reset`, the link of a pull request stays in the working tree and git no
  longer tracks it.
- **Whom section 2.2 refuses.** Of 735 public projects with an `AGENTS.md` or a `CLAUDE.md` at their root, read on
  2026-12-24, 102 link one to the other, which stays. 5 link one or both to another file of the clone, and none links
  one out of it. Followed, such a link had `setup agents` turn one text into several copies.

**What breaks if this is wrong.** A read left out of section 2.1 puts a secret of the machine in a public log.

## 4. Consequences

- A clone whose configuration is a link to a file outside it is refused by every command that reads its working tree.
- A project that shares its `AGENTS.md` between clones by a link to a file outside them is refused by `tessr setup
  agents` until that file is one of the clone.
- A project whose `AGENTS.md` or `CLAUDE.md` is a link to another file puts the text in `AGENTS.md`, and makes the other
  names links to it, before `tessr setup agents` serves it.
- A clone whose configuration is a link to another of its files is refused by every command that reads its working tree.

## 5. Alternatives rejected

- **Reading a file through a link and marking the text as foreign.** The text would still be in a commit.

## 6. Acceptance criteria

- AC-draft-32c1f8-12 — No file Tessera names itself is read through a link out of the clone, and nothing of its text is shown
- AC-draft-5a18af-1 — A file that Tessera names itself is refused where it is a link, wherever it leads
