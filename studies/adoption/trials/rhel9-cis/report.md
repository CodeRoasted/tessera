# Trial: rhel9-cis

**Verdict.** No fit: the numbered things here are 352 Ansible tasks in YAML, numbered by the CIS benchmark and
renumbered at each edition, and `tessr` can hold none of them. The link check, which needed a Registry over an empty
folder to run at all, did catch one real broken link in the window.

Tried at `5ef5363f`, with `tessr` build `3a7544fe983f`.

## What init said

```
1 folder of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... init recognises none of your folders of documents ...
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; if you have none yet: ...
```

Enter at every question writes nothing, which is the right state. The text is true. It does not help a newcomer: it
never says that the project has nothing for `tessr`, and its `next:` invites a declaration that leads nowhere.

## The decisions

| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Can the controls be a Registry? | In part: UG-15.4 says that candidates are `.md` files | By trying, below |
| Can I keep the link check alone? | No | `[registries]` left empty is refused: "expected at least 1 entry" |

- `tessr setup declare tasks --prefix CIS` succeeds, and says nothing about a folder with no Markdown file. Once it has
  landed, `tessr adopt tasks --plan` prints `nothing to adopt`, and a mint offers `CIS-1` at `tasks/CIS-1.md`.
- `tessr setup declare tasks/section_1/cis_1.5.x.yml` is refused, `E-DECLARE-PATH`.
- `config/registries.toml` therefore declares `docs/adr`, a folder that does not exist. It leaves out every control.

No time to a configuration was measured.

## Findings

None at the tip, over the 4 Markdown files. `findings.csv.gz` holds the one finding of the replay.

## Citations

Census of five patterns, 3,239 occurrences, 0 read by `tessr`:

| Form | Example | Occurrences |
|---|---|---|
| Toggle variable | `rhel9cis_rule_1_5_3` | 1,670, of which 352 are the definitions |
| Number in a task name | `1.5.1 \| PATCH \| Ensure ...` | 1,028: 353 top-level tasks, the rest their sub-tasks |
| Task tag | `rule_1.5.1` | 380 |
| Bare number opening a changelog line | `- 2.3.3: ...` | 112 |
| File of a subsection | `cis_1.5.x.yml` | 49 |

Most are the project's own statement of a control, in code, rather than one document citing another. At the tip a
script of mine found each control with its tag and its default, and no toggle in use without a control. The six
unknown toggles are in comments and in `Changelog.md`. Two top-level tasks share the number `5.4.2.7`, by intent.

## Replay

The 11 first-parent commits of the window: 10 passed, 1 refused, none unjudged.

- **Refused rightly**: `724a09f`, `README.md:92` links `./ChangeLog.md`; the file is `Changelog.md`. The project
  repaired it in `11becb3`, four months later. The same link had been broken from 2023-04-10 to 2024-08-22.
- **Not seen**: all through the window, `vars/is_container.yml` switched off 34 control numbers that the edition in use
  did not have. Others in it had moved: its `# cron` block sets `rhel9cis_rule_5_1_1`, an sshd control by then. The
  project rewrote the file in `b9571cf` (2026-07-06). None of these commits introduced it.

The rename and the deletion of a cited document were not tried by hand: there is no document to rename or delete.

## Needs

| Need | Evidence |
|---|---|
| `no-fit` | No numbered Markdown document. `init` should say so |
| `other-format` | 352 controls in 46 YAML files |
| `outside-number` | Positions in the CIS benchmark, 3 to 5 parts |
| `own-heading-number` | The control inside a file is the unit cited |
| `several-folders` | One numbering over `tasks/section_1` to `section_7` |
| `citation-form` | 3,239 occurrences unread |
| `other:renumbered` | Of 230 numbers in both editions, 124 have another title |
| `other:registry-required` | The link check cannot run without a Registry |

No single need keeps the controls out: lifting any one of them alone would adopt nothing, so each counts 0 in
`blocks_adoption`. `other:renumbered` is the deepest (inferred): a reused number contradicts the tool's promise.

## What would make its maintainers refuse

Everything they number stays outside, and a Ledger on their remote would serve an empty folder. A plain link checker
would have caught the same link (inferred, not run).

## Not covered

- The audit repository that shares these numbers.
- Whether the retitled numbers are all different controls: titles were compared by text, so some are rewordings.
- The effect of the stale container file on a real run: no project code was run.
