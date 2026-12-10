"""Fixed launch paths, held gate refusal, environment and exec, disposable fixture."""
import os,pathlib,pwd,subprocess,tempfile,fcntl
assert os.geteuid()==0
src=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix="rr-launch-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";etc.mkdir(mode=0o755)
    usr=d/"usr";base=usr/"libexec/rr-diagnostics-v3"
    for p in (usr,usr/"libexec",base,base/"lab",base/"lab/update",base/"lab/luci"):p.mkdir(mode=0o755)
    update=base/"lab/update/update-loop.sh";diag=base/"lab/luci/unified-loop.sh"
    for p,n in ((update,"update"),(diag,"diagnostics")):
        p.write_text("test \"$#\" = 0 && test -z \"$RR_TEST_UNSAFE\" || exit 9\nprintf '"+n+"\\n'\n");p.chmod(0o644)
    text=(src/"rr-service-launch.c").read_text().replace('"/etc"','"'+str(etc)+'"').replace('"/usr/libexec/rr-diagnostics-v3"','"'+str(base)+'"').replace('AT_FDCWD,"/usr"','AT_FDCWD,"'+str(usr)+'"')
    (d/"launcher.c").write_text(text)
    (d/"cgroup-enrollment.c").write_bytes((src/"cgroup-enrollment.c").read_bytes())
    def compile(out,fixture=False):
        if fixture:
            # Positive execution fixture bypasses only kernel enrollment check.
            (d/"launcher.c").write_text(text.replace("f<0||check_enrollment(name)","f<0||(check_enrollment(name),0)"))
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(d/"launcher.c"),"-o",str(out)],check=True)
    actual=d/"actual";compile(actual)
    fake=d/"fixture";compile(fake,True)
    def run(exe,rc,*args,out=b"",**kw):
        r=subprocess.run([str(exe),*args],capture_output=True,timeout=4,env=dict(os.environ,RR_TEST_UNSAFE="1"),**kw)
        assert (r.returncode,r.stdout)==(rc,out),(r.returncode,r.stdout,r.stderr)
    run(actual,3,"rr-update")
    run(fake,0,"rr-update",out=b"update\n");run(fake,0,"rr-diagnostics-v3",out=b"diagnostics\n")
    run(fake,2,"network");run(fake,2,"rr-update","extra")
    u=pwd.getpwnam("nobody");run(fake,2,"rr-update",user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    gate=etc/"rr-install-in-progress";gate.mkdir();run(fake,6,"rr-update");gate.rmdir()
    gate.symlink_to(d/"missing");run(fake,6,"rr-diagnostics-v3");gate.unlink()
    fd=os.open(etc,os.O_RDONLY|os.O_DIRECTORY)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);run(fake,3,"rr-update")
    finally:os.close(fd)
    update.chmod(0o666);run(fake,3,"rr-update");update.chmod(0o644)
    alias=d/"alias";os.link(update,alias);run(fake,3,"rr-update");alias.unlink()
    update.unlink();update.symlink_to(diag);run(fake,3,"rr-update")
print("RR-11 guarded launcher, actual unenrolled refusal and fixed disposable exec PASS")
