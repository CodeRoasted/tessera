# UC-5 — An editor or an agent

For whoever reads citations in an editor, hands the repository to a coding agent, or is that agent.

## 1. How do I follow a Citation in my editor?

Tessera has a language server: with it, your editor shows a cited document when you point at its id, jumps to it, and lists what cites it. The guide sets it up for VS Code, Claude Code and Neovim.

See: [setting up each editor](../../../../docs/user-guide/005-your-editor.md#2-setting-it-up), [what each gesture does](../../../../docs/user-guide/005-your-editor.md#1-what-you-see).

## 2. My editor is not one of those

Any editor that speaks the language server protocol can use it. You give your editor five settings, the first being the command it starts. The guide lists them, and names editors that take them.

```sh
tessr system lsp
```

See: [setting up each editor, and other editors](../../../../docs/user-guide/005-your-editor.md#2-setting-it-up), [what a plugin for another editor needs](../../../../docs/user-guide-depth/005-language-server-and-editors.md).

## 3. The editor shows nothing

Check first that the folder you opened is the root of your clone, that your editor finds `tessr`, and that `tessr status` runs there. The server keeps a log in your clone, and the guide says where.

See: [when it does not work](../../../../docs/user-guide/005-your-editor.md#3-when-the-editor-shows-nothing), [what the server prints, and where its log is](../../../../docs/user-guide-depth/005-language-server-and-editors.md).

## 4. The editor marks an id that is right, or misses one that is wrong

The editor shows what `tessr check` would say of your working tree, and never fetches. An id that someone else just took stays marked until you fetch. An id written as code, or in a file Tessera does not read, is never marked.

See: [what each gesture does, and what reads grey or red](../../../../docs/user-guide/005-your-editor.md#1-what-you-see), [where citations are read](../../../../docs/user-guide/008-citing.md#1-where-an-id-is-a-citation).

## 5. How do I give my coding agent the registries?

Run `tessr setup agents`, then commit what it wrote. It writes the instructions an agent reads on arrival, and, for Claude Code, the skills and the plugin through which the agent reads your documents by their addresses.

```sh
tessr setup agents
```

See: [what setup agents writes](../../../../docs/user-guide/006-your-agent.md), [writing the files coding agents read](../examples/EX-007-tessr-setup-agents.md#2-write-the-files-coding-agents-read-and-print-the-commit-that-lands-them), [what the Claude Code plugin gives an agent](../../../../docs/user-guide/006-your-agent.md#2-the-claude-code-plugin).

## 6. What can an agent do through Tessera, and what can it never do?

Through the MCP door an agent only reads: what an Address holds, what it cites, what cites it, what is broken. The door never writes and never takes a number. An agent with a shell can run `tessr` as you do: its instructions tell it what to ask you first.

See: [the tools, and what each answers](../../../../docs/user-guide/006-your-agent.md#4-the-mcp-door), [what the door protects, and what it does not](../../../../docs/user-guide/003-drafts-and-agents.md#2-what-drafting-guarantees-and-what-it-does-not).

## 7. My agent is not Claude Code

It can still run `tessr`, read the instructions `tessr setup agents` writes in `AGENTS.md`, and use the MCP door, once you admit it in the configuration and start the door under its name. The plugin, the skills and the Prompt hint are for Claude Code alone.

See: [which agent hosts are admitted](../../../../docs/user-guide/006-your-agent.md#4-the-mcp-door), [what setup agents writes](../../../../docs/user-guide/006-your-agent.md).

## 8. The agent cited an id that does not exist, or numbered a file itself

The check refuses both, at the commit and in CI, as it would for you. Have the agent correct the id, or take a real number with `tessr mint`. Its instructions already say never to choose an id, and to read `tessr brief` before it cites.

See: [the one verdict each Citation gets](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [asking for a number never granted](../examples/EX-018-tessr-resolve.md#4-ask-for-a-number-never-granted-and-read-which-ones-exist), [what setup agents writes](../../../../docs/user-guide/006-your-agent.md).

## 9. I want to cut the agent's access right now

Close the MCP door: every request is refused from that moment, in this working tree. Each worktree has a switch of its own: run it in each worktree an agent uses. It closes the door only: an agent that has a shell can still run `tessr`.

```sh
tessr system mcp close
```

See: [closing the door at once](../../../../docs/user-guide/006-your-agent.md#5-cutting-an-agents-access), [closing and opening the MCP door](../examples/EX-028-tessr-system-mcp.md#3-close-the-mcp-door-at-once-it-refuses-every-request).

## 10. What is the Prompt hint, and how do I turn it off?

The Prompt hint is a hook of Claude Code. It reads each prompt you send and points the agent at the documents it names, each by its address and title; the agent decides whether to read them. It never blocks a prompt. It has no switch of its own: to turn it off, disable the plugin, or Claude Code's hooks.

See: [what the hint shows you, and what the agent reads](../../../../docs/user-guide/006-your-agent.md#3-the-prompt-hint), [what it never does](../../../../docs/user-guide/006-your-agent.md#3-the-prompt-hint).

## 11. I am an agent arriving in a repository that uses Tessera

Read the Tessera block in `AGENTS.md` or `CLAUDE.md`, then run `tessr status`. Read `tessr brief <id>` before you cite an id, take numbers with `tessr mint` only, and run `tessr check` before you commit. Never retire, reset or purge unless the human asks.

```sh
tessr status
```

See: [what setup agents writes for your agents](../../../../docs/user-guide/006-your-agent.md), [how an agent uses the door](../../../../docs/user-guide/006-your-agent.md#4-the-mcp-door).

## 12. I am an agent with no terminal, and a command wants an answer

Give the answer as options. `tessr init --defaults` asks nothing, and `tessr setup agents` takes its answers for each file it would change. The red buttons take a confirmation as options too: pass it only on the human's word.

See: [what init writes, and what it refuses](../../../../docs/user-guide/001-start-here.md#2-the-first-minutes), [what setup agents writes](../../../../docs/user-guide/006-your-agent.md), [what every red button asks of you](../../../../docs/user-guide/018-recovery-and-leaving.md#1-what-every-red-button-asks).

## 13. An answer through the MCP door is cut short

The answer says so itself, and gives the offset at which to go on. Call the same tool again with that offset.

See: [how an answer is bounded, and how to read the rest](../../../../docs/user-guide/006-your-agent.md#4-the-mcp-door).

## 14. How does a script or an agent read tessr's answers as data?

Add `--json` to the command. The answer is one object, and a refusal is one too, with its code, its message and its `next`. The exit code says whether it is your files or your environment.

See: [how to read an error](../../../../docs/user-guide/020-errors.md#1-the-shape-of-an-error), [the JSON output of brief](../../../../docs/user-guide/004-brief.md#4-its-neighbour-tessr-resolve), [what the exit code tells you](../../../../docs/user-guide/007-a-commit-refused.md#1-reading-a-finding).

## 15. Can an agent set Tessera up in an existing repository by itself?

It can prepare everything and show it to you. The mapping skill has it survey your folders, propose each Registry and print each plan. It never adopts and never commits: you read the proposal and land it.

See: [what the mapping skill has an agent do](../../../../docs/user-guide/002-existing-documents-and-debt.md#4-what-debt-does-not-cover), [declaring a Registry over a folder](../examples/EX-002-tessr-setup-declare.md#2-declare-a-registry-over-a-folder-of-notes-already-there).

## 16. How do I take the graph to another tool?

Export it. One command writes your documents, their citations and your declared names as one JSON document, for the tree you name.

```sh
tessr system graph --json
```

See: [writing the Knowledge graph as JSON](../examples/EX-031-tessr-system-graph.md#3-write-the-knowledge-graph-as-json-to-a-file-for-an-exporter), [every API endpoint](../../../../docs/user-guide-depth/021-engine-protocol.md).

## 17. My agent works on my repository: how do I make sure it breaks nothing?

If you let an agent handle Tessera, you should probably draft. Before it starts, give it a branch, start drafting there and commit the line. Its instructions, from `tessr setup agents`, tell it to draft and never to validate. Nothing it runs then writes what others share until you review `tessr draft stop --plan` and run `tessr draft stop`. This is a safeguard, not a permission. Your agent host's permissions can forbid it `tessr draft stop`. To make every branch draft, land `policy.draft = "all"`.

```sh
git switch -c agent-work && tessr draft start && git add .tessera && git commit -m "Draft every act"
```

See: [what drafting protects](../../../../docs/user-guide/003-drafts-and-agents.md#2-what-drafting-guarantees-and-what-it-does-not), [drafting every act of a branch](../../../../docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch).

## 18. My agent switched branch, or I have several agents: how do I make every branch draft?

Set `policy.draft = "all"` in `.tessera/registries.toml` and land that commit on your Default branch. From then on every branch of every clone drafts, with no line to delete, and only `tessr draft stop` writes a Ledger. To repair a Ledger, or to use `--now`, land the commit that sets it back to `"endings"` first.

See: [drafting every act of a branch](../../../../docs/user-guide/003-drafts-and-agents.md#1-the-route-of-a-drafting-branch), [the configuration keys](../../../../docs/user-guide/015-configuration.md#3-the-keys-you-set-most).
