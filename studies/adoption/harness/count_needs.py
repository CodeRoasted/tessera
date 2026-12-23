#!/usr/bin/env python3
"""Count the needs of the thirty adoption trials. Reads trials/*/result.json and the judge's files; writes nothing.

    python3 -I harness/count_needs.py            every table of needs.md

No trial's result is edited. Where a trial's figure is read under another definition, the change stands in a table below,
with its reason. Every table is checked against the result it changes: the script stops when they no longer agree.
"""
import collections
import csv
import gzip
import itertools
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
R = {}
for path in sorted(ROOT.glob("trials/*/result.json")):
    result = json.loads(path.read_text())
    R[result["id"]] = result
assert len(R) == 30, len(R)


def title(text):
    print(f"\n## {text}")


def need(condition, message):
    if not condition:
        sys.exit(f"count_needs: a table no longer agrees with the trials: {message}")


# ---------------------------------------------------------------------------------------------------------------------
# 1. Findings
# ---------------------------------------------------------------------------------------------------------------------
# Findings of a configuration other than the one the harness ran. Kept apart, as jenkins-jep and peps already do.
FINDINGS_APART = {
    "gesetze": "its 210 come from config/all-acts, tried by hand; the configuration of the replay gives 0",
}
# (project, from, to, count, reason). "case" is the class apart: the anchor differs from an existing one by letter case.
MOVES = [
    ("cosmos-sdk", "true", "case", 3, "#Validation twice, #Store-branching: recomputed from the clone"),
    ("ember-rfcs", "undecided", "case", 44, "the trial's rule B, recomputed"),
    ("go-proposals", "false", "case", 13, "13 of the 17 Gitiles anchors differ by case only, recomputed; the judge saw 3"),
    ("k8s-keps", "undecided", "case", 9, "the trial's rule; 7 recomputed, 2 read by hand"),
    ("ms-terminal", "undecided", "case", 13, "the trial's rule, recomputed"),
    ("rust-rfcs", "true", "case", 80, "the trial's rule B, recomputed; one more case-only anchor stays noise (unused definition)"),
    ("ss14-docs", "true", "case", 4, "recomputed"),
    ("swift-evolution", "undecided", "case", 8, "the trial's rule B; 7 recomputed, 1 read by hand"),
    ("rust-rfcs", "true", "false", 5, "judge 273: the heading states { #id }, which the project's mdBook honours; the same holds 5 times in 0048"),
    ("go-proposals", "true", "false", 2, "judge 57: the heading states {#fixes}, which Gitiles honours; two links use it"),
    ("nist-oscal", "noise", "false", 1, "judge 176: a folder the build writes, and the sentence says so; same class as ruff's 91"),
]
# Judge's verdicts not followed: 250 rhel9-cis (judged at the tip; the finding is of a replayed commit, and the project
# repaired it), 72 go-proposals (a link to XXX: noise, as the same thing is in k8s-keps, which the judge did not see).
JUDGE_NOT_FOLLOWED = {"250", "72"}

# (project, start of the trial's cause) -> group. Groups name what makes the finding false.
ROOTLINK, SITEFORM, BUILT, ELSEWHERE = "path from the site's root", "link syntax of the site", "page or file the build writes, copies or renames", "right at another address than the file's own"
ANCHOR, FOLDER, NODOC, PLACE = "anchor made by another rule than GitHub's", "number held in a folder the registry cannot hold", "number with no document here, rightly", "placeholder or test data"
FALSE = {
    "cosmos-sdk": [("link to a file the site build", BUILT)],
    "ember-rfcs": [("placeholder", PLACE), ("link right on the site", ELSEWHERE)],
    "go-proposals": [("a source file", BUILT), ("Gitiles anchors", ANCHOR)],
    "hugo-docs": [("path from the site", ROOTLINK), ("glossary link", SITEFORM), ("definition-list", ANCHOR), ("shortcode", SITEFORM),
                  ("anchor from or to", ANCHOR), ("relative page path", BUILT), ("explicit heading id", ANCHOR)],
    "jabref": [("the alternative text", ANCHOR)],
    "k8s-keps": [("the cited document stands", FOLDER), ("the document's own number", FOLDER), ("an issue or open", NODOC),
                 ("a KEP of another", NODOC), ("placeholder", PLACE)],
    "ms-terminal": [("GitHub prefixes", ANCHOR), ("a text a bot", ELSEWHERE)],
    "nist-oscal": [("the build copies", BUILT), ("GitHub path", ELSEWHERE)],
    "prom-runbooks": [("a root-relative", ROOTLINK)],
    "rgaa": [("the layout rewrites", SITEFORM), ("site URL", ROOTLINK)],
    "ruff": [("link to a page the build", BUILT), ("placeholder", PLACE), ("heading id by attr_list", ANCHOR), ("HTML at the end", ANCHOR)],
    "rust-rfcs": [("link right in the Cargo", ELSEWHERE), ("citation of a pull", NODOC), ("placeholder", PLACE)],
    "slips": [("placeholder id in test", PLACE), ("placeholder id in prose", PLACE), ("number reserved", NODOC)],
    "ss14-docs": [("link to a page of the built", ROOTLINK)],
    "swift-evolution": [("placeholder", PLACE)],
    "who-immz": [("page.html", BUILT), ("the fragment is appended", ANCHOR), ("a package", BUILT), ("artifacts.html", BUILT)],
}
# What the moves of MOVES do to the groups.
FALSE_MOVES = {("go-proposals", ANCHOR): -13 + 2, ("rust-rfcs", ANCHOR): 5, ("nist-oscal", BUILT): 1}

CLASSES = ["true", "false", "noise", "case", "undecided"]
F = {}
for pid, r in R.items():
    if pid in FINDINGS_APART:
        F[pid] = collections.Counter()
        continue
    F[pid] = collections.Counter({c: r["findings"].get(c, 0) for c in CLASSES})
    need(sum(F[pid].values()) == r["findings"]["total"], f"{pid}: classes against total")
for pid, src, dst, n, _ in MOVES:
    need(F[pid][src] >= n, f"{pid}: {src} -> {dst}")
    F[pid][src] -= n
    F[pid][dst] += n

groups = collections.defaultdict(collections.Counter)
for pid, rules in FALSE.items():
    left = [c for c in R[pid]["false_causes"] if not c["cause"].startswith("variant")]
    for start, group in rules:
        hit = [c for c in left if c["cause"].startswith(start)]
        need(len(hit) == 1, f"{pid}: false cause '{start}'")
        groups[group][pid] += hit[0]["count"]
        left.remove(hit[0])
    need(not left, f"{pid}: false cause without a group: {left}")
for (pid, group), n in FALSE_MOVES.items():
    groups[group][pid] += n


def findings():
    title("Findings, configuration of the harness, after the moves")
    print("| project | " + " | ".join(CLASSES) + " | total |")
    tot = collections.Counter()
    for pid, c in F.items():
        tot += c
        if sum(c.values()):
            print(f"| {pid} | " + " | ".join(str(c[k]) for k in CLASSES) + f" | {sum(c.values())} |")
    print("| all | " + " | ".join(str(tot[k]) for k in CLASSES) + f" | {sum(tot.values())} |")
    wo = tot - F["hugo-docs"]
    print("| all but hugo-docs | " + " | ".join(str(wo[k]) for k in CLASSES) + f" | {sum(wo.values())} |")
    raw = collections.Counter()
    for pid, r in R.items():
        raw += collections.Counter({k: r["findings"].get(k, 0) for k in CLASSES[:3] + ["undecided"]})
    print("as the trials wrote them:", dict(raw), "total", sum(raw.values()), "| apart:", FINDINGS_APART)
    print("projects with no finding:", [p for p in F if not sum(F[p].values())])
    print("projects with a false one:", sum(1 for p in F if F[p]["false"]), "| with a true one:", sum(1 for p in F if F[p]["true"]),
          "| case-only:", sum(1 for p in F if F[p]["case"]))
    title("False findings by cause")
    total = sum(sum(g.values()) for g in groups.values())
    need(total == tot["false"], f"false by cause {total}, by project {tot['false']}")
    rest = total - F["hugo-docs"]["false"]
    for group, c in sorted(groups.items(), key=lambda x: -sum(x[1].values())):
        n, m = sum(c.values()), sum(c.values()) - c["hugo-docs"]
        print(f"| {group} | {n} | {100 * n / total:.1f} % | without hugo-docs {m} | {100 * m / rest:.1f} % | {dict(c)} |")
    print("all", total, "without hugo-docs", rest)


def judge():
    title("The judge against the trials")

    def rows(name):
        with gzip.open(ROOT / "judge" / name, "rt") as handle:
            return list(csv.DictReader(handle))

    key = {k["id"]: k for k in rows("KEY.csv.gz")}
    for name in ("verdict-A.csv.gz", "verdict-B.csv.gz"):
        v = rows(name)
        bad = [x for x in v if x["class"] != key[x["id"]]["class"]]
        case = [x for x in bad if "case" in x["reason"].lower() and "letter case" in x["reason"] or "case-only" in x["reason"]]
        print(f"{name}: {len(v)} judged, {len(v) - len(bad)} agree, {len(case)} differ by letter case only and are called "
              f"{sorted({x['class'] for x in case})}, others: "
              f"{[(x['id'], x['project'], key[x['id']]['class'], x['class']) for x in bad if x not in case]}")
    print("not followed:", sorted(JUDGE_NOT_FOLLOWED))


# ---------------------------------------------------------------------------------------------------------------------
# 2. Enter at every question
# ---------------------------------------------------------------------------------------------------------------------
# `right_by_enter` is true both for a good registry and for a rightly empty end, and false both for a harmless nothing and
# for a bad state. Outcomes read again in each report:
ENTER = {
    "right registry": ["govuk-aws", "slips"],
    "nothing, rightly": ["comply-soc2", "future-standards", "hugo-docs", "nist-oscal", "prom-runbooks", "rhel9-cis", "ruff", "who-immz", "ss14-docs"],
    "nothing, though there are numbered documents": ["asvs", "cosmos-sdk", "ember-rfcs", "k8s-keps", "mastg", "moj-modplatform", "ms-terminal", "rgaa",
                                                     "rust-rfcs", "stylecop", "swift-evolution", "wstg"],
    "the commit init asks for is refused by init's own hook": ["jabref"],
    "a useless empty registry": ["jenkins-jep", "multicodec", "peps", "riscv-isa"],
    "a bad state": ["gesetze", "go-proposals"],
}


def enter():
    title("Enter at every question")
    need(sorted(sum(ENTER.values(), [])) == sorted(R), "ENTER")
    good = set(ENTER["right registry"] + ENTER["nothing, rightly"])
    need(good == {p for p in R if R[p]["init"]["right_by_enter"]}, "ENTER against right_by_enter")
    for k, v in ENTER.items():
        print(f"| {k} | {len(v)} | {', '.join(v)} |")


# ---------------------------------------------------------------------------------------------------------------------
# 3. Citations
# ---------------------------------------------------------------------------------------------------------------------
# One entry for each `citations` row of the trial, in its order: a category, or a list [(category, occurrences, read)] that
# splits the row. Categories that start with "-" are kept apart: they are no citation of one document by another in prose.
#   -gen generated or converted data    -data hand-written data and code    -def a definition or a document's own metadata
#   -self a link inside one page        -foreign documents of other bodies  -other images, includes, functions
CITES = {
    "asvs": [[("dashed", 2, 0), ("-data", 956, 0)], "name", "dotted", "dotted", "url"],                 # 956 in mapping files
    "comply-soc2": [[("dotted", 79, 0), ("-gen", 90, 0)], "-def", "name", [("file", 2, 0), ("-gen", 140, 0)]],  # two copies; one generated Go file
    "cosmos-sdk": ["space", "rel", "dash", "url", "site", "url", "nosep"],
    "ember-rfcs": ["hash", "space", "nosep", "dash", "hash", "issue", "issue", "url", "url", "rel"],     # row 5: lower case
    "future-standards": ["rel", "-self", "rel", "url", "url", "site"],
    "gesetze": ["-gen", "-gen", "-other"],                                                              # texts made by a script from the official source
    "go-proposals": ["dash", "rel", "url", "url", "issue", "issue", "issue", "issue", "hash", "issue"],
    "govuk-aws": ["rel", "rel", "url", "space", "space"],
    "hugo-docs": ["site", "site", "role", "-self", "role"],
    "jabref": ["dash", "space", "rel", "url", "url", "name"],
    "jenkins-jep": ["dash", "space", "rel", "url"],
    "k8s-keps": ["dash", "space", "hash", "url", "issue", "issue", "url", "site", "rel", "-def"],
    "mastg": ["dashed", "dashed", "dashed", "dashed", "-foreign", "-foreign"],
    "moj-modplatform": ["rel", "url", "space", "dash"],
    "ms-terminal": ["dash", "rel", "url", "issue", "issue", "issue"],
    "multicodec": ["-def", "rel", "-foreign", "-foreign"],
    "nist-oscal": [[("-data", 6447, 0), ("-gen", 16795, 0)], [("-data", 3977, 0), ("-gen", 10383, 0)], "-gen", "-gen",
                   [("-data", 621, 0), ("-gen", 2484, 0)], [("-data", 2087, 0), ("-gen", 3478, 0)], [("-data", 4417, 0), ("-gen", 21973, 0)]],
    "peps": ["role", "role", "space", "dash", "-def", "url", "file", "file"],
    "prom-runbooks": ["role", [("name", 20, 0), ("-def", 108, 0)], "site"],                             # 108 pages name themselves
    "rgaa": ["dotted", "role"],
    "rhel9-cis": ["-data", "-data", "-data", "dotted", "-data"],
    "riscv-isa": ["role", "role", "role", "-other", "rel", "rel"],
    "ruff": ["nosep", "-data", "-gen", "site", "url", "issue"],                                         # row 3: mostly test snapshots, an upper bound
    "rust-rfcs": ["space", "hash", "nosep", "dash", "hash", "issue", "issue", "url", "url", "rel"],      # row 5: lower case
    "slips": ["dash", "space", "url", "rel", "file"],
    "ss14-docs": ["rel", "rel", "site", "url", "-self", "issue", "site", "url", "site"],
    "stylecop": ["nosep", "nosep", "rel", "file", "-data"],
    "swift-evolution": ["dash", "space", "hash", "dash", "rel", "url", "url", "issue", "url"],            # row 3: lower case; row 8: forum thread
    "who-immz": ["-gen"] * 8,                                                                           # files a script writes from spreadsheets
    "wstg": ["rel", [("dashed", 63, 45), ("-gen", 270, 0)], "dashed"],                                  # 270 in generated checklists
}
NAMES = {
    "dash": "id with a dash, `RFC-1`", "space": "id with a space, `RFC 1`", "hash": "`RFC #1`, or lower case `rfc-1`",
    "nosep": "no separator, `SA1000`", "dotted": "several parts, `6.2.1`", "dashed": "a dash or an edition inside the prefix, `WSTG-INFO-02`",
    "url": "URL of the document", "issue": "issue, pull request or thread, by URL or `#n`", "rel": "relative link to the file",
    "site": "site path or extensionless link", "role": "role, macro or shortcode, `:pep:`", "name": "by its name or title", "file": "file name in code or CI",
    "-gen": "apart: generated data", "-data": "apart: hand-written data and code", "-def": "apart: definitions and own metadata",
    "-self": "apart: links inside one page", "-foreign": "apart: documents of other bodies", "-other": "apart: images, includes",
}
C = {}
for pid, rows in CITES.items():
    have = R[pid]["citations"]
    need(len(rows) == len(have), f"{pid}: {len(rows)} categories for {len(have)} forms")
    C[pid] = collections.defaultdict(lambda: [0, 0])
    for row, h in zip(rows, have):
        parts = row if isinstance(row, list) else [(row, h["occurrences"], h["read"])]
        need(sum(p[1] for p in parts) == h["occurrences"] and sum(p[2] for p in parts) == h["read"], f"{pid}: split of {h['form']}")
        for cat, n, read in parts:
            C[pid][cat][0] += n
            C[pid][cat][1] += read


def citations():
    title("Citations by form (occurrences; one place can count under two forms)")
    prose = [0, 0]
    for cat, name in NAMES.items():
        ps = {p: c[cat] for p, c in C.items() if c.get(cat, [0, 0])[0]}
        n, read = sum(v[0] for v in ps.values()), sum(v[1] for v in ps.values())
        if cat[0] != "-":
            prose[0] += n
            prose[1] += read
        top = sorted(ps.items(), key=lambda x: -x[1][0])[:4]
        print(f"| {name} | {len(ps)} | {n} | {read} | {', '.join(f'{p} {v[0]}' for p, v in top)} |")
    print("prose in all", prose, f"{100 * prose[1] / prose[0]:.1f} %")
    big = {"stylecop", "hugo-docs", "peps", "ruff"}
    n, read = (sum(v[i] for p, c in C.items() if p not in big for k, v in c.items() if k[0] != "-") for i in (0, 1))
    print("without", sorted(big), n, read, f"{100 * read / n:.1f} %")


# ---------------------------------------------------------------------------------------------------------------------
# 4. Replay
# ---------------------------------------------------------------------------------------------------------------------
# The trials disagree on one refusal: a new document, complete and rightly numbered, that nobody registered. jabref, mastg,
# slips, stylecop and wstg call it right; ember, go, rust, swift and prom call it wrong. It is one thing, so one class.
#   (real defect, new document not registered, a move not recorded, wrong, effect of the replay)
REFUSED = {
    "ember-rfcs": (0, 2, 0, 0, 0), "future-standards": (1, 0, 0, 0, 0), "go-proposals": (0, 2, 0, 0, 0), "hugo-docs": (0, 0, 0, 8, 0),
    "jabref": (0, 3, 0, 0, 0), "mastg": (0, 1, 0, 0, 0), "ms-terminal": (1, 0, 0, 0, 0), "prom-runbooks": (0, 10, 0, 0, 0),
    "rgaa": (0, 0, 0, 7, 0), "rhel9-cis": (1, 0, 0, 0, 0), "rust-rfcs": (0, 3, 0, 0, 0), "slips": (0, 1, 0, 0, 0),
    "ss14-docs": (2, 0, 0, 0, 0), "stylecop": (0, 4, 0, 0, 0), "swift-evolution": (0, 6, 0, 0, 0), "wstg": (0, 4, 2, 3, 15),
}
# New documents with a number of their own that entered in the replayed window. `new_documents` mixes them with named files
# (gesetze 48, prom 72), translations (stylecop 16 for 4 rules) and unnumbered specs (ms-terminal 1).
NEW_NUMBERED = {"ember-rfcs": 2, "go-proposals": 2, "jabref": 3, "mastg": 10, "peps": 1, "rust-rfcs": 3, "slips": 1, "stylecop": 4, "swift-evolution": 6, "wstg": 4}


def replay():
    title("Replay")
    keys = ["commits", "replayed", "passed", "refused", "refused_rightly", "refused_wrongly", "not_judged"]
    tot = {k: sum(r["replay"][k] for r in R.values()) for k in keys}
    print(tot, "refused for older findings only:", tot["replayed"] - tot["passed"] - tot["refused"])
    for pid, parts in REFUSED.items():
        need(sum(parts) == R[pid]["replay"]["refused"], f"{pid}: refused")
    need(sum(map(sum, REFUSED.values())) == tot["refused"], "refused in all")
    names = ["real defect", "new document not registered", "a move not recorded", "wrong", "effect of the replay"]
    for i, name in enumerate(names):
        print(f"| {name} | {sum(p[i] for p in REFUSED.values())} | { {k: v[i] for k, v in REFUSED.items() if v[i]} } |")
    print("numbered documents that entered:", sum(NEW_NUMBERED.values()), "in", len(NEW_NUMBERED), "projects")
    print("projects with no refusal:", sum(1 for r in R.values() if not r["replay"]["refused"]))


# ---------------------------------------------------------------------------------------------------------------------
# 5. Needs
# ---------------------------------------------------------------------------------------------------------------------
# code of the trials -> need. A code absent here is dropped or handled below.
MERGE = {
    "outside-number": "number", "other:number-blocks": "number", "other:history-counter": "history", "other:reused-number": "history",
    "several-folders": "folders", "other:one-template": "shapes", "other:number-twice": "shapes", "other:two-prefixes-one-folder": "shapes",
    "own-row-number": "rows", "other:file-and-rows": "rows", "other-format": "format", "fork-contributor": "contributor", "first-minutes": "minutes",
    "false-alarm": "site rules", "other:site-root": "site rules", "other:built-copy": "site rules", "other:renderer": "site rules",
    "other:site-anchor": "site rules", "house-form": "house form", "copies": "copies", "other:renumbering": "renumbering",
    "other:renumbered": "renumbering", "no-fit": "say no", "named": "names", "other:link-check-alone": "links alone",
    "other:registry-required": "links alone", "other:title-number": "stated number", "other:own-metadata": "stated number",
    "other:no-title": "no title", "other:byte-order-mark": "no title", "other:draft-number": "draft name", "other:reserved": "absent number",
    "other:foreign-id": "foreign id", "other:vendored": "vendored", "existing-duplicate": "duplicate",
}
# Added from the reports, where the text shows a need the json leaves out; taken away, where the evidence is of something else.
ADD = {
    "links alone": (["future-standards", "hugo-docs", "multicodec", "peps", "ruff"], "each report asks whether links can be checked with no registry, and is refused"),
    "history": (["wstg"], "mints 100 for 12 and 28 for 26 in 2 of 13 registries"),
    "foreign id": (["cosmos-sdk", "jenkins-jep", "k8s-keps"], "RFC-6902 of the IETF 6 times; JEP 290 of Java; 10 KEPs of other repositories"),
    "absent number": (["ember-rfcs", "k8s-keps", "rust-rfcs"], "open or closed proposals with no file: 15 numbers, 47 findings, 2 findings"),
    "draft name": (["mastg"], "MASTG-BEST-0x01 is refused"),
    "vendored": (["ms-terminal", "ruff"], "2 and 4 findings in vendored files"),
    "parts": (["asvs", "rgaa"], "6.2.1 and 10.4 are one number"),
    "dashed prefix": (["asvs", "mastg", "wstg"], "v5.0.0-1.2.5, MASTG-BEST-0005, WSTG-INFO-02"),
}
TAKE = {
    "number": (["comply-soc2", "gesetze", "multicodec", "nist-oscal", "rhel9-cis", "ruff", "who-immz"],
               "another body numbers things tessr cannot hold: no mint is at stake"),
    "folders": (["rgaa", "rhel9-cis"], "rgaa is a number of two parts (need 'parts'); rhel9-cis holds no document"),
    "site rules": (["gesetze", "k8s-keps", "slips", "swift-evolution"], "their false findings are labels, folders and placeholders, no link of a site"),
}
# Documents one need alone keeps out. The trials gave one document to several needs, or counted documents they did adopt.
ALONE = {
    "folders": {"k8s-keps": 544, "mastg": 771, "ms-terminal": 1}, "format": {"jenkins-jep": 67, "peps": 749},
    "copies": {"stylecop": 633}, "shapes": {"ms-terminal": 29, "stylecop": 4}, "parts": {"rgaa": 92}, "duplicate": {"ember-rfcs": 6, "go-proposals": 2,
    "cosmos-sdk": 2, "ms-terminal": 1, "rust-rfcs": 1, "swift-evolution": 1}, "zero": {"jabref": 1},
}
ALONE_NOTE = {
    "0, not 345": "asvs: a requirement needs both its row and its number of three parts",
    "0, not 1505 three times": "slips: own number, one file in two roles, one double row, all three",
    "0, not 670 three times": "multicodec: format, hexadecimal and row, all three",
    "0, not 159": "mastg DEMO: two numbers in the name and several folders, both",
    "0, not 60, 45, 683, 52": "first-minutes: a question answered `declare` lifts it; the documents were adopted",
    "0, not 6636, 36, 9, 987, 505, 1196, 4256, 86": "named, no-fit and reused-number: adopted all the same, or nothing to adopt",
}


def needs():
    title("Needs after merging: projects")
    N = collections.defaultdict(set)
    dropped = collections.Counter()
    for pid, r in R.items():
        for n in r["needs"]:
            if n["code"] in MERGE:
                N[MERGE[n["code"]]].add(pid)
            elif n["code"] != "citation-form":
                dropped[n["code"]] += 1
    for k, (ps, _) in ADD.items():
        need(not N[k] & set(ps), f"ADD {k}")
        N[k] |= set(ps)
    for k, (ps, _) in TAKE.items():
        need(set(ps) <= N[k], f"TAKE {k}: {set(ps) - N[k]}")
        N[k] -= set(ps)
    for k, ps in sorted(N.items(), key=lambda x: -len(x[1])):
        print(f"| {k} | {len(ps)} | alone keeps out {sum(ALONE.get(k, {}).values())} | {', '.join(sorted(ps))} |")
    print("codes left on their own:", dict(dropped))
    raw = collections.Counter(n["code"] for r in R.values() for n in r["needs"])
    print("codes as the trials wrote them:", dict(raw.most_common()))


# ---------------------------------------------------------------------------------------------------------------------
# 6. Simulation
# ---------------------------------------------------------------------------------------------------------------------
LABEL = {
    "N": "a document can take the number it is given", "L": "the address of a document, issue or pull request cites it",
    "S": "space or no separator (ruled, not built)", "Q": "`RFC #1` and lower case", "D": "a dash or an edition inside the prefix",
    "P": "a number of several parts", "R": "role and shortcode", "F": "one numbering over several folders", "T": "several name shapes in one folder",
    "W": "a row keeps the number it states", "X": "reStructuredText and AsciiDoc", "G": "a project may renumber", "I": "init's own draft lands",
    "K": "contributors without push rights", "H": "house form", "O": "one file is a document and a table, with one known double row",
}
NEVER = {
    "comply-soc2": "criteria are YAML keys of the AICPA; policies have names", "future-standards": "nine guides known by name",
    "gesetze": "texts generated from an official source; nobody writes an id", "hugo-docs": "pages known by path",
    "multicodec": "hexadecimal codes in a CSV file every implementation reads", "nist-oscal": "controls are elements of XML files",
    "prom-runbooks": "keyed by the alert's name", "rhel9-cis": "Ansible tasks numbered by a benchmark that renumbers",
    "riscv-isa": "a book of named rules; only a side table of 55 rows is numbered (its need is W)", "ruff": "rows of Rust code; numbers are being given up",
    "ss14-docs": "proposals known by name", "who-immz": "generated FSH files, named by process and antigen",
}
UNLOCK = {"url": "L", "issue": "L", "space": "S", "nosep": "S", "hash": "Q", "dashed": "D", "dotted": "P", "role": "R"}
# held: share of the trial's `documents` that can be adopted, for a set of needs met.
HELD = {
    "asvs": lambda m: 1.0 if {"W", "P"} <= m else 0.0, "jenkins-jep": lambda m: float("X" in m), "peps": lambda m: float("X" in m),
    "k8s-keps": lambda m: (681 if "F" in m else 139) / 683, "mastg": lambda m: (75 + 771 * ("F" in m) + 159 * ({"F", "T"} <= m)) / 1005,
    "ms-terminal": lambda m: (19 + 29 * ("T" in m) + ("F" in m)) / 52, "rgaa": lambda m: 1.0 if "P" in m else 14 / 106,
}
# read: base and gains where the plain forms would mislead.
READ = {
    "asvs": (986, 0, {"D": 958, "P": 9, "L": 1}),              # the mapping files are data, but people do rely on these ids
    "go-proposals": (53, 7, {"L": 46}),                       # places that name a design; most issue numbers name none
    "ms-terminal": (184, 5, {"L": 179}),                      # the same
    "jenkins-jep": (411, 0, {"X": 258, "L": 70, "S": 5}),     # JEP-N, read in the renamed copy
    "k8s-keps": (2650, 370, {"F": 841, "S": 58, "Q": 24, "L": 910}),  # 841 of the reads are refused until the folders are joined
}
MINT_WRONG = {"asvs", "ember-rfcs", "go-proposals", "jenkins-jep", "k8s-keps", "ms-terminal", "peps", "rust-rfcs", "slips", "stylecop"}
EXTRA_USABLE = {"mastg": {"D"}, "wstg": {"D", "G"}}           # its own ids cannot be declared; it renumbers before each release
EXTRA_GOOD = {"asvs": {"G"}, "jabref": {"I", "K", "H"}, "slips": {"W", "O"}}  # the reasons their reports give; slips: 16 of 31 commits add a coin type
USABLE_HELD, USABLE_READ, GOOD_HELD, GOOD_READ = 0.80, 0.40, 0.90, 0.55


def read_share(pid, met):
    if pid in READ:
        total, base, gains = READ[pid]
    else:
        prose = {k: v for k, v in C[pid].items() if k[0] != "-"}
        total, base = sum(v[0] for v in prose.values()), sum(v[1] for v in prose.values())
        gains = collections.Counter()
        for cat, (n, read) in prose.items():
            if cat in UNLOCK:
                gains[UNLOCK[cat]] += n - read
    return (base + sum(n for k, n in gains.items() if k in met)) / total


def fit(pid, met, strict=False):
    met = set(met)
    if pid in NEVER:
        return "never"
    held = HELD.get(pid, lambda m: min(1.0, R[pid]["adopted"] / R[pid]["documents"]))(met)
    read = read_share(pid, met)
    mint = pid not in MINT_WRONG or "N" in met
    if held < USABLE_HELD or read < USABLE_READ or not EXTRA_USABLE.get(pid, set()) <= met or (strict and not mint):
        return "poor"
    good = held >= GOOD_HELD and read >= GOOD_READ and mint and EXTRA_GOOD.get(pid, set()) <= met
    return "good" if good else "usable"


def minimal(pid, goals):
    found = []
    for size in range(len(LABEL) + 1):
        for s in itertools.combinations(LABEL, size):
            if any(set(f) <= set(s) for f in found):
                continue
            if fit(pid, s) in goals:
                found.append(s)
        if found:
            return ["+".join(f) or "none" for f in found]
    return ["none found"]


def simulate():
    title("Simulation: the rule against the trials' own verdicts, nothing met")
    for pid in R:
        got = fit(pid, ())
        if got != "never" and got != {"none": "poor"}.get(R[pid]["fit"], R[pid]["fit"]):
            print("differs:", pid, "trial", R[pid]["fit"], "rule", got)
    changing = [p for p in R if p not in NEVER]
    print("never:", len(NEVER), "| the others:", len(changing), "| verdicts:", dict(collections.Counter(r["fit"] for r in R.values())))
    title("Minimal sets")
    for pid in changing:
        print(f"| {pid} | {R[pid]['fit']} | held {HELD.get(pid, lambda m: R[pid]['adopted'] / R[pid]['documents'])(set()):.0%}, read {read_share(pid, ()):.0%} "
              f"| usable: {' or '.join(minimal(pid, {'usable', 'good'}))} | good: {' or '.join(minimal(pid, {'good'}))} |")
    for strict in (False, True):
        def score(met):
            now = [fit(p, met, strict) for p in changing]
            return sum(x != "poor" for x in now), sum(x == "good" for x in now)

        base = score(())
        title("Greedy order" + (", strict: a wrong mint is never usable" if strict else ""))
        print("nothing met:", base)
        met, left = [], set(LABEL)
        while left:
            best = max(sorted(left), key=lambda k: (score(met + [k]), k in "NL"))
            gain = score(met + [best])
            if gain == score(met):
                pair = max(itertools.combinations(sorted(left), 2), key=lambda q: score(met + list(q)), default=None)
                if not pair or score(met + list(pair)) == score(met):
                    trio = max(itertools.combinations(sorted(left), 3), key=lambda q: score(met + list(q)), default=None)
                    if not trio or score(met + list(trio)) == score(met):
                        break
                    pair = trio
                before = {p for p in changing if fit(p, met, strict) != "poor"}, {p for p in changing if fit(p, met, strict) == "good"}
                met += pair
                left -= set(pair)
                best = "+".join(pair)
            else:
                before = {p for p in changing if fit(p, met, strict) != "poor"}, {p for p in changing if fit(p, met, strict) == "good"}
                met.append(best)
                left.remove(best)
            after = {p for p in changing if fit(p, met, strict) != "poor"}, {p for p in changing if fit(p, met, strict) == "good"}
            print(f"+ {best}: usable or better {len(after[0])}, good {len(after[1])} | new usable {sorted(after[0] - before[0])}, new good {sorted(after[1] - before[1])}")
        for size in (1, 2, 3):
            ranked = sorted(itertools.combinations(LABEL, size), key=lambda q: score(q), reverse=True)
            top = [q for q in ranked if score(q) > base][:9]
            print(f"best sets of {size}:", ", ".join(f"{'+'.join(q)} {score(q)}" for q in top))


if __name__ == "__main__":
    findings()
    judge()
    enter()
    citations()
    replay()
    needs()
    simulate()
