"""The Action's annotations: `tessr check --json` on standard input, each finding printed as a GitHub
workflow command, `::error file=<path>,line=<line>,col=<col>,title=<code>::<message>`, `line` and `col` only when
the finding's location carries them, in check's order. A format only: it reads the report and changes no exit
code, so an empty or unreadable report prints nothing. Before them stands one `::warning` that holds what the change stops
judging (`configuration.loosens`, ADR-14.2), then, on a pull request, one on the debt it adds to (AC-389). When the report names a `baseline_candidate` (UGD-7.1), the
identity baseline notice follows the findings: `::notice title=identity baseline::<commit> can be the identity
baseline: [identity] baseline = "<commit>"`. Each entry of its `missing`, a Registry whose Ledger may be missing (ADR-2.2),
follows as a `::warning`. With `--count`, it prints the number of findings instead
(ignored ones are not findings), which the judge step's `on-findings: report` line names; with
`--configuration`, the number of them that are a configuration `check` cannot read (an `E-CONFIG-*` code), which
fails the job under either `on-findings`; with `--look`, the name of the red check that asks a reviewer to look, nothing
where nothing asks it."""

from __future__ import annotations

import json
import os
import re
import sys
import unicodedata

LOCATION = re.compile(r"(.+?):([0-9]+)(?::([0-9]+))?", re.DOTALL)
WARNING_CHARACTERS = 4096
"""How much of a warning a runner keeps."""
LOOK_CHARACTERS = 100
NAMED_IN_THEIR_WORDS = ("ignore", "tessr:ignore")
"""The parts whose text names their file (`wire.loosened_part`)."""


def escaped(text: str, property_value: bool) -> str:
    """The workflow command's escaping: `%` everywhere, `:` and `,` in a property's value too; each character that can act
    on the reader's screen as the package escapes it (`errors.visible`), which this script does not import."""
    text = "".join(char.encode("unicode_escape").decode("ascii")
                   if unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") else char for char in text)
    text = text.replace("%", "%25")
    return text.replace(":", "%3A").replace(",", "%2C") if property_value else text


def annotation(finding: dict) -> str:
    location = str(finding.get("location", ""))
    match = LOCATION.fullmatch(location)
    path, line, col = match.groups() if match else (location.split("#", 1)[0], None, None)
    fields = [f"file={escaped(path, True)}", *([f"line={line}"] if line else []), *([f"col={col}"] if col else []),
              f"title={escaped(str(finding.get('code', '')), True)}"]
    return f"::error {','.join(fields)}::{escaped(str(finding.get('message', '')), False)}"


def missing_warning(item: dict) -> str:
    key = item.get("registry", "")
    message = (f"{key}: this job found no ledger of {key}: it judged the files alone, where a retired entry or name reads "
               "as bound; with a network: tessr system fetch; if a fetch finds no ledger, whoever owns these numbers: "
               "tessr setup converge; see tessr explain E-ALLOC-ABSENT")
    return f"::warning title=missing ledger::{escaped(message, False)}"


def counted(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def loosened_part(part: dict) -> str:
    """One part of what the change stops judging, as `check` prints it."""
    said, files = part["key"] + ("" if part["change"].startswith(":") else " ") + part["change"], part.get("files")
    return said if files is None or part["key"] in NAMED_IN_THEIR_WORDS else f"{said} ({counted(len(files), 'file')})"


def loosened_warning(parts: list[dict]) -> str:
    """One warning, at the first part, of as many whole parts as a runner keeps, its text opening with their number."""
    path, line, _ = LOCATION.fullmatch(parts[0]["at"]).groups()
    lead, shown = f"{counted(len(parts), 'change')}: ", [loosened_part(part) for part in parts]
    text = lead + "; ".join(shown)
    kept = len(shown)
    while len(text) > WARNING_CHARACTERS:
        kept -= 1
        text = lead + "; ".join([*shown[:kept], f"and {len(shown) - kept} more, which tessr check prints"])
    return f"::warning file={escaped(path, True)},line={line},title=this pull request stops judging::{escaped(text, False)}"


def debt_added(files: list[dict]) -> str:
    """What the change adds to the debt, and the first file."""
    return f"adds {counted(sum(item['added'] for item in files), 'finding')} to the debt: {files[0]['path']}"


def debt_warning(files: list[dict]) -> str:
    said = "; ".join(f"adds {counted(item['added'], 'finding')} to the debt of {item['path']} ({item['before']} → {item['after']})"
                     for item in files)
    return (f"::warning file={escaped(files[0]['path'], True)},line={files[0]['line']},"
            f"title=this pull request adds to the debt::{escaped(said, False)}")


def look(parts: list[dict], files: list[dict]) -> str:
    """The name of the red check: how much that was judged is judged no more, with the first key, then what the debt gains;
    empty where neither is."""
    before = [part for part in parts if part.get("judged_before")]
    causes = [f"stops judging {counted(len(before), 'thing')}: {before[0]['key']}"] if before else []
    name = escaped("; ".join([*causes, *([debt_added(files)] if files else [])]), False)
    return name if len(name) <= LOOK_CHARACTERS else name[:LOOK_CHARACTERS - 1] + "…"


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        report = json.loads(sys.stdin.buffer.read().decode("utf-8", "surrogateescape"))
    except ValueError:
        report = None
    findings = report.get("errors", []) if isinstance(report, dict) else []
    if argv == ["--count"]:
        print(len(findings))
        return 0
    if argv == ["--configuration"]:
        print(sum(str(finding.get("code", "")).startswith("E-CONFIG-") for finding in findings))
        return 0
    parts = (report.get("configuration") or {}).get("loosens", []) if isinstance(report, dict) else []
    grown = (report.get("debt_grown") or {}).get("files", []) if isinstance(report, dict) else []
    if argv == ["--look"]:
        name = look(parts, grown)
        print(name, end="\n" if name else "")
        return 0
    if parts:
        print(loosened_warning(parts))
    if grown and os.environ.get("GITHUB_EVENT_NAME") == "pull_request":
        print(debt_warning(grown))
    for finding in findings:
        print(annotation(finding))
    proposed = report.get("baseline_candidate") if isinstance(report, dict) else None
    if isinstance(proposed, str):
        print(f'::notice title=identity baseline::{proposed} can be the identity baseline: '
              f'[identity] baseline = "{proposed}"')
    for item in report.get("missing", []) if isinstance(report, dict) else []:
        print(missing_warning(item))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
