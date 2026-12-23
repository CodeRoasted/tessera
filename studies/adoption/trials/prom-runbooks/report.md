# Trial: prom-runbooks

**Verdict.** No fit: a runbook is keyed by the name of its alert, and `tessr` can only give it a number that nobody
would cite. With the nearest configuration it refused 10 of 17 commits, all wrongly, and missed the three real slips
that entered in the same window.

Tried at `a685d14c`, with `tessr` build `3a7544fe983f`.

## What init said

```
12 folders of documents, none numbered or recognised. Create docs/adr as a registry of decision records? [y/N]
tessr: error[E-INIT-EMPTY]: ... init recognises none of your folders of documents ...
  next: if your documents are in a folder: tessr setup declare <folder> --prefix <PREFIX>; ...
```

Enter at every question writes nothing, which is the right state. The `next:` is the wrong advice here: it leads to
numbering 117 files, 9 of which are `_index.md`, the section pages of the Hugo site.

## The decisions

| Question | Does the guide answer? | How I settled it |
|---|---|---|
| Can the file name be the key? | Yes: UG-16.1 wants one number field | `{title}.md` is refused, rule T1 |
| Should the runbooks get numbers? | It says how (UG-2.1), not when it is worth it | 108 adopted, to let the rest run |
| Is `_index.md` a document? | UG-15.4 lists the names left out, not this one | Excluded by hand |
| Can the names be declared? | Yes, UG-12 | Tried by hand, see Citations |
| A link to a route of the site? | Yes: `links.untracked`, UG-15.3 | Debt in the trial; the key also clears it, once landed |

`config/registries.toml` is the nearest configuration, not an honest one. It gives each runbook an `ALERT` number.
No time to a configuration was measured.

## Findings

One, false: `content/_index.md:26` links `/docs/add-runbook`. Hugo serves `content/` at the root of `baseURL`, and
`content/docs/add-runbook.md` exists. With `links.untracked = ["docs/*"]` the finding stays until the
configuration lands on the default branch, then goes. `findings.csv.gz` also holds the 72 findings of the replay.

## Citations

| Form | Example | Occurrences | Read |
|---|---|---|---|
| Hugo shortcode | `{{< ref "./NodeRAIDDegraded.md" >}}` | 7 | 0 |
| Alert name | `NodeFilesystemSpaceFillingUp` | 128, most of them a runbook's own heading | 0 |
| Route of the site | `/docs/add-runbook` | 1 | 1, refused |

The 7 shortcodes are all the links between runbooks, and all lead to a file that exists.

**The glossary, by hand.** A Global registry over a new table of the 108 names makes `tessr` read 115 names: 108 are a
page's own heading, 7 name another alert, and 2 of those 7 are "Watchdog timer", another thing. The headings cannot
serve as the rows themselves: the Global registry takes tables only, and at most 64 files.

## Replay

The 17 first-parent commits of the window: 7 passed, 10 refused, none unjudged.

- **All 10 refusals are wrong**: 72 findings, each `E-ENTRY-UNREGISTERED` on a new runbook that follows the project's
  own instructions. The printed `next:` cleared every one, by giving a number.
- **Not seen**, and all three still there at the tip:
  - `ce0a5fb`: `PrometheusRemoteWriteBehind.md` is headed `# PrometheusRemoteStorageFailures`, another alert's name;
  - `ea632f2`: `NodeFilesystemFilesFillingUp.md:58` sends the reader to itself for more steps;
  - `ab9d183`: a second `PrometheusOperatorSyncFailed`, without `.md`, with another text, beside the first.

By hand on the tip:

| Act | Result |
|---|---|
| Mint a runbook | `content/runbooks/ALERT-109.md`, `# ALERT-109 — KubeNodePressure`: wrong name, wrong folder, no front matter |
| Rename `NodeRAIDDegraded.md`, which another page links | Passes; the link in `NodeRAIDDiskFailure.md:8` is then broken, and nothing says so |
| Delete the same file | Refused, `E-ENTRY-UNBOUND`, for its number. The page that links it is not named |

## Needs

| Need | Evidence |
|---|---|
| `named` | 108 runbooks; 10 commits refused for want of a number |
| `citation-form` | 7 of 7 links between runbooks unread |
| `house-form` | The minted file has the wrong name, folder and front matter |
| `no-fit`, `first-minutes` | `init` does not say it, and its `next:` leads to numbering section pages |
| `false-alarm` | The one finding |

## What would make its maintainers refuse

Every contributor who adds a runbook would be stopped until someone with push rights takes a number for it, and the
number appears nowhere on the site. The links they do write would stay unchecked.

## Not covered

- The site was not built; that Hugo itself refuses a broken `ref` is from its documentation, not run.
- Whether each runbook matches an alert that `kube-prometheus` still ships: that is another repository.
