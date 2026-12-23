# NIST OSCAL content: trial of `tessr`

**Verdict.** No fit: the repository holds 1,196 numbered controls, all of them elements inside XML files that NIST
numbers, and `tessr` sees neither a control nor one of the 17,549 references to controls that people write in `src/`. Its
maintainers should not adopt it, and `init` comes close to saying so but does not.

Tried at `f0de6d8d8c05`, build `3a7544fe983f`, schema 15. Everything below was run, unless marked inferred.

## What init said
`tessr init`, Enter at each of its three questions (3.9 s with a warm engine; the plan before it took 28 s):

```
22 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: … init recognises none of your folders of documents …
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; …
```

True, and Enter leaves nothing, which is the right end here. But the message reads as a missing step, not as an answer:
nothing says that the numbered things it could not see are in 111 XML, JSON and YAML files, which it never manages.

## Decisions on the way

| Question | Does the guide answer? | Settled |
|---|---|---|
| Is there anything here for `tessr`? | No chapter says for whom it is not | By reading the tree: 32 markdown files, all of them read-me, licence, template or note |
| Can a catalogue be declared? | Partly (UG 15.4, `.md` only) | `E-DECLARE-PATH` on the JSON file |
| Can I have the link check with no registry? | No | Refused: "table has too few entries; expected at least 1 entry" |
| 19 broken links | Yes (UG 2.2) | Debt, 5 files, as drafted |

No honest configuration exists. `config/` declares an empty `docs/adr`, which is what a "yes" to `init` gives, so
that the rest could run. It leaves out every document of the project.

## Findings
19: 3 true, 15 false, 1 noise.

| Class | Count | Rule and proof |
|---|---|---|
| false | 7 | `CONTRIBUTING.md` links `../../issues`. On GitHub the file is at `blob/main/`, so the link is the issue tracker |
| false | 8 | `src/nist.gov/SP800-53/rev4/README.md` links `../../../nist.gov/…`. `build/Makefile` copies this file to `nist.gov/SP800-53/rev4/`; the two are identical, and every target exists from there. In `src/` itself the links are dead |
| true | 2 | `README.md`: `github.com/usnistgov/…` without `https://`; `nist.gov/AI100-1/v1.0`, a folder named `ver1` |
| true | 1 | `LICENSE.md`: an anchor to a heading that does not exist |
| noise | 1 | `build/README.md` links `./generated`, which the build writes and `.gitignore` lists |

`links.untracked = ["../../issues", "../../issues/**"]` is accepted as `valid (worktree)` and changes nothing: the 7
findings stay. A maintainer has no word that the pattern can never match.

## Citations

| Form | Occurrences | of them in `src/` | Read |
|---|---|---|---|
| `href="#ac-2"`, XML | 23,242 | 6,447 | 0 |
| `href="#ac-2_smt.a"`, a part of a control, XML | 14,360 | 3,977 | 0 |
| `"href": "#ac-2"`, JSON | 51,750 | 0 | 0 |
| `href: '#ac-2'`, YAML | 25,875 | 0 | 0 |
| `#SR-03.17.02`, SP 800-171 and 172 | 3,105 | 621 | 0 |
| `<with-id>`, `control-id` | 5,565 | 2,087 | 0 |
| Label in prose or a title, `AC-2(1)` | 26,390 | 4,417 | 0 |

The files outside `src/` are converted by the build, so `src/` alone measures what people write. The last row was counted
again after the harness run, with a stricter pattern, by a script that gives the harness's own figures on the other six.
Some of its matches name the control they stand in, so it is an upper bound.

## Replay
15 commits, 15 passed. None was refused, and none could have been. Three times in this window the project repaired
exactly the kind of defect that `tessr` exists for, and it saw none of them:

- `5c83a33` (issue 301): `SA-24` linked `#ac-2_smt.a.5`, which does not exist, and `#ac-2_smt.b`, the wrong control;
- `b34cfcd`: a task pointed at an activity that no list holds;
- `b6eb3ee`, `d56011a` (issue 305): objectives and labels were missing.

The hook took 2.7 s in the median, but 56.7 s and 20.5 s on the two commits that publish converted files, on a loaded
machine. By hand: a heading that names `AC-99999` passes, as it must without a registry. No mint, rename or deletion of
a project document was tried, since none can be registered.

## Needs
- `no-fit`: 1,196 controls. The tool should say it: "your numbered things are in XML; I manage markdown."
- `other-format`: 17,549 unread references. Not enough alone: a control is also an element inside a file, not a file.
- `outside-number`: NIST gives the numbers; `mint` has no meaning here.
- `false-alarm`: 15 of 19.
- `other:link-check-alone`: 3 true findings came from the link check, which cannot be had without a registry.

## What would make its maintainers refuse
It manages nothing of theirs. They already check labels, names and references with Schematron rules in
`src/nist.gov/SP800-53/rev5/xml/`, on the format they write.

## Not covered
The JSON and YAML labels as declarations; whether the Schematron rules run in CI. `LICENSE.md` and the two `README.md`
findings were judged by reading, not on the rendered site. First check 64.5 s, then 2.2 s, engine 358 MB.
