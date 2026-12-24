Verdict: refused

Three small changes are asked, named below. The design itself stands: outside the thirty its rule does as well as on them.
Judged at `45963e75` on 2026-12-24, on a machine at load 13 to 32. Everything here was run, unless it says **not run**.

## What must change
1. **The answer `adr` can give a used number to a second document.** The question says `Type adr, links, or a folder to declare`. In a tree whose
   folder is `adr`, holding numbers 1, 21 and 102, the first line is `tessr can hold adr, and Enter does not declare it`. The owner types
   `adr`, and gets an empty Registry at `docs/adr`. After the landing, `tessr mint adr "Next one"` prints `ADR-1	docs/adr/ADR-1.md`, beside
   `adr/0001-t.md`. Number 1 then names two documents. The build of main offers the folder `adr` itself. Change: a word that is also a folder of
   the tree must mean the folder, or the two answers must take words that no path can equal (`links` has the same fault).
2. **Enter declares pages that state no number.** Section 2.2 passes "a folder with no number", against its own reason, "evidence in the documents, not
   in the folder's name". In mozilla-appservices, `docs/design` (ten named pages, none numbered) becomes `DN` by Enter. The next steps are
   `tessr adopt docs/design --plan`, and every new page there is refused at its commit until it takes a `DN` number for good (`commit exit 1`, on
   a small tree). Main does the same. Change: a recognised folder that holds documents, none numbered, is no yes. An empty one may stay.
3. **A false sentence turns a yes away.** On tekton: `no folder name, file name or link gives their prefix`, where 148 links in
   `teps/README.md` read `[TEP-0001](0001-…)`. Seven links of a file to its own
   sections, such as `[TEP-0023: …](#…)` in `0090-matrix.md`, count as links that name that file by another number, and bar the prefix. Change: a link of a file to itself is no evidence for or against. With that
   one condition added to `read_prefixes`, the answer is `tessr fits teps: 148 numbered documents; 147 titled with their number, 148 linked by it`.
   Where a prefix is barred all the same, the line must say that links disagree, not that none gives it.

## The holdout: twelve projects, the expectation written before the run
The harness's `prepare` and `init`, local bare remote, Enter at each question.

| Project | Expected | Said | Enter leaves | Answer | Enter | `wrong_if` |
|---|---|---|---|---|---|---|
| nats-adr | yes, `ADR`, 55 | yes, 55 | 55 adopted, gaps skipped, 2 numbers `reused`, second `init` green | right | right | one clause: the generated `README.md` is not mentioned |
| adr-tools | yes, `ADR`, 9 | yes, 9 | 9 adopted, green | right | right | no |
| mozilla-appservices | yes, `ADR`, 11 | yes, 10, **and `docs/design`** | `ADR` 10 adopted, `DN` over 10 pages | wrong | **wrong** | **yes, twice**: `docs/design` by Enter; record 0000 left out |
| tekton-teps | yes, `TEP`, 148 | **choose**, prefix | nothing | wrong | **wrong** | no |
| k8s-hard-way | no | choose, own and prefix | nothing | wrong | right | no |
| rails-weblog | no | no, 0 of 511 | nothing | right | right | no |
| pandoc | no | no, names | nothing | right | right | no |
| mkdocs | no | no, 3 of 39 | nothing | right | right | no |
| matrix-msc | no | choose, range: 4577 may be another's | nothing | wrong by the word; the reason is the expected one | right | no |
| aries-rfcs | choose, 2 folders | choose, `features`, 87 of 134 | nothing | right | right | no |
| dotcom-rendering | choose, 2 folders | **no**, repeat: 35 share 30 | nothing | wrong | right | no |
| bitwarden-docs | yes, `ADR`, 45 | yes, 45 | 45 adopted, 13 findings as debt, green | right | right | no |

- **The word is right in 7 of 12. What Enter leaves is what was expected in 10 of 12.** Counted as the 17 of 30 is, where a choose is not right and
  a project that numbers by pull request is not either: **7 of 12** (nats-adr, adr-tools, bitwarden-docs, k8s-hard-way, rails-weblog,
  pandoc, mkdocs). That is 58 % against 57 %: the bars are not fitted to the thirty. With changes 2 and 3 it would be 9, if record 0000 is forgiven.
- No wrong number was granted by Enter in the twelve. The two failures are the first two kinds a maintainer meets: too much, and too little.
- **dotcom-rendering**: `35 numbered documents share 30 numbers, so a number does not name one document` is false of it. Two series in two folders each start at 0.
  The repeat is counted over the tree, though a Registry holds one folder. Counting it in each folder would answer choose.
- **Expectations I find wrong or too strict**: `matrix-msc` (choose with that reason serves the owner better than no; its own text half says so), and the `README.md`
  clause of `nats-adr`, which no answer of `init` could know. Record 0000: no Registry of any build holds 0, and `init` names the file. I kept all as written.

## The promise
| Defect | Main | Prototype |
|---|---|---|
| 3 | `MASTG-TECH-0058.md` adopted as 1 or 2 | **repaired**: refused with its own number; a folder of them adopts at 3, 58, 60, and mints 61 |
| 5 | the jump is not said | **repaired**: said, with its command; that horizon, landed first, is told in the commit and the next is 4 |
| 6 | the first commit is refused | **repaired**: asked, `reused` written, the commit passes, 0 findings |
| 10 | `.rst` folder declared, `PEP-1` | **repaired for the folder of `.rst` alone.** With one `notes.md` in it, it is declared, and `mint` gives `PEP-1` beside `pep-0001.rst`, in silence |

- **Left of defect 3**, under prefix `TECH`: `Tech-0062-foo.md`, `x-tech-0061.md`, `[TECH-74] foo.md`, `TECH#64.md`, `TECH.63.md` are still adopted as 1. The contract lists its
  separators and case, so this is its limit. 19 names tried on both builds: 4 more are refused than on main, none less.
- A Registry replaced by `links.alone` is refused, at the commit and at `check`. But its `next:` says to land the removal alone, and a configuration with neither is refused too.

## Links alone
- On a planted file of 19 lines it finds dead paths, images, references, an anchor and a conflict; it leaves code, `mailto:`, `//host` and `{{< ref >}}` alone.
- **It says falsely**: `../../issues/1`, `docs/t` and `docs/t.html` of a site, `/guide/` (the offer warns of this one alone), `{#custom}` anchors, `#L3`. **It misses** `<a href>`.
- **It reads `.md` alone.** rails-weblog has 503 `.markdown` posts: `debt: 0 findings in 0 of 7 files`, and a commit that adds a dead link to a `.markdown` file
  passes. The offer says "to a Markdown file", and the first line counted 511 documents.
- On the holdout: k8s-hard-way 0, tekton 42, matrix 15, aries 21, bitwarden 14, dotcom 12, mozilla 61, mkdocs 28, pandoc 194. The ones I opened in tekton and matrix (seven) are true.
  At mkdocs nearly all are fixtures or anchors of included files, and in pandoc many are samples. All nine land, and their second `init` ends `nothing left to run`.
- A new dead link in a file already in debt passes, as the offer says.

## The time
Processor seconds of the engine, one whole `init` with Enter, builds in turn:

| Project | Main | Prototype |
|---|---|---|
| govuk-aws, 3 runs | 4.2, 3.6, 3.9 | 3.3, 2.7, 2.5 |
| jabref | 38.4 | 20.1 |
| swift-evolution | 11 to 13 (declares nothing); 36.0 when told to declare, and then refused | 50 and 55 with no debt question; **108.2** with three |

- **The cause**: each answer is a new request, and each request after the last title builds the whole draft again. In process, the request before the history
  question took 12.8 s and the next 14.8 s. swift-evolution asks four questions there, so it drafts five times. Each draft
  parses every document four times (2420 parses for 604 files, in the builder's profile). Main has the same fault at its debt questions; the history question adds one more.
- **A lost engine**: the limit is on one request, not on the whole. One is 13 to 20 s of processor here, so on an idle machine a maintainer of 600 documents
  waits five times that in silence and loses nothing (inferred). It takes a machine five times slower, or some 3 000 documents. At load 26 I saw answers of 76 and
  101 s and no loss; the builder saw one. Keeping the draft between two answers would remove most of it. Reserve, not a refusal.

## The texts, read as a stranger
- **Clear**: every yes; the range line of matrix-msc; the history lines; the offer of links.
- **An empty repository** reads `tessr is not for these documents as they stand: 0 of 0 have a number in their names (one in ten is needed).` It has no document, and it is the one that `tessr`
  suits best. It needs words of its own.
- **A choose with no terminal gives no reason**: `tessr can hold teps, and Enter does not declare it:; expected a folder that fits, found none.` It ends on a colon, and an agent has no Enter.
  The lines that follow, and the `not declared:` line that section 2.5 keeps, are not printed. Section 2.5 asks for both, so the contract disagrees with itself.
- **`next:` never names the folder** that the first line named: `tessr setup declare <folder>`, where `tessr setup declare teps` was known.
- `to begin decision records: mkdir -p docs/adr` prints also where `docs/adr` is the folder held.
- `tessr find x` under links alone ends `next: name one registry: ` and nothing after it.

## The planted faults
27 faults, one at a time in a copy, against the test file of their criterion: **21 caught, 6 survive**. Survivors, each a bar that no test holds:
- exactly one repeat in ten read as no fact (`>` for `>=`, `fit._no`), though section 2.3 now decides it;
- a link counted under another prefix than the folder's (`fit.points`);
- a title that opens with `12` taken for number 1 (`fit._titled`, its end);
- a recognised folder of `.rst` alone passing as a yes (`fit.passing`);
- `TECH-73a` read as 73 (`detect.stated_beside`, its end);
- links of hidden files counted (`_Readings.links`).

Caught: one in ten, half for a format, a name and a range, three proofs, their sum, `WSTG-REC`, `_index.md`, a known name against the range, a prefix inside a word,
`links` left free in a declaration, the key left behind, `[scopes]` beside it, the horizon's notice, a declined folder kept, the history line, the
shallow clone, documents always opened, the number a mint would give, `README.md`, the count of other folders.

## The older tests
No older test file was changed. I read the failures of 22 of the 73, in the builder's logs, among ten criteria. 18 are what he says: the first lines, the empty repository, the
root with no title. Four lose a thing that the contract does not take away: `ac299_records_of_two_prefixes`, `ac465_a_root_of_several_prefixes` and `ac299_numbered_records_at_the_root_stating_no_prefix`
lose the ready commands (`git mv …`, `tessr setup declare .`), and `ac541_without_a_link` its `held:` line. The builder names two of these.

## Not reached
The harness's own replay of links alone; a push race and merges in both orders (no change of the allocator); the 73 tests run again (read only); time on an idle machine;
no second reader who foretells the answer; `.adoc` or `.rst` as a format held, since no build holds one.
