# Trial: `moj-modplatform` (Ministry of Justice, Modernisation Platform, Terraform repository)

**Verdict: good fit for the records, small gain.** One command the guide gives adopts all 45 records with no finding, and
116 commits replay without a refusal. But `init` with Enter declares nothing, and the check does not judge links in the 140
`.md.erb` pages of their site, where at least six dead links are.

Tried at `25c9c63b`, `tessr` build `3a7544fe983f`. All below was shown by a command, unless marked inferred.

## First ten minutes
`tessr init`, Enter four times, 7.6 s (loaded machine):

    architecture-decision-record: 45 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
    docs/sip: 2 numbered documents. Declare it, exclude it, or judge it as it stands? [judge]
    nothing declared
    next: to run it again: tessr init; to declare a folder: tessr setup declare <folder> --prefix <PREFIX>

- **Enter leaves nothing**: no file, no hook. That is harmless, and the `next:` line leads out.
- What it says is true but thin. It counted 45 numbered records in a folder named `architecture-decision-record`, and offers
  no prefix and no reason to declare it; "judge it as it stands" does not say that nothing will be judged. `decisions`,
  `adr` and `design` are names it recognises; this one, the full name of the same thing, is not.
- `docs/sip` holds `119-proposed-change.md` and `sprint-133-assessment.md`: an issue number and a sprint number (inferred
  from the text), no numbering. Not declaring it is right.

The guide covers this in two places: UG-1.2 ("answer `declare`, since Enter declares nothing") and UG-2.1.

    $ tessr setup declare architecture-decision-record --key decisions --prefix ADR
    decisions: file_name {n:04}-{title}.md (unchanged)
      45 numbered, ADR-1 to ADR-45

then commit, push, `tessr init`: `adopted 45 in decisions`. `tessr check`: `✓ 0 findings`.

## The configuration (`config/registries.toml`)
| Question | Does the guide answer? | Settled |
|---|---|---|
| The folder is not proposed: what now? | Yes, UG-1.2 and UG-2.1 | `setup declare` |
| Which prefix? | Partly: no evidence is shown here; `ADR` is in their text | `ADR` |
| Which sections must a record hold? | Yes, UG-14 | the proposed shape: Status and Context required, five optional |
| Will the site's pages be checked? | Partly: UG-8.1 tells of markdown files and "plain text"; `.md.erb` is not named | nothing to set |

## Findings: 0
None, with every link judged: the 86 Markdown files are clean. This is not a blind check: a renamed record, a deleted one and a
bad id were each refused by hand (below).

Not reported, and wrong. The first group is a need; the rest is outside what `tessr` claims to read.
- Seven links of the site's pages resolve to no page, by the site's own rule (`x.html` is built from `x.html.md.erb`; a
  browser stops at the root). Four in `source/index.html.md.erb` go to runbooks deleted in 2026; `rotating-secrets` names a page
  moved in October 2025; one image path is wrong. The seventh, `auth0-…-migration.html`, has a source named
  `.md.erb`, so I cannot tell without building the site.
- Records `0031` and `0032` are titled `# 30.`, as `0030` is. `tessr brief` prints `ADR-31 "30. LLMs will be hosted …"`.
- The hand-kept index omits `0044`. It numbers itself with `1.` on every line, so `0045` shows as 44. Its status marks
  differ from the records' for `0029` and `0041`.

## Citations: 54 places, 49 read, 5 unread
| Form | Example | Occurrences | Read |
|---|---|---|---|
| relative link to the file | `[Use AWS SSO](0003-use-aws-sso.md)` | 48, of which 44 in the index | 48 |
| absolute URL on GitHub | `…/blob/main/architecture-decision-record/0022-patching-strategy.md` | 5 | 0 |
| `ADR n`, a space | `[ADR 0043: Enforce S3 KMS…](https://github.com/…)` | 2, both on a URL above | 0 |
| `ADR-n`, a dash | `documented in ADR-43` | 1 | 1 |

Four of the five unread are every citation the published pages make of a record. They are read as plain text, so
neither the URL nor `ADR 0043` counts. `tessr brief ADR-22 --list cited-by` shows the index and not the patching page.

## Replay: 116 commits, 25 November to 21 December 2026; 116 pass, 0 refused
- No record was added, renamed or edited, so the window says little about numbers. The hook cost 0.8 s, at most 1.3 s.
- Caught: nothing. Broken in the window and unseen: nothing. The seven links above were dead at its start and at its end.

By hand on the tip:
- `tessr mint decisions "Use OpenTofu"` gives `ADR-46`, `architecture-decision-record/0046-use-opentofu.md`: number and name right.
  Content: `# ADR-46 — Use OpenTofu`, `## Status`, `## Context`. Theirs open `# 46. Use OpenTofu`, `Date:`, a status with its
  emoji, and hold `## Decision` (44 of 45) and `## Consequences` (40), which the shape makes optional and mint leaves out. The index
  line is still theirs to add, and nothing asks for it.
- Rename of `0045`: refused, dead link in the index (right). Delete of `0022`: refused, `E-ENTRY-UNBOUND` and the index
  link (right), silent on the patching page that links it.
- In a `.md.erb` page, `ADR-99` is refused; `ADR 0099` and a link to `../nowhere.html` pass.

## Needs
| Need | Count |
|---|---|
| `other-format` | 140 `.md.erb` pages, 332 relative links not judged, 6 dead and 1 undecided |
| `citation-form` | 5 places unread: a URL to GitHub, 2 of them with `ADR n` as text |
| `first-minutes` | 45 records found and not proposed; Enter declares nothing |
| `house-form` | every mint: foreign title, no date, no `Decision` |
| `other:title-number` | 2 records whose title states another number |

`fork-contributor`: not shown; the window's merges come from branches of the repository itself.

## What would make its maintainers refuse
Little breaks here that it would catch. They added 16 records since January 2024, by 11 authors, and I found no number given twice
at the tip. Copying the last record also brings their form, which `tessr mint` does not.

## Not covered
The site was not built; the history of the numbers was read by `setup declare`, which reported no reuse; the Action.
