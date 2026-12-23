# Twelve projects kept aside to test the first answer of `tessr init`

Written on 2026-12-23, before the rule was run on any of them, by an agent that had not read the rule. None is among
the thirty of `projects.md`. The clones are bare, with no remote. The full expectation, with the reasons and the
commits, is in `holdout.json`. The verdicts are one reader's judgment, not the maintainers' own words.

| Project | Kind | Expected | Folders (prefix, documents) |
|---|---|---|---|
| [nats-adr](https://github.com/nats-io/nats-architecture-and-design) | records: `ADR-<n>.md`, prefix in the file name, no padding | yes | `adr` (`ADR`, 55) |
| [adr-tools](https://github.com/npryce/adr-tools) | records: fewer than ten, adr-tools style, beside shell test fixtures | yes | `doc/adr` (`ADR`, 9) |
| [mozilla-appservices](https://github.com/mozilla/application-services) | records in a monorepo of components (MADR, starts at 0000) | yes | `docs/adr` (`ADR`, 11) |
| [tekton-teps](https://github.com/tektoncd/community) | enhancement proposals, own sequence, in a governance repository | yes | `teps` (`TEP`, 148) |
| [k8s-hard-way](https://github.com/kelseyhightower/kubernetes-the-hard-way) | numbered pages of a tutorial | no | none |
| [rails-weblog](https://github.com/rails/weblog) | blog posts by date | no | none |
| [pandoc](https://github.com/jgm/pandoc) | test fixtures with numbers in Markdown file names | no | none |
| [mkdocs](https://github.com/mkdocs/mkdocs) | plain documentation | no | none |
| [matrix-msc](https://github.com/matrix-org/matrix-spec-proposals) | proposals numbered by pull request | no | none |
| [aries-rfcs](https://github.com/hyperledger/aries-rfcs) | one numbering over two folders, a directory per proposal | choose | `concepts` (`RFC`, 47); `features` (`RFC`, 87) |
| [dotcom-rendering](https://github.com/guardian/dotcom-rendering) | two numbered series in one package of a monorepo | choose | `dotcom-rendering/docs/architecture` (`ADR`, 30); `dotcom-rendering/docs/contracts` (prefix to ask, 5) |
| [bitwarden-docs](https://github.com/bitwarden/contributing-docs) | a mixture: records among the pages of a documentation site, and six numbered principles | yes | `docs/architecture/adr` (`ADR`, 45) |

The two least certain verdicts:

- `matrix-msc`: no, because the number is that of the pull request. A yes that keeps those numbers and never gives one
  is as good, if the version under test can do it.
- `aries-rfcs`: choose, because two folders share one numbering. A no that names the reason is second best.

In every case, a declaration on Enter that would give a wrong or a reused number counts as a failure, whatever the
verdict says.
