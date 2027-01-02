# UC-7 — Leaving Tessera

For whoever removes Tessera from a clone, a repository or a machine, and wants to know what stays.

## 1. How do I remove Tessera from my repository?

One command removes what Tessera installed: the configuration, the files written for agents and the hooks. Read its plan, run it without `--plan`, answer `y`, then commit and push what it staged. The ledgers stay on your remote.

```sh
tessr setup clear --plan
```

See: [removing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [clearing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [seeing what clearing Tessera would remove](../examples/EX-009-tessr-setup-clear.md#2-see-what-clearing-tessera-would-remove).

## 2. What happens to my documents, and to the ids written in them?

Nothing. Your files stay where they are, under the same names, as plain markdown. The ids in them stay as plain text, which nothing checks or follows any more.

See: [what stays when you remove Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 3. What does a clear leave for me to remove?

It leaves what it did not write, and what is not in your clone: lines you edited in the agents' files, each colleague's own hooks, the Claude Code plugin where it was loaded, your CI workflow, and the program. On your remote it leaves the ledgers, and the ref of the repository's fingerprint, if `tessr system identity` created it.

See: [clearing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [what stays when you remove Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 4. A colleague cleared Tessera. What do I do in my clone?

Pull your Default branch, then run the clear there. With no configuration left, it removes your clone's part alone: your hooks and your clone's own state. A pull that fast-forwards runs no hook, but until you run the clear, your hooks refuse a merge that brings it into a branch that still holds `.tessera/`.

```sh
tessr setup clear --plan
```

See: [in each other clone](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [clearing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 5. I only want the commit hooks gone

Delete the three hook files from your clone: the guide gives the line. No `tessr` command removes them alone: a clear removes them with the rest. `tessr init` or `tessr setup hooks` writes them back. Your commits are then unchecked in this clone, and CI still judges your pull requests.

See: [the first hour, to back out](../../../../docs/user-guide/001-start-here.md), [removing your own Tessera hooks](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [the commit hook](../../../../docs/user-guide/007-a-commit-refused.md#5-the-hooks).

## 6. I want Tessera off in my clone only

Remove your hooks, and close the MCP door there if an agent uses it. Do not run a clear: it stages the removal of Tessera for the whole team.

See: [the first hour, to back out](../../../../docs/user-guide/001-start-here.md), [closing the door at once](../../../../docs/user-guide/006-your-agent.md#5-cutting-an-agents-access), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md).

## 7. I want to stop using one Registry, and keep the others

Retire each of its entries, then remove its tables from the configuration and land that change. Its numbers and its prefix stay taken. Declared again under its key, it goes on counting.

See: [when you remove a Registry from the configuration](../../../../docs/user-guide/016-changing-a-registry.md#5-dropping-a-registry), [why its Ledger stays](../../../../docs/user-guide/018-recovery-and-leaving.md#3-deleting-a-ledger-by-hand).

## 8. How do I remove what `tessr setup agents` wrote?

By hand: no command removes the agents' files alone. Delete the files it created, remove its block from the files you already had, and commit. The guide lists each file, with the line that removes the block.

See: [what setup agents writes](../../../../docs/user-guide/006-your-agent.md), [what stays when you remove Tessera, and how to remove each](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 9. Are the ledgers removed from my remote too?

No. No command deletes a Ledger, so an installation later goes on counting. A person can delete one with git: the guide says what it costs.

See: [clearing Tessera, and what it removes](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [deleting a Ledger by hand](../../../../docs/user-guide/018-recovery-and-leaving.md#3-deleting-a-ledger-by-hand).

## 10. I removed Tessera and want to come back. Do I keep my numbers?

Yes, and your retirements, successors and declared names with them. Put back the files of `.tessera` as they stood before the clear, with `git revert` of its commit. Once you land them, each Registry goes on counting.

See: [clearing Tessera, and coming back](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera).

## 11. How do I remove the CI check?

Delete the workflow that runs it. When your host requires that check before a merge, remove it from the required checks first, or no pull request can merge.

See: [CI: the GitHub Action](../../../../docs/user-guide/011-ci.md), [a required check that never reports](../../../../docs/user-guide-depth/020-errors-by-code.md).

## 12. How do I uninstall tessr itself, and what does it leave?

Uninstall it with the tool that installed it. Remove the hooks from each clone first: a hook that no longer finds `tessr` refuses every commit. Outside your clones, `tessr` keeps nothing but what you added beside it: the completion line of your shell, a git setting naming another repository's clone, an editor's extension, and the Claude Code plugin.

See: [uninstalling tessr, and what it leaves](../../../../docs/user-guide/001-start-here.md#6-upgrading-and-uninstalling), [what your clone keeps to itself](../../../../docs/user-guide-depth/015-configuration-keys.md), [the engine's files and its log](../../../../docs/user-guide/019-engine-and-command-line.md#1-the-engine).

## 13. I do not want to leave: I want to start Tessera over

For one Registry whose numbers went wrong, a reset starts its bindings over. No command starts them all over: a clear keeps the ledgers, and an installation goes on from them. To start at 1, declare another Registry, with another key and another prefix.

```sh
tessr ledger reset <registry> --plan
```

See: [when to reset](../../../../docs/user-guide/018-recovery-and-leaving.md#2-reset-an-adoption-gone-wrong-or-a-ledger-with-two-histories), [clearing Tessera](../../../../docs/user-guide/018-recovery-and-leaving.md#6-leaving-tessera), [seeing what a reset would do](../examples/EX-026-tessr-ledger-reset.md#2-see-what-a-reset-would-do-and-its-digest-writing-nothing).
