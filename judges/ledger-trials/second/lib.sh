# source me: gives D, safe, n (new build), o (old build)
D=$(mktemp -d /dev/shm/p5-judge2/t.XXXX); cd "$D"
export GIT_CONFIG_GLOBAL=$D/gc HOME=$D/home; mkdir -p $D/home; export XDG_RUNTIME_DIR=$D/run; mkdir -p -m700 $D/run
git config --file $D/gc user.name J; git config --file $D/gc user.email j@example.invalid; git config --file $D/gc init.defaultBranch main; git config --file $D/gc protocol.file.allow always
P=/opt/numbers/venv/bin/python
mkdir -p $D/bin; printf '#!/bin/sh\nPYTHONPATH=${SRC:-/dev/shm/p5-judge2/w5/src} exec /opt/numbers/venv/bin/python -m tessr "$@"\n' > $D/bin/tessr; chmod +x $D/bin/tessr; export PATH=$D/bin:$PATH
safe() { case "$(git rev-parse --show-toplevel 2>/dev/null)" in "$D"/*) ;; *) echo "not in my trial: $PWD" >&2; exit 9;; esac
         case "$(git remote get-url origin 2>/dev/null || echo "$D")" in "$D"*|"file://$D"*|"none") ;; *) echo "real remote" >&2; exit 9;; esac; }
n() { safe; echo "\$ tessr $*"; SRC=/dev/shm/p5-judge2/w5/src tessr "$@" </dev/null 2>&1; echo "[exit $?]"; }
o() { safe; echo "\$ old-tessr $*"; SRC=/dev/shm/p5-judge2/m/src tessr "$@" </dev/null 2>&1; echo "[exit $?]"; }
stop() { for r in $D/*/; do (cd $r && [ -d .git ] && { PYTHONPATH=/dev/shm/p5-judge2/w5/src $P -m tessr system engine stop >/dev/null 2>&1; }) ; done; true; }
cfg() { mkdir -p .tessera docs/dec; cat > .tessera/registries.toml; }
tt() { safe; local a=$1; shift; echo "\$ [tty, types '$a'] tessr $*"; TYPED="$a" $P - "$@" <<'Y'
import os,pty,sys,select,time
pid,fd=pty.fork()
if pid==0:
    os.environ['PYTHONPATH']=os.environ.get('SRC','/dev/shm/p5-judge2/w5/src'); os.execv('/opt/numbers/venv/bin/python',['python','-m','tessr',*sys.argv[1:]])
out=b'';sent=False;t=time.time()
while time.time()-t<90:
    r,_,_=select.select([fd],[],[],1)
    if r:
        try: b=os.read(fd,65536)
        except OSError: break
        if not b: break
        out+=b
        if not sent and b'[y/N]' in out: os.write(fd,os.environ['TYPED'].encode()+b'\n'); sent=True
_,st=os.waitpid(pid,0)
print(out.decode().replace('\r',''),end=''); print('[exit %d]%s'%(os.waitstatus_to_exitcode(st),'' if sent else ' (never asked)'))
Y
}
W=/dev/shm/p5-judge2/w5/src; M=/dev/shm/p5-judge2/m/src
