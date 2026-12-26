"""Generate `src/tessr/foundation/unicode15.py`: the Unicode 15.0.0 tables the slug function, the
markdown parser and the heading anchors of check's links arm carry.

The tables come from the Unicode Character Database files of version 15.0.0, never from the running
Python's `unicodedata` (Python 3.12 ships 15.0.0, 3.13 ships 15.1.0, 3.14 ships
16.0.0). Usage:

    mkdir ucd && cd ucd
    for f in UnicodeData.txt CaseFolding.txt CompositionExclusions.txt DerivedNormalizationProps.txt \
             SpecialCasing.txt; do
        curl -sSfO https://www.unicode.org/Public/15.0.0/ucd/$f
    done
    python3 tools/unicode15/generate.py --ucd ucd

Each input file is checked against its SHA-256 below before it is read, and the composition exclusions
derived from UnicodeData.txt and CompositionExclusions.txt are checked against the
Full_Composition_Exclusion property of DerivedNormalizationProps.txt: two producers of one fact.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

UCD_SHA256 = {
    "UnicodeData.txt": "806e9aed65037197f1ec85e12be6e8cd870fc5608b4de0fffd990f689f376a73",
    "CaseFolding.txt": "cdd49e55eae3bbf1f0a3f6580c974a0263cb86a6a08daa10fbf705b4808a56f7",
    "CompositionExclusions.txt": "3b019c0a33c3140cbc920c078f4f9af2680ba4f71869c8d4de5190667c70b6a3",
    "DerivedNormalizationProps.txt": "d5687a48c95c7d6e1ec59cb29c0f2e8b052018eb069a4371b7368d0561e12a29",
    "SpecialCasing.txt": "78b29c64b5840d25c11a9f31b665ee551b8a499eca6c70d770fcad7dd710f494",
}
ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "src" / "tessr" / "foundation" / "unicode15.py"
# The Unicode License v3 as https://www.unicode.org/license.txt published it on 2026-11-04, verbatim: the terms
# that https://www.unicode.org/terms_of_use.html, named by each UCD 15.0.0 file, sets on its Data Files. The file is
# one of the package's licence files, and the one source of the notice the output carries (AC-239).
UNICODE_NOTICE = (ROOT / "LICENSES" / "Unicode-3.0.txt").read_text("utf-8")
MAX_CODE_POINT = 0x10FFFF
LINE_WIDTH = 100

# note: the slug function, the markdown parser's delimiter rules and the residue gate need only these classes; every
# other value is `x`.
CATEGORY_CLASS = {
    "Mn": "n", "Mc": "c", "Me": "e", "Nd": "d", "Nl": "N", "No": "N",
    "Lu": "L", "Ll": "L", "Lt": "L", "Lm": "o", "Lo": "o",
    "Pc": "p", "Pd": "p", "Pe": "p", "Pf": "p", "Pi": "p", "Po": "p", "Ps": "p",
    "Sc": "p", "Sk": "p", "Sm": "p", "So": "p", "Zs": "z", "Zl": "s", "Zp": "s", "Cf": "f",
}


def read_checked(ucd: Path, name: str) -> list[str]:
    data = (ucd / name).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != UCD_SHA256[name]:
        raise SystemExit(f"{name}: SHA-256 {digest}, expected {UCD_SHA256[name]} (the Unicode 15.0.0 file)")
    return [line.split("#", 1)[0].strip() for line in data.decode("utf-8").splitlines()]


def parse_unicode_data(lines: list[str]):
    categories = ["x"] * (MAX_CODE_POINT + 1)
    combining: dict[int, int] = {}
    decomposition: dict[int, tuple[bool, tuple[int, ...]]] = {}
    lowercase: dict[int, tuple[int, ...]] = {}
    range_start: tuple[int, str] | None = None
    for line in lines:
        if not line:
            continue
        fields = line.split(";")
        code = int(fields[0], 16)
        name, category, ccc, decomp, lower = fields[1], fields[2], int(fields[3]), fields[5], fields[13]
        cls = CATEGORY_CLASS.get(category, "x")
        if name.endswith(", First>"):
            range_start = (code, cls)
            continue
        if name.endswith(", Last>"):
            assert range_start is not None and range_start[1] == cls, line
            for point in range(range_start[0], code + 1):
                categories[point] = cls
            range_start = None
            continue
        categories[code] = cls
        if ccc:
            combining[code] = ccc
        if lower:
            lowercase[code] = (int(lower, 16),)
        if decomp:
            parts = decomp.split()
            compat = parts[0].startswith("<")
            if compat:
                parts = parts[1:]
            decomposition[code] = (compat, tuple(int(part, 16) for part in parts))
    return categories, combining, decomposition, lowercase


def parse_special_lowercase(lines: list[str], simple: dict[int, tuple[int, ...]]) -> dict[int, tuple[int, ...]]:
    """The full lower-case mapping: UnicodeData's simple mapping, replaced by each unconditional row of
    SpecialCasing.txt (one with no condition list); a code point mapped to itself is left out."""
    lowercase = dict(simple)
    for line in lines:
        if not line:
            continue
        fields = [field.strip() for field in line.split(";")]
        if fields[4]:
            continue
        code = int(fields[0], 16)
        mapping = tuple(int(part, 16) for part in fields[1].split())
        if mapping == (code,):
            lowercase.pop(code, None)
        else:
            lowercase[code] = mapping
    return lowercase


def parse_case_folding(lines: list[str]) -> dict[int, tuple[int, ...]]:
    folding: dict[int, tuple[int, ...]] = {}
    for line in lines:
        if not line:
            continue
        code, status, mapping = (field.strip() for field in line.split(";")[:3])
        if status in ("C", "F"):
            folding[int(code, 16)] = tuple(int(part, 16) for part in mapping.split())
    return folding


def parse_code_point_list(lines: list[str], property_name: str | None) -> set[int]:
    points: set[int] = set()
    for line in lines:
        if not line:
            continue
        fields = [field.strip() for field in line.split(";")]
        if property_name is not None and (len(fields) < 2 or fields[1] != property_name):
            continue
        first, _, last = fields[0].partition("..")
        points.update(range(int(first, 16), int(last or first, 16) + 1))
    return points


def composition_pairs(combining, decomposition, explicit_exclusions: set[int], derived_exclusions: set[int]):
    excluded = set(explicit_exclusions)
    for code, (compat, parts) in decomposition.items():
        if compat:
            continue
        if len(parts) == 1 or combining.get(code, 0) != 0 or combining.get(parts[0], 0) != 0:
            excluded.add(code)
    canonical = {code for code, (compat, _) in decomposition.items() if not compat}
    if excluded != derived_exclusions & canonical:
        missing = sorted(derived_exclusions & canonical - excluded)
        extra = sorted(excluded - derived_exclusions)
        raise SystemExit(f"composition exclusions disagree with Full_Composition_Exclusion: "
                         f"missing {[hex(c) for c in missing]}, extra {[hex(c) for c in extra]}")
    return {parts: code for code, (compat, parts) in decomposition.items()
            if not compat and len(parts) == 2 and code not in excluded}


def category_ranges(categories: list[str]) -> tuple[list[int], str]:
    starts, codes = [], []
    for point, cls in enumerate(categories):
        if not codes or codes[-1] != cls:
            starts.append(point)
            codes.append(cls)
    return starts, "".join(codes)


def wrapped(items: list[str], indent: str = "    ") -> str:
    lines, current = [], indent
    for item in items:
        if len(current) + len(item) + 1 > LINE_WIDTH and current.strip():
            lines.append(current.rstrip())
            current = indent
        current += item + " "
    if current.strip():
        lines.append(current.rstrip())
    return "\n".join(lines)


def render(categories, combining, decomposition, folding, pairs, lowercase) -> str:
    starts, codes = category_ranges(categories)
    code_lines = [codes[index:index + 90] for index in range(0, len(codes), 90)]
    out = [
        "# The tables below are derived from the Unicode Character Database 15.0.0, data files of Unicode, Inc.",
        "# (https://www.unicode.org/Public/15.0.0/ucd/), under the Unicode License v3 (SPDX: Unicode-3.0),",
        "# whose copyright and permission notice follows.",
        "#",
        *(f"# {line}".rstrip() for line in UNICODE_NOTICE.splitlines()),
        "",
        '"""Unicode 15.0.0 tables for the slug function, the markdown parser and the heading anchors, generated',
        "by tools/unicode15/generate.py from the Unicode Character Database files of version 15.0.0 (SHA-256",
        "pinned there). Regenerate, never edit.",
        "",
        "CATEGORY_STARTS/CATEGORY_CODES: the general category as ranges, one class letter per range start:",
        "n Mn, c Mc, e Me, d Nd, N Nl or No, L a letter that has a case (Lu, Ll, Lt), o one that has none (Lm, Lo),",
        "p any punctuation (P*) or symbol (S*), z Zs, s Zl or Zp, f Cf, x anything else (unassigned included).",
        "COMBINING: canonical combining class, non-zero values only.",
        "DECOMPOSITION: code point -> (compatibility mapping?, mapped code points), one level deep.",
        "CASE_FOLDING: full case folding (status C and F), code point -> code points.",
        "COMPOSITION: canonical pair -> primary composite (Full_Composition_Exclusion removed).",
        "LOWERCASE: the full lower-case mapping (UnicodeData's simple mapping, SpecialCasing's unconditional rows),",
        'code point -> code points; a code point that maps to itself is left out."""',
        "",
        'UNIDATA_VERSION = "15.0.0"',
        "",
        "CATEGORY_STARTS = (",
        wrapped([f"{start}," for start in starts]),
        ")",
        "CATEGORY_CODES = (",
        "\n".join(f'    "{chunk}"' for chunk in code_lines),
        ")",
        "COMBINING = {",
        wrapped([f"{code}: {ccc}," for code, ccc in sorted(combining.items())]),
        "}",
        "DECOMPOSITION = {",
        wrapped([f"{code}: ({compat}, ({', '.join(map(str, parts))},))," for code, (compat, parts)
                 in sorted(decomposition.items())]),
        "}",
        "CASE_FOLDING = {",
        wrapped([f"{code}: ({', '.join(map(str, parts))},)," for code, parts in sorted(folding.items())]),
        "}",
        "COMPOSITION = {",
        wrapped([f"({first}, {second}): {code}," for (first, second), code in sorted(pairs.items())]),
        "}",
        "LOWERCASE = {",
        wrapped([f"{code}: ({', '.join(map(str, parts))},)," for code, parts in sorted(lowercase.items())]),
        "}",
        "",
    ]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ucd", type=Path, required=True, help="directory holding the five UCD 15.0.0 files")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    categories, combining, decomposition, simple = parse_unicode_data(read_checked(args.ucd, "UnicodeData.txt"))
    lowercase = parse_special_lowercase(read_checked(args.ucd, "SpecialCasing.txt"), simple)
    folding = parse_case_folding(read_checked(args.ucd, "CaseFolding.txt"))
    explicit = parse_code_point_list(read_checked(args.ucd, "CompositionExclusions.txt"), None)
    derived = parse_code_point_list(read_checked(args.ucd, "DerivedNormalizationProps.txt"),
                                    "Full_Composition_Exclusion")
    pairs = composition_pairs(combining, decomposition, explicit, derived)
    args.output.write_bytes(render(categories, combining, decomposition, folding, pairs, lowercase).encode("utf-8"))
    print(f"wrote {args.output}: {len(decomposition)} decompositions, {len(folding)} foldings, "
          f"{len(pairs)} compositions, {len(combining)} combining classes, {len(lowercase)} lower-case mappings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
