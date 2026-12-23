"""The table of `address-citation.md`: what each rule reads and finds, from the list `address_counts.py --list .` prints.

    python3 -I address_counts.py --list . > <file> && python3 -I address_rules.py <file>

A row counts occurrences by project. Whether a finding is a true defect was judged by reading; the script only counts."""
import collections
import re
import sys

RULES = [
    ("edge: file address to a document of another file, markdown", r"^edge · file · markdown"),
    ("edge: number address, markdown", r"^edge · number · markdown"),
    ("edge: page address, markdown", r"^edge · page · markdown"),
    ("edge: any address, other text and front matter", r"^edge · \w+ · text"),
    ("  of the edges, those with no id of the document on their line", r"^edge .* alone"),
    ("a permalink to a commit, of a document", r"^address · file · commit, lands · a document"),
    ("a file address inside its own document, or number or page of itself", r"^address .* itself"),
    ("dead file address, markdown link, definition or bare", r"^address · file · (default|former) branch, dead · .* · (link|definition|bare)$"),
    ("dead file address, code span or block", r"^address · file · (default|former) branch, dead · .* · code$"),
    ("dead file address, other text", r"^address · file · (default|former) branch, dead · .* · (text|front matter)$"),
    ("dead at a commit or another branch, which the tree cannot tell", r"^address · file · (commit|other ref), dead"),
    ("page address, no document", r"^address · page · no document"),
    ("page address, another title", r"^address · page · another title"),
    ("number address, no document", r"^address · number · no document"),
    ("fragment of a file address: lands", r"^anchor · lands"),
    ("fragment of a file address: letter case", r"^anchor · letter case"),
    ("fragment of a file address: dead", r"^anchor · dead"),
    ("id with a dash, no document: all", r"^id · dash · not held"),
    ("  the text of a link to its own number's address or elsewhere", r"^id · dash · not held · (number|page|elsewhere)"),
    ("id with a space, no document: all", r"^id · space · not held"),
    ("  the text of a link to its own number's address or elsewhere", r"^id · space · not held · (number|page|elsewhere)"),
    ("id with a dash, a document, link to elsewhere", r"^id · dash · held · elsewhere"),
    ("id with a space, a document, link to elsewhere", r"^id · space · held · elsewhere"),
    ("wrong pair, id with a dash", r"^id · dash · held · .*ANOTHER"),
    ("wrong pair, id with a space", r"^id · space · held · .*ANOTHER"),
]

GH = "https://github.com/"
TEMPLATES = {      # section 5 of the design, as a configuration would write it
    "rust-rfcs": [GH + "rust-lang/rfcs/blob/main/{path}", GH + "rust-lang/rfcs/blob/master/{path}", GH + "rust-lang/rfcs/pull/{n}",
                  GH + "rust-lang/rfcs/issues/{n}", "https://rust-lang.github.io/rfcs/{n}-{title}.html"],
    "ember-rfcs": [GH + "emberjs/rfcs/blob/master/{path}", GH + "emberjs/rfcs/pull/{n}", "https://rfcs.emberjs.com/id/{n}-{title}",
                   "https://emberjs.github.io/rfcs/{n}-{title}.html"],
    "go-proposals": [GH + "golang/proposal/blob/master/{path}", "https://go.googlesource.com/proposal/+/master/{path}",
                     "https://go.googlesource.com/proposal/+/refs/heads/master/{path}", "https://golang.org/design/{n}",
                     "https://golang.org/design/{n}-{title}", "https://golang.org/issue/{n}", "https://go.dev/issue/{n}",
                     GH + "golang/go/issues/{n}"],
    "swift-evolution": [GH + "swiftlang/swift-evolution/blob/main/{path}", GH + "swiftlang/swift-evolution/blob/master/{path}",
                        GH + "apple/swift-evolution/blob/main/{path}"],
    "k8s-keps": [GH + "kubernetes/enhancements/tree/master/{path}", GH + "kubernetes/enhancements/blob/master/{path}",
                 "https://git.k8s.io/enhancements/{path}", GH + "kubernetes/enhancements/issues/{n}", "https://kep.k8s.io/{n}"],
    "jabref": [GH + "JabRef/jabref/blob/main/{path}", "https://devdocs.jabref.org/decisions/{n}-{title}.html"],
    "slips": [GH + "satoshilabs/slips/blob/master/{path}"],
    "ms-terminal": [GH + "microsoft/terminal/blob/main/{path}", GH + "microsoft/terminal/issues/{n}"],
}


def matcher(template):
    """A template as the record reads it: `http` and `https` one scheme, the host in any case, the rest exact."""
    host, _, rest = template.removeprefix("https://").partition("/")
    rest = re.escape(rest).replace(r"\{path\}", "[^?#]*").replace(r"\{n\}", "[0-9]+").replace(r"\{title\}", "[^/?#]+")
    return re.compile(rf"https?://(?i:{re.escape(host)})/{rest}(?=[/?#]|$)")


def main():
    rows = [line.rstrip("\n").split("\t") for line in open(sys.argv[1], encoding="utf-8")]
    for name, pattern in RULES:
        by = collections.Counter(row[0] for row in rows if len(row) > 3 and re.search(pattern, row[1]))
        print(f"{sum(by.values()):6}  {name}: " + ", ".join(f"{key} {count}" for key, count in by.most_common()))
    for key, templates in TEMPLATES.items():
        found = [row[4] for row in rows if row[0] == key and row[1].startswith("edge")]
        patterns = [matcher(template) for template in templates]
        print(f"by its lines in section 5, {key}: {sum(any(p.match(url) for p in patterns) for url in found)} of {len(found)} edges")
    places = collections.defaultdict(lambda: collections.defaultdict(set))
    for row in rows:
        if row[1].startswith("edge"):
            places[row[0]]["id" if row[1].endswith("beside its id") else "alone"].add((row[2], row[3]))
    print("distinct places (file, line, document) an address alone names: " +
          ", ".join(f"{key} {len(found['alone'])}" for key, found in places.items() if found["alone"]))


if __name__ == "__main__":
    main()
