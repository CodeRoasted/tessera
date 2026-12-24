# The first minute: what `init` says, and when the answer is no

The contract is `ADR-draft-77aa66-1` and its ten criteria, `AC-draft-77aa66-2` to `AC-draft-77aa66-11`. **The promise is not weakened.** No
answer to a question of `init` frees a number: the earlier draft of this design had one that did, and it is gone. An
adoption refuses one case more of a number its name denies. The answers to the review are in `first-minute-answers.md`.

**V**: a command showed it on the pinned trees. **S**: a scratch simulation of the rule, on the thirty trees. **I**: inferred. No
prototype exists.

## The need
- Enter at every question is right in 11 of 30, and in 9 of these nothing happens. 22 projects ask for better first minutes.
- 12 hold nothing `tessr` manages, and none was told. 7 of the thirty would use the link check alone.
- The steps `init` leads to offer wrong numbers in go-proposals, asvs and mastg (defect 3), and `PEP-1` over `.rst` (defect 10).
- Three have a next number set by a file long gone (need 19, defect 5). jabref's first commit is refused (defect 6).

## Three designs
**A. Say it better.** The same decisions, other words. In go-proposals: `design: 122 files, 87 numbered 2775 to 76331. Declare it as a
registry? [Y/n]`. The maintainer reads more and presses the same Enter. No folder is seen that was not.

**B. One answer with its fact, then the questions** (chosen). `init` reads file names, prints yes, no or "you choose" with the count
that decided, and declares by Enter only what the documents show to be theirs. In go-proposals:
```
tessr can hold design, and Enter does not declare it:
  89 of the 73557 numbers from 2775 to 76331 are used (half is needed). Numbers so far apart are most often given elsewhere, by an issue or a pull request. tessr mint would give 76332, and that source may give it to another document.
```
**C. Declare every numbered folder, sort later.** In wstg, Enter gives 15 registries, one for each chapter folder, each
numbering from 1. Each needs a prefix, for good.

| | A | B | C |
|---|---|---|---|
| Enter right, of 30, counted as `needs.md` does | 11 | **17** (S) | 9 or fewer (I) |
| Folders with no records declared by Enter | 1 (gesetze), and 4 empty `docs/adr` | 0 (S) | 30 (S) |
| Projects of the 12 told no | 0: today's reader cannot tell them from asvs | 12 (S) | 0 |
| Opens | nothing | links alone; a fact for each project that is refused | a configuration everywhere |
| Costs | words | one key, two options (`--links` and the answer to one question), one new code, one code widened | an owner who must undo |
| The promise | kept; wrong adoptions stay | kept; wrong adoptions refused | kept; more wrong adoptions |

## The choice: B, with three bars
A cannot say no truly. C makes permanent what nobody read. B needs three bars, each printed on the line it decides:

- **three** documents titled with their number, or linked by it, for Enter to declare their folder;
- **half** of a range used, for the same; half of the numbered files unreadable, for a no;
- **one in ten** documents numbered, or a no; one number in ten repeated, and a no.

The earlier draft had six bars, seven reasons, and series, places in an order and editions to tell apart. On the thirty, the
three bars give the same yeses, with less to foretell. On the yes (S), six folders pass, all right:

| Folder | Titled with its number | Linked by it | Range used | Prefix from |
|---|---|---|---|---|
| govuk-aws `docs/architecture/decisions` | 36 of 38 | 2 | 38 of 39 | its links |
| jabref `docs/decisions` | 0 | 34 | 87 of 87 | its links |
| moj-modplatform `architecture-decision-record` | 43 of 45 | 0 | 45 of 45 | its name, now recognised |
| cosmos-sdk `docs/architecture` | 61 of 62 | 48 | 60 of 75 | its file names |
| swift-evolution `proposals` | 0 | 574 | 575 of 575 | its links |
| swift-evolution `proposals/testing` | 0 | 28 | 30 of 30 | its links |

**What the simulation taught.** The earlier rule counted ids in prose. In mastg, 44 `MASWE-n` ids of another body fall among the 75
numbers of `best-practices`, and Enter would have declared it as `MASWE`, for good. Links alone count now, and no yes is lost.

### What it says on the thirty (S)
| Answer | Fact | Projects |
|---|---|---|
| yes, 5 | | govuk-aws, jabref, moj-modplatform, cosmos-sdk, swift-evolution |
| choose, 6 | half of the range | go-proposals, slips; ember-rfcs, rust-rfcs, k8s-keps, mastg, which also lack a proof or a prefix, and the last two hold several folders |
| no, 19 | fewer than one in ten | comply-soc2, hugo-docs, multicodec, prom-runbooks, rhel9-cis, riscv-isa, ruff, ss14-docs |
| | a format not held | peps, jenkins-jep |
| | names it cannot read | asvs, ms-terminal, rgaa, gesetze, future-standards, nist-oscal |
| | numbers that repeat | wstg, who-immz, stylecop |

13 of the 19 noes open no document. wstg, who-immz, stylecop, ms-terminal, hugo-docs and ruff hold a folder of two readable
numbers, so all their Markdown is read once, 3 s at most in the simulation. A yes costs that read too.

**Enter is right in 17**: 5 yes, and the 12 projects that hold nothing `tessr` manages. In the 13 others Enter writes nothing, and
the owner has read why. In swift-evolution Enter leaves 832 as the next number, and says so.

## The texts
**No**, hugo-docs, word for word:
```
tessr is not for these documents as they stand: 15 of 1037 have a number in their names (one in ten is needed).
  nearest: content/en/_common, 4 numbered documents: 0 titled with their number, 0 linked by it (3 are needed)
  not read: the inside of a data file or of a table, so not a number that stands there
Two parts of tessr work here all the same:
  adr     begin decision records in docs/adr: each gets a number that no other branch can take
  links   refuse a commit that adds a dead relative link or a merge conflict to a .md file, and number nothing.
          A link that starts with / is judged as a path of the repository. A file that holds a dead link today is kept
          as debt: its dead links are counted and never refuse a commit.
Type adr, links, or a folder to declare; Enter writes nothing [nothing]
nothing written
next: to begin decision records: mkdir -p docs/adr && tessr setup declare docs/adr; to check links alone: tessr init --links; to declare a folder, with a prefix such as ADR: tessr setup declare <folder> --prefix <PREFIX>
```
The same, after `tessr is not for these documents as they stand: `:
- **multicodec**: `0 of 1 have a number in their names (one in ten is needed).`
- **rhel9-cis**: `0 of 4 have a number in their names (one in ten is needed).`
- **gesetze**: `2149 of 2149 numbered names have a form tessr cannot read (1/1-dm-goldmuenzg/index.md …; half is too many).` Then `a/adr has a name
  tessr knows and holds one page, index.md`.
- **peps**: `753 numbered files ending in .rst, a format tessr does not read as documents (peps/pep-0001.rst …), of 753 numbered (half is too
  many).`
- **asvs**: `225 of 225 numbered names have a form tessr cannot read (5.0/en/0x10-V1-Encoding-and-Sanitization.md …; half is too many).`
- **wstg**: `167 numbered documents share 26 numbers, so a number does not name one document (one repeat in ten is too many).` Then `nearest:
  document/11-Injection, 25 numbered documents: 0 titled with their number, 0 linked by it (3 are needed)`, and the missing prefix.

**Choose**: go-proposals, above. **k8s-keps**: `tessr can hold keps/sig-node, and Enter does not declare it:`, `139 of the 6363 numbers … are used (half
is needed). …`, the missing prefix, and `it holds 139 of the 695 numbered documents read. A registry holds one folder: tessr would call every
other number unknown.` **rust-rfcs**: `tessr can hold text, …`, `647 of the 4032 numbers from 1 to 4032 are used (half is needed). …`, and `0 titled with
their number, 2 linked by it (3 are needed): nothing shows that these numbers are the documents' own.`

**Yes**, then the questions of today:
- **cosmos-sdk**: `tessr fits docs/architecture: 62 numbered documents; 61 titled with their number, 48 linked by it as ADR (3 are enough); 60 of
  the 75 numbers from 2 to 76 used (half is enough).` The tutorial folders are one question, whose Enter is none.
- **jabref**: `ADR-40 named another document in the past. Let it name the document that holds it today? [Y/n]`. The first commit passes.
- **swift-evolution**, after the draft: `history: the next number will be SE-832, not SE-576: proposals/0831-substring-affordances.md, deleted on
  2017-07-18, stated 831. A later horizon would free it, and every number deleted before it, in every registry. To see them all: tessr
  setup horizon ef317762 --plan`.

### What it says wrongly
- **wstg**: its tests do have ids, `WSTG-INFO-02`, that no file name states. The fact printed is true of the names.
- **stylecop**: a no, though `documentation` alone would hold 207 pages. `nearest:` names it, and its question takes the path.
- **slips**: Enter gave its 23 files, and now nothing. Its next mint would be wrong, and the line says so.
- **mastg**: named for `techniques/android`, though `best-practices` is the folder with no gap.
- **The thirty chose the bars.** Nearest misses (S): 0.082 of the documents against 0.19; 0.45 of a range against 0.80; 2 links against 28. The second
  is `techniques/android`. Only projects outside the thirty can prove them.

## What is wrong if the choice is wrong
A false no sends away records in a folder of an unknown name, neither titled nor linked by number. It is one answer from the
truth: the question takes a folder. A false yes gives a prefix for good, so Enter needs three points.

## Rulings to change
| Ruling | Old | New | If the owner says no |
|---|---|---|---|
| RUL-165.2 | "It is the default where nothing shows the folder is another numbering." | It is the default unless the folder's prefix is known, three of its documents are titled with or linked by their own number, and half of its range is used: declaring is then the default | The answer stays, its yes asks with no as the default; cosmos-sdk and swift-evolution lose Enter |
| RUL-164.3 | "A folder Tessera does not recognise is the user's to decide: declared by him, excluded, or judged as it stands" | the same, and: such folders are asked in one question that declares; an exclusion is written | One question for each folder, 15 in wstg |
| RUL-111 | "declares a Registry for every folder it recognises that holds markdown files" | … whose documents are numbered over half of their range, or that holds its `README.md` alone | gesetze and go-proposals keep their bad Enter |

RUL-165.1 stays whole: with no terminal `init` still refuses `E-INIT-ASK` and names how to answer.

**Sentences elsewhere that change with the build:** README (`yes is the default in an empty repository`); ADR-26.2.3; ADR-26.2.19 (`init` refuses
the same way: it asks); ADR-26.2.21 (`docs/adr`, numbered folders, the root); ADR-26.2.23 (the order, questions 3 and 4); ADR-26.2.26.2 (a file's links to itself); AC-542, whose fixture `docs/design` is drafted by `tessr setup declare docs/design`; ADR-5.2; ADR-8.2 (the key,
and its removal by a declaration); AC-299 (`DN-021` beside `DN-102`, `docs/adr`) and AC-465; UG-1.2, UG-2.1, UGD-2.1, UGD-2.2.1, UGD-15, UGD-16.1,
UGD-20; UC-1.5, UC-1.8 and UC-1.13; the mapping skill. A case is owed: "Is Tessera for my repository?"

## Who does not use it
A repository with a configuration sees no question, no key and no slower check. Two answers do change there: `adopt`, by hand or by the hook,
refuses a name that states a number beside its Registry's prefix, and `setup detect` proposes the text the names share.

## What the prototype must prove, and where
1. The table above on all thirty, and no document opened for the thirteen.
2. **On ten public projects that are not of the thirty**, picked before the run: how many answers a reader calls wrong.
3. **A reader foretells**: given the three bars and ten trees, a person or a model that has not read the code says the answer first.
4. Enter to a green second `init` in the five yeses.
5. Links alone, over the windows of rhel9-cis, ss14-docs, future-standards and nist-oscal: the true refusals of the trials come back.
6. The printed steps of asvs, mastg, stylecop and peps end with no wrong number granted.

## Interfaces with the other pieces
- **`site-links` decides defect 12**: `check_links = false` is no longer drafted for a folder, its section 6. Nothing here decides it again. If its key
  for a site's root lands, the sentence on `/` in the offer of links follows it.
- **`formats`**: the text of `E-DECLARE-FORMAT`, its condition and the list of formats are ruled here, in `ADR-draft-77aa66-1.2.7`. Every rule and message
  takes the formats a Registry of the build may hold. If `.rst` and `.adoc` join them, peps and jenkins-jep become **choose**, by half of
  the range, with no change here. What a grant does beside unread files is one rule, in
  the same words in both records, and tested by both until they meet.
- **`given-number`**: a key that says who gives the numbers would make Enter right in go-proposals, rust-rfcs, ember-rfcs and slips.
- **`several-folders`** and **`spelling`** each remove one reason to choose.

## After the judge
On twelve projects kept aside the word was right in 7. Three rules changed, for reasons that hold on any tree, and no bar did: `adr` is not offered beside records, a
recognised folder of named pages is no yes, and a file's links to itself prove nothing. A number that an unread file states is passed over by every grant.
**The time**: a run builds its draft twice (record 2.9), where the prototype built it once for each late answer: five times in swift-evolution, 108 s of
processor. If the builder cannot hold that, the limit stays with that figure.

## Left out
- Numbers inside files (tables, YAML): the no says that it did not look.
- The `held: prefix` lines that offer `GPL` or `UTF` in jabref and cosmos-sdk: AC-539 asks for them.
- Titles that disagree with names (need 14, 11 documents): the plan names them, and the name decides.
- A template that begins with `#` (defect 4).
