"""The front-matter fixture (UG-8.2 **Front matter**, AC-221): an entry opening with front matter in a registry of the
default form (`DEC-1`) and in one of a declared form (`SPEC-1`), each citing the other from its front matter; the
documents tests and the LSP tests read it."""

from __future__ import annotations

from pathlib import Path

from support.world import FORMS_REGISTRIES, local_repo_with

FRONT = "---\nstatus: accepted\nsee: {see}\n---\n"
"""The front matter AC-221 names: four lines, the address on line 3 at column 6 (1-based)."""

DEC_1 = FRONT.format(see="SPEC-1") + "# DEC-1 — One\n\n## Decision\n\nWe decide.\n"
SPEC_1 = FRONT.format(see="DEC-1") + "# SPEC-1 — Spec\n\n## 1 Decision\n\nWe specify.\n"
DEC_2 = "# DEC-2 — Two\n\nText.\n"
DEC_3 = "---\nsee: `DEC-2`\n---\n# DEC-3 — Three\n\nText.\n"
"""A token in a code span of the front matter."""
DEC_4 = "---\nid: DEC-4\n---\n# DEC-4 — Four\n\nText.\n"
"""The entry's own id in its front matter (RUL-130: a citation, since an entry declares its id only on its title
heading line)."""

MISREAD = "DEC-1.dec-1-one.decision"
"""The address the misread heading gave `DEC-1`'s section: the title heading read as a section under the setext
heading the closing `---` made of the YAML."""
README = f"# Readme\n\n{MISREAD} and DEC-1.decision.\n"

GUIDE = "---\nsource: [one](spec/SPEC-1.md)\ngone: [gone](missing.md)\n---\n# Guide\n\nText.\n"
"""Two relative links in a front matter: one into the declared registry, which a move relocates, one to no file."""

FILES = {"docs/dec/DEC-1.md": DEC_1, "docs/spec/SPEC-1.md": SPEC_1, "docs/dec/DEC-2.md": DEC_2,
         "docs/dec/DEC-3.md": DEC_3, "docs/dec/DEC-4.md": DEC_4, "README.md": README, "docs/guide.md": GUIDE}


def front_matter_repo(world, name: str = "front") -> Path:
    """The fixture committed on main, both registries adopted."""
    return local_repo_with(world, FILES, FORMS_REGISTRIES, name=name, adopt=("docs/dec", "docs/spec"))
