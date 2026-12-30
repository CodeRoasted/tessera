# UG-20 — Errors and exit codes

This guide lists no error code one by one. The program does that itself, for the version you run:

```
$ tessr explain E-CITE-UNKNOWN
E-CITE-UNKNOWN, exit 1
A Citation names an id the Ledger view of its Registry does not hold. Above the
view, the number may have been granted in another clone since the last fetch,
so fetch before anything else, and never mint to make it resolve: a mint grants
the next number, never the one cited. An id written as an example goes in a
code span, a line of fixtures takes tessr:ignore <reason>, and a file of
fixtures goes in citations.exclude.
see: docs/user-guide-depth/020-errors-by-code.md#37-citations-and-links in Tessera's source repository
```

It answers with no repository, for every code `tessr` can print.

In depth: UGD-20 (where each code points, its cases and its `next:`, area by area).

## 1. The shape of an error

<!-- replay: not run: the shape of an error, written with placeholders -->

```
tessr: error[<CODE>]: <where>: <what is wrong>; expected <x>, found <y>.
  did you mean: <a command>
                "<its title>"
  next: <what to do>
  after: <what to do once that is done>
```

- The code never changes. The word after `E-` names its area.
- `<where>` is a file with its line and column, a key of the configuration, a ref, or an argument.
- `did you mean:` names near candidates. A suggestion is never the answer: read it before you write it in.
- `next:` is the action to take first. UG-7 says how to read one.
- `after:` stands under few errors. It says in words what is left to do once the `next:` is done, often with what its
  command gave you.
- From a subfolder, each command starts with `cd` and the top of your repository, so that it runs where you are. With
  `--json`, run the commands from the top.
- A refusal of a history read that finds numbers given to two documents ends with a `history:` line, which names the
  Horizon that would clear them all and what it leaves read.

With `--json`, the same refusal is an `error` object, beside `exit`, `coordinate` and `engine_version`, with `code`,
`location`, `message`, `expected`, `found`, `next` and `suggestions`, and `after` when a line follows it, `after:` or
`history:`. `tessr check --json` lists its findings under `errors`, each such an object.

## 2. Exit codes

| Exit | Means | Where the fix is |
|---|---|---|
| 0 | nothing is wrong | nowhere |
| 1 | refused: your files, the configuration or the request has a defect | in your files, your configuration or your command |
| 2 | Tessera could not judge: git, the remote, the engine or the clone's history is missing or out of reach | in your environment |
| 130 | you interrupted, with Ctrl-C, a door or a command that was waiting for your answer | nowhere: nothing was judged |

## 3. The families, and where each is at work

| Codes | About | Chapter |
|---|---|---|
| `E-INIT-*`, `E-CONFIG-*` | setting up, and the configuration | UG-1, UG-15 |
| `E-CITE-*`, `E-LINK-*` | a Citation or a relative link | UG-7, UG-8 |
| `E-ENTRY-*`, `E-ADOPT-*`, `E-RETIRE-*` | a document's number and its state | UG-7, UG-9 |
| `E-DRAFT-*`, `E-MOVES-*`, `E-SYNC-*` | drafts and the lines of `.tessera/moves` | UG-3, UG-9 |
| `E-DEBT-*` | an item of the debt list | UG-2 |
| `E-CHECK-*`, `E-HOOK-*` | what `check` could not judge, and the commit hook | UG-7, UG-11 |
| `E-NAME-*` | a declared name | UG-12 |
| `E-SHAPE-*` | a document that does not fit its Registry's shape | UG-14 |
| `E-FORM-*`, `E-MIGRATE-*`, `E-MOVE-*`, `E-CONVERGE-*` | file names, forms, and a Registry that changes | UG-16 |
| `E-MINT-*`, `E-ALLOC-*` | taking a number, and the Ledger on your remote | UG-17 |
| `E-RESET-*` | a red button | UG-18 |
| `E-ENGINE-*`, `E-CLIENT-*`, `E-CLI-*` | the engine, a stale client, a command line | UG-19 |
| any other | | `tessr explain <CODE>` |

More: `tessr explain <CODE>`, `tessr explain UC-3` (a commit refused), `tessr explain UC-3.12`.
