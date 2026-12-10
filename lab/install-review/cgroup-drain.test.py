"""Disposable drain watcher: real held directory FDs, synthetic group events.
No real cgroup mounting, procd, service stop or network operation.
"""
import os,pathlib,subprocess,tempfile,fcntl,time
assert os.geteuid()==0
src=pathlib.Path(__file__).resolve().parent
token="a"*64
with tempfile.TemporaryDirectory(prefix="rr-drain-fixture-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";etc.mkdir(mode=0o755)
    session=etc/"rr-install-journal";session.mkdir(mode=0o700)
    root=d/"cgroup";root.mkdir(mode=0o755)
    groups=[]
    for name in ("rr-update","rr-diagnostics-v3"):
        g=root/"services"/name/"instance1";g.mkdir(parents=True,mode=0o755)
        groups.append(g)
    adapter=d/"adapter.sh";observer=d/"observer.sh";commit=d/"commit.sh"
    for p in (observer,commit):p.write_text("exit 0\n");p.chmod(0o644)
    def setevents(g,data): (g/"cgroup.events").write_bytes(data)
    for g in groups:setevents(g,b"populated 1\nfrozen 0\n")
    def write_adapter(body):
        adapter.write_text("test \"$#\" = 1 && test \"$1\" = "+token+" || exit 3\n"+body+"\n");adapter.chmod(0o644)
    text=(src/"rr-cgroup-drain.c").read_text().replace('"/sys/fs/cgroup"','"'+str(root)+'"').replace('"/usr/libexec/rr-install-supervisor/stop-rr-services.sh"','"'+str(adapter)+'"')
    text=text.replace('"/etc"','"'+str(etc)+'"')
    text=text.replace('"/usr/libexec/rr-install-supervisor/observe-quiescence.sh"','"'+str(observer)+'"').replace('"/usr/libexec/rr-install-supervisor/commit-rr-stop.sh"','"'+str(commit)+'"')
    (d/"cgroup-events.c").write_bytes((src/"cgroup-events.c").read_bytes())
    # Production binary refuses ordinary filesystem; positive fixture bypasses
    # only filesystem magic and uses short deadline, not group identity checks.
    def compile(name,fixture=False):
        code=text
        if fixture:code=code.replace("(!cg||(!fstatfs(fd,&fs)&&(unsigned long)fs.f_type==MAGIC))","(!cg||!fstatfs(fd,&fs))").replace("elapsed(&start,300)","elapsed(&start,1)")
        c=d/(name+".c");c.write_text(code)
        out=d/name
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(c),"-o",str(out)],check=True)
        return out
    actual=compile("actual");fake=compile("fixture",True)
    stamp=d/"called"
    def run(exe,rc,out=b"",tok=token):
        r=subprocess.run([str(exe),tok],capture_output=True,timeout=5)
        assert (r.returncode,r.stdout)==(rc,out),(r.returncode,r.stdout,r.stderr)
    write_adapter("touch '"+str(stamp)+"'")
    run(actual,3);assert not stamp.exists()
    run(fake,2,tok="bad");assert not stamp.exists()
    fd=os.open(session,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(fake,6);assert not stamp.exists()
    finally:os.close(fd)
    # Kill the supervising process while its trusted adapter is still running.
    # The inherited open description must keep the session locked.
    done=d/"adapter-done"
    write_adapter("touch '"+str(stamp)+"'\nsleep 2\ntouch '"+str(done)+"'")
    proc=subprocess.Popen([str(fake),token],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        limit=time.monotonic()+2
        while not stamp.exists() and time.monotonic()<limit:time.sleep(.02)
        assert stamp.exists()
        proc.kill();proc.wait(timeout=2)
        assert not done.exists()
        run(fake,6)
        limit=time.monotonic()+4
        while not done.exists() and time.monotonic()<limit:time.sleep(.02)
        assert done.exists()
        # The adapter writes its marker just before exit; wait for its lock FD.
        fd=os.open(session,os.O_RDONLY|os.O_DIRECTORY)
        try:
            while True:
                try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);break
                except BlockingIOError:
                    assert time.monotonic()<limit
                    time.sleep(.02)
        finally:os.close(fd)
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    stamp.unlink()
    write_adapter("exit 7");run(fake,3)
    write_adapter("touch '"+str(stamp)+"'");run(fake,6);assert stamp.exists();stamp.unlink()
    write_adapter("\n".join("printf 'populated 0\\nfrozen 0\\n' > '"+str(g/"cgroup.events")+"'" for g in groups))
    marker=d/"committed"
    commit.write_text("touch '"+str(marker)+"'\n");commit.chmod(0o644)
    observer.write_text("exit 3\n");run(fake,3);assert not marker.exists()
    observer.write_text("exit 0\n");run(fake,0,b"observed_drained\n");assert marker.exists();marker.unlink()
    commit.write_text("exit 3\n");run(fake,3)
    commit.write_text("exit 0\n")
    setevents(groups[1],b"bad\n");run(fake,3);setevents(groups[1],b"populated 0\nfrozen 0\n")
    g=groups[0]
    write_adapter("mv '"+str(g)+"' '"+str(g)+".old'\nmkdir '"+str(g)+"'\nprintf 'populated 0\\nfrozen 0\\n' > '"+str(g/"cgroup.events")+"'")
    run(fake,3)
    write_adapter("rm -f '"+str(g/"cgroup.events")+"'\nrmdir '"+str(g)+"'");run(fake,3)
print("RR-11 drain held group identity, populated timeout, replacement/disappearance refusal PASS")
