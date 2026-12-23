# `given-number`: numbers that come from elsewhere, and authors who cannot push

**The chosen design weakens the promise in one case, and says so first.** In a Registry that declares its numbers come
from elsewhere, a number belongs to the first document that *lands* with it, not to the first that asks a Ledger. So:
(a) a landing nobody recorded yet, dropped by a forced push of the Default branch, frees its number; (b) two open pull
requests can state one number, both green, until one lands. In (b) no id ever names two documents. In (a) it can.
Design 1 below has neither, at the price of one act by a maintainer for each document.

Contract: `docs/adr/ADR-draft-a47165-1.md` and AC-draft-a47165-2 to AC-draft-a47165-14. **V**: a command showed it.
**I**: inferred. What a design prints is proposed, never run.

## The need
- Need 2: 9 projects, a mint wrong in all 9. Need 10: 15 projects; 36 of the 76 refused commits were complete documents.
- Of those 36, 19 are in the projects this piece serves (swift-evolution 6, stylecop 4, rust-rfcs 3, ember-rfcs 2,
  go-proposals 2, mastg 1, slips 1). The other 17 (prom-runbooks 10, wstg 4, jabref 3) are not met here.
- Forks are the rule: 247 of the last 290 pull request merges of rust-rfcs, 155 of 216 in swift-evolution (trials).

**How often is one number stated twice?** (V) I walked the first-parent history of ten projects, `git log --no-renames
--diff-filter=AD`, from `trials/src`, on 2026-12-23. The script stays in the scratchpad, `trials/given-number/sim.py`.

| Project | Numbers landed | Files landed as `0000` | A second file landed beside the holder | Holder gone, another file took it | New path in one commit | The read |
|---|---|---|---|---|---|---|
| rust-rfcs | 649 | 205 | 1 | 1 | 7 | 0.5 s |
| ember-rfcs | 271 | 55 | 11 | 2 | 4 | 0.1 s |
| go-proposals | 89 | 0 | 2 | 0 | 1 | under 0.1 s |
| k8s-keps | 693 | 4 | 1 | 0 | 24 | 1.3 s |
| ms-terminal, flat files | 20 | 0 | 1 | 0 | 0 | 0.3 s |
| jenkins-jep | 67 | 3 | 0 | 0 | 0 | 0.1 s |
| peps | 749 | 0 | 0 | 0 | 0 | 3.0 s |
| slips, proposals | 23 | 1 | 0 | 0 | 0 | 0.2 s |
| stylecop | 207 | 0 | 0 | 0 | 0 | 0.3 s |
| swift-evolution | 576 | 47 | 27 | 4 | 11 | 1.8 s |

- Columns 4 to 6 count events, not numbers: ember's 11 are 6 numbers, 5 of them counted again when a file was renamed.
- A tracker does not prevent it: rust 2071, go 25530 and 55022, KEP 2133, terminal 2046. An editor prevents it less.
- "New path in one commit" is a rename or another document under the same number. Only a person can say which.

## Today, in a copy of the Rust case (V, `trials/given-number/today.sh`)
A toy with `text/0001`, `0002` and `4030`, `candidates = "named"`:

| Step | What is printed |
|---|---|
| `tessr mint text "My awesome feature" --plan` | `would mint RFC-4031	text/4031-my-awesome-feature.md` |
| `text/0000-my-feature.md`, staged or committed | `E-FORM-NAME`, `next: if it is no record, exclude it …; if it is one, rename it so that its name states a number no file states` |
| renamed to `4033-…`, committed | `E-ENTRY-UNREGISTERED`, `next: RFC-4033 was never allocated, though the ledgers were just fetched: claim it: tessr adopt …` |
| a citation of `RFC-4040`, open elsewhere | `expected an id up to RFC-4030`, `did you mean: tessr brief RFC-4030`, `next: correct the id` |
| two files 4033 landed, one after the other | red at both; `tessr adopt text --plan` refuses both, `E-ADOPT-DUPLICATE`: nobody holds 4033 |

## Three designs
All three share the key `numbers_from`, the refused mint and the rename of `0000`.

### Design 1, the Ledger first, by a maintainer (on rust-rfcs)
```toml
[registries.rfcs]
prefix = "RFC"
title = "Rust RFCs"
numbers_from = "the pull request that adds the document"
[registries.rfcs.storage]
kind = "directory"
path = "text"
file_name = "{n:04}-{title}.md"
candidates = "named"
```
The pull request is red, `E-ENTRY-UNREGISTERED`, until someone who may push runs `gh pr checkout 4033 && tessr adopt
text/4033-x.md` and starts the job again. The number is in the Ledger before the merge, so the second claim of 4033 is
refused at its `adopt`. Everything exists but the key.

### Design 2, a robot reserves at the opening (on ember-rfcs)
The same configuration, and a workflow on `pull_request_target` that runs a new command, `tessr reserve RFC-1200
--for text/1200-x.md`, with a credential that writes the ledgers. The pull request is green a minute later. The
second claim is refused while both are open. Each pull request that never lands leaves a row, and pull requests far
outnumber documents: rust-rfcs has passed number 4033 with 649 documents.

### Design 3, the landing gives the number (on rust-rfcs and slips) — chosen
The same configuration, and nothing to run. A free number passes on a pull request with a notice. The first document to
land with it holds it, read from the Default branch's history. The next command that writes a Ledger records it.

| | 1, maintainer | 2, robot | 3, landing |
|---|---|---|---|
| Opens | the 9 projects, with one act for each document | the same, no act | the same, no act; a contributor needs no `tessr` |
| Costs | a red pull request and a person with push rights each time; that person must know `tessr` | a write credential in a job strangers start; a new command; GitHub alone | a history read, only where the key is declared |
| Breaks | nothing | `ADR-14`: the gate never writes | `RUL-3` and `RUL-13` as worded |
| Two open claims | seen at the second `adopt` | seen at the second opening | seen at the second's next check after the first lands |
| Forced push of the Default branch | the number stays taken | stays taken | freed if no Ledger recorded it |
| Who can burn a number | who may push | anyone who opens a pull request | who may merge |

## The choice
Design 3. A maintainer of these projects gains nothing from a grant: the number is already given. What they lack is the
refusal of a second document, and design 3 gives it with no act, no credential and no `tessr` on the contributor's side.
Design 1 is what remains if the owner keeps `RUL-3` as it is: the same key, criteria 2 and 3 whole, and 8, 9, 10 and 14 but
for the steps where a free number passes unregistered. (Criteria are named here by the last number of their draft ids.)

It also removes the ground of three judged defects **in such a Registry**, and nowhere else:
- **Defect 1**: no grant before a landing, so no pending row for a printed `relink` to hand over. Rows left from before
  the key are covered by criterion 8.
- **Defect 2**: the `next:` no longer orders a `relink`; it asks which document it is, and names the other Entry that
  lost its file. A person can still answer wrongly. The line is in the diff, for the reviewer.
- **Defect 7**: a fork cannot mint, and what its own Ledger records binds nobody: the upstream's landing decides.

In a counting Registry all three stand as judged, and need their own repair.

## The stories in design 3

### 1. Rust, from a fork
| Who, where | Command | Printed |
|---|---|---|
| author, fork | writes `text/0000-x.md`, pushes, opens the pull request | nothing |
| CI | `tessr check --tree HEAD` | `E-FORM-NAME … next: rename it to the number it was given: git mv text/0000-x.md text/<number>-x.md` |
| GitHub | numbers it 4033 | |
| author | `git mv text/0000-x.md text/4033-x.md`, pushes | nothing |
| CI | the same check | exit 0, `notice[given]: text/4033-x.md states RFC-4033, which no document holds; it holds it once it lands on main` |
| maintainer | the merge button | nothing |
| CI on `main` | `tessr check --tree default` | `✓ 0 findings` |
| anyone, later | `tessr sync`, or any command that writes a Ledger | `recorded RFC-4033 text/4033-x.md, landed at <sha12>` |

rust-rfcs once merged `0000-` files and renamed them after (205, but 5 since 2024). The check now refuses that merge.

### 2. Two pull requests, one number
| Step | Who sees what |
|---|---|
| both open | each green. **Nobody sees it.** No document holds the number yet |
| the first merges | it holds 4033 |
| the second's job runs again | red: `E-ENTRY-TAKEN: text/4033-other.md … RFC-4033 is text/4033-x.md, landed at <sha12>`, `next: rename it to the number it was given: git mv …` |
| the second is merged on its old green | `main` is red at the second file, for everyone. `RFC-4033` still reads as the first |
| both in one commit | red at both, and neither holds it, until one is renamed |

A merge queue or "require branches to be up to date" removes the fourth row. UG-11 should say so.

### 3. A coin type chosen by an applicant
`numbers_from = "the applicant"` on a File registry. The applicant adds a row and opens a pull request: green, one notice.
A second row 1019 is refused in any tree that holds both, `E-FORM-ROWS`, as slips' `GEEQ` and `ZENO` should have been.
- Today such a row must read `COIN-1019`. slips writes `1019`, so this story needs the piece `row-number`.
- slips also cannot declare `slip-0044.md` beside its proposals. Neither piece changes that.
- multicodec is not served: CSV, and hexadecimal.
- A row changed in place, or deleted and added again for another coin, reads as the same Entry, today and here.

### 4. A maintainer types `tessr mint rfcs "My awesome feature"`
```
tessr: error[E-MINT-GIVEN]: rfcs: a document of this registry takes its number from the pull request that adds the document, so tessr grants none; expected a document written under the number it was given, found a mint.
  next: write it as text/<number>-my-awesome-feature.md, <number> being the one it was given, and commit it
```
Exit 1, nothing written, nothing fetched. The block for agents says the same before they try.

### 5. Document A cites a proposal still open elsewhere
Refused, as today, with words that are true: no document here holds `RFC-4040`, here or on `main`; `next: if its document
has not landed, cite it once it has, and write the id in backticks until then; else correct the id`. When both are in
one pull request, it passes. Accepting it would let a mistyped id pass, then name whatever lands there. It is a small
loss: 47 places in k8s-keps, 2 in rust-rfcs. Those already in the tree go to debt. Citing the open pull request by its
URL is the piece `address-citation`.

### 6. Blocks by category
The author picks the next number of the block, as stylecop and jenkins-jep do: `SA1147.md`, green, held once landed. A
number already taken is refused. **`tessr` does not know the blocks**, neither to propose a number nor to refuse one in the
wrong block. Two projects of thirty want that; it is left out.

### Who can give a number twice
| Step | Who could | When it is seen, by whom |
|---|---|---|
| the tracker or the editor issues it | an editor; two trackers, as in ember-rfcs | not seen by `tessr` until two files state it |
| two pull requests open | any two authors | not seen |
| the second lands | the maintainer who merges a stale green | at once, by the check on `main`; the id keeps its first document |
| the holder is deleted, another file takes the number | any author | on the pull request, `E-ENTRY-TAKEN`, recorded or not |
| the holder's file is replaced under another title | an author who writes a `relink` line | by the reviewer, in `.tessera/moves` |
| the file is replaced under the same path | any author; a bad answer to git's `add/add` conflict (V) | **not seen**, today either. It matters where a name is only the number: slips, stylecop, peps, jenkins-jep |
| the Default branch is forced back | who may force it | seen if recorded, **not seen** if not |
| a fork grants | nobody | — |

## What is wrong if the choice is wrong
- If maintainers merge stale greens often, `main` goes red often. swift-evolution's 27 events are the warning.
- If the read of history is slow or differs between clones, `check` is slow or untrue exactly where it must be trusted.
- If a wrong number lands, it is spent, and its real owner cannot use it. jenkins-jep moved 401 to 234 the same day.
- If the owner of a Registry that could mint declares the key for convenience, he trades prevention for detection. The
  guide must say: declare it only when somebody else chooses the number.

## Rulings to change
| Ruling | Old | New |
|---|---|---|
| `RUL-3` | "A number is allocated by pushing a ref on the team's own git remote, outside every branch, so two branches, clones or agents can never receive the same number; offline, an id is provisional and resolved against the remote later." | The same, then: "A Registry that declares where its numbers come from allocates none: the first document to land on the Default branch with a number holds it, and the Ledger records it from there." |
| `RUL-13` | "A file added without an id may exist while drafting and is refused at commit." | "A file added without an id may exist while drafting and is refused at commit, unless its Registry takes its numbers from elsewhere and its name states a number no document holds." |

No change: `RUL-12`, `RUL-14` (a landing writes no Ledger), `RUL-159`, `RUL-186`, `RUL-189`, `RUL-199` (0 is still no
number), `RUL-209` (the model followed: a tip is read before its recording).

**Sentences elsewhere that would change**: `ADR-2.2` first bullet and `ADR-5.2` on unregistered files, one sentence each
that points to the new record; `ADR-1.2`, the schema absorbs the key; `AC-2`, whose list of notices gains
`notice[given]`; `UG-17.2` "A mint always gives the next number"; `UG-10.2` last paragraph; `UG-11.3`, the merge queue;
`UG-15.3`, the key; `CONTRIBUTING.md`, nothing, since Tessera's own registries count.

## What the prototype must prove
1. Criteria 3 to 8 on the toy fixture, first. If criterion 5 fails (a recording changes a verdict), the design is wrong.
2. The replays of rust-rfcs, ember-rfcs, go-proposals, stylecop, slips, mastg and swift-evolution with the key: the 19
   refusals fall to 0, and no other finding changes.
3. k8s-keps (`sig-node`) and ms-terminal by hand, the acts of their reports. jenkins-jep and peps wait for `formats`.
4. The events of the table above, played on ember-rfcs and swift-evolution: each second file is refused, and each holder is
   the one `sim.py` names.
5. Cost: first and warm `check` with and without the key on rust-rfcs and k8s-keps, and criterion 14 on cosmos-sdk.

## Left out
Asking GitHub whether 4033 is this pull request. Blocks. Hexadecimal. A mint that takes `--number`. A Registry that does
both. Reserved numbers with no document (slips 18 and 26), which stay debt. Need 10 in a counting Registry: a contributor
there drafts, as built, and somebody with push rights validates.
