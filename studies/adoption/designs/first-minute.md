# The first minute: what `init` says, and when the answer is no

The contract is ADR-draft-77aa66-1 and its ten criteria, AC-draft-77aa66-2 to AC-draft-77aa66-11. **The promise is not
weakened**: no design here lets a number go to two documents. One part strengthens what an adoption grants.
**V** means a command showed it on the pinned trees. **S** means a scratch simulation of the rule, run on the thirty trees
with the product's own name reader. No prototype exists. **I** means inferred.

## The need
- Enter at every question is right in 11 of 30, and in 9 of these nothing happens. 22 projects ask for better first minutes.
- 12 hold nothing `tessr` manages, and none was told. 7 of the thirty would use the link check alone.
- The steps `init` leads to offer wrong numbers in go-proposals, asvs and mastg (defect 3), and `PEP-1` over `.rst` (defect 10).
- Three have a next number set by a file long gone (need 19, defect 5). jabref's first commit is refused (defect 6).
- What `init` sees today: Markdown files directly in one folder, under twelve templates. Everything else is "none".

## Three designs
**A. Say it better.** The same decisions, other words. In go-proposals:
```
design: 122 files, 87 numbered 2775 to 76331. Declare it as a registry? [Y/n]
```
The maintainer reads more and presses the same Enter. No folder is seen that was not. Nothing stops `TECH-100`.

**B. Survey, verdict, then the questions** (chosen). `init` reads file names first, and says yes, in part or no before
it asks. Enter declares a folder only where the documents show that the numbers are theirs. In go-proposals:
```
tessr can hold these documents only in part: 91 documents use 89 of the numbers 2775 to 76331 (design/2775-binary-only-packages.md …)
  Numbers this far apart are most often given elsewhere, by an issue or a pull request. tessr would hold these files, and
  tessr mint would give 76332, which that source may give to another document.
design: 91 files. Declare it as a registry? [y/N]
```

**C. Declare every numbered folder, sort later.** Enter always gives a configuration, and debt absorbs the noise. In wstg,
Enter gives 15 registries, one for each chapter folder, each numbering from 1. Each needs a prefix, for good.

| | A | B | C |
|---|---|---|---|
| Enter right, of 30, counted as `needs.md` does | 11 | 17 (S) | 9 or fewer (I) |
| Folders with no records declared by Enter | 1 (gesetze), and 4 empty `docs/adr` | 0 (S) | 30 (S) |
| Projects of the 12 told no | 0: today's reader cannot tell them from asvs | 12 (S) | 0 |
| Opens | nothing | links alone; a reason for each project that fits in part | a configuration everywhere |
| Costs | a day | a survey, one key, one option, three refusals | a question less, and an owner who must undo |
| Breaks | nothing | three rulings change; slips loses its Enter | the rule that a prefix is chosen |
| The promise | kept; wrong adoptions stay | kept; wrong adoptions stopped | kept; more wrong adoptions |

## The choice: B
A cannot say no truly: today's reader answers "none numbered" over asvs and over hugo-docs alike. C makes permanent
what nobody read. B needs one new idea, the survey of names, and everything else follows from its three answers.

**From what evidence.** A folder fits when its prefix is known, its documents state or are cited by their own number, and
half of the numbers in its range are used. On the thirty (S), six folders pass, all right:

| Folder | Title states its number | Bound by a link or a token | Share of its range used |
|---|---|---|---|
| govuk-aws `docs/architecture/decisions` | 36 of 38 | 2, and a recognised name | 0.97 |
| jabref `docs/decisions` | 0 of 86 | 34 | 1.00 |
| moj-modplatform `architecture-decision-record` | 43 of 45 | 0; the name joins the list | 1.00 |
| cosmos-sdk `docs/architecture` | 61 of 62 | 48 | 0.80 |
| swift-evolution `proposals`, `proposals/testing` | 0 | 574 of 576; 28 of 30 | 1.00 |

The nearest folders that must fail: slips 0.14, ember-rfcs 0.21, rust-rfcs 0.16, go-proposals 0.00 of their range. The 30
folders of pages (cosmos-sdk 7, wstg 15, who-immz 4, and four more) have no title and no citation of three numbers.

### The answers to the four questions
1. **Fits, in part, or no**: the texts below.
2. **The default when a folder is numbered**: declare, when the three points hold. Otherwise nothing, in one question
   for all folders, not 15. Numbers far apart: asked, with no as the default.
3. **`tessr check` with no Registry**: yes, under `[links] alone = true`, and never without that key. It promises dead
   relative links, dead anchors and conflict markers in tracked Markdown, on each commit. It promises nothing on ids, URLs or
   a site's own rules, and it writes no ref.
4. **A number that disagrees with the name**: the file is withheld from its folder's adoption, and refused by its path,
   until a template reads it or the owner writes `--ignore-name`.

## The texts, on twelve of the thirty
Counts are those of the simulation. The build may count a few files otherwise.

**The clear no**, hugo-docs, word for word:
```
tessr is not for this repository: its documents are not numbered one by one.
  read: the names of 1301 tracked files, 1037 of them documents
  numbers met: none
  not read: the inside of a file, so not a number in a table, in a heading or in a data file
One part of tessr needs no number, the link check: it refuses a commit that adds a relative link to a file or a
heading that does not exist, or that leaves a merge conflict in a document.
Check the links of these 1037 Markdown documents, with no registry and no number? [y/N]
nothing written
next: to check links alone: tessr init --links; if a folder does hold numbered documents: tessr setup declare <folder> --prefix <PREFIX>
```
The same text, with these middle lines:
- **gesetze**: `read: the names of 10709 tracked files, 6637 of them documents`, `numbers met: 101 of 6637 documents
  (l/luftvodv_106 …)` and two more series, `a/adr is named like decision records and holds one page, index.md`.
- **who-immz**: `numbers met: 82 files in 6 folders count from the start in each
  (library/9789275119532-eng/sections/sec-001-111-definition-of-ehealth.md …): a place in an order`.
- **rhel9-cis**: `read: the names of 148 tracked files, 4 of them documents`, `numbers met: none`.
- **multicodec**: `read: the names of 8 tracked files, 1 of them documents`, `numbers met: none`; its question is
  `Create docs/adr as a registry of decision records? [y/N]`.

**In part**, each after `tessr can hold these documents only in part: `, then its second line and the link question:
- **peps**: `752 numbered files ending in .rst, a format tessr does not read as documents (peps/pep-0001.rst …)` / `No registry can hold them, and one declared
  here would start a second numbering beside theirs.`
- **k8s-keps**: `664 numbered documents share one numbering over 32 folders (keps/sig-node holds 139)` / `A registry holds one
  folder. tessr would call every other number unknown, and could give it again.`
- **asvs**: `most of 225 file names hold two numbers (5.0/en/0x10-V1-Encoding-and-Sanitization.md …)` / `tessr reads one
  number in a name and cannot tell which is the document's. Do not adopt this folder as it stands.`
- **go-proposals**: above, under design B.

**Yes**, then the questions of today:
- **cosmos-sdk**: `tessr fits docs/architecture: 62 numbered documents, 61 titled with their own number, 48 cited by it as
  ADR.` Then `docs/architecture: 62 files. Declare it as a registry? [Y/n]`, and for the seven tutorial folders nothing but
  the one question `Declare one of these folders? Its path, or Enter for none [none]`.
- **jabref**: `tessr fits docs/decisions: 86 numbered documents, 34 cited by their own number as ADR.` Then `ADR-40
  named another document in the past. Let it name the document that holds it today? [Y/n]`. The first commit passes.
- **swift-evolution**: `tessr fits proposals: 576 numbered documents, 574 cited by their own number as SE.` Then `The next
  number would be SE-832, not SE-576: proposals/0831-substring-affordances.md, deleted on 2017-07-18, stated 831. Read history from after
  that deletion, and give SE-576? [y/N]`.

### What it would say on the others (S)
| Verdict | Projects |
|---|---|
| yes, 5 | govuk-aws, jabref, moj-modplatform, cosmos-sdk, swift-evolution |
| in part, 12 | the four above; ember-rfcs, rust-rfcs, slips (given elsewhere); jenkins-jep (format); mastg (several folders); stylecop (same numbers); ms-terminal (`#`); rgaa (two parts) |
| no, 13 | the five above; comply-soc2, future-standards, nist-oscal, prom-runbooks, ruff, ss14-docs, riscv-isa, wstg |

### What it would say wrongly
- **wstg: no.** Its pages have ids, `WSTG-INFO-02`, that no file name states. The needs call it one that could change, with
  a renumbering the promise forbids. The no is right today and its reason is thin.
- **slips: in part, Enter nothing.** Today Enter gives its 23 files. It lost that because its next mint is wrong (174 for 28).
- **stylecop**: one of its four folders would fit, once the shared text `SA` is a template. The line does not say so.
- **swift-evolution**: `policies/0001-…` is still not mentioned, and Enter still leaves 832 as the next number.
- **riscv-isa**: the no is silent on `marchid.md`, a table of 55 numbers. It says that it did not look.
- **mastg**: three of its seven series are named, not seven.
- **The thirty chose the bars.** One in ten: the smallest series that must count is 0.16 of its documents (rgaa), the largest
  that must not is 0.065 (wstg). One half: 0.80 against 0.21. Both gaps are wide, and proved on nothing else.

## What is wrong if the choice is wrong
A false no turns away a project that fits: records of an unknown folder, that nothing cites, untitled by number, under a
tenth of the documents. It is one line from the truth, since the text names the series and the command. A false yes declares
a prefix for good. That is why Enter needs three points, and the no needs only names.

## Rulings to change
| Ruling | Old | New | If the owner says no |
|---|---|---|---|
| RUL-165.2 | "It is the default where nothing shows the folder is another numbering." | It is the default unless the folder's own documents state or are cited by their numbers under one prefix, and half of the numbers in its range are used: declaring is then the default. | The verdict stays, its yes asks with `[judge]`; cosmos-sdk and swift-evolution lose Enter |
| RUL-164.3 | "A folder Tessera does not recognise is the user's to decide: declared by him, excluded, or judged as it stands" | the same, and: folders that show no number of their own are asked in one question, and each keeps its written form | One question for each folder, 15 in wstg |
| RUL-111 | "declares a Registry for every folder it recognises that holds markdown files" | …that holds records, or no document but its `README.md`; its numbers far apart, only on a yes | gesetze and go-proposals keep their bad Enter |

ADR-26.2.19 already decides that `init` refuses a reused number as `setup declare` does. Here `init` asks instead.

**Sentences elsewhere that change with the build:** ADR-26.2.21 (the default of `docs/adr`; numbered folders; the root),
ADR-26.2.23 (questions 3 and 4), ADR-5.2 ("Why withheld, and not refused" gains the second rule), ADR-8.2 (a
configuration with no Registry), AC-299 and AC-465 (defaults), UG-1.2, UG-2.1, UGD-2.2.1 (the shared text), UGD-15 (the key),
UC-1.5, UC-1.8 and UC-1.13. A new case is owed: "Is Tessera for my repository?"

## Who does not use it pays nothing
A repository with a configuration sees no question, no key and no slower check. A first `init` that ends in no opens no
document. The names of each of the thirty trees were read in 0.4 s or less (V, `git ls-tree` and the scratch reader), where
`init` took 144 s on gesetze and 222 s on cosmos-sdk in the trials, on a loaded machine. One new question appears only where history holds its cause.

## What the prototype must prove, and where
1. The verdicts of the table above, on all thirty, with no document opened for the thirteen: an audit of opened files.
2. **On ten public projects that are not of the thirty**, picked before the run: how many verdicts a reader calls wrong. This
   alone tests the bars.
3. Enter to a green second `init`: jabref, moj-modplatform, cosmos-sdk, swift-evolution, govuk-aws.
4. Links alone, over the trial windows of rhel9-cis, ss14-docs, future-standards and nist-oscal: the true refusals the trials
   found come back. Over hugo-docs: how many false ones a yes brings, and whether the one debt question is enough.
5. The printed steps of asvs, mastg, stylecop and peps end with no wrong number granted.

## Interfaces with the other pieces
- `given-number`: a key that says who gives the numbers. With it, "given elsewhere" is drafted with that key and Enter says yes
  again, in go-proposals, rust-rfcs, ember-rfcs and slips. Until then Enter declares nothing there.
- `formats`, **one text holds**: this piece takes the words that piece proposes, for `init` (`<n> numbered files ending in .txt, a
  format tessr does not read as documents`) and for `E-DECLARE-FORMAT`, whole, with its condition (two files or more, and no
  numbered file of a read format). ADR-draft-77aa66-1.2.8 states them. That piece owns the list of formats and the first
  `mint` (`E-MINT-NUMBERING`). Two things are added here: a folder in each entry (`jep/<n>/README.adoc`) counts, and `init`
  puts its line after `tessr can hold these documents only in part: `. If that piece lands, `.md` becomes `.md, .rst or
  .adoc`, and peps and jenkins-jep move to "given elsewhere". `init`'s survey does not count `.html` and `.textile`: site
  templates would swell the count of documents.
- `several-folders`, `spelling`: each removes one reason of **in part** when it is built.
- `site-links`: links alone is worth little in hugo-docs, rgaa and ruff until it is built.

## Left out
- Numbers inside files (tables, headings, YAML): the no says it did not look.
- `check_links = false` drafted for one dead link (defect 12, 7 projects): it is not among this piece's defects, no piece owns it,
  and it blunts the yes in govuk-aws. It needs an owner.
- The `held: prefix` lines that offer `GPL` or `UTF` in jabref and cosmos-sdk: AC-539 asks for them.
- Titles that disagree with names (need 14, 11 documents): the plan names them, nothing stops them. The name decides.
- A template that begins with `#` (defect 4). The first mint in a hand-written configuration over unread files (defect 10) is `formats`'.
