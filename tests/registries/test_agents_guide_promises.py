"""What the User guide and the cases promise of the mapping skill `tessr setup agents` writes (UG-2.4, UC-5.15): the
agent that follows it never adopts and never commits. The skill's text is all that holds an agent to it."""

from __future__ import annotations

from tessr.registries.agents import MAP_SKILL


def test_the_mapping_skill_tells_the_agent_never_to_adopt_commit_or_edit_a_document():
    text = " ".join(MAP_SKILL.split())
    missing = [act for act in ("never adopt", "never commit", "never edit a document") if act not in text]
    assert missing == [], f"the skill no longer says: {missing}"
