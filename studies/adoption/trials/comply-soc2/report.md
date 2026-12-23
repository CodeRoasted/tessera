# Trial: comply-soc2

**Verdict.** Poor fit: the 61 criteria that these documents cite are keys of a YAML file, and the policies are named, not
numbered, so numbering them serves nobody. A glossary of the policies' names is the one part of `tessr` that reads
something real here, and the project would have to write that file.

Tried at `aab48494`, with `tessr` build `3a7544fe983f`.

## What init said

```
58 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... init recognises none of your folders of documents ...
```

Enter at every question writes nothing, which is the right state. The count of 58 includes the folders of the vendored
Go packages, which hold 64 of the Markdown files. It does not say that nothing here is numbered by the project.

## The decisions

| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Can the criteria be a Registry? | In part: UG-15.4 says that candidates are `.md` files | No: `E-DECLARE-PATH` on the YAML file |
| Should named documents get a number? | It says how (UG-2.1), not when it is worth it | Adopted 27 policies, to let the rest run |
| Can the names be declared instead? | Yes, UG-12 | Tried by hand, see Citations |
| What to do with vendored packages? | UG-2.2 has `exclude`, without naming this case | Kept as debt, to count them |

`config/registries.toml` is the nearest configuration, not an honest one. It gives `access.md` the id `POL-1`, which no
text uses. It leaves out the criteria, the 5 narratives, the 4 procedures, and the second copy in `example/`.
No time to a configuration was measured.

## Findings

16, all `E-LINK-TARGET`, all noise. The rule, checked by computation on every one: the file is under `vendor/`. They are
READMEs of Go packages whose linked files `go mod vendor` leaves out. The project's own documents give none.

## Citations

| Form | Example | Occurrences | Read |
|---|---|---|---|
| Criterion in front matter | `- CC5.3` | 169 in three copies, 79 of them in `themes/` | 0 |
| Criterion as a YAML key, its definition | `CC5.3:` | 183 | 0 |
| Policy or narrative by its exact name | `Risk Assessment Policy` | 58 in `themes/`, own names left out | 0 |
| Document by its file name | `encryption.md` | 142, of which 140 in one generated Go file | 0 |

**The glossary, by hand.** I declared a Global registry with a table of the 32 policy and narrative names. `tessr` then
read 42 of the 58 mentions. The other 16 are all on lines indented by four spaces, which it takes for code. The
project renders with `pandoc -f markdown`, where `i.` under `a.` is a nested list (inferred, pandoc was not run).

**Names that lead nowhere.** Other mentions use a title that no document has, such as `Data Center Security Policy`,
`BYOD Policy`, `Security Incident Management Policy` and `Access Control Policy`. My pattern finds 27, a few of them
no real reference. Neither configuration reports them.

## Replay

The 11 first-parent commits of the window all passed; none was unjudged. The start of the window already held 5 link
findings in vendored Hugo pages, and 2 debt items for files that did not exist yet. Not seen:

- 5 policies satisfy `CC9.9`, a criterion that the standard does not define, in both copies, since 2018. It may be a
  placeholder, so whether it is a defect is undecided.
- `24ff9dd` copied `example/` over `themes/` and undid a correction made in `2cef618`; `3ebccc2` reverted it that day.

By hand on the tip:

| Act | Result |
|---|---|
| Mint a policy | `POL-28.md` holding `# POL-28 — Acceptable Use Policy`: wrong name, and no front matter, which the project's loader requires (read in `internal/model/fs.go`, not run) |
| Add a policy as the project does | Refused, `E-ENTRY-UNREGISTERED`: wrong here, the file is complete |
| Rename a policy's file | Passes, and the number follows |
| Delete a policy | Refused, `E-ENTRY-UNBOUND`, with three clear ways out |
| Delete criterion `CC5.3`, which a narrative cites | Passes in silence |

## Needs

| Need | Evidence |
|---|---|
| `outside-number`, `other-format`, `citation-form` | 61 criteria of the AICPA, in YAML, cited 169 times |
| `named` | 36 documents keyed by a name; 58 mentions by name |
| `house-form` | A minted policy has neither the name nor the front matter |
| `copies` | `themes/` and `example/` hold the same documents; 8 files differ |
| `no-fit` | `init` does not say it |
| `other:vendored` | Every finding is in third-party packages |
| `other:indented-list` | 16 of 58 mentions are taken for code |

## What would make its maintainers refuse

The check they would want is "does this criterion exist in the standard, and does each one have a policy". `tessr`
answers neither. It asks instead for a number on each policy, and its first findings are in other people's packages.

## Not covered

- The policy sets that companies generate from this theme, where the documents really live.
- The 27 unknown titles were found by a pattern and not sorted one by one.
