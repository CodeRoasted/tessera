"""The Action's annotations: `tessr check --json` on standard input, each finding printed as a GitHub
workflow command, `::error file=<path>,line=<line>,col=<col>,title=<code>::<message>`, `line` and `col` only when
the finding's location carries them, in check's order. A format only: it reads the report and changes no exit
code, so an empty or unreadable report prints nothing. When the report names a `baseline_candidate` (UGD-7.1), the
identity baseline notice follows the findings: `::notice title=identity baseline::<commit> can be the identity
baseline: [identity] baseline = "<commit>"`. Each entry of its `missing`, a Registry whose Ledger may be missing (ADR-2.2),
follows as a `::warning`. With `--count`, it prints the number of findings instead
(ignored ones are not findings), which the judge step's `on-findings: report` line names; with
`--configuration`, the number of them that are a configuration `check` cannot read (an `E-CONFIG-*` code), which
fails the job under either `on-findings`."""

from __future__ import annotations

import json
import re
import sys
import unicodedata

LOCATION = re.compile(r"(.+?):([0-9]+)(?::([0-9]+))?", re.DOTALL)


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


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(errors="backslashreplace")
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
