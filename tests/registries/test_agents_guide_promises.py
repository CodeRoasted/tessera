"""What the User guide and the cases promise of the mapping skill `tessr setup agents` writes (UG-2.4, UC-5.15): the
agent that follows it never adopts and never commits. The skill's text is all that holds an agent to it."""

from __future__ import annotations

from tessr.registries.agents import MAP_SKILL


def test_the_mapping_skill_leaves_every_adoption_and_every_commit_to_the_human():
    """The rule, and the two steps whose line commits, adopts or migrates, each of which names who runs it."""
    text = " ".join(MAP_SKILL.split())
    said = ("never adopt", "never commit", "never edit a document",
            "a document stays unregistered until it is adopted. The human runs that line.",
            "run that plan and show it: the human applies it before the configuration lands.")
    missing = [words for words in said if words not in text]
    assert missing == [], f"the skill no longer says: {missing}"
