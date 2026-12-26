p='fixed/src/tessr/citations/foreign_history.py'; s=open(p).read()
def r(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
r('_FETCH = ("-c", "fetch.negotiationAlgorithm=noop",','_FETCH = ("-c", "fetch.negotiationAlgorithm=noop", "-c", "pack.threads=1", "-c", "fetch.unpackLimit=1",')
r('ENTRIES = 1 << 19','ENTRIES = 1 << 18')
r('"""The most files of such a list."""','"""The most files of such a list."""\nLINES = 100_000\n"""The most lines of a file that is read: its parse keeps up to 2 KB for each."""')
# lines and dots, before a file is given to a parser
r('''            for oid in held:
                use(oid, self._object(out, oid, b"blob"))''','''            for oid in held:
                data = self._object(out, oid, b"blob")
                lines = data.splitlines()
                if len(lines) > LINES:
                    raise _Unread(PAST_LIMITS)
                use(oid, data)''')
r('''        def read(oid: str, data: bytes) -> None:
            try:
                plain''','''        def read(oid: str, data: bytes) -> None:
            if sum(line.count(b".") ** 2 for line in data.splitlines()) > DOTS:  # a dotted key costs the square of its parts
                raise _Unread(PAST_LIMITS)
            try:
                plain''')
r('LINES = 100_000','DOTS = 10 ** 7\nLINES = 100_000')
r('self._keep("sections", len(section.title))','self._keep("sections", 8 * len(section.title))')
r('self._keep("walk", 8 * len(at))','self._keep("walk", 8 * len(at) + PIECE * len(changed))')
r('''            stands[entry_id] = {(''','''            self._keep("stands", PIECE * sum(map(len, holds.values())))
            stands[entry_id] = {(''')
r('''                if commits > COMMIT_BYTES or kind''','''                if kind == b"tree":
                    self.largest = max(self.largest, int(size))
                if commits > COMMIT_BYTES or kind''')
r('        self.filtered = False\n','        self.filtered = False\n        self.largest = 0\n')
r('''            raise _Unread(PAST_LIMITS)
        nothing: State''','''            raise _Unread(PAST_LIMITS)
        if 2 * self.largest * max(path.count("/") + 1 for path in at) > 4 * FOLDER_BYTES:  # `git log` holds two at each depth
            raise _Unread(PAST_LIMITS)
        nothing: State''')
open(p,'w').write(s)
p='fixed/src/tessr/citations/identity.py'; s=open(p).read()
r('''    for offset in sorted(offset for offset in openings if start <= offset < end):''','''    for offset in openings[bisect_left(openings, start):bisect_left(openings, end)] if False else _within(openings, start, end):''')
r('''def rooted(data: bytes, start''','''def _within(openings, start, end):
    from bisect import bisect_left
    offsets = list(openings) if not hasattr(openings, "offsets") else openings.offsets
    return offsets[bisect_left(offsets, start):bisect_left(offsets, end)]


def rooted(data: bytes, start''')
r('''    out = []
    for node in nodes:
        body_start = min(node.body_start, node.end)''','''    class O(dict): pass
    openings = O(openings); openings.offsets = sorted(openings)
    out = []
    for node in nodes:
        body_start = min(node.body_start, node.end)''')
open(p,'w').write(s)
