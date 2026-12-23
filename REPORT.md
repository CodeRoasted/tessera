# Counterexample search on `tessr`

The search ran on 2026-12-23, on `main` at `a6791434`, in one Linux container of 4 cores.

| Property | Result |
|---|---|
| 1. Same answer | no counterexample within the bounds below |
| 2. Same verdict | **6 defects**: `check --changed`, and so the commit hook, passes a staged tree that `check` refuses |
| 3. No internal error | no traceback and no `E-ENGINE-INTERNAL`; **4 defects** of time: `check` waits more than 10 s on ordinary markdown, since its time grows with the square of the links |

Each defect has a red test on this branch: 13 test cases, which all fail on `main`. No product file is changed.

## 1. What ran

`tools/counterexample_search.py` generates every case from a printed seed, `<property>:<seed>:<case>`, in throwaway
repositories with a local bare remote. A comparison is one question asked of two engines, one judgement of a tree by
`check` and by `check --changed`, or one command run.

| Property | Seeds | Cases | Steps | Comparisons | Time | Found |
|---|---|---|---|---|---|---|
| 1, 2 jobs | `same-answer:101:0` to `:194` | 195 | 9,781 | 6,444 | 1,329 s | nothing |
| 1, 2 jobs, `--configuration` | `same-answer:102:0` to `:259` | 260 | 13,139 | 8,816 | 1,146 s | nothing |
| 2, 1 job | `same-verdict:201:0` to `:116` | 117 | 10,602 | 1,945 | 1,329 s | 4 cases, D1 and D6 |
| 2, 1 job, `--configuration --statements` | `same-verdict:202:0` to `:205` | 206 | 12,714 | 2,359 | 1,145 s | 101 cases, in 15 groups |
| 3, 1 job | `no-crash:301:0` to `:184` | 185 | 5,716 | 3,813 | 1,325 s | 5 cases, all waits above 10 s |
| 3, 1 job | `no-crash:302:0` to `:219` | 220 | 6,884 | 4,600 | 1,142 s | 1 case, a wait of 13.3 s |

Of the 4,304 judgements of property 2, `check` refused 2,939 trees, and 560 of those for findings in no changed path
only, with a green `HEAD`: those are the ones that can show a difference. The first case of each of the 15 groups was
read, and each is a form of D2, D4, D5 or D6. No run had a failure of the harness itself.

The first round used the generator without `--configuration`, an option added after it that draws nothing when it is
off, so its seeds replay with the script as committed. `--minutes` ended every run, so a seed range is the cases begun,
not the 5,000 asked for. Example: `python3 tools/counterexample_search.py same-answer --seed 101 --cases 195 --jobs 2`.

**The harness can fail.** `--plant` puts one fault in a copy of the package:

| Fault planted | Seeds | Result |
|---|---|---|
| `hint`: a title table kept under a key that no longer names its tree | `same-answer:7:0` to `7:3` | caught in 2 of 4 cases, first at `7:0`, 40 s |
| `nodes`: an address table kept under a key that no longer names the document's bytes | `same-answer:7:0` to `7:3` | caught in 3 of 4 cases, first at `7:0`, 27 s |
| `verdict`: `--changed` drops the findings it should keep | `same-verdict:7:0` to `7:3` | caught in 4 of 4 cases, 19 s |

By hand, beside the generator: 143 single edits of the configuration and 28 edits across files, each judged by both
checks; and 17 shapes of long document at two sizes.

## 2. Same verdict: six defects

In all six, `HEAD` passes the full check, one path is staged, `tessr check --tree staged` exits 1, and `tessr check
--tree staged --changed` and `tessr system pre-commit` exit 0. **Expected:** both exit 1. The tests are in
`tests/citations/test_check_changed_elsewhere.py`; each was replayed at least twice, through the command line.

| | Fewest steps, from a green `HEAD` holding `REC-1` | What `check` alone reports |
|---|---|---|
| D1 | commit `git mv docs/adr/REC-1.md docs/adr/one.md`; then `git rm docs/adr/one.md` | `E-ENTRY-UNBOUND` at `docs/adr/REC-1.md` |
| D2 | move and rewrite the file, `tessr relink REC-1 docs/adr/one.md`, commit; then remove `.tessera/moves` | `E-ENTRY-UNBOUND` and `E-ENTRY-UNREGISTERED` |
| D2, second form | retitle and rewrite a cited section, `tessr fix confirm REC-1.1`, commit; then remove `.tessera/moves` | `E-CITE-IDENTITY` at the citing file |
| D3 | remove an item of `.tessera/ignore.toml` whose finding is still there, or lower its count from 2 to 1 | `E-CITE-UNKNOWN` at the citing file |
| D4 | change a registry's `prefix`, or declare a registry whose prefix a file already uses (`PLAN-4`) | `E-CITE-STALE`, or `E-CITE-UNKNOWN`, at the citing file |
| D5 | change a registry's `storage.path` and leave its files where they are | `E-ENTRY-UNBOUND` for each entry |
| D6 | add `docs/adr/REC-1.MD` beside `docs/adr/REC-1.md` | `E-FORM-PORTABLE` at `docs/adr/REC-1.md` |

D1 needs no unusual act: rename a document, commit, delete it later, and the hook says nothing. The generator found D1
(`same-verdict:201:99`) and D6 (`same-verdict:201:46`). D2 to D5 were found by hand. With `--configuration` and
`--statements` the generator then found D2 (`same-verdict:202:178`, which it shrank to the steps above), D4 and D5 too;
it did not find D3. It also found one more finding of D4's kind: `E-NAME-DUPLICATE`, when a registry is given a name that
a row already declares.

**The record that decides.** ADR-8.2: `--changed` "judges only what a change can have affected; its errors are exactly
the full check's errors in that set, never a different verdict". It has a tightening judged by the full check because a
commit that edits no Entry "would pass `--changed` and turn the default branch red at the merge". The same sentence
describes D2 to D5. For D3, ADR-11.4 adds: "Removing an entry, or lowering its count, takes effect on the branch that
does it." For D4, ADR-8.2 says the commit that changes a prefix "carries the rewrite of every old token".

**The rule this report applies.** From a green `HEAD`, `--changed` refuses every tree the full check refuses because of
the change, wherever the finding is located. `E-IGNORE-STALE` alone is exempt, by ADR-11.2. By this rule all six are
defects, and the red tests stay as they are. Two reasons:

- ADR-8.2 is the decision, and it speaks of what a change can have *affected*. `tessr help check` promises users the
  same: "judge only what a change relative to HEAD can affect".
- AC-74 defines the errors of `--changed` as those "located in changed files or citing a node whose bytes changed". Read
  alone, it would allow all six. But it would also allow the tightening that ADR-8.2 refuses by name, so it cannot be the
  whole rule.

**For the owner: may AC-74 be amended to say this?** Only the owner can change a criterion. Recommendation: yes. Keep its
sentence for the scripted edits, and add that a finding the change brings is reported wherever it is located. Until then
the two texts differ, and nothing else in this report depends on the answer.

**A simple way to keep the promise**, for whoever fixes it; it was not built or measured here. A change to any file of
`.tessera/` is judged by the full check, which covers D2 to D5; such a commit then costs a full check. For D1 and D6, a
finding on an Entry is also kept when the change removes the file the Entry was bound to, or adds a path that collides
with it.

**The cause**, in `src/tessr/citations/check.py`:

- `:4945` keeps a finding only when the path it is located in changed (`in_scope`, `:4843`). D1, D5 and D6 are located
  at the path the Ledger records or at the other file, and so is D2's first form.
- `:4972` judges only the citations of changed files and changed nodes. D2's second form, D3 and D4 are lost there.
- `:4770` already sends a form change, a tightening and a change of `candidates` to the full check. The Moves file, the
  ignore list, a declaration and a change of storage path are not in that list.

## 3. No internal error: four defects of time

`check` takes time in the square of the links in four places. None is the known slow parser on odd symbols: these
documents hold plain links and plain link reference definitions. **Expected:** time in proportion to the document.

One file, `docs/adr/REC-4.md`, was written into a repository of about 20 small documents, then `tessr check` ran once, on
the idle machine. The two times are two replays; 30 s is where the harness stops waiting.

| | Document | Size | `check` | Twice the size |
|---|---|---|---|---|
| D7 | 10,000 links on one line | 140 kB | 10.4 s, 9.5 s | over 30 s, twice |
| D8 | 4,000 definitions in a row | 70 kB | 5.4 s, 5.5 s | 19.9 s, 21.2 s |
| D9 | 4,000 definitions, each after a paragraph | 102 kB | 11.0 s, 11.0 s | over 30 s, twice |
| D10 | one paragraph of 6,000 lines, a link on each | 84 kB | 14.2 s, 15.0 s | over 30 s, twice |
| none | plain prose, for comparison | 192 kB | 2.1 s, 2.2 s | |

| | Shape | Cause | Red test |
|---|---|---|---|
| D7 | many links, or code spans, on one line | `src/tessr/citations/citations.py:208`, each id compared with every excluded range of its line | `tests/citations/test_citations_time.py` |
| D8 | link reference definitions one after another | `src/tessr/documents/markdown.py:511`, the rest of the paragraph joined again for each definition | `tests/documents/test_markdown_time.py`, `in-a-row` |
| D9 | link reference definitions, each after a paragraph | `src/tessr/documents/markdown.py:500`, `children.remove` compares every earlier block | the same file, `one-by-one` |
| D10 | a paragraph with a link on each line | `src/tessr/documents/markdown.py:1656`, every line start read for each link | the same file, the third test |

The generator found the waits (`no-crash:301:52`, `no-crash:301:127`); the four shapes were isolated by hand. The tests
measure a ratio, not a duration: 4 times the text takes 12 to 20 times as long, and they accept up to 8. No record sets
a time for a document of this size; the bound is this search's own, 10 s.

Not counted as defects, though above 10 s: a file of 90,000 dead links (900 kB) takes 12.4 s and 12.2 s, and one of
100,000 refused citations (1 MB) takes 13.4 s and 15.0 s. That time looks proportional to the findings, which make some
25 MB of output.

## 4. What the search did not cover

- **The in-process engine.** Properties 1 and 2 ran each engine in a process of its own, with its scans inline. The scan
  pool and the HTTP transport ran only as the commands of property 3 use them. The MCP and LSP doors and concurrent
  clients did not run.
- **Answers.** `brief`, `find`, `hint`, `resolve`, `list`, `cites`, `citers` and `check` were compared as JSON, without
  the engine's cost. A `hint` that a background build left partial, which its record allows, was asked again first.
- **Configurations.** Foreign scopes, a knowledge base file, submodules, shallow clones and grafts were not generated.
- **Verdicts.** `E-IGNORE-STALE` is exempt, since ADR-11.2 judges it on the full check alone. A case ends at its first
  difference, so what a known defect hides later in that case was not seen.
- **Platforms.** Linux and Python 3.13 only.
- **The rest of the suite** was not run. `tests/system/test_layout.py` passes, and `tessr check` reports 0 findings.
