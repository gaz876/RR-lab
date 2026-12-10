#!/usr/bin/env python3
"""Root-only disposable fixtures; no live service or /etc modification."""
import os,pathlib,pwd,tempfile,subprocess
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
    run(2,"--clear");run(2,"--hold",user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    run(0,"--hold")
    assert marker.is_dir() and marker.stat().st_mode&0o777==0o700 and marker.stat().st_uid==0
    run(6,"--hold")
    # Actual gate checks in source: exercise the exact shell predicate in all paths.
    files=["lab/luci/cache-policy.sh","lab/luci/rr-diagnostics-v3.init","lab/update/rr-update.init","lab/update/update-loop.sh","lab/update/update-tick.sh"]
    predicate="[ ! -e /etc/rr-install-in-progress ] && [ ! -L /etc/rr-install-in-progress ]"
    for file in files:
        assert predicate in (ROOT/file).read_text(),file
    def allowed():
        return subprocess.run(["sh","-c",predicate.replace("/etc/rr-install-in-progress",str(marker))]).returncode==0
    assert not allowed()
    marker.rmdir();assert allowed()
    marker.symlink_to(d/"missing");assert not allowed();run(6,"--hold");assert marker.is_symlink()
    marker.unlink();marker.write_text("invalid");assert not allowed();run(6,"--hold")
    marker.unlink();etc.chmod(0o777);run(3,"--hold");assert not marker.exists()
    etc.chmod(0o755);run(0,"--hold");assert not allowed()
print("RR-11 persistent gate exclusive creation, no clear, unsafe entry and service predicate refusal PASS")
