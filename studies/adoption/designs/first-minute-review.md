# Review of `first-minute`, against what the repository holds

Read at `45a1c252`: the design, `ADR-draft-77aa66-1`, criteria 2 to 11 (named by the last number of their draft ids).
**V**: I ran it with the `tessr` of main, in throwaway repositories, or read it on the pinned trees. **I**: inferred
from the text. Nothing of the design is built.

**Verdict.** Nine points block. None asks for another design: survey, verdict, then questions is right. But the verdict
has cases with no text, two rules break decisions that stand, and one yes (never the default)
frees numbers that nobody names.

## The points that block

| # | The sentence | What it meets | What would settle it |
|---|---|---|---|
| **B1** | Section 2.1: **in part** when a series holds one document in ten; section 2.4 gives seven reasons | A plain series has none of the seven: one folder, `.md`, one number in each name, no gap, titles without numbers, no citation. It is criterion 5's own fixture *Neither*, and the likeliest stranger's folder (`docs/specs/0001-x.md` to `0006-x.md`). Verdict **in part**, first line unwritten (I) | An eighth reason, `nothing shows these numbers are the documents' own`, with its second line, the command that declares, and a row in criterion 4 |
| **B2** | 2.1: the survey "opens no document" and "ends in a verdict"; **yes** needs section 2.3, which reads titles, links and tokens. `init` opens documents where a folder "holds two numbered files or more, or its name is recognised" | wstg and who-immz are a **no** and hold such folders, so they are opened, against section 3 ("it costs only names") and the design's proof 1 ("no document opened for the thirteen"). Criterion 2 wants nothing opened beside `docs/x/adr/index.md`; 2.1 opens it, its name being recognised | Say which folders are opened: not one whose series is a place in an order, not a recognised one with no record. Say that a **yes** costs a read of every document |
| **B3** | 2.7, point 2: a file states a number when "three candidates or more of the Registry share the text before it" | ADR-5.2: "The rule reads the name and nothing else, so a file's status never changes when another file is added (ADR-1.4)". Here the third `eip-*.md` changes the first two. It also refuses what ADR-5.2 promises, "Its own path adopts it". V: with `eip-1.md` to `eip-3.md`, `init`'s and the plan's lines print `tessr adopt t/eip-3.md --plan`; each would now meet `E-ADOPT-STATED`. Under prefix `V`, `v2-plan.md` "states nothing" in ADR-5.2, and states 2 here | Drop point 2, or keep it for the folder's adoption alone and let the path adopt. Rewrite the `next:` of `E-ENTRY-UNREGISTERED`, of `init`'s `not adopted:` and of the `withheld` line, and add each to criterion 9 |
| **B4** | Criterion 9: `tessr adopt t` withholds `MASTG-TECH-0058.md` and "grants one number"; the path is refused `E-ADOPT-STATED` | ADR-5.2 refuses, before any write, a name that "a template `setup detect` would propose numbers". Section 2.8 makes `MASTG-TECH-{n:04}.md` such a template. V, on `TECH-5-a.md`, `TECH-6-b.md`, `notes.md`: `tessr adopt t --plan` exits 1, `E-ADOPT-NAME-NUMBER` twice, grants nothing. So the build refuses the folder, under another code: one case, two codes | Choose one: extend `E-ADOPT-NAME-NUMBER` (its `next:` already gives rename, template, `exclude`) and add `--ignore-name` to it; `E-ADOPT-STATED` only for a name no template reads, if at all |
| **B5** | 2.9: "Read history from after that deletion, and give SE-576?"; the design: "The promise is not weakened" | The Horizon is one for the repository, and frees every number deleted behind it. V: `0040-gone.md` and `0831-x.md` deleted, the Horizon put after them in the draft: the commit passes with no `notice[horizon]`, which ADR-6.2 asks for, and the next mint is `DEC-2`. The number 40 is freed and nobody said so. RUL-158.4: "The move names every number it frees, in every registry". ADR-2: a number that named a document names no other | The question lists every number it frees, in every folder; or `init` only names the fact and prints `tessr setup horizon <commit> --plan`. The design's first lines state the case. Say that the commit must be on the first-parent chain, and what two folders with two such deletions ask |
| **B6** | **No**: "tessr is not for this repository"; section 4: a false no needs "a folder of another name … under a tenth of the documents" | Two more false noes. (a) Five distinct numbers make a series, so three records `cr/CR-1-x.md` to `CR-3-x.md` are not one: if they state no number inside, the answer is **no** with `numbers met: none`, over files main offers to declare (V). (b) A project with prose folders that wants to begin decision records, which README, UG-1.2, ADR-26.2.21 and AC-299 all serve: main asks `Create docs/adr …? [y/N]` and prints `mkdir -p docs/adr && tessr setup declare docs/adr`. Both leave, and the new `next:` leads there only to `E-DECLARE-PATH` (V) | The first line speaks of the documents, not of the repository. Keep `if you have none yet: mkdir -p docs/adr && tessr setup declare docs/adr`. `numbers met:` names a series of two to four. Restate section 4 |
| **B7** | 2.6: links alone "judges … no path from a site's root", "by the rules … of ADR-8.2"; the question says that it "refuses a commit that adds a relative link to a file … that does not exist" | V: a commit that adds `[y](/functions/y/)` is refused `E-LINK-TARGET`. `needs.md` counts 1,983 such false findings. In a file kept as debt, a new dead relative link passes with `notice[debt]` (V), and debt is the default. So the offer is untrue twice, first in hugo-docs, which the design takes as its model | State both in the offer or in its answer: links from a site's root are judged as paths, and a file kept as debt is never refused. Or leave such links out under `alone`, as a rule of its own, with `site-links` |
| **B8** | 2.4: with no terminal, **no** and **in part** refuse `E-INIT-EMPTY`, "never `E-INIT-ASK`: there is no answer to write" | There is one, the link question, whose written form 2.6 gives. RUL-165.1: with no terminal `init` "refuses, and names how to answer"; the design does not list it as changed, nor UC-1.13. Not decided: `init` with no terminal on a **yes**; the `next:` of **in part**, everywhere; `tessr init --links` with no terminal and findings; `--links` beside `--preset`, `--defaults`, `--json` or a configuration that exists | A table: verdict by door (terminal, `--defaults`, `--plan`, no terminal, `--json`), each cell with its lines, exit code and `next:`. RUL-165.1 in the list of rulings |
| **B9** | 2.3: "every other numbered folder is asked in one question"; criterion 3: the link question is its "one question" | Under **no**, are the folders of wstg, or `cases/`, offered? The design says "one question for all folders, not 15" of wstg, and criterion 3 says none. Also not decided: the project's name and Scope, which ADR-26.2.23 asks first and `[project]` needs; a yes to a folder, then the link question; `declare`, `exclude` and `judge`, which the one question no longer offers (RUL-165.2, AC-299's `not declared:` lines) | The ordered list of questions for each verdict, in place of ADR-26.2.23's, and what becomes of `not declared:` and of an exclusion |

## To repair

| # | The sentence | What it meets, and what would settle it |
|---|---|---|
| R1 | 2.2: "A name led by a date or a year states none" | V: ss14-docs holds 86 files `maintainer-meeting-2021-09-19.md`, six years, 86 of 341 documents. Not *led* by a date, so a series of six numbers at 25 %, and **in part**, where the design says **no**. The scratch simulation skips a year anywhere. Say "whose first number is a date or a year" |
| R2 | 2.2: "the text before their first number" | In `0x10-V1-a.md` the first number is `0`, so criterion 4's third row holds one distinct number and is no series (V: a plain reader finds none in asvs). Define the hexadecimal form |
| R3 | 2.4: "one line for each series, three at most" | Which three? V: in gesetze the largest is `muenz`, 277 files and 8 numbers; the design prints `luftvodv_` first. Give the order, and say whether the count is files or distinct numbers |
| R4 | 2.9: a yes by default writes `reused`, and `--defaults` takes it | ADR-26.2.19, "**`init` refuses the same way**", for which RUL-159.4 calls the step "the owner's". The design notes it, the record does not. ADR-26.2.23, "The horizon is shown, not asked", also falls. Name both as replaced |
| R5 | 2.9: "`init` makes the history read" | A shallow clone cannot. No line says what is asked or refused there, nor in Local mode before a first commit |
| R6 | 2.6: `setup declare` removes `alone` in the declaration's diff | V, UGD-7: a declaration that also changes `links.untracked` is refused `E-CHECK-DECLARE`. The key needs its exception in ADR-8.2, for the check and the hook; criterion 8 should commit through the hook |
| R7 | 2.6: `tessr init` once links alone has landed | The chain converges, then prints `next: tessr setup agents`, whose text tells agents to mint. Say where the chain ends. Say also what `setup clear` does, and whether `[scopes]` and `[policy]` may stand beside the key |
| R8 | 2.6: a new key, `registries` no longer required | ADR-1.2 ties each to a schema's number. Say which schema absorbs it |
| R9 | 2.8: `setup declare` refuses a folder with two numbered files of an unread format and none of a read one | `notes/` with `overview.md`, `scan-1.txt`, `scan-2.txt` is refused, and the `next:` offers no way to number the `.md` beside them. Refuse only where the folder holds no Markdown document, or give an option. `formats` shares the text |
| R10 | 2.1: documents are opened only for a numbered or recognised folder | ADR-26.2.26.3 and AC-541 draft `docs/roadmap.md`, a file with no number, from links into its headings. Under this rule it is never read, and the answer is **no**. Exempt it or say that it falls |
| R11 | Design: "no slower check, no changed answer" for who does not use it | 2.7 and 2.8 change `adopt`, the hook's adoption and `detect` in repositories already set up. Section 4 says so; the design's paragraph should. It costs two options and two new codes, not "one option, three refusals" |
| R12 | `--plan` "prints the same text" | ADR-26.2.23 fixes its first line, `init would ask, and this plan takes each default in brackets:`. And "nothing written" in a plan? Give the plan's whole text once |
| R13 | `"verdict"` in `--json`: `answer`, `documents`, `series` | An agent gets neither the reason nor its second line, which is where "Do not adopt this folder" stands. Add `reason`, `folder` and the lines |
| R14 | The **yes** line | No criterion holds it. Its forms at zero are unwritten: jabref has no title, moj-modplatform no citation. Section 2.4 says "cited by it", the design "cited by their own number" |
| R15 | Sentences that change | Missing from the list: README (`yes is the default in an empty repository`), RUL-165.1, ADR-26.2.3, ADR-26.2.19, UGD-2.1, UGD-16.1, UGD-20 (`E-INIT-EMPTY`), and the mapping skill, which names the folders `init` does not recognise |

Remarks. `tessr mint would give 76332` in go-proposals: `design/80645/` exists there, a folder of images (V), so the higher
number is already in the tree, unseen. "Check the links of these 1037 Markdown documents" repeats the count of all seven
formats: in peps the two differ. The question offers the check in rgaa and hugo-docs, where the design says it is worth little.

## What a stranger would misunderstand

| The text | What is read |
|---|---|
| `its documents are not numbered one by one` | In wstg every file begins with a number and every test has an id. The reader concludes that the tool looked badly. `a place in an order` explains it, two lines later, in words of ours |
| `numbers met: 101 of 6637 documents (l/luftvodv_106 …)` | That these 101 are a candidate. Nothing says "too few to count: one in ten is the bar" |
| `not read: the inside of a file …` | Good: the most honest line of the page. Kept |
| `with no registry and no number?` | "Registry" was never explained. `Only check the links …, and number nothing?` says it |
| `nothing written`, then `if a folder does hold numbered documents` | Clear. But `<PREFIX>` is unexplained: one example, `ADR`, is enough |
| `can hold these documents only in part`, then `No registry can hold them` (peps) | A contradiction: none is held. "In part" is false for formats, `#`, two parts and two numbers. Say `cannot hold these documents yet` there |
| `Do not adopt this folder as it stands.` | "Adopt" is not known yet, and nothing says what to do instead |
| `48 cited by it as ADR` | "It" is the number; the reader looks for a person or a folder |
| `declare`, then `The next number would be SE-832` | Clear, and the best question of the set, once it says what else it frees (B5) |

**Can its reader predict the verdict? No.** Six bars decide it: five numbers, one document in ten, three folders, eight in
ten, half of a range, three citations. No text prints one, and a maintainer one file under a bar cannot know. Each line
should end with its bar, as the `held:` lines of ADR-26.2.26.1 must (`3 distinct numbers propose it`): `36 of 38 titled
with their number (half is enough)`, `89 numbers used of 73557 (half is needed)`. A **no** should name the nearest series
and what it lacks. An agent needs the same in `--json`.

## Claims checked on the pinned trees (V)

Right: hugo-docs 1301 files, 1037 documents, no series; gesetze 10709, 6637, 101, and `a/adr` with `index.md` alone; rhel9-cis
148 and 4; multicodec 8 and 1; k8s-keps 139 in `keps/sig-node`; who-immz 82 in 6 folders; stylecop 828 in 4; wstg 167; rgaa 106;
swift-evolution's 831, added and deleted on 2017-07-18, highest living 575. Wrong or loose: ss14-docs (R1), gesetze's order
(R3). Not checked: Enter right in 17, and the counts of citations.

## Sound

The key `alone`, written and never inferred. The three points of Enter, on the six folders. RUL-165.2, RUL-164.3 and RUL-111
quoted as they stand. `E-DECLARE-FORMAT` agrees with `formats`. A lone `index.md` read as a page. A wrong number refused
rather than warned of, whatever its code.
