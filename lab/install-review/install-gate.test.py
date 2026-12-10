#!/usr/bin/env python3
"""Root-only disposable fixtures; no live service or /etc modification."""
import os,pathlib,pwd,tempfile,subprocess,fcntl
ROOT=pathlib.Path(__file__).resolve().parents[2]
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-install-gate-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";etc.mkdir(mode=0o755)
    marker=etc/"rr-install-in-progress"
    source=(ROOT/"lab/install-review/rr-install-gate.c").read_text().replace('"/etc"','"'+str(etc)+'"')
    (d/"gate.c").write_text(source)
    exe=d/"gate"
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(d/"gate.c"),"-o",str(exe)],check=True)
    def run(expect,*args,**kw):
        r=subprocess.run([str(exe),*args],capture_output=True,timeout=4,**kw)
        assert r.returncode==expect,(r.returncode,expect,r.stderr)
    token="a"*64; other="b"*64
    run(2,"--clear",token);run(2,"--hold");run(2,"--hold","0"*64);run(2,"--hold","A"*64)
    run(2,"--hold",token,user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    run(3,"--check",token)
    run(0,"--hold",token)
    assert marker.is_dir() and marker.stat().st_mode&0o777==0o700 and marker.stat().st_uid==0
    run(6,"--hold",token)
    # Actual gate checks in source: exercise the exact shell predicate in all paths.
    files=["lab/luci/cache-policy.sh","lab/luci/rr-diagnostics-v3.init","lab/update/rr-update.init","lab/update/update-loop.sh","lab/update/update-tick.sh"]
    predicate="[ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ]"
    for file in files:
        assert predicate in (ROOT/file).read_text(),file
    def allowed():
        return subprocess.run(["sh","-c",predicate.replace("/etc/rr-install-in-progress",str(marker))]).returncode==0
    assert not allowed()
    record=marker/"transaction.sha256"
    assert record.read_bytes()==(token+"\n").encode()
    assert record.stat().st_mode&0o777==0o600
    run(0,"--check",token);run(3,"--check",other)
    run(2,"--clear",token);assert not allowed()
    extra=marker/"unexpected";extra.touch();run(3,"--check",token);extra.unlink()
    record.chmod(0o644);run(3,"--check",token);record.chmod(0o600)
    record.write_text(token);run(3,"--check",token);record.write_text(token+"\n")
    alias=d/"alias";os.link(record,alias);run(3,"--check",token);alias.unlink()
    record.unlink();run(3,"--check",token);assert not allowed()
    record.symlink_to(d/"missing");run(3,"--check",token);record.unlink()
    marker.rmdir();assert allowed()
    marker.symlink_to(d/"missing");assert not allowed();run(6,"--hold",token);assert marker.is_symlink()
    marker.unlink();marker.write_text("invalid");assert not allowed();run(6,"--hold",token)
    marker.unlink();etc.chmod(0o777);run(3,"--hold",token);assert not marker.exists()
    etc.chmod(0o755);run(0,"--hold",token);assert not allowed();run(0,"--check",token)
    # Explicit owner-reviewed archive; never an automatic clear.
    history=etc/"rr-install-history"
    evidence="c"*64
    run(3,"--archive",token,"installed",evidence);assert not allowed()
    history.mkdir(mode=0o700)
    journal=etc/"rr-install-journal";journal.mkdir(mode=0o700)
    run(3,"--archive",token,"installed",evidence);assert not allowed()
    receipt=marker/"release.review"
    def review(outcome="installed",tx=token,ev=evidence):
        receipt.write_text("rr-install-release-v1 "+tx+" "+outcome+" "+ev+"\n")
        receipt.chmod(0o600)
    review()
    run(2,"--archive",token,"unknown",evidence)
    run(2,"--archive",token,"installed","0"*64)
    run(3,"--archive",other,"installed",evidence)
    run(3,"--archive",token,"abandoned",evidence)
    run(3,"--archive",token,"installed","d"*64)
    run(2,"--archive",token,"installed",evidence,user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    run(3,"--check",token)
    receipt.chmod(0o644);run(3,"--archive",token,"installed",evidence);receipt.chmod(0o600)
    extra=marker/"unexpected";extra.touch();run(3,"--archive",token,"installed",evidence);extra.unlink()
    old=history/token;old.mkdir(mode=0o700)
    run(6,"--archive",token,"installed",evidence);assert not allowed();old.rmdir()
    history.chmod(0o755);run(3,"--archive",token,"installed",evidence);history.chmod(0o700)
    fd=os.open(journal,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(6,"--archive",token,"installed",evidence);assert not allowed()
    finally:os.close(fd)
    journal.chmod(0o755);run(3,"--archive",token,"installed",evidence);journal.chmod(0o700)
    run(0,"--archive",token,"installed",evidence)
    assert allowed() and (old/"transaction.sha256").read_text()==token+"\n"
    assert (old/"release.review").read_text()=="rr-install-release-v1 "+token+" installed "+evidence+"\n"
    run(6,"--hold",token);assert allowed()
    run(0,"--hold",other);assert not allowed()
    review("rolled-back",other)
    run(0,"--archive",other,"rolled-back",evidence)
    assert allowed() and (history/other/"release.review").is_file()
print("RR-11 bound gate, owner receipt, no-replace archive and replay refusal PASS")
