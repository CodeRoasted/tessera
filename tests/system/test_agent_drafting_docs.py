"""AC-483 (ADR-34.2.11.8, RUL-189): the User guide, the cases and the examples say that an agent handling Tessera should
draft. Read as committed: each place the criterion names holds the sentence, then the line that starts a branch for
the agent, the owner's plan and validation, and `policy.draft = "all"` named as what makes every branch draft."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.reads_repository

REPO = Path(__file__).resolve().parents[2]
GUIDE = REPO / "docs/user-guide"
MANUAL = REPO / "src/tessr/manual"
SENTENCE = "If you let an agent handle Tessera, you should probably draft"
START = 'git switch -c agent-work && tessr draft start && git add .tessera && git commit -m "Draft every act"'
PLACES = {
    "the first hour, where it names tessr setup agents": (GUIDE / "024-the-first-hour.md", "**Next hour.**"),
    "the MCP door, on what it protects": (GUIDE / "015-the-mcp-door.md", "## 7. What the door protects"),
    "adoption, on drafted endings": (GUIDE / "007-adoption-and-entry-states.md", "**Drafting every act.**"),
    "what tessr setup agents writes": (GUIDE / "005-convergence-init-agents-and-the-plugin.md",
                                       "## 6. What `tessr setup agents` writes"),
    "the case of an agent working on a repository": (MANUAL / "cases/UC-005-an-editor-or-an-agent.md",
                                                      "## 17. My agent works on my repository"),
    "the example of tessr draft start": (MANUAL / "examples/EX-040-tessr-draft-start.md", "## 5. An agent's branch"),
}


def section(path: Path, opening: str) -> str:
    """The text of `path` from the first line that starts with `opening` to the next heading of its level or above."""
    text = path.read_text("utf-8")
    at = next(match.start() for match in re.finditer(r"^.*$", text, re.M) if match.group().startswith(opening))
    body = text.index("\n", at) + 1
    level = len(opening) - len(opening.lstrip("#")) if opening.startswith("#") else 2
    after = re.search(rf"^#{{1,{level}}} ", text[body:], re.M)
    return text[at:body + after.start()] if after else text[at:]


@pytest.mark.parametrize("place", sorted(PLACES))
def test_ac483_each_place_says_an_agent_should_draft_and_shows_how(place):
    """Read with its lines joined, as a paragraph is rendered."""
    path, opening = PLACES[place]
    text = " ".join(section(path, opening).split())
    assert SENTENCE in text, f"{path.relative_to(REPO)}: {place} lacks the sentence"
    after = text[text.index(SENTENCE):]
    for needed in (START, "tessr draft stop --plan", "tessr draft stop", 'policy.draft = "all"'):
        assert needed in after, f"{path.relative_to(REPO)}: {place} names no {needed!r} after the sentence"


def test_ac483_the_configuration_row_states_what_all_refuses_and_how_it_is_turned_off():
    row = next(line for line in (GUIDE / "002-configuration.md").read_text("utf-8").splitlines()
               if line.startswith("| `policy.draft` |"))
    for needed in ("every branch", "`tessr draft stop`", "landed on the Default branch"):
        assert needed in row, (needed, row)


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
