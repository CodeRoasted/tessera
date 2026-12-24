"""AC-332: over an import, a section its view excludes alone, of an Entry the view shows, is answered with the same bytes
as a section that Entry never had."""

from __future__ import annotations

from support import kbimport
from support.kbrepos import Sandbox, view_fixture

POLICY = ('schema = 1\n[views.public]\ninclude = ["adr", "lexicon"]\nexclude = ["ADR-2", "Vault", "ADR-1.2"]\n'
          'dangling = "remove"\n')
WITHHELD, NEVER = "ADR-1.2", "ADR-1" + ".9"


def test_a_section_the_view_excludes_alone_is_answered_as_one_its_entry_never_had(tmp_path):
    # refs: AC-332
    box = Sandbox(tmp_path / "box")
    folder = None
    try:
        clone = view_fixture(box)
        file = kbimport.exported(box, clone, tmp_path / "out", "public", POLICY)
        publisher = kbimport.key(tmp_path / "keys")
        publisher.sign(kbimport.manifest_of(file))
        folder = kbimport.folder(tmp_path / "import/kb", [file], kbimport.trust({"upstream": publisher.line}))
        tools = ("resolve", "brief", "cites", "citers")
        _, (shown, *answers) = kbimport.session(
            box, folder.parent, [("resolve", {"address": "ADR-1.1"}),
                                 *((tool, {"address": address}) for tool in tools for address in (WITHHELD, NEVER))],
            "--kb", str(folder))
        assert not shown.refused, shown.value
        for tool, withheld, never in zip(tools, answers[::2], answers[1::2]):
            assert never.refused and never.value.startswith("tessr: error[E-KB-ABSENT]"), f"{tool}: {never.value}"
            assert withheld.refused, f"{tool} answers the excluded section: {withheld.value}"
            assert withheld.value.replace(WITHHELD, NEVER) == never.value, \
                f"{tool} tells an excluded section from one that never was:\n{withheld.value}\n{never.value}"
    finally:
        if folder is not None:
            kbimport.stop(box, folder)
        box.stop()
