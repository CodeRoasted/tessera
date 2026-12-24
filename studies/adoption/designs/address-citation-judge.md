Verdict: accepted with reserves

# The judge of `address-citation`

Judged: b7439c66, on 2026-12-23, by one who wrote none of it. "Before" is the build of 66a91b3b, whose `src/` is main's at the
merge base. "Run" means that I ran it. The load was 20 to 40, so only processor times are compared.

**The edges are right and can go on**: sections 2.1 to 2.4, 2.6 and 2.7 of the record. **Section 2.5, the id named elsewhere, must not
be built as written**: it changes what a text cites in silence, and it lets another person's mint turn the Default branch red. The
three projects become usable without it.
## 1. What must change before a build
1. **An excused id takes the next document that is minted, and nobody is told.** Run, in a registry whose last number is 1:
   - `plan.md` holds `[NOTE-2](https://github.com/other/notes/issues/2), the queue design of the other team`. `check`: `✓ 0 findings`,
     `named elsewhere: 1 id in 1 file`. Before, this was `E-CITE-UNKNOWN`.
   - `tessr mint notes "Colour of buttons"` prints `NOTE-2`, and no word of `plan.md`. `check`: `✓ 0 findings`; the count line is
     gone. `tessr brief NOTE-2` lists `plan.md:3` as a citer of "Colour of buttons".
   - The same by `adopt`, by the merge of a branch, and by a validated draft, whose `--plan` does not say it either.
   - The record admits it (section 4), not how near it is: the number at risk is the next integer.
2. **A mint on a side branch turns the Default branch red, with no commit there.** Not in the record. Run: `[NOTE-2](…)` is on main,
   green. A colleague mints `NOTE-2` on a branch. After a fetch the same commit of main is `E-CITE-PENDING`, exit 1, until that branch
   lands. Its `next:` says "merge the branch that holds its document", which is wrong for an id of another project.
   It happens with the Registry's own template too, on the right number: a proposal cited by its issue, then adopted on its branch.
3. **A clone that has not fetched passes what a fetched one refuses.** `[NOTE-2](<host>/pull/2)`, `NOTE-2` granted on another branch:
   before, `check` fetches and says `E-CITE-PENDING`. Now it says `✓ 0 findings`, and after `tessr system fetch` it refuses the same tree.
   This is the rule "it starts no fetch by itself".

**The smaller rule that I ask for.** Excuse an id only when its link carries its own number **by a template of its own Registry**, and
excuse it for `E-CITE-UNKNOWN` and `E-CITE-PENDING` alike. Then:
- a later grant of that number is what the link names, so the text keeps its meaning, and points 2 and 3 go. Reasoned, not built;
- 25 of the 44 ids stay excused, and by the review's count 122 of 146 once an id with a space is read (95 of rust-rfcs' 98);
- the 19 lost are all in k8s-keps. I read them: 10 name a document of `jobset`, `descheduler`, `lws` or `spark-operator`, for which RUL-202.11 rules
  a scope already; 9 link a pull request with another number.
If the wide rule is kept, every act that grants a number must name the places that it captures, before it writes.

## 2. What passes today and was refused yesterday
One id each, in a registry that holds `NOTE-1`; all pass, and one line counts them. The driver is `judge-ac/a1.py` of the scratchpad.

| A person's mistake | Text |
|---|---|
| a wrong number over a link to the right file, at a commit, on another branch or on the raw host | `[NOTE-9](…/blob/0a1b2c3d/docs/notes/0001-wire.md)` |
| the same, by a URL form that nobody declared | `…/pulls/1`, `…/issues/1`, `www.` before the host, `…/tree/main/…`, the page without `.html` |
| a document written and not added to git | `[NOTE-16](…/pull/16)` |
| the same wrong number in the text and in the link | `[NOTE-111](…/pull/111)` |
| any id in a long link text | `[see the plan, NOTE-22 and NOTE-23 supersede it](https://x.example/)` |

The smaller rule refuses all of them but the third and the fourth. With it, a label is still excused at its definition and
refused at its use, `[words][NOTE-50]`: the builder's guess 2. Say it, or excuse both.

## 3. A configuration green on its branch and red after
- A random driver, 110 pairs of configurations over six files (`links.urls`, `urls`, debt, history): 39 changes were green
  when staged, **5 of them red once landed, all `E-DEBT-STALE`**. A file listed as debt for an id that `urls` now excuses, or for a dead link
  whose template is removed, is paid by the landing. Taking the entry out in the same commit is refused too (`E-CITE-UNKNOWN`), so one red
  commit of the Default branch cannot be avoided. `tessr fix` repairs it.
- **Main has the same hole** with `links.untracked` (run), and section 4 of the record names it. So it is no reason to refuse. But section 3, "each
  reading alone gives a branch a green that its merge turns red", lets a reader believe that both do not. It is k8s-keps' case.
- No other case found: no finding of the keys appears at the landing that the branch did not show. Two branches green apart, one
  removing a template, one using it, are red together: the ordinary race.

## 4. The URLs
Sixty shapes, each as a link and bare, run. Right: query, fragment, final slash, doubled slash, `..`, `%2F`, `%2D`, the host's case, `/files?w=1#x`,
leading zeros, a closing `)` or full stop. A branch with a slash works, by one template for each branch, the longest first. A path in another letter case is refused, which is right.
Read as nothing, without a word: `HTTPS://`, a port, `www.`, `%31` for a digit.
- **A URL with a number of more than 4,300 digits stops every `check`**, `E-ENGINE-INTERNAL`. An id as long does it on main, by another
  line. Small, and cheap to refuse.

## 5. Are the edges real
- **Sixty-seven read by hand, 67 right**: 24 of rust-rfcs and 16 of ember-rfcs, drawn at random, and all 27 of go-proposals.
- By script, over all 808 edges read by URL there: where the link's text holds a number, 2 differ in truth, both the authors' own slip (`[RFC 192]` to
  the file of `RFC-195`; `[RFC2789]` to pull 3231). The tool lists the link's target and says nothing.
- **The tracker is the right one**: of 646 headers of rust-rfcs that name their pull request, 1 differs from the file's number; of ember-rfcs' 272, none.
- **The wrong tracker** is silent, as the record says, but its example does no harm today. Declared on k8s-keps, `pull/{n}` meets 258 such URLs;
  4 carry a KEP's number, 2 in that KEP's own document and 2 that name it rightly. It would make no wrong edge, but it would refuse the 9 right
  ids whose pull request has another number.

## 6. Do the three become usable
**Yes, all three, by the rule of `needs.md`, section 7** (80 % held, 40 % read), with the committed code, run again; my figures are the builder's.

| | Held | Read, as `needs.md` counts | Places read | Places that name a document here |
|---|---|---|---|---|
| rust-rfcs | 100 % | 2.9 → 48.5 % | 563 of 1,344, 41.9 % | 561 of 981, 57 % |
| ember-rfcs | 98 % | 4.3 → 48.7 % | 271 of 607, 44.6 % | 271 of 355, 76 % |
| go-proposals | 98 % | 7.5 → 58.5 %, 31 of 53 | 33 of 367, 9.0 % | the same 31 of 53 |

- "Held" is the trials' figure; I did not count it again. None becomes good: the mint still gives a wrong number (need 2).
- For go-proposals the rule counts the 53 places that name a design, and the prototype's report gives 33 of 367 without saying so. The design foresaw 47 of 53: it is 31.
- **Usable is not green.** `check` still gives 316, 61 and 53 findings there. This piece takes away 2 of them and adds 4, all true.

## 7. Why the trials show fewer than 44
Because 42 of the 44 are in k8s-keps, which the builder did not run; with one Registry on `sig-node`, as the trial has, most KEPs have no
Entry. I moved its proposals into one folder in a copy (647 documents, two duplicates left out) and ran the prototype: **42 ids named elsewhere, in 19
files**, 23 by the Registry's own template and 19 by none. With rust-rfcs' 2 that is 44. The figure is true, and it is worth nothing until `several-folders`
is built: two Registries cannot declare the same `issues/{n}`, which is refused `E-CONFIG-SEMANTIC`.

## 8. The other checks
- **A project that the design gave no line for**, `moj-modplatform`, with `blob/main` and `tree/main`: 54 of 54 places read, 0 findings, though the design counts 119
  bare placeholders there.
- **Replays**, which the builder left: ember-rfcs 5 commits, rust-rfcs 6, go-proposals 7: the same verdicts as the trials, 2, 3 and 2 refused, for the
  old reasons. No commit is refused for a URL.
- **Who declares nothing**: `check --json` gives the same bytes on `slips` and `govuk-aws`, six turns each. Warm processor time, medians of 30
  checks: 0.28 before and 0.30 s, 0.38 and 0.45 s; the ranges overlap, 0.35 to 0.46 against 0.31 to 0.67. No cost shown, a small one not excluded.
- **The builder's word on his red tests**: `test_the_seven_ids_…` is wrong as he says (`entry_verdict` gives nothing for a retired id). I corrected it in my copy.
  C5 must be corrected too.
- **The older tests**: no test changed after 66a91b3b, no older test file at all. Run: 13 files of the domains touched, 317 pass, 2 fail, both in `tests/system/test_layout.py`, both `No module named pip`. The first of
  the two fails on the code before too; that second run was cut there.

## 9. Planted faults
Eighteen, one at a time, in a copy, each against the tests named for it. **Fourteen are caught, four survive.** Caught: the templates out of the cache's key; the number not
compared; any id with no document excused; the shortest template read; the Default branch's keys alone; a landing's debt for any finding; the residue covered by a URL;
an image's text; a closing `)`; the whole line excused; history; one reading enough to excuse; `--changed` not widened; debt beside another file.

| Survives | What holds it today |
|---|---|
| the new path written raw, with no `%XX` | only the tests of `tessr fix`, red until AC-518. The code is right (run: a registry moved to `docs/é +n`) |
| a folder's URL rewritten to a file that is no `README.md` | the same; the tester said that no test states it |
| an id in a link **in a table cell** no longer excused | no test has a table. The code is right (run) |
| a directive counts a URL that one configuration alone reads | no test |

## 10. Not reached
The 105 tests as a whole, so the builder's "100 pass" is his word, but for those that section 9 ran; k8s-keps' dead links and the cost of its first check; `ms-terminal`; the replay of swift-evolution;
exports beyond the two tests; the language server; two clones racing on a push. The driver of section 3 is random, not exhaustive.
