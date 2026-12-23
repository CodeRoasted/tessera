"""Faults to plant in a build, each one way the contract can be broken, and the tests that must turn red.

    python3 faults.py list                              the clauses in words, and where each fault goes
    python3 faults.py lane <build folder> <name>...     plants each in a copy and runs its tests (what `run-faults` starts)

An edit names a file under src/tessr, the text it replaces and what stands in its place. The text is of the earlier
build (72516351): on another build whose code differs, the fault is reported NOT PLANTED, and the judge plants it by
hand at the place `where` tells."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

UPGRADE = "tests/citations/test_check_schema_upgrade.py"
NEWER = "tests/config/test_config_schema_newer.py"
SCOPES = "tests/citations/test_scopes_schema.py"
RATCHET = "tests/citations/test_check_bump_ratchet.py"
CONFIG, CHECK, FOREIGN, SHAPES, SERVICE = ("config/config.py", "citations/check.py", "citations/scopes.py",
                                           "documents/shapes.py", "engine/service.py")
READER = '    14: lambda document: {**document, "schema": SCHEMA_VERSION},\n'
MAPPED = ('    14: lambda document: {{**document, "schema": SCHEMA_VERSION, "registries": {{key: {{**one, {change}}} '
          'for key, one in document["registries"].items()}}}},\n')

FAULTS = {
    "no-reader": ("AC-draft-3b2d9d-1, the sequence ends; ADR-6.2",
                  "The build holds no reader of schema 14, so history before the bump is one it cannot read.",
                  "config.py, RELEASED_SCHEMAS", [(CONFIG, READER, "")], UPGRADE, "passes_whatever or rewritten_before"),
    "baseline-asked": ("AC-draft-3b2d9d-1, the sequence ends",
                       "A bump from a released schema is still refused without an identity baseline that reaches it.",
                       "check.py, bump_baseline_refusal",
                       [(CHECK, "why = None if reads_schema(desired_schema) else _bump", "why = _bump")], UPGRADE,
                       "schema_line_alone or on_a_branch"),
    "wrong-folder": ("AC-draft-3b2d9d-1, the verdicts are those of the release",
                     "The reader of schema 14 gives each Registry another storage path than its own.",
                     "config.py, RELEASED_SCHEMAS",
                     [(CONFIG, READER, MAPPED.format(change='"storage": {**one["storage"], "path": "elsewhere/" + one["storage"]["path"]}'))],
                     UPGRADE, "rewritten_before or the_list_the_release_gave"),
    "labels-dropped": ("AC-draft-3b2d9d-1, the verdicts are those of the release",
                       "The reader of schema 14 loses the Document form, so old section numbers are read as slugs.",
                       "config.py, RELEASED_SCHEMAS",
                       [(CONFIG, READER, '    14: lambda document: {**document, "schema": SCHEMA_VERSION, "registries": {key: '
                                         '{k: v for k, v in one.items() if k != "document"} for key, one in '
                                         'document["registries"].items()}},\n')],
                       UPGRADE, "rewritten_before or the_list_the_release_gave"),
    "history-passed-over": ("AC-draft-3b2d9d-1, no meaning changes in silence",
                            "A commit of schema 14 is taken as one that declares no configuration, as if older than the "
                            "adoption: a section rewritten before the bump is then resolved by the present tree.",
                            "config.py, readable_at and registries_at_many",
                            [(CONFIG, "        out[commit] = not unreadable(diagnostics)\n",
                              "        out[commit] = None if b'schema = 14' in contents[REGISTRIES_FILE] else not unreadable(diagnostics)\n"),
                             (CONFIG, READER, "")], UPGRADE, "rewritten_before or carried_a_document"),
    "baseline-rides": ("AC-draft-3b2d9d-1, the identity baseline still lands apart",
                       "A bump that also adds, changes or removes the identity baseline passes.",
                       "check.py, bump_baseline_refusal", [(CHECK, "    elif proposed != current:\n        why, expected",
                                                            "    elif False:\n        why, expected")], UPGRADE,
                       "changes_the_identity_baseline or asks_for_the_push"),
    "baseline-first": ("AC-draft-3b2d9d-1, the identity baseline still lands apart",
                       "The refusal's next: lands the change of the baseline first, then the bump, which no build can do.",
                       "check.py, bump_baseline_refusal",
                       [(CHECK, 'parts = [(BUMP_PART, frozenset({SCHEMA_PATH})), ("the change to identity.baseline", frozenset())]',
                         'parts = [("the change to identity.baseline", frozenset()), (BUMP_PART, frozenset({SCHEMA_PATH}))]')],
                       UPGRADE, "changes_the_identity_baseline"),
    "unreleased-read": ("AC-draft-3b2d9d-1, a schema no release has carried keeps its baseline",
                        "The build reads schema 13 too, which no release carried, and asks no baseline of its bump.",
                        "config.py, RELEASED_SCHEMAS", [(CONFIG, READER, READER + READER.replace("14:", "13:"))], UPGRADE,
                        "from_an_unreleased_schema_no"),
    "value-bare": ("AC-draft-3b2d9d-1, a schema no release has carried keeps its baseline",
                   "The next: prints the baseline's commit with no quotes, which does not parse where it says to paste it.",
                   "check.py, bump_baseline_refusal", [(CHECK, 'set baseline = "{commit}" under', "set baseline = {commit} under")],
                   UPGRADE, "from_an_unreleased_schema_no"),
    "hook-adopts": ("AC-draft-3b2d9d-1, any other file is judged as in any commit; RUL-208.4",
                    "During a bump the commit hook reads the staged consent and gives a loose file a number.",
                    "service.py, _adopt_staged",
                    [(SERVICE, "        if bump_in_flight(self.git) is not None:\n            return {\"plan\": False, \"policy\": "
                               "False, \"registries\": []}\n        try:\n            state = self.desired()\n",
                      "        try:\n            state = self.desired() if bump_in_flight(self.git) is None else "
                      "self._configured(self._reach(STAGED, None, read=True))[1]\n")], UPGRADE, "never_adopted"),
    "ratchet-lost": ("AC-draft-3b2d9d-1, a document the new schema refuses; AC-593; ADR-21.2",
                     "An old Entry under enforce = \"new\" is grandfathered whole again, however much it grew.",
                     "shapes.py, _bound", [(SHAPES, "    return cap if base is None else max(cap, base)\n",
                                            "    return cap if base is None else 10 ** 9\n")], UPGRADE + " " + RATCHET,
                     "shortened or over_an_old_entry"),
    "newer-told-to-lower": ("AC-draft-3b2d9d-2, a newer file",
                            "A configuration newer than the tool is told `set schema = <the tool's>`.",
                            "config.py, _const_next", [(CONFIG, 'if path == ("schema",) and type(value) is int and value > SCHEMA_VERSION:',
                                                        "if False:")], NEWER, "at_the_tree_alone or own_file"),
    "newer-told-to-land": ("AC-draft-3b2d9d-2, a newer Default branch refuses every command",
                           "Over a newer Default branch a command is told to land a schema bump.",
                           "config.py, load_desired", [(CONFIG, "if type(schema) is int and schema > SCHEMA_VERSION:\n            raise "
                                                                "DesiredNewer", "if False:\n            raise DesiredNewer")], NEWER,
                           "reads_a_newer or brings_the_newer"),
    "lowered-as-bump": ("AC-draft-3b2d9d-2, the number is never lowered",
                        "A tree that lowers the number over a newer Default branch is judged as a schema bump, and passes.",
                        "config.py, bump_in_flight", [(CONFIG, "schema >= SCHEMA_VERSION:\n        return None",
                                                       "schema == SCHEMA_VERSION:\n        return None")], NEWER,
                        "below_the_default"),
    "lowered-as-repair": ("AC-draft-3b2d9d-2, the number is never lowered",
                          "A tree that lowers the number is judged as a repair of the Default branch's configuration.",
                          "check.py, configuration", [(CHECK, "isinstance(exc, DesiredRefused) and not isinstance(exc, DesiredNewer) and",
                                                       "isinstance(exc, DesiredRefused) and")], NEWER, "below_the_default"),
    "two-instructions": ("AC-draft-3b2d9d-2, an older file under a newer Default branch gets one instruction",
                         "Beside the upgrade it asks for, check also prints `set schema`.",
                         "check.py, _beside_desired", [(CHECK, "        if type(stated) is int and stated != SCHEMA_VERSION:\n",
                                                        "        if False:\n")], NEWER, "told_to_upgrade_alone or at_the_tree_alone"),
    "two-routes": ("RUL-208.5; ADR-8.2", "While a bump waits, a refused verb also offers a tool of the older schema.",
                   "config.py, bump_next",
                   [(CONFIG, re.compile(r'alone, judged by its own configuration: tessr check --tree staged"\)'),
                     'alone, judged by its own configuration: tessr check --tree staged, or run this command with a tool '
                     'of schema " + str(default_schema) + " until the bump lands")')], UPGRADE, "names_the_landing_alone"),
    "foreign-unread": ("AC-draft-6e5bb0-1, the citing repository upgrades first; ADR-33.2.3",
                       "A foreign tip at schema 14 is not read: its citations are unverified, and a wrong id passes.",
                       "scopes.py, _schema_unread", [(FOREIGN, "type(schema) is int and not reads_schema(schema) else None",
                                                      "type(schema) is int and schema != SCHEMA_VERSION else None")], SCOPES,
                       "upgrades_first_and_check or released_schema"),
    "scope-says-fetch": ("AC-draft-6e5bb0-1, the Scope upgrades first",
                         "The notice of a tip at a newer schema says to fetch, which brings the same tip again.",
                         "scopes.py, Unread.next", [(FOREIGN, "        if self.schema > SCHEMA_VERSION:\n",
                                                     "        if self.schema > SCHEMA_VERSION:\n            return FETCH_NEXT\n"
                                                     "        if self.schema > SCHEMA_VERSION:\n")], SCOPES,
                         "told_to_upgrade or newer_scope"),
    "older-scope-says-upgrade": ("AC-draft-6e5bb0-1, an older schema no release has carried stays unverified",
                                 "The notice of a tip at schema 13 asks to upgrade tessr, already newer than it.",
                                 "scopes.py, Unread.next", [(FOREIGN, "        if self.schema > SCHEMA_VERSION:\n", "        if True:\n")],
                                 SCOPES, "older_schema_no_release or older_scope"),
    "record-outlives": ("AC-draft-6e5bb0-1, the upgrade is enough",
                        "The record of a tip the release kept out is told after the upgrade, and no check fetches for it.",
                        "scopes.py, last_unread and outlived",
                        [(FOREIGN, "return None if reads_schema(record.schema) else record", "return record"),
                         (FOREIGN, "return record is not None and reads_schema(record.schema)", "return False")], SCOPES,
                        "is_enough or outlives_its_first"),
}
BY_HAND = [
    ("AC-draft-3b2d9d-1, a protected Default branch", "The merge commit of a bump's branch and a moved Default branch is judged "
     "as a bump on its first parent alone, and refused.", "check.py, configuration, and baseline.py, read_point"),
    ("AC-draft-3b2d9d-1, a bump that carried a document", "After it, a Citation the older baseline covers passes with no word.",
     "identity.py, _unread_point and _floored"),
    ("RUL-208.4", "One writer, `tessr setup converge` or `tessr ledger reset --plan`, reads the tree's configuration during "
     "the bump and writes, or plans to.", "service.py, desired() in that verb"),
    ("RUL-208.1", "A fetch validates a configuration before it fetches, so a clone cannot learn that the bump has landed.",
     "service.py, the fetch verb"),
    ("AC-draft-3b2d9d-1, no released schema is forgotten", "SCHEMA_VERSION is raised to 16 with no reader of 15, once a release "
     "carried 15.", "config.py, RELEASED_SCHEMAS"),
]


def plant(tree: Path, edits: list) -> str | None:
    for rel, old, new in edits:
        path = tree / "src/tessr" / rel
        text = path.read_text("utf-8")
        found = len(old.findall(text)) if isinstance(old, re.Pattern) else text.count(old)
        if found != 1:
            return f"{rel} holds {found} times {(old.pattern if isinstance(old, re.Pattern) else old).strip()[:90]!r}"
        path.write_text(old.sub(lambda _: new, text) if isinstance(old, re.Pattern) else text.replace(old, new), "utf-8")
    return None


def tests(tree: Path, files: str, words: str) -> tuple[int, int, list[str], str]:
    env = {**os.environ, "PYTHONPATH": "src"}
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "--tb=line", "-p", "no:cacheprovider", "--basetemp",
                           str(tree.parent / "t"), *files.split(), "-k", words], cwd=tree, env=env, capture_output=True,
                          encoding="utf-8")
    red = re.findall(r"^FAILED \S+::(\S+)", done.stdout, re.M)
    count = lambda word: int((re.findall(rf"(\d+) {word}", done.stdout) or ["0"])[-1])
    return count("failed") + count("error"), count("passed"), red, (done.stdout + done.stderr)[-900:]


def main() -> int:
    if sys.argv[1] == "list":
        for number, (name, (clause, words, where, edits, files, key)) in enumerate(FAULTS.items(), 1):
            print(f"{number}. {name}: {words}\n     clause: {clause}\n     where: {where}\n     tests: {files} -k '{key}'")
        print("\nIn words alone, for the judge to plant by hand:")
        for clause, words, where in BY_HAND:
            print(f"- {words}\n     clause: {clause}\n     where: {where}")
        return 0
    build, bad = Path(sys.argv[2]), 0
    for name in sys.argv[3:]:
        clean = name.startswith("clean:")
        _, _, _, edits, files, key = FAULTS[name.removeprefix("clean:")]
        with tempfile.TemporaryDirectory() as scratch:
            tree = Path(scratch) / "tree"
            shutil.copytree(build, tree)
            if name == "two-routes" and not clean and "run this command with \"" in (tree / "src/tessr" / CONFIG).read_text("utf-8"):
                print("NOTHING TO PLANT two-routes: this build prints the second route already; its tests:")
                edits = []
            if not clean and (why := plant(tree, edits)):
                print(f"NOT PLANTED {name}: {why}")
                bad = 1
                continue
            failed, passed, red, tail = tests(tree, files, key)
        if clean:
            bad |= bool(failed) or not passed
            print(f"{'clean' if passed and not failed else 'RED UNPLANTED' if failed else 'NO TEST RAN, no answer,'} {name[6:]}: {failed} failed, {passed} passed"
                  + "".join(f"\n    {one}" for one in red) + ("" if passed else f"\n{tail}"))
        else:
            ran = failed + passed > 0
            bad |= not failed
            print(f"{'CAUGHT' if failed else 'SURVIVED' if ran else 'NO TEST RAN, no answer,'} {name}: {failed} failed, {passed} passed"
                  + (f"; first {red[0]}" if red else f"\n{tail}"))
    return bad


if __name__ == "__main__":
    sys.exit(main())
