#!/usr/bin/env python3
"""Native gate and journal, disposable root; real process exit at write boundaries."""
import os,pathlib,pwd,subprocess,tempfile
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
token="a"*64; other="b"*64
phases=("prepared","stop_started","services_stopped","manager_started","manager_finished","health_verified")
with tempfile.TemporaryDirectory(prefix="rr-native-journal-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";etc.mkdir(mode=0o755)
    gate=etc/"rr-install-in-progress";history=etc/"rr-install-journal";history.mkdir(mode=0o700)
    def compile(name,output,checkpoint=None):
        src=(ROOT/name).read_text().replace('"/etc"','"'+str(etc)+'"')
        if checkpoint:
            mark="/* checkpoint-"+checkpoint+" */"
            assert src.count(mark)==1
            src=src.replace(mark,"_exit(91);")
        source=d/(output+".c");source.write_text(src)
        exe=d/output
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(source),"-o",str(exe)],check=True)
        return exe
    g=compile("rr-install-gate.c","gate")
    j=compile("rr-install-journal.c","journal")
    def run(exe,rc,*args,out="",**kw):
        r=subprocess.run([str(exe),*args],capture_output=True,timeout=4,**kw)
        assert r.returncode==rc,(args,r.returncode,rc,r.stderr,r.stdout)
        assert r.stdout.decode()==out,(args,r.stdout,out)
    run(j,3,"--prepare",token,"1","0")
    run(g,0,"--hold",token)
    run(j,2,"--prepare",token,"1","0",user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    run(j,3,"--prepare",other,"1","0")
    run(j,2,"--prepare",token,"2","0")
    run(j,0,"--prepare",token,"1","0")
    run(j,6,"--prepare",token,"0","0")
    run(j,0,"--status",token,out="prepared 1 0\n")
    run(j,3,"--advance",token,"manager_started")
    for phase in phases[1:]:
        run(j,0,"--advance",token,phase)
        run(j,0,"--status",token,out=phase+" 1 0\n")
        run(j,3,"--advance",token,phase)
    slot=history/token;assert len(list(slot.iterdir()))==6
    p=slot/"03-manager-started";original=p.read_bytes()
    p.write_bytes(original.replace(b" 1 0\n",b" 0 0\n"));run(j,3,"--status",token)
    p.write_bytes(original);p.chmod(0o644);run(j,3,"--status",token);p.chmod(0o600)
    alias=d/"alias";os.link(p,alias);run(j,3,"--status",token);alias.unlink()
    p.unlink();run(j,3,"--status",token);p.symlink_to(d/"missing");run(j,3,"--status",token)
    p.unlink();p.write_bytes(original);p.chmod(0o600)
    extra=slot/"unexpected";extra.touch();run(j,3,"--status",token);extra.unlink()
    run(j,0,"--status",token,out="health_verified 1 0\n")
    assert gate.exists()
    # Test-only reset of the fixture gate; never production cleanup.
    (gate/"transaction.sha256").unlink();gate.rmdir()
    for i,point in enumerate(("created","prepared","published")):
        tok=chr(ord("c")+i)*64
        run(g,0,"--hold",tok)
        run(j,0,"--prepare",tok,"0","1")
        run(j,0,"--advance",tok,"stop_started")
        run(j,0,"--advance",tok,"services_stopped")
        dying=compile("rr-install-journal.c","die-"+point,point)
        run(dying,91,"--advance",tok,"manager_started")
        assert gate.is_dir()
        if point=="published":
            run(j,0,"--status",tok,out="manager_started 0 1\n")
        else:
            run(j,3,"--status",tok)
        run(j,3,"--advance",tok,"manager_started")
        (gate/"transaction.sha256").unlink();gate.rmdir()
print("RR-11 native persistent journal, gate binding, ordered records, prior services and process interruption PASS")
