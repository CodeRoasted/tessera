# KBG-2 — Merge files

Each repository exports its own Knowledge base file. To read several repositories as one, put their files in one
knowledge folder with a trust file, and merge them: `tessr kb merge` writes one file that keeps each repository's file
whole as a part, tells the parts apart by their Scope, and judges again each Citation one part makes of another. It
reads the files alone: no repository, no git, no network.

```sh
tessr kb merge kb --out merged.kb.zip
```

## 1. The folder and its trust file

The folder holds the files, each `<name>.kb.zip` with its signature beside it, `<name>.kb.manifest.json.sig`, and a
`trust.toml` that you write, never one downloaded with the files:

```toml
schema = 1

[teams.platform]
key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI… platform-ci"

[teams.docs]
key = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI… docs-ci"
scopes = ["docs"]
```

- Each part must be signed by a key a team pins, in the namespace `tessera-kb`, as the publisher signs the manifest
  the export writes beside the file: `ssh-keygen -Y sign -n tessera-kb -f <key> <name>.kb.manifest.json`. A team's
  `scopes`, when given, names the scopes its key may sign.
- `[files."<file>.kb.zip"] trusted = true` reads that file of the folder unsigned. For a merged file, it reads every
  part of it unsigned, signed or not: it vouches for the file, never for a part of it. A signature beside the file that
  cannot be read still refuses it, `E-KB-SIGNATURE`. The key is the file's whole name, `tessera.kb.zip`, never
  `tessera`: a key that does not end `.kb.zip` is refused `E-KB-TRUST`. A key naming a file the folder does not hold
  does nothing, so taking a file out of the folder needs no edit of the trust file.
- In a git working tree, the folder, the files in it and the folders above it are no links: a pull request could make
  one lead to a private file, and mark that file trusted. The merge is then refused `E-ENGINE-UNREACHABLE`, exit 2: copy
  the file in. A file that you give by its path to `tessr kb text`, `verify` or `import`, to `--trust`, or to the MCP
  door's `import`, is refused in the same way. Outside a git working tree, links are followed.
- `not_before = "YYYY-MM-DD"` refuses a part whose commit is older.
- `home = "<scope>"` names the part a bare Address in a question goes to first; the merged file records it.

With no folder named, the merge reads the one `TESSR_KB_DIR` names, else `.tessera/kb/` in the working directory or
above, if it is yours or root's (KBG-3.1). Inside a clone it finds none, and is refused `E-KB-IN-CLONE`: name the
folder. The merged file is written to `--out`, `merged.kb.zip` by default, and never inside the folder, where the next
merge, and the engine of that folder, would read it as one more input.

## 2. Parts and scopes

Each part keeps the Scope it was exported as. Two parts of one Scope are refused `E-KB-MERGE`: rename one in the trust
file, `[files."<file>.kb.zip"] scope = "<new>"` for one repository's file, or `[files."<file>.kb.zip".parts.<scope>]
scope = "<new>"` for a part of a merged file, keyed by the Scope that part holds in it. A merged file can be merged
again: its parts are taken whole, and its own renames and home are not kept, so each part starts again from the Scope it
was exported as.

Two parts are of one repository when their fingerprints are equal, or when both views declare the same `repository`
URL: two views of one repository, or two exports of it. They are refused `E-KB-MERGE` unless the trust file marks both
`same_repository = true`.

A part's Scope must never name another repository than the one its citing parts mean by it. If an open Citation in one
part writes the Scope `lib`, and the part of Scope `lib` in the merged file is not the repository that Citation was
verified against, the merge is refused `E-KB-MERGE`, naming the Citation: rename that part.

A part finds the repository it cites by the fingerprint its export recorded for the Scope, so each repository's
fingerprint must exist, and be fetched by every repository that cites it, before those repositories export (KBG-1.5).
A part exported while the repository it cites had no fingerprint records none: if a part of that Scope is merged beside
it, the merge is refused `E-KB-MERGE`, naming the Citation. Create the fingerprint in the cited repository (`tessr
system identity`), fetch it in the citing one (`tessr system fetch`), and export the citing part again.

## 3. Citations between parts

Each Citation of another repository that its part's export verified is judged again against the part of that
repository, found by its fingerprint, never by its Scope's name. `bindings.jsonl` holds one line for each, with one
verdict:

| Verdict | When |
|---|---|
| `verified` | the part is at the commit the Citation was verified at, and holds the cited node |
| `verified-identical` | the part is at another commit, and the cited node's text, state, successor and names are the same: a Digest of them, written at the export, equals the one the merge computes |
| `foreign-changed` | the part is at another commit, and that Digest differs: what was cited changed since |
| `unverified` | `not-comparable`, the part's view cut or rewrote the cited node; `no-part`, no part is of that repository; `ambiguous`, several are, and not one alone is at the cited commit |
| `absent` | the part's view does not show the cited node, or its repository does not hold it at that commit |

A Citation its export left `unverified` or `refused` is not judged again: it keeps its export's verdict. At the cited
commit itself, two files whose Digests of one node differ disagree about that commit, and the merge is refused
`E-KB-MERGE`, naming both: export them again.

To have every Citation `verified`, export the cited repository at the commit the citing one fetched, which its file's
stamp names under `stamp.scopes.<scope>.tip`.

## 4. What the merged file holds

The merged file is a zip of `merge.json`, `README.md`, `bindings.jsonl`, then each part under `parts/<scope>/`: its
five members and its signature, byte for byte as its publisher wrote them, so anyone can still verify each part with
its publisher's key:

```sh
unzip -p merged.kb.zip parts/docs/manifest.json > m.json
unzip -p merged.kb.zip parts/docs/manifest.json.sig > m.json.sig
ssh-keygen -Y verify -f allowed_signers -I docs -n tessera-kb -s m.json.sig < m.json
```

`merge.json` names each part: its Scope, the Scope it was exported as, its content identity, its commit and date, its
repository's fingerprint and URL, its view, whether it withholds, and the fingerprint of the key that verified it,
`null` for a part read unsigned. The merged file's content identity is the Digest of `merge.json`: the same parts under
the same trust file give the same `merge.json`, so the same content identity, whatever the order of the files or how
the merges were grouped. As for an export, the zip's own bytes are the same only where the deflate library is.

`README.md` tells an agent with no tool but a file reader how to read the parts and the verdicts; each part's own
`README.md` stays its index. `tessr kb text merged.kb.zip` prints the merged `README.md`, then each part's `README.md`
and text. `tessr kb verify merged.kb.zip` checks every member against `merge.json` and each part against its own
manifest; with `--trust`, it names each part's publisher.

A merged file holds every part's bytes: it is as private as its most private part.

The engine serves a knowledge folder by this same merge, a merged file in it read as its parts (KBG-3).

## 5. Refusals

Each refusal writes no file, exits 1, or 2 for a link or for another account's folder (section 1), and ends with a
`next:` line.

### 5.1. `E-KB-MERGE`

Two parts of one Scope; two parts of one repository not both marked `same_repository`; a Scope an open Citation writes
that names another part than its target, or a Scope whose repository had no fingerprint when the citing part was
exported; a rename naming a part a merged file does not hold, or the Scope and `same_repository` of one part written on
a merged file; a `home` naming no part's Scope; two files that disagree about one commit. The location names the files.

### 5.2. `E-KB-SIGNATURE` and `E-KB-STALE`

A part no pinned key verifies, named with its file, and why: no signature, another key, other bytes, another
namespace, a key whose `scopes` leave the part out. A part older than `not_before`.

### 5.3. `E-KB-MEMBER`, `E-KB-FORMAT` and `E-KB-REQUIRES`

A file whose zip is not exactly its members, a member that differs from its manifest or from `merge.json`, a format or
a feature this build does not read.

### 5.4. `E-KB-TRUST` and `E-KB-EMPTY`

No trust file in the folder, or one that is no schema 1, or a `[files."…"]` key that does not end `.kb.zip`, its
`next:` naming the file of the folder the key begins; no `*.kb.zip` file to merge.

### 5.5. `E-CLI-USAGE` and `E-KB-IN-CLONE`

An `--out` inside the folder, or where no file can be written; no folder named inside a clone.
