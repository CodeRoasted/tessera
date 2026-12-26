import sys, os, time, resource, tomllib, copy, hashlib
T = os.environ.get('TREE', '/tmp/claude-0/s/575538055764/scratchpad/wt-build')
sys.path.insert(0, T + '/src')
from tessr.citations import identity
from tessr.config import config as C

class G:

    def object_oid(s, k, d):
        return hashlib.sha1(d).hexdigest()
raw = open(T + '/.tessera/registries.toml', 'rb').read()
num = tomllib.loads(raw.decode())
num['registries']['adr']['document'] = {'kind': 'markdown', 'labels': [{'on': 'heading', 'shape': 'number', 'syntax': '{label}. '}] + ([{'on': 'item', 'shape': 'number', 'syntax': '{label}. '}] if 'item' in sys.argv[2:] else [])}
reg = C.state_from({C.REGISTRIES_FILE: num}, None, raw).registries['adr']
M = 8 << 20

def L(unit, n=99990):
    n = min(n, (M - 100) // max(1, len(unit)))
    return b'# ADR-1 - T\n\n' + unit * n
W = {'tiauto': lambda: b'# ADR-1 - T\n\n## 9. ' + b'<a:b>' * 1600000 + b'\n', 'tianch': lambda: b'# ADR-1 - T\n\n## 9. ' + b'{#a}' * 2000000 + b'\n', 'qitems': lambda: L(b'>' * 70 + b'- a\n'), 'setext': lambda: L(b'a\n=\n', 49990), 'autol': lambda: L(b'<a:b>' * 15 + b'\n'), 'nest12': lambda: L(b'- ' * 12 + b'a\n'), 'num': lambda: L(b'1. ' * 12 + b'a\n'), 'emptyitem': lambda: L(b'-\n'), 'deepcont': lambda: b'# ADR-1 - T\n\n' + b''.join(b' ' * (2 * i) + b'- a\n' for i in range(2000)), 'headspar': lambda: b'# ADR-1 - T\n\n' + b''.join(b'## %d. t\nw\n' % (i + 10) for i in range(49990)), 'items': lambda: L(b'- a\n'), 'items80': lambda: L(b'- ' + b'a' * 70 + b'\n'), 'nest': lambda: L(b'> - a\n'), 'nest20': lambda: L(b'> ' * 20 + b'- a\n'), 'nest35': lambda: L(b'- ' * 39 + b'a\n'), 'inl': lambda: L(b'*a* [c](d) `e` ' * 5 + b'\n'), 'star': lambda: L(b'*a ' * 26 + b'\n'), 'starclosed': lambda: L(b'*a*' * 26 + b'\n'), 'brk': lambda: L(b'[' * 80 + b'\n'), 'links': lambda: L(b'[a](b)' * 13 + b'\n'), 'img': lambda: L(b'![a](' * 16 + b'\n'), 'ent': lambda: L(b'&amp;' * 16 + b'\n'), 'code': lambda: L(b'`a`' * 26 + b'\n'), 'tbl': lambda: L(b'|a|\n'), 'tblr': lambda: b'# ADR-1 - T\n\n|' + b'a|' * 40 + b'\n|' + b'-|' * 40 + b'\n' + (b'|' + b'a|' * 40 + b'\n') * 99900, 'defs': lambda: b'# ADR-1 - T\n\n' + b''.join((b'[a%d]: b\n' % i for i in range(99900))), 'par': lambda: b'# ADR-1 - T\n\n' + b'a\n\n' * 49000, 'hr': lambda: L(b'***\n'), 'html': lambda: L(b'<b>\n\n', 49000), 'onestar': lambda: b'# ADR-1 - T\n\n' + b'*a*' * ((M - 100) // 3), 'onelink': lambda: b'# ADR-1 - T\n\n' + b'[a](b)' * ((M - 100) // 6), 'onecode': lambda: b'# ADR-1 - T\n\n' + b'`a`' * ((M - 100) // 3), 'onebr': lambda: b'# ADR-1 - T\n\n' + b'[' * (M - 100), 'tistar': lambda: b'# ADR-1 - T\n\n## 9. ' + b'*a ' * ((M - 100) // 3) + b'\n', 'tistarc': lambda: b'# ADR-1 - T\n\n## 9. ' + b'*a*' * ((M - 100) // 3) + b'\n', 'tilink': lambda: b'# ADR-1 - T\n\n## 9. ' + b'[a](b)' * ((M - 100) // 6) + b'\n', 'tibr': lambda: b'# ADR-1 - T\n\n## 9. ' + b'[' * (M - 100) + b'\n', 'tiimg': lambda: b'# ADR-1 - T\n\n## 9. ' + b'![a](' * ((M - 100) // 5) + b'\n', 'ticode': lambda: b'# ADR-1 - T\n\n## 9. ' + b'`a`' * ((M - 100) // 3) + b'\n', 'tiamp': lambda: b'# ADR-1 - T\n\n## 9. ' + b'&amp;' * ((M - 100) // 5) + b'\n', 'tilt': lambda: b'# ADR-1 - T\n\n## 9. ' + b'<a ' * ((M - 100) // 3) + b'\n', 'tiemo': lambda: b'# ADR-1 - T\n\n## 9. \xf0\x9f\x98\x80' + b'a' * (M - 100) + b'\n', 'onequote': lambda: b'# ADR-1 - T\n\n' + b'>' * (M - 100) + b'\n', 'onelist': lambda: b'# ADR-1 - T\n\n' + b'- ' * ((M - 100) // 2) + b'a\n', 'heads': lambda: b'# ADR-1 - T\n\n' + b''.join((b'## %d. t\n' % (i + 10) for i in range(99900))), 'heads2': lambda: b'# ADR-1 - T\n\n' + b''.join((b'## %d. *t* [a](b)\n' % (i + 10) for i in range(99900))), 'oitems': lambda: b'# ADR-1 - T\n\n' + b''.join((b'%d. t\n' % (i + 10) for i in range(99900))), 'items2': lambda: L(b'- 1. *a* [b](c)\n')}

def one(k):
    d = W[k]()
    import re
    n = 0
    for f in re.finditer(rb"\[|(?:[-+*>#]|[0-9][.)])[ \t\r\n]", d):
        n += 1
        if n > int(os.environ.get('SIGNS','50000')):
            d = d[:f.start()] + b"\n"; break
    d += b"a\n" * max(0, min(99990 - d.count(b"\n"), (M - len(d)) // 2)) if not k.startswith('ti') else b""
    import threading
    def dog():
        time.sleep(float(os.environ.get('MAX','20'))); print(k,sys.argv[2:],len(d)>>10,'KB CUT', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss>>10,'MB',flush=True); os._exit(0)
    threading.Thread(target=dog,daemon=True).start()
    t = time.time()
    import resource
    try:
        r = identity.node_facts(G(), d, 'ADR-1', reg, every=True)
        r = None if r is None else len(r)
    except BaseException as e:
        r = type(e).__name__ + str(e)[:80]
    print(k, sys.argv[2:], len(d) >> 10, 'KB nodes', r, '%.1fs' % (time.time() - t), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss >> 10, 'MB', flush=True)
if __name__ == '__main__':
    if sys.argv[1] == 'all':
        print(*W)
    else:
        one(sys.argv[1])