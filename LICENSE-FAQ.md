# Licence FAQ

This FAQ explains the licence; it grants and narrows nothing. Where they differ, [`LICENSE`](LICENSE) prevails.

Tessera is under the Business Source License 1.1 with an Additional Use Grant. Its Terms let anyone copy, modify,
redistribute and make non-production use of it. The grant adds free production use for some users. Nothing in the
grant narrows non-production use: the grant says so in its opening paragraph.

## What is production use?

Neither the Business Source License nor the grant defines it. The Licensor reads it this way: **use is production when
an organization relies on what Tessera does to its real documents.** Everything else is non-production use, which
anyone may make, at any size, with no time limit.

| Non-production use: free for everyone | Production use |
|---|---|
| Evaluating Tessera, with no time limit | Relying on Tessera in a repository that holds the organization's real documents |
| Testing it, including on a copy of a real repository | The commit hook, or a CI job, judging real commits |
| Developing Tessera itself, or a fork of it | Agents minting and citing numbers for the organization's real decisions |
| Learning it | |
| Demonstrations | |
| Synthetic data, or a copy of real data that nothing relies on | |

## Who may use it in production for free?

Production use is free in each of these cases, under the conditions the grant's paragraph states:

- **An individual** (grant (a), paragraph 1): a person using Tessera for their own work, their personal projects, and
  the work they do as a self-employed person, such as a freelancer or sole trader, for their clients. This holds
  directly or through a company they alone own and in which no one else uses Tessera; a person in wage portage who
  only invoices their own clients counts as self-employed. A client's own staff, CI pipelines or servers running
  Tessera are the client's use, covered only if the client is.
- **A Small Organization** (grant (b), paragraphs 2 to 5, 8 and 9): one whose Revenue plus Funding, counted together
  with all of its Affiliates, is under US$1,000,000. Revenue is, broadly, everything it earned or received in its last
  completed financial year, before costs; Funding is everything it has ever received for its equity or for an
  instrument convertible into it. Paragraphs 3 and 4 define both exactly. A Government Entity never qualifies
  (paragraph 6), nor does an organization formed or used mainly to pass the use on to a larger one. An organization
  qualifies day by day; one that crosses the threshold keeps the grant for 60 days.
- **An Educational Institution** (grant (c), paragraph 7): an accredited school, college or university, for teaching
  its enrolled students and for Non-commercial Research as paragraph 7 defines it. Its administration and operations
  are not covered.
- **Teaching, learning, and developing or testing Tessera or a modification of it** (grant (d)), where it operates only
  on repositories and data that exist for that purpose.

Any other production use needs a commercial licence.

## I am an employee. May I use Tessera at work?

You may evaluate, test and learn it for free, whatever your employer's size: that is non-production use.

Production use as an employee, officer or member of staff, including staff an agency supplies, is the organization's
use (grant, paragraph 1). Unless the grant covers your organization's own production use, as it does for a Small
Organization, the organization needs a commercial licence before you rely on Tessera in its real repositories, install
the hook on its real commits or put it in its CI.

## What is not under this licence at all?

- **The MIT-0 Files.** The licence lists them: "(a) the Python module tessr.registries.agents: the file
  tessr/registries/agents.py in a wheel or an installed package, src/tessr/registries/agents.py in the source tree and
  in a source distribution; (b) every file below the directories .claude/plugins/, .claude/skills/tessera/ and
  .claude/skills/tessera-map/ of the source tree, which a source distribution also holds and a wheel does not; (c)
  everything that `tessr setup agents` writes into any repository", the text it adds to an existing file included. They
  are under MIT No Attribution ([`LICENSES/MIT-0.txt`](LICENSES/MIT-0.txt)): your copy is yours. The licence adds that
  "the MIT-0 grant covers those files and that text only. It grants no right to use the rest of the Licensed Work, which
  they call."
- **Tessera's output in your repository.** "What the Licensed Work writes into a repository from that repository's
  own content (its entries, rows, ledgers and git refs) is not part of the Licensed Work."
- **The Unicode tables** in the module `tessr.foundation.unicode15` (`src/tessr/foundation/unicode15.py` in the source
  tree), under the Unicode License v3
  ([`LICENSES/Unicode-3.0.txt`](LICENSES/Unicode-3.0.txt)).
- **The copy of deal**, a library for contracts in code: every file below `src/tessr/foundation/deal/` but its
  `__init__.py`, copied from a modified version of [deal](https://github.com/life4/deal), under the MIT License
  ([`src/tessr/foundation/deal/LICENSE`](src/tessr/foundation/deal/LICENSE)).

## When does it become open source?

Each version becomes Apache License 2.0 four years from the date it is first publicly distributed: that is its
Change Date. No version has a fixed date.

## Where do I ask for a commercial licence?

contact@coderoast.fr.
