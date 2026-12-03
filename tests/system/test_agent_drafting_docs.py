"""AC-483 (ADR-34.2.11.8, RUL-189): the User guide, the cases and the examples say that an agent handling Tessera should
draft. Read as committed: the User guide's chapter on drafts opens with the sentence, then runs the route of a drafting
branch, the owner's plan and validation, and names `policy.draft = "all"` as what makes every branch draft; its
chapter on an agent and the User guide in depth say what the block tells an agent; the case and the example hold the
sentence, then the line that starts a branch for the agent."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.reads_repository

REPO = Path(__file__).resolve().parents[2]
GUIDE = REPO / "docs/user-guide"
DEPTH = REPO / "docs/user-guide-depth"
MANUAL = REPO / "src/tessr/manual"
DRAFTS = GUIDE / "003-drafts-and-agents.md"
GUIDE_SENTENCE = "If you let an agent handle Tessera for you, you should probably draft"
SENTENCE = "If you let an agent handle Tessera, you should probably draft"
START = 'git switch -c agent-work && tessr draft start && git add .tessera && git commit -m "Draft every act"'
PLACES = {
    "the case of an agent working on a repository": (MANUAL / "cases/UC-005-an-editor-or-an-agent.md",
                                                      "## 17. My agent works on my repository"),
    "the example of tessr draft start": (MANUAL / "examples/EX-040-tessr-draft-start.md", "## 5. An agent's branch"),
}


def joined(text: str) -> str:
    """`text` with its lines joined, as a paragraph is rendered."""
    return " ".join(text.split())


def section(path: Path, opening: str) -> str:
    """The text of `path` from the first line that starts with `opening` to the next heading of its level or above."""
    text = path.read_text("utf-8")
    at = next(match.start() for match in re.finditer(r"^.*$", text, re.M) if match.group().startswith(opening))
    body = text.index("\n", at) + 1
    level = len(opening) - len(opening.lstrip("#")) if opening.startswith("#") else 2
    after = re.search(rf"^#{{1,{level}}} ", text[body:], re.M)
    return text[at:body + after.start()] if after else text[at:]


@pytest.mark.parametrize("place", sorted(PLACES))
def test_ac483_the_case_and_the_example_say_an_agent_should_draft_and_show_how(place):
    path, opening = PLACES[place]
    text = joined(section(path, opening))
    assert SENTENCE in text, f"{path.relative_to(REPO)}: {place} lacks the sentence"
    after = text[text.index(SENTENCE):]
    for needed in (START, "tessr draft stop --plan", "tessr draft stop", 'policy.draft = "all"'):
        assert needed in after, f"{path.relative_to(REPO)}: {place} names no {needed!r} after the sentence"


def test_ac483_the_chapter_on_drafts_opens_with_the_sentence_then_runs_the_route_of_a_drafting_branch():
    """The sentence stands in the chapter's lead, before its first section; the route's commands follow it, each a
    line of its own, in the order a reader types them."""
    text = DRAFTS.read_text("utf-8")
    lead = joined(text[:text.index("\n## ")])
    assert GUIDE_SENTENCE in lead, lead
    lines = [line.strip() for line in text[text.index("\n## "):].splitlines()]
    route = ["$ git switch -c agent-work", "$ tessr draft start", "$ git add .tessera",
             '$ git commit -m "Draft every act"', "$ tessr draft stop --plan", "$ tessr draft stop"]
    at = 0
    for command in route:
        assert command in lines[at:], f"{DRAFTS.relative_to(REPO)}: no {command!r} after line {at} of the route"
        at = lines.index(command, at) + 1


def test_ac483_the_chapter_on_drafts_says_what_drafting_guarantees_and_what_the_policy_does():
    guarantees = joined(section(DRAFTS, "## 2. What drafting guarantees"))
    for needed in ("The instructions `tessr setup agents` writes tell an agent to keep drafting and never run it "
                   "unless you ask", "This is a safeguard, and it is no permission system"):
        assert needed in guarantees, (needed, guarantees)
    team = joined(section(DRAFTS, "## 4. Drafting for a whole team"))
    for needed in ('`policy.draft = "all"`', "makes every branch of every clone draft every act",
                   "`tessr draft stop` alone takes numbers", 'by a commit that sets it back to `"endings"`, landed '
                   "there", "read from your Default branch"):
        assert needed in team, (needed, team)


def test_ac483_the_chapter_on_an_agent_says_it_drafts_and_shows_where():
    text = joined((GUIDE / "006-your-agent.md").read_text("utf-8"))
    for needed in ('an agent that handles Tessera should draft: the block tells it to, and policy.draft = "all" on '
                   "main makes every branch draft", "to draft unless you told it not to, and never to validate a draft",
                   "If the agent will take numbers or end documents, put it on a drafting branch first"):
        assert needed in text, needed


def test_ac483_the_depth_on_drafting_says_what_the_block_tells_an_agent_and_what_the_policy_does():
    text = joined(section(DEPTH / "003-drafting.md", "### 9.3. Agents, the hook and `policy.draft`"))
    for needed in ("tells it to draft unless you told it not to", "to run `tessr draft stop --plan` and report what it "
                   "prints", "never to run `tessr draft stop` without `--plan`",
                   'Under `policy.draft = "all"` every tree of every clone drafts',
                   "`tessr draft stop` is the one writer", "landed on your Default branch"):
        assert needed in text, (needed, text)


def row(path: Path) -> str:
    """The row of `policy.draft` in the table of `path`."""
    return next(line for line in path.read_text("utf-8").splitlines() if line.startswith("| `policy.draft` |"))


def test_ac483_the_configuration_rows_state_what_all_refuses_and_how_it_is_turned_off():
    assert '`"all"` makes every branch draft every act' in row(GUIDE / "015-configuration.md")
    keys = row(DEPTH / "015-configuration-keys.md")
    for needed in ("on every branch", "what a tree that holds the line `drafting` refuses",
                   "`tessr draft stop` alone then writes a Ledger", "landed on the Default branch"):
        assert needed in keys, (needed, keys)


def test_ac483_the_cases_hold_the_newcomer_s_and_the_agent_s_line_and_the_question_of_every_branch():
    newcomer = section(MANUAL / "cases/UC-001-installing.md", "## 20.")
    assert 'git switch -c my-work && tessr draft start && git add .tessera && git commit -m "Draft every act"' in newcomer
    agents = (MANUAL / "cases/UC-005-an-editor-or-an-agent.md").read_text("utf-8")
    assert START in section(MANUAL / "cases/UC-005-an-editor-or-an-agent.md", "## 17.")
    question = "My agent switched branch, or I have several agents: how do I make every branch draft?"
    assert question in agents, "the cases of an editor or an agent ask how every branch drafts"
    answer = agents[agents.index(question):]
    assert 'policy.draft = "all"' in answer and '"endings"' in answer, answer[:600]


def test_ac483_the_examples_show_the_agent_s_branch_the_drafted_ending_and_claude_md():
    """An example section runs one command of its entry (`tessr.doors.manual`): the start example's section on an
    agent's branch runs the start and prints its commit, and the refusal of an act with `--now` in a tree that drafts,
    with the same act drafted as its `next:`, is the retire example's."""
    start = (MANUAL / "examples/EX-040-tessr-draft-start.md").read_text("utf-8")
    agent = start[start.index("## 5. An agent's branch"):]
    assert SENTENCE in agent and 'next: git add .tessera/moves && git commit -m "Draft every act"' in agent, agent
    retire = (MANUAL / "examples/EX-013-tessr-retire.md").read_text("utf-8")
    refused = retire[retire.index("## 7. In a tree that drafts"):]
    assert "error[E-DRAFT-SHARED]: --now: " in refused and "  next: tessr retire DEC-2 --force" in refused, refused
    stop = (MANUAL / "examples/EX-041-tessr-draft-stop.md").read_text("utf-8")
    assert re.search(r"^would retire DEC-\d+ ", stop, re.M) and "endings: " in stop, "the stop example's plan"
    agents = (MANUAL / "examples/EX-007-tessr-setup-agents.md").read_text("utf-8")
    assert "wrote CLAUDE.md" in agents and "`@AGENTS.md`" in agents, "the setup agents example's CLAUDE.md"
