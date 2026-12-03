# Security policy

## Reporting a vulnerability

Report a vulnerability privately, never in a public issue, a pull request or a discussion.

- **Preferred:** GitHub's private vulnerability reporting. On this repository's **Security** tab, choose **Report a
  vulnerability**. The report, and the advisory drafted from it, stay visible to the maintainers and to you alone
  until the advisory is published.
- **Otherwise:** write to contact@coderoast.fr, with "security" in the subject.

A useful report holds the version or commit affected, the platform, the steps or a minimal repository that reproduce
the issue, and what an attacker gains. Do not include a secret, a token or a private repository's content: describe
it instead.

## What happens next

The maintainers acknowledge a report, confirm or dispute it, and agree a disclosure date with you. A confirmed
vulnerability is fixed in a release, and its advisory is published on this repository with that release, crediting
you unless you ask otherwise.

## Supported versions

Tessera is pre-release. A fix lands on the default branch and in the next release; no earlier version receives one.

## What is in scope

In scope: the `tessr` package (the engine, the command line, the LSP and MCP doors), the GitHub Action
(`action.yml`, `ci/`), the editor extensions under `editors/`, the Claude Code plugins, and what `tessr setup agents`
writes into a repository. Tessera runs on your machine and your git remote, so a report that needs write access to
your own repository, your git remote or your machine's account is out of scope unless Tessera widens what that
access already grants.
