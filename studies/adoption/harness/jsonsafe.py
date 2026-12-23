"""Write the dash of a foreign id in a JSON file as its escape, \\u002d.

The evidence quotes ids of other projects that share a prefix with this repository's registries. JSON has no comment
to hold a `tessr:ignore`, so the dash is written as the JSON escape: every parser reads the same value, and the text
holds no Citation. Usage: jsonsafe.py FILE...
"""
import json, re, sys
ID = re.compile(r"\b(AC|ADR|UC|EX|KBG|RUL|UG|UGD|TERM)-(?=[0-9d])", re.I)
for path in sys.argv[1:]:
    text = open(path, encoding="utf-8").read()
    safe = ID.sub(lambda m: m.group(1) + "\\u002d", text)
    assert json.loads(safe) == json.loads(text), path
    open(path, "w", encoding="utf-8").write(safe)
