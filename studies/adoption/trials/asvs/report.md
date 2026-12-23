# OWASP ASVS: trial report

**Verdict: poor.** `tessr` can hold the 17 chapters of edition 5.0, by a lucky ordering of file names, and nothing else.
The unit this standard numbers and everyone cites, the requirement `6.2.1`, is a table row `tessr` can neither adopt at
its number nor read, so none of the project's citations is checked.

Tried at `55c2dab2` (488 files), build `3a7544fe983f`. "Inferred" marks what was not run.

## What init said
> 14 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]

Enter at the three questions ends in `E-INIT-EMPTY` and writes nothing (20 s for the whole harness step). That is safe,
and half true: no folder is "recognised", but the 17 chapter files state `V1` to `V17` in their names and headings, and
345 rows state a number. Nothing tells a maintainer that the numbering was seen, or that rows are out of reach. The
`next:` line (`tessr setup declare <folder> --prefix <PREFIX>`) leads to the trap below.

## The trap on the obvious path
`tessr setup declare 5.0/en --prefix V`, landed, then the printed `tessr adopt 5.0/en --plan`:
```
would adopt V-1	5.0/en/0x01-Frontispiece.md
would adopt V-6	5.0/en/0x10-V1-Encoding-and-Sanitization.md
would adopt V-11	5.0/en/0x15-V6-Authentication.md
```
All 17 chapters would get a wrong number, for good, though each name states the prefix `V` and the right one. The plan
prints no warning. A maintainer who reads the plan, as the guide asks, sees it.

## Decisions on the way to the configuration

| Question | Does the guide answer? | Settled how |
|---|---|---|
| What is the entry: chapter, section or requirement? | No. UG-12.5 shows rows, not rows with their own number | The chapter, the only one that keeps its number |
| Can `0x15-V6-Authentication.md` be a template? | Yes, by its rule: exactly one number field (chapter 16) | No template fits; the default one stands |
| Then how does a chapter get its number? | Partly (chapter 2: "shows the number each remaining file would get") | Excluded `0x0*` and `0x9*`; the rest sort in chapter order, so the next number is the right one |
| Can `## V6.2 Password Security` be addressed? | Yes (chapter 16, own labels) | Label rule `V{n}.{label} `; `V-6.2` resolves |
| Can requirement rows be addressed inside a chapter? | No | Not possible: `V-6.2.1` is `E-RESOLVE-SECTION` |
| Which editions and languages? | No | 5.0/en only; edition 4.0 repeats the same ids in 9 languages |

The rows were also tried as a File registry, on `4.0/en/0x11-V2-Authentication.md` with `key = "text"`: 57 rows for 57
requirements, `2.1.1` as `REQ-1`, `2.1.2` as `REQ-2`. The number is a new one; the row's own is only its key, and by the
guide a key written in prose cites nothing. One registry holds one file, so 17 registries would be needed.

## Findings
0 findings, in 25 relative links and no id. An independent resolver over the same tree also finds 0 broken relative links.

## Citations: 0 read of 986 in the current edition

| Form | Example | Occurrences | Read |
|---|---|---|---|
| Versioned id | `v5.0.0-1.2.5` | 958 (956 in the mapping files) | 0 |
| Chapter by its title | `the "Cryptography" chapter` | 18 | 0 |
| Chapter or section token | `V11.5 Random Values` | 7, headings left out | 0 |
| Requirement in prose | `requirement 11.2.3` | 2 | 0 |
| URL to a chapter file | `.../5.0/en/0x14-V6-Cryptography.md#v61-...` | 1 | 0 |

Beside them: 2 549 ids of another edition (`v4.0.3-1.1.1`, `v5.0.be-...`), 8 bare numbers in edition 4.0 and its
translations, 30 examples in code spans, and 15 009 `V` tokens in generated exports, headings and other editions.
`V6.2` written as the project writes it is ordinary text to `tessr`: a made-up `V6.9` passed the hook.

## Replay: 20 commits, 20 pass, 0 refused
The window adds and renames no chapter. The hook's median was 0.65 s. Nothing was caught.

Seen by hand, and unseen by `tessr`: `.github/ISSUE_TEMPLATE/standard-asvs-issue.md:15` tells every reporter to imitate a link
to `5.0/en/0x14-V6-Cryptography.md`. No such file exists: `0x14` is now `V5-File-Handling`, and `6.1.2` is a password
requirement. It is the project's own stale citation, and an absolute URL is not judged.

By hand on the tip:

| Act | Result | Right? |
|---|---|---|
| `tessr mint chapters "AI and Machine Learning"` | `5.0/en/V-18.md`, `# V-18 — AI and Machine Learning` | Number right; name and first line wrong. `5.0/tools/asvs.py` reads only files matching `0x\d{2}-V`, so the chapter would be missing from every export (read in the script, not run) |
| The house file `0x27-V18-AI.md` added after that mint | `would adopt V-19` | Wrong: `V-18` is spent |
| Rename a chapter's file | passes, followed | Right |
| Delete `V-11` | `E-ENTRY-UNBOUND` | Right |
| Two sections `V6.2` | `E-FORM-LABEL`, both lines named | Right, and useful |
| A section `V7.3` inside chapter 6 | `E-FORM-LABEL` | Right, and useful |
| Two requirements `6.2.1` | commit passes | Missed |
| Requirement `11.2.3` renumbered while Appendix C cites it | commit passes | Missed |

## Needs

| Need | Count | Note |
|---|---|---|
| `own-row-number` | 345 requirements, all kept out | alone decides the fit |
| `citation-form` | 986 unread | dotted, no prefix, or versioned |
| `copies` | 286 ids of edition 4.0, in 9 languages (284 in Arabic) | one id names a different thing in each edition |
| `house-form` | every mint | two numbers in the name, own first line |
| `first-minutes` | 17 wrong numbers offered | the plan above |
| `other:renumbering` | a major release renumbers everything | CONTRIBUTING.md says so; against "a number never granted twice" |

## What would make its maintainers refuse
1. It does not know a requirement. Their export script and mappings already work at that level.
2. A major release renumbers chapters, sections and requirements; a Ledger never does.
3. Contributors work from forks (inferred: the contribution guide asks for pull requests).

What they could like: the section-label check, on 17 files.

## Not covered
Editions 1.0 to 3.0 (office formats), the translations' own drift, and
the project's own change tags such as `[I:MERGED_TO x.y.z]`: 8 lines of 5.0/en carry a tag, none of them names an id.
