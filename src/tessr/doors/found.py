"""The text `tessr find` prints (ADR-36.2.5, ADR-36.2.6): a plan's declarations, the rows of the stages, then each hit
on a line of its place, Address, kind, depth, state, field values, path and lines (the path alone where its source
names no line), with its text under it."""

from __future__ import annotations

from typing import Any, Callable

from .. import quantity
from ..foundation import wire
from ..foundation.errors import as_written, visible

TABLE = "table"
_EXTRAS = (("untitled", "untitled"), ("not_written", "not written"), ("off_shape", "off shape"))


def _form(form: dict[str, Any]) -> str:
    return str(form.get("form")) if form.get("form") != "label" else f'{form.get("on")} {form.get("shape")} "{form.get("syntax")}"'


def _field(rule: dict[str, Any]) -> str:
    said = f"{rule['name']} ({rule['value']}"
    if rule["values"]:
        said += f": {', '.join(rule['values'])}"
    if rule["cites"]:
        said += f", cites {', '.join(rule['cites'])}"
    return said + ("" if rule.get("required") else ", optional") + ")"


def declared_lines(row: dict[str, Any]) -> list[str]:
    """What the Registry of `row`, a row of `kinds`, declares, one line a stage, each ending with the filters that
    read it; a Registry of table rows has no part below an Entry, and so no filter of the Document form. What a knowledge base
    file, which a stranger writes, leaves out of them is `None`."""
    declared = row["declared"]
    rows = declared["rows"] or {}
    table = rows.get("on") == TABLE
    if declared.get("file_name") is not None:
        form = declared["file_name"]
    elif table:
        form = f"table column \"{rows.get('column')}\""
    else:
        form = f"heading level {rows.get('level')} \"{rows.get('syntax')}\""
    if table:
        document = "a row is one node"
    else:
        forms = ", ".join(_form(form) for form in row.get("forms") or () if form.get("form") != "id")
        sections = ", ".join(" ".join(part for part in (rule["label"], rule["title"]) if part is not None)
                             for rule in declared["sections"])
        document = (f"{forms}; " if forms else "") + (f"sections: {sections}" if sections else "no section declared") \
            + f" ({declared['headings']})  ->  --section, --heading, --depth, --kind"
    fields = "; ".join(_field(rule) for rule in declared["fields"]) or "no field declared"
    return ["declared:",
            f"  1 Registry form   {form}  ->  --n, --title",
            f"  2 Document form   {document}",
            f"  3 Entry shape     {fields}; Ledger: {', '.join(wire.FIND_LEDGER_NAMES)}  ->  --where",
            "  4 content         words, or --regex"]


def head_line(row: dict[str, Any]) -> str:
    return f'{row["registry"]} {row["prefix"]} "{row["title"]}" · {row.get("lifetime")} · {row["storage"]} {row.get("path")}'


def _counts(counted: dict[str, int]) -> str:
    return ", ".join(f"{name} {count}" for name, count in sorted(counted.items()))


def _extra(row: dict[str, Any]) -> str:
    """What a stage's row counts beyond the three columns: the entries by state, the untitled entries, the parts that
    do not write a field and those off its kind, or the passages that hold any word and each word's count."""
    said = [f"by state: {_counts(row['by_state'])}"] if "by_state" in row else []
    said += [f"{words} {row[name]}" for name, words in _EXTRAS if name in row]
    if "any_word" in row:
        said.append(f"any word {row['any_word']}; " + _counts(row["per_word"]))
    return ", ".join(said)


def stage_lines(stages: list[dict[str, Any]]) -> list[str]:
    """The rows of the stages as a table, its filter column as wide as its longest filter."""
    width = max(len("filter"), *(len(row["filter"]) for row in stages))
    lines = [f"stage {'filter'.ljust(width)}  entries    parts passages"]
    for row in stages:
        extra = _extra(row)
        lines.append(f"{row['stage']:<5} {row['filter'].ljust(width)}  {row['entries']:>7}  {row['parts']:>7} "
                     f"{row['passages']:>8}" + (f"  {extra}" if extra else ""))
    return lines


def _hit_lines(hit: dict[str, Any]) -> list[str]:
    said = [hit["address"], hit["kind"], f"depth {hit['depth']}", hit["state"]]
    if hit["superseded_by"] is not None:
        said.append(f"superseded by {hit['superseded_by']}")
    for name, field in hit["fields"].items():
        value = "not written" if field["value"] is None else field["value"]
        said.append(f"{name}: {value}" + (" (off shape)" if field["off_shape"] else ""))
    said.append(hit["path"] if hit["lines"] is None else f"{hit['path']}:{hit['lines'][0]}-{hit['lines'][1]}")
    lines = [f"{hit['n']}  " + " · ".join(said)]
    if hit["text"]:
        lines += [f"    {visible(line)}" if line else "" for line in as_written(hit["text"]).replace("\r\n", "\n").split("\n")]
        lines += ["    […]"] if hit["cut"] else []
    return lines


def _cut_line(record: dict[str, Any], next_line: Callable[[str], str]) -> list[str]:
    if "cap" in record:
        return [f"{quantity(record['left_out'], 'passage', 'passages')} left out: an entry enters at most 3 in rank "
                "order", next_line(record["next"])]
    first = record["offset"] + 1 if record["returned"] else record["offset"]
    said = f"hits {first} to {record['offset'] + record['returned']} of {record['total']}"
    return [said if record["next_offset"] is None else f"{said}; --offset {record['next_offset']} reads on"]


def find_text(payload: dict[str, Any], next_line: Callable[[str], str], stamp: str | None) -> str:
    """The answer of `tessr find` as text: under `--plan` the Registry's line and its declarations, or with no
    Registry every Registry's with its count of entries, then a query's rows when it has words; the rows of the
    stages; each hit and its text; each cut; the stamp, if any; then the `next:` line where the answer gives one."""
    if "registries" in payload:
        lines = []
        for row in payload["registries"]:
            lines += [f"{head_line(row)} · {quantity(row['entries'], 'entry', 'entries')}", *declared_lines(row)]
        return "\n".join([*lines, *(stage_lines(payload["stages"]) if "stages" in payload else ()), *([stamp] if stamp else ())])
    lines = [head_line(payload["kind"]), *declared_lines(payload["kind"])] if "declared" in payload else []
    lines += stage_lines(payload["stages"])
    for hit in payload.get("hits", ()):
        lines += _hit_lines(hit)
    for record in payload["bounds"]["truncated"] if "bounds" in payload else ():
        lines += _cut_line(record, next_line)
    lines += [stamp] if stamp else []
    if payload.get("next") is not None:
        lines.append(next_line(payload["next"]))
    return "\n".join(lines)
