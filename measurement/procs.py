"""Every exec/exit on the machine from ftrace's sched events, with argv read at exec from /proc: kind, seconds."""
import re,sys,json,os
T="/sys/kernel/tracing"
def put(p,v): open(f"{T}/{p}","w").write(v)
put("trace_clock","mono"); put("buffer_size_kb","16384")
put("events/sched/sched_process_exec/enable","1"); put("events/sched/sched_process_exit/enable","1"); put("tracing_on","1")
out=open(sys.argv[1],"w"); live={}
for line in open(f"{T}/trace_pipe",errors="replace"):
    m=re.search(r"\s([\d.]+): sched_process_(exec|exit): (.*)",line)
    if not m: continue
    t=float(m[1])
    if m[2]=="exec":
        pid=int(re.search(r"\bpid=(\d+)",m[3])[1])
        try: a=open(f"/proc/{pid}/cmdline","rb").read().split(b"\0")[:7]
        except OSError: a=[re.search(r"filename=(\S+)",m[3])[1].encode()]
        live[pid]=(t,[x.decode("utf8","replace")[:120] for x in a])
    else:
        pid=int(re.search(r"\bpid=(\d+)",m[3])[1])
        if pid in live:
            t0,a=live.pop(pid); out.write(json.dumps([t0,round(t-t0,5),a])+"\n"); out.flush()
