# KBG-3 — Serve a knowledge folder

Outside a clone, Tessera's engine serves a knowledge folder: the Knowledge base files in it, merged when it starts, to
any agent through the MCP door and to `tessr` on the command line. Nothing is fetched and nothing is written but the
engine's own cache; the folder can be read-only.

```sh
tessr system mcp --kb kb
```

## 1. The folder

The engine serves the folder `--kb` names, else the one `TESSR_KB_DIR` names, else `.tessera/kb/` in the working
directory or above. The folder holds the files, each with its signature beside it, and the `trust.toml` you write
(KBG-2, section 1). Inside a clone, `tessr system mcp --kb <folder>` serves the folder it names, and a door started
there with no `--kb` serves the clone. `TESSR_KB_DIR` is not read inside a clone. A repository that declares no Scope
exports a file of no Scope: the engine serves it when it serves no other file of the folder, and `tessr kb merge`
refuses it, as every part of a merged file needs a Scope.

On Linux and macOS, a `.tessera/kb/` that the engine finds must be yours or root's, and so must `.tessera/` and the
folder that holds it. Otherwise the command is refused `E-ENGINE-UNREACHABLE`:

- **If you trust its owner,** name the folder with `TESSR_KB_DIR` or `--kb`.
- **To share one with every account of a machine,** have root own the three folders.
- **The owner alone decides,** as for git. A folder of yours that others can write is read, whoever owns the
  files in it.
- **The owner is the one that the file system reports,** even where it gives every file the same one, as a FAT disk or a
  Windows share can. On Windows no owner is checked: name the folder yourself.
- **In a container or a sandbox that maps only some accounts,** all the others show as one, which is never taken for
  you: name the folder, and know that such accounts, if they share a cache directory, are not told apart there.
- **To root,** the folder of another account is refused until root trusts it (UG-19.1).

When it starts, the engine merges every `*.kb.zip` of the folder by the code `tessr kb merge` runs, and serves the
result from memory: a merged file in the folder is read as its parts. What the merge refuses is left out and the rest
merged again, until a merge holds:

- a file that cannot be read whole, whatever is wrong with it or with its name, or whose member differs from its
  manifest or from `merge.json`, is left out whole;
- in a git working tree, a file that is a link, or whose signature is one, is left out whole, `E-ENGINE-UNREACHABLE`
  (KBG-2.1); where the folder or its `trust.toml` is one, every question is refused with that code;
- a file whose signature stands beside it and cannot be read is left out whole, `E-KB-SIGNATURE`, trusted or not;
- a part no pinned key verifies, or older than `not_before`, is left out alone, the other parts of its file served;
- two files the merge cannot serve together, two parts of one Scope or of one repository not marked
  `same_repository`, are both left out;
- a `home` whose part was left out serves nothing: a bare Address would otherwise go to another part.

Every answer names what was left out in `knowledge_base.refused`, each item its `file`, its `part` when one part of
a merged file was left out, and its `code`, so no answer looks whole when something is missing. `tessr status` lists
each part served, then each refusal. A folder that serves no part refuses every question `E-KB-EMPTY`, naming each
file with its code.

The merge is cached under your cache directory, which on Linux and macOS must be yours or root's, keyed by the engine's
build, the trust file's bytes and each file's Digest, so a second start reads no zip. Deleting the cache changes no
answer.

The engine reads the folder once, when it starts. A change to the folder takes effect at its next start: a trust file
placed or edited, a key removed, `not_before` raised, a file added, replaced or removed. Another folder put in its place
is read at the next command. The engine stops itself after 10 minutes with no request. To apply a change at once, stop
it, and the next command starts it again:

```sh
tessr system engine stop --kb kb
```

`--kb` names the folder from any directory, a clone included. A refusal of the folder ends its `next:` line with this
command, the folder's absolute path in place of `kb`.

Revoking a key therefore means redeploying: replace the trust file, then stop the engine. An agent started
anew reaches the engine that runs, which still trusts the old key.

## 2. One part, or several

A folder that serves one part answers as that file served alone, with no Scope in its Addresses. Over two parts or
more, every Address an answer returns is written with its part's Scope, `<scope>::<address>`, in `resolve`, `brief`,
`cites`, `citers`, `list`, `find` and `hint`. A Citation keeps the form its part wrote it in. Cite the scoped Address
a tool returned, never an Address as a text writes it.

An argument names its part by Scope: `docs::ADR-12`, `docs::Ledger`, and for `list` and `find` `docs::adr`. An
Address in a `find` `--where` value is read in the part of the registry asked, written bare or with that part's Scope;
written with another Scope it is refused `E-FIND-VALUE`, as it is in a clone, since a field cites the registries of
its own repository; its `next:` names the registries the field cites, never the value bare. A bare
argument is resolved in the one part that declares it: the part that declares the Address's prefix or the registry
key, or holds the name. Declared by several, it is refused `E-KB-AMBIGUOUS`, which names a scoped candidate for each,
in the order of their Scopes:

```text
tessr: error[E-KB-AMBIGUOUS]: ADR-1: ADR-1 is an address of a prefix several parts of this knowledge base declare, so it names none of them alone
  next: ask again with one of: app::ADR-1, team::ADR-1
```

The candidates follow what each part declares, never what it shows: a part that withholds `ADR-1` is still named, so
the refusal tells no one what a part withholds. A Scope no part has is refused `E-KB-NO-PART`, naming the parts'
Scopes.

`home = "<scope>"` in the trust file gives a bare argument to that part whenever it declares it, and to that part
alone: an Address it declares and does not hold is `E-KB-ABSENT`, never another part's. The answer lists in
`across.also` the other parts that declare the argument, so the choice is visible.

## 3. What other parts add: `across`

An answer about a node of one part is the answer that part's file gives served alone, its Addresses scoped. What the
other parts add stands apart, in `across`, so that plugging in or leaving out a part changes no count, order, page or
score of another part's answer:

- `across.citers`, in `brief` and `citers`: the Citations of other parts that the merge bound to this node,
  `verified`, or `verified-identical` with both commits, each with its citing Entry's title;
- `across.bindings`, in `brief` and `cites`: each of this node's own Citations of another part, with its verdict at
  the merge (KBG-2, section 3), its target by its Scope in this merge and that target's title, and both commits;
- `across.also`, in every answer that resolves an argument: the other parts that declare an argument the home part
  answered.

`find` with words and no registry searches every part's registries and ranks the hits as one list, each hit's
`address` and `registry` scoped. Each hit's score is counted over its own part, so the hits of one part keep the order
that part's file gives them served alone. A hit of a query of one registry holds its `registry` scoped too,
`<scope>::<key>`, which is the argument `find` takes over the folder.

Each list of `across` is cut on its own by the answer's `max_results`, with its own truncation record,
`across.truncated`; `brief` reads it further with `list` set to `across.citers` or `across.bindings` and an `offset`.

## 4. Stamps and trees

An answer about one part carries that part's commit as its `coordinate`. An answer about no single part, `kinds`,
`hint` and `find` with no registry, carries the merge's content identity. `tree` accepts `default`, that part's
commit, its content identity or the merge's; for an answer about no single part, `default` or the merge's identity
alone. Another part's commit is refused `E-KB-TREE`.

`knowledge_base` holds the `identity` of what is served: over one file, or a file of no Scope, that file's own
content identity, as `tessr kb verify` prints it; over several, the merge's, the one `tessr kb merge` prints of the same
folder. It holds `merger_version`, `home`, the parts the answer read, each with its Scope, content identity, commit,
date, fingerprint, publisher and `withholds`, and `refused`. Its `sha256` is the Digest of the one file the folder holds, and `null` when
it holds several: no merged file exists then, only the merge's content identity. No answer states an age: each part's
date says how old its knowledge is.

Over several parts, `kinds` lists the parts first, each with its `exported_as` and `configuration`, then every part's
registries, each with its Scope.

## 5. The hint

The hint reads the text in each part and scopes each item by its part. A bare Address whose prefix several parts
declare, or a name several parts hold, gives one item of class `ambiguous`: its `span` and its `candidates`, with no
address and no title, unless the home part declares it. The answer stays whole: no later call resolves an ambiguity.
A part that does not declare an Address's prefix says nothing of it when another part does. A title or a near match
stays one item per part. A span `<scope>::<address>` is read in its part as that part reads the span alone, in any
case, padded or in a former prefix, `docs::adr-012` as `adr-012`, each item naming the span as written; one whose
Scope no part has is named unresolved.

## 6. Read-only

Every writing command, `check` among them, is refused `E-KB-READONLY`: each part was judged at its export, and no
repository is here. To change what is served, export again, replace the file in the folder and restart the engine.

## 7. Refusals

Each refusal below exits 1 and ends with a `next:` line.

### 7.1. `E-KB-AMBIGUOUS`

A bare Address, registry key or name that several parts declare, with no `home` part declaring it. Ask again with one
of the scoped candidates.

### 7.2. `E-KB-NO-PART`

A Scope no part of the folder has; the refusal names the parts' Scopes.

### 7.3. `E-KB-EMPTY` and `E-KB-TREE`

A folder that serves no part; a `tree` that names another part's commit, or any other tree.
