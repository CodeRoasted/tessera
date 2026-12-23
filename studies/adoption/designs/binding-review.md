# Review of `binding`

By the reviewer of the knowledge, 2026-12-23, on commit `94bc20f8`; section 6 added the same day. "The record" is `ADR-draft-3516c1-1`; "criterion 2" is
`AC-draft-3516c1-2`, and so on. *Run* means tried today with build 3a7544fe983f, in throwaway repositories with a local
bare remote. *Read* means that it follows from the text of the contract, or from the code. Nothing is built, so no verdict of
the new rule was observed.

**Verdict: the idea stands (descent, then evidence). Four points block. No redesign, but point 2 needs a new decision.**

## 1. Points that block

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| 1 | "This design stops each way that git or the Ledger can prove. It leaves three"; section 6: `defects-2.md` 2 closed "yes, both ways" | **A rebase passes in green.** *Run*: B commits `Second` in `ADR-2.md`; A's `First` lands under it; B runs `git rebase origin/main` and keeps his side of the conflict. The new commit shows `M docs/adr/ADR-2.md`, one parent, on `main`. Rule 2 of the record then reads: descended, bound. `git merge --squash` gives the same `M`. This is defect 2 by the other ordinary command, and criterion 4 tests merges alone. The commit hook does not run on `git rebase --continue` (*run*, with a hook that prints a line), so it cannot catch it either | Say it in the first lines and in 2.6, as an ordinary act and not only as "replaced in place in one commit". Correct section 6. Then decide what is shown: at least a notice of `check` on a branch that names each number whose title changed since the fork, with both titles. It refuses none of the 284 retitles. Add the rebase and the squash merge to criterion 4 |
| 2 | "Stops wrongly: 1 in 11,199, and a title changed before the first commit" | **An amended commit, or a branch squashed before its review, is that case too.** *Run*: `tessr mint adr First`, commit, new title and body, `git commit --amend`. The hook's parent still holds `First`, so by rule 2 the hook passes; the commit made is one addition with neither bytes nor title, so `check` in CI refuses it. The two disagree on the same text. `git reset --soft main` and one commit do the same. **How often titles change there** (my count, at the branch's first commit that holds the file against its landing by merge commit): ember 26 of 252, `kubernetes/enhancements` 31 of 657, swift-evolution 3 of 211. The replay sees only landings, so it counts none of them | Decide when the author is told: for example, the line of rule 4 asked for, or written, as soon as the title of an Entry that has not landed changes, while git still shows the edit. Then a criterion: amend, `rebase -i` with a fixup, `reset --soft`, each with the hook and `check` of the commit giving one verdict |
| 3 | 2.4: the `next:` "gives the new document a number of its own", for every `E-ENTRY-OTHER`; section 6: for a renumbering "the `next:` puts its number back" | **The two contradict each other.** In criterion 7, document `C`, granted 3, stands at 2. Followed as 2.4 says, `C` is adopted as 5: a document loses its number, by the printed advice. Criterion 7 states no `next:`, so a tester cannot tell | A separate `next:` for section 2.3 (rename to the number that had the title), walked in criterion 7 for the shift and for the exchange, where the first rename meets a file that exists |
| 4 | 2.2: "even when a **later** commit adds a file at the recorded path"; section 6: `defects-2.md` 8 "yes" | **A move and its stub in one commit are not covered.** *Run*: `git mv ADR-2.md first-moved.md`, a stub written at `ADR-2.md`, one commit: git shows `M ADR-2.md`, `A first-moved.md`. By rule 2 the stub is descended, so `ADR-2` is the stub, and `check` tells the real document `tessr adopt`: it becomes `ADR-3`. A squash of two such commits before review does the same | git can prove it: the recorded text stands, byte for byte, at a new path of the same step, and the old path has other bytes. Say whether the Entry follows it, and test one commit beside two. If not, state it as a limit |

## 2. Points to repair

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| 5 | Criterion 2: the `next:`, "followed as printed, gives B's document the next number, and `tessr check` exits 0" | **Three walks fail.** *Rows, run*: `tessr mint coins Delta` adds `COIN-4 Delta` and leaves `COIN-3 Delta`, still refused. *`candidates = "named"`, run* (8 of the trials' configurations use it): with `{PREFIX}-{n}.md`, adopting `second.md` is refused `E-ADOPT-OUTSIDE`. *An untracked file, run*: `git mv` stops, "not under version control", and `check` judges the working tree | The words for a row (change its key, or mint, move the text, delete the old row); for `named`, a mint or the next number's name; `mv` where the file is not in the index |
| 6 | "A title is compared whole … An empty title is no evidence" | `tessr status` prints `""` for a file with no first-level heading, or with two (*run*). By my count of headings that is 642 of 657 Rust RFCs and 79 of 272 of ember. There the rule is bytes alone, which section 5 rejects: an adopted file edited before its first commit, or amended after it, is refused, and both titles in the message are empty | State it, with the count; say what the message prints. Consider the file's own name, or its first heading, as evidence |
| 7 | "The place" | Undefined across a change of the declaration that this repository admits: storage path (`AC-125`), prefix (a row `RUL-9` becomes `RL-9`, `ADR-1.2`), Row form (`ADR-8.2`), storage kind (state `other-kind`), another `title_column`. A builder must guess whether the walk crosses such a commit, and by which declaration an old title is read. Read plainly, a relocation is an addition of every Entry | One sentence (the declaration at each commit, or the present one), and one fixture for each |
| 8 | Drafts are named once, for endings | A drafted document is granted with its title at the validation. On another branch that holds the same draft with a later title, `tessr sync` renames it by the Ledger's `map`: git shows an addition with another title. The `map` proves the Entry, and the record does not read it. Also open: a file adopted by a drafted line at a pending Entry's place is `E-DRAFT-CONFLICT` today: which code wins? And in a drafting tree the `next:` gives a provisional id, not "the next number" | Name the `map` as evidence; one criterion with a draft validated later, on the branch and on a stacked one |
| 9 | "Whether the `mint` line before a reset is still read must be settled by the reviewer" | **Settled: yes, over every parent, not the first alone.** A reset keeps a number only with the same number and locator (`_rows`, `recovery/reset.py`), so its older grant stands. But two histories that both granted `ADR-3.md` or `#COIN-3` agree on the locator, so the number is kept with **two** granted titles, and both documents would be witnessed. That hole exists today and this rule would hide it | Read the blob in the head and the newest grant whose blob it is; two grants of one number with different titles are no evidence. Say what happens after `tessr setup clear`, when only a new first commit is left |
| 10 | "one line `title <n> <title>` per document" | A heading may hold U+2028 or U+0085. The readers use Python's `splitlines()`, which cuts there: a document titled `X<U+2028>retire 1` writes a line that `recorded_acts` reads as an act. *Run*: `init` adopts such a title. `mint` refuses LF and CR alone, so the gap is there already; adoption opens it to text that nobody typed for the Ledger | Escape or fold those characters, and put one in criterion 9 |
| 11 | "Sentences elsewhere that would change" | **One is missing, and it gives the bad advice.** The `next:` of `E-CITE-PENDING` and `E-RESOLVE-PENDING` ends "if this tree holds the document under another name: tessr relink …" (`pending_next`), and `AC-28` quotes it. Criterion 2 makes B meet it at each citation of the granted id, a first line `# ADR-2 — Second` included | Print it only on evidence, or tell B that the number is another document's. Amend `AC-28` |
| 12 | The record names `check`, `brief`, `status`, `relink`, `sync` | **Readers it does not name.** `judge()` has some 45 callers, and takes no Default branch commit. Among them: `resolve`, `find`, `system graph`, the language server (which judges unsaved text), the MCP door, the Prompt hint, completion, Scopes, `adopt` (it answers `E-ADOPT-KNOWN`, "the row already resolves", to B), `adopt_on_commit`, `retire`, `reset`, `kb export --tree <rev>`. A file made by the export carries no git, so the answer must be fixed when it is written. `landed_pending` repeats the binding rule by existence alone | "Every reader reads one judgement", the list, and a criterion that asks the same Entry through each door; for `adopt`, its code and its `next:` |
| 13 | Section 2: "*A shallow clone*: `check` already refuses it … No new refusal" | True for `check`. `brief`, `resolve`, `status` and the editor answer there today for an Entry at its recorded place, and `AC-40` asks for `E-RESOLVE-SHALLOW` once a state needs history. On a branch in a shallow clone, an added or edited document now does | Say that it is a new refusal of the reads, or answer `bound` with a notice; one criterion |
| 14 | "Refused `E-ENTRY-OTHER` … and it is an Unregistered file" | One finding or two? `E-ENTRY-UNREGISTERED` at the same file would print `tessr relink ADR-2`, by `stated_pending` | "One finding, this one", in criterion 2 |
| 15 | 2.1: "The Default branch is not judged against itself"; 2.2 has no such limit | Once a stub has landed unjudged, does `main` bind the moved file or the stub? Rule 1 says the stub, 2.2 the moved file, and `tessr sync` records one of them | One order, and one line in criterion 6 |
| 16 | "or that the Default branch's history held at that place" | It reaches behind a number declared reused, or behind the Horizon, where `RUL-199.1` says that nothing of that number is read. The title of the earlier document would bind the wrong text | Bound it by the Horizon, the reuse, and the grant |
| 17 | Criterion 3, last paragraph | It compares the script with a list written for the script. A build that does nothing passes. The cases above it should pass on the build of today too (*read*), so criterion 2 carries the proof | Replay through the product, or drop the paragraph |
| 18 | Criterion 10 | "No call that lists commits" holds only when the tree equals the tip of `main`; a branch merely behind `main`, the common case, differs at each place that `main` edited. A median within 5 % is not stable on a shared machine (load 17 to 28 here). Only `check` is measured, while `brief` and the editor now walk too | Add the branch that is behind and changes nothing; count calls, not time; add one warm `brief` |

## 3. Remarks

- **2.3 stops honest retitles too.** "Authentication" becomes "Authentication (old)" while a newer record takes the plain
  title: refused, and only `tessr explain` tells the way out. The 110 stops of wstg are right; the cost elsewhere is unknown.
- **`E-ENTRY-OTHER` and `.tessera/ignore.toml`**: say that it cannot be ignored (`IGNORABLE`), or why it may be.
- **An older build** calls the line of rule 4 `E-MOVES-LINE`. A team with two versions is red until both are new. Section 8
  asks this question of the `title` line alone.
- **slips 1016** went from "Core" to "reserved": an emptied number, not another document. So 3 of the 5 stops are other
  documents, not 4.
- **Template titles.** swift-evolution landed "Feature name" as a title and later changed it (0045, 0168, 0445, 0481). Two
  such documents at one number read as one: 2.6 says so, without this example.

## 4. The replay, run again

`binding_replay.py` on jabref (`docs/decisions` by path, `docs/adr` by number) and on swift-evolution by path (19.7 s): the
three outputs equal the designer's, byte for byte. I read the stops: jabref 0018 and 0019 are other documents; swift 0519 is
a stub added after a rename; 0200 is the same proposal rewritten. The classes that it does not count:

(1) what a branch did before its landing: retitles, amends, squashes, conflicts of a rebase (points 1 and 2); (2) a first
landing, 661 in swift-evolution, never compared with a granted title; (3) edits made inside a merge; (4) a key that one file
states twice; (5) a move between folders, jabref's `docs/adr` and `docs/decisions` being two runs; (6) the product's own
title: the script takes the first `#` line anywhere, a code block included, never the `""` of point 6.

## 5. Checked and sound

- The old sentence of `RUL-13`, and the quotations of `ADR-5.2`, `ADR-9`, `ADR-34.2.9` and `UGD-9.1`, are exact.
- The readers of `op` in `ledger.py` skip a verb they do not know (*read*): `title` lines need no schema bump there.
- *Read* against the rules, these ordinary acts pass: a cherry-pick of the adding commit, a revert, a branch cut before the
  grant or before a deletion, a branch kept after its squash landed, a merge by hand of two edits, a conflict ended with
  `--ours` (refused, rightly), and a fork's own `main`, which only the upstream refuses.
- A table keyed by id must declare `title_column` (*run*). A name stays outside, as `ADR-34.2.9` has it.

## 6. Beside `contract/ledger-trust-2` (5349298e)

*Read* only, from its diff against `main` (records, criteria, guides); none of its code was run. Its drafts are cited by their
own ids: a place holds one Entry, `AC-draft-65e3d9-2`; drafts, `AC-draft-65e3d9-1`; landed numbers, `AC-draft-32b49e-1`.

**In one line: it guards the moment when a number is given; it leaves alone what a tree reads at a recorded place.** Its
`ADR-5.2` still says "bound: the recorded locator exists in the tree, whatever its content", and its `ADR-9` "whatever it
contains". That sentence is the cause that `defects-2.md` names for six breaks.

**What it already gives**

| Rule of `binding` | There |
|---|---|
| The granted title as evidence, whole, read by one walk of the Ledger's commits (2.1, 2.4) | Yes, for two uses: the `next:` of a file that states a pending id (`ADR-26.2.24.7`), and a draft that a `map` line names |
| Descent: walk back through the parents that hold the line, a merge followed into the branch that brought it (2.1) | Yes, for drafts alone, with the title or place "now or in an earlier state". **`RUL-153` is reworded for it**: a precedent for the change to `RUL-13` |
| No bare `relink` for a second document (2.4) | In part: under another title, or in a clone that did not give the number, a choice whose first action is still that `relink` |
| A drafted file at another Entry's place is not that Entry (my point 8) | Yes: `E-DRAFT-CONFLICT`, the Entry pending, also after the draft was committed or moved. `binding` should yield to it |
| A retired number stays its document's (section 4) | For a grant only: a retired Entry keeps its place. A row or file written there by hand is not judged |

**What it contradicts**

| `binding` | There | What follows |
|---|---|---|
| `tessr relink` refuses a target with no evidence, `E-RELINK-OTHER`, unless `--force` | "`tessr relink`, given to another document. The command says that the Entry is now that file, and records it": a stated limit | A choice for the owner. If the refusal is kept, the first action of its choice is refused whenever the title differs |
| Criterion 8: the second document's `next:` holds no `relink` | `AC-30` there prints the choice, word for word | One must change. Its words serve the author who retitled, whom `binding` sends away (point 2) |
| The same title is evidence in any clone | Only "in the clone that gave it"; elsewhere the same title gets the choice | Its rule is the stricter for the advice. `check` cannot use it: CI is never that clone |
| A `title` line for each adoption (criterion 9) | "An Entry that was adopted has no recorded title", and `AC-30` tests that the choice then names none | `AC-30` changes if the line comes |
| Number and landed document: the one granted wins; rule 4 needs `--force` | `tessr relink <id> <landed file> --now` gives the number to the document that landed, printed by `E-ALLOC-LANDED`, with no title compared | `E-RELINK-OTHER` must except it, or that `next:` leads to a refusal |
| When nothing can tell, refuse | For a draft, "a number whose title or place no reachable commit of the Ledger states is the draft's" | Two defaults for one doubt: say why they differ |
| A place is compared as written | Under full case folding and NFC | Take its definition |

Its stated limit "git stops the second merge, where a person chooses which document stays" speaks of adopted paths alone, and
**is too kind**: the wrong choice is green, by `--ours` (`defects-2.md` 2) or by a rebase (point 1, *run*).

**The judged breaks, on paper**

| Break | Under that contract |
|---|---|
| `defects.md` 1, first block (the hook's `relink`) | **Open, narrower.** The choice replaces the order, and names no title, since the number came from `adopt`. Its first action, then `sync`, still moves the number |
| `defects.md` 1, second block; `defects-2.md` 1 and 5 (a file or row at the recorded place) | **Open** once A's grant came first: no grant is made, so no rule is asked. Closed only where B's document landed before A's grant: A is then refused `E-ALLOC-LANDED` |
| `defects.md` 2 (renumbering, then `relink`) | **Open, and kept on purpose**: the bare `relink` stays for a file "that states the number of an unbound Entry" |
| `defects-2.md` 2 (a merge that keeps the other row), 3 (a row under a retired or deleted number), 8 (a stub at the old path) | **Open** |
| `defects-2.md` 4 (`rows.key` changed), 7 (nested registries; not of `binding`) | **Open**, not mentioned |
| `defects.md` 7 (a fork's own Ledger) | Closed but for a wrong word: no Ledger starts without a person's `y`. After it, a fork's file at the same path still binds upstream |
| `defects.md` 8 (one key, two ids); `defects-2.md` 6 (a folder that had deleted a number); `defects-2.md` 9 (a huge id) | Closed: by `AC-draft-65e3d9-2` for each grant; by `E-ALLOC-LANDED`, the removed number being above the counter; by `AC-23`, no step per skipped number |
| `defects.md` 3, 4, 5, 6, 9, 10, 11, 12 | I found no rule of it that answers them; none is about the binding |

**What this asks of `binding`.** Keep the judgement of a tree (2.1 to 2.3): nothing there does it, and eight of the nine
breaks that `binding` took are still open (its section 1 says eight; the list holds nine). Drop what that contract settles (the drafts, and the words of the choice), and
bring the three meeting points to the owner: a refusal in `relink`, a `title` line, and the exception for the landed
document. The four blocking points of section 1 stand: that contract answers none of them.
