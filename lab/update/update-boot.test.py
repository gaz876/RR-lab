#!/usr/bin/env python3
"""Actual native boot-directory helper, disposable tmpfs fixtures."""
import os,pathlib,pwd,tempfile,subprocess,shutil
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-boot-",dir="/dev/shm") as raw, tempfile.TemporaryDirectory(prefix="rr-boot-code-") as build:
    d=pathlib.Path(raw);d.chmod(0o755)
    b=pathlib.Path(build);b.chmod(0o755)
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    store=conf/"store";store.mkdir(mode=0o700)
    floor=store/"floor";floor.write_bytes(b"fixture");floor.chmod(0o600)
    # Use actual primary group name (nobody/nogroup on Ubuntu).
    import grp
    source=(ROOT/"rr-update-boot.c").read_text().replace('"/tmp"','"'+str(tmp)+'"').replace('"/etc/rr-update"','"'+str(conf)+'"').replace('getpwnam("rrupdate")','getpwnam("nobody")').replace('getgrnam("rrupdate")','getgrnam("'+grp.getgrgid(u.pw_gid).gr_name+'")')
    (b/"boot.c").write_text(source)
    exe=b/"boot"
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(b/"boot.c"),"-o",str(exe)],check=True)
    def run(expect):
        r=subprocess.run([str(exe)],capture_output=True,timeout=5)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert floor.read_bytes()==b"fixture"
    p=tmp/"rr-update-protected";w=tmp/"rr-update-work"
    run(0);run(0)
    assert p.stat().st_uid==0 and p.stat().st_gid==0 and p.stat().st_mode&0o777==0o700
    assert w.stat().st_uid==u.pw_uid and w.stat().st_gid==u.pw_gid and w.stat().st_mode&0o777==0o700
    assert not (p/"clock").exists()
    (p/".service-lock").mkdir();run(6);(p/".service-lock").rmdir()
    (p/".lock").mkdir();run(6);(p/".lock").rmdir()
    w.chmod(0o755);run(3);assert w.stat().st_mode&0o777==0o755;w.chmod(0o700)
    w.rmdir();w.symlink_to(store);run(3);assert w.is_symlink();w.unlink()
    p.rmdir();p.symlink_to(store);run(3);assert p.is_symlink();p.unlink()
    run(0)
    # Simulated reboot: remove only the fixture's volatile tree.
    shutil.rmtree(p);shutil.rmtree(w);run(0)
    assert not (p/"clock").exists()
    assert subprocess.run([str(exe)],user=u.pw_uid,group=u.pw_gid,extra_groups=[],capture_output=True).returncode==2
    assert subprocess.run([str(exe),"extra"],capture_output=True).returncode==2
print("RR-11 tmpfs boot provisioning, idempotency, lock and hostile entry refusal PASS")
