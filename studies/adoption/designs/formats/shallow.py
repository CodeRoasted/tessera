"""Throwaway: the shallow readers priced by the design. Each returns title, [(line, level, text)], literal lines."""
import re
ADORN = re.compile(r"([!-/:-@\[-`{-~])\1*[ \t]*\Z")
OPEN_LITERAL = re.compile(r"[ \t]*\.\. (?:code-block|code|sourcecode|parsed-literal|literalinclude|raw|math|productionlist)::")
EXPLICIT = re.compile(r"[ \t]*\.\.(?:[ \t]|\Z)")
HEADER = re.compile(r"[A-Z][A-Za-z-]*: ")

def indent(line): return len(line.expandtabs(8)) - len(line.expandtabs(8).lstrip())

def rst(text):
    lines = text.split("\n")
    heads, literal, styles, title = [], set(), [], None
    i, n = 0, len(lines)
    if n and HEADER.match(lines[0]):
        while i < n and lines[i].strip():
            if lines[i].startswith("Title: "): title = (i + 1, lines[i][7:].strip())
            i += 1
    before_blank = True
    while i < n:
        line = lines[i]
        if not line.strip():
            before_blank = True; i += 1; continue
        code = OPEN_LITERAL.match(line)
        if EXPLICIT.match(line) or line.rstrip().endswith("::"):
            base, j = indent(line), i + 1
            if code or not EXPLICIT.match(line):
                if not code:                                   # the paragraph ends here only when a blank follows
                    if j < n and lines[j].strip(): i += 1; before_blank = False; continue
                while j < n and (not lines[j].strip() or indent(lines[j]) > base):
                    if lines[j].strip(): literal.add(j + 1)
                    j += 1
                i = j; before_blank = True; continue
            if re.match(r"[ \t]*\.\.(?:[ \t]+(?!\[|_|\||[a-zA-Z][\w:+.-]*::).*)?\Z", line):   # a comment
                while j < n and (not lines[j].strip() or indent(lines[j]) > base): j += 1
                i = j; before_blank = True; continue
            i += 1; before_blank = False; continue
        if line.lstrip().startswith(">>> "):
            while i < n and lines[i].strip(): literal.add(i + 1); i += 1
            continue
        if before_blank and line[0] not in " \t":
            if (ADORN.match(line) and i + 2 < n and lines[i+1].strip() and lines[i+2].rstrip() == line.rstrip()
                    and len(line.rstrip()) >= len(lines[i+1].strip())):
                style, at, head, step = line[0] * 2, i + 2, lines[i+1].strip(), 3
            elif (i + 1 < n and ADORN.match(lines[i+1]) and not ADORN.match(line) and
                    (len(lines[i+1].rstrip()) >= len(line.rstrip()) or len(lines[i+1].rstrip()) >= 4)):
                style, at, head, step = lines[i+1][0], i + 1, line.strip(), 2
            else:
                before_blank = False; i += 1; continue
            if style not in styles: styles.append(style)
            level = styles.index(style) + 1
            heads.append((at, level, head)); i += step; before_blank = True
            if title is None: title = (at, head)
            continue
        before_blank = False; i += 1
    return title, heads, literal

FENCE = re.compile(r"(-{4,}|\.{4,}|\+{4,}|/{4,}|```)[ \t]*(?:\w[\w,+-]*)?\Z")
ADOC_HEAD = re.compile(r"(={1,6}|#{1,6})[ \t]+(\S.*?)(?:[ \t]+\1)?\Z")
SETEXT = {"=": 1, "-": 2, "~": 3, "^": 4, "+": 5}

def adoc(text):
    lines = text.split("\n")
    heads, literal, title = [], set(), None
    i, n = 0, len(lines)
    blank = True
    while i < n:
        line = lines[i].rstrip()
        fence = FENCE.match(line)
        two = blank or (i and (lines[i-1].startswith(("[", "//", ".")) or lines[i-1].startswith("endif::")))
        if fence:
            j = i + 1
            while j < n and lines[j].rstrip() != fence.group(1):
                literal.add(j + 1); j += 1
            i = j + 1; blank = True; continue
        if two and line[:1] == " " and blank:
            j = i
            while j < n and lines[j].strip(): literal.add(j + 1); j += 1
            i = j; continue
        found = ADOC_HEAD.match(line)
        if found and two:
            heads.append((i + 1, len(found.group(1)), found.group(2)))
        elif (two and line[:1].isalnum() and i + 1 < n and (u := lines[i+1].rstrip()) and u[0] in SETEXT and
              len(set(u)) == 1 and abs(len(u) - len(line)) <= 1 and len(u) >= 2):
            heads.append((i + 1, SETEXT[u[0]], line)); i += 1
        if heads and title is None: title = (heads[0][0], heads[0][2])
        blank = not line; i += 1
    return title, heads, literal
