"""Read-only real host probe and non-cgroup fixtures; no mounting or service changes."""
import json,os,pathlib,pwd,subprocess,tempfile
assert os.geteuid()==0
src=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix="rr-cgroup-capability-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    fake=d/"fake";fake.mkdir(mode=0o755)
    for name in ("cgroup.controllers","cgroup.subtree_control"):
        (fake/name).write_text("cpu memory\n")
    def compile(source,out):
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(source),"-o",str(out)],check=True)
    actual=d/"actual";compile(src/"cgroup-capability.c",actual)
    fixture=d/"fixture.c";fixture.write_text((src/"cgroup-capability.c").read_text().replace('"/sys/fs/cgroup"','"'+str(fake)+'"'))
    exe=d/"probe";compile(fixture,exe)
    def run(program,*args,**kw):
        return subprocess.run([str(program),*args],capture_output=True,timeout=4,**kw)
    expected=dict(cgroup_v2="unverified",update_instance="unverified",diagnostics_instance="unverified",containment="unverified")
    r=run(exe);assert r.returncode==3 and json.loads(r.stdout)==expected
    r=run(actual);assert r.returncode in (0,3)
    obj=json.loads(r.stdout);assert obj["containment"]=="unverified"
    assert obj["cgroup_v2"]==("detected" if r.returncode==0 else "unverified")
    assert set(obj)==set(expected)
    # A real cgroup2 mount on the CI runner must be recognized when its
    # standard root files have trusted metadata and readable bounded contents.
    root=pathlib.Path("/sys/fs/cgroup")
    if root.is_dir():
        magic=subprocess.check_output(["stat","-f","-c","%t",str(root)]).strip()
        paths=[root,root/"cgroup.controllers",root/"cgroup.subtree_control"]
        if magic==b"63677270" and all(p.exists() and not p.is_symlink() and p.stat().st_uid==p.stat().st_gid==0 and not p.stat().st_mode&0o22 for p in paths):
            assert r.returncode==0,(obj,r.stderr)
    r=run(actual,"extra");assert r.returncode==2 and not r.stdout
    u=pwd.getpwnam("nobody")
    r=run(actual,user=u.pw_uid,group=u.pw_gid,extra_groups=[])
    assert r.returncode==2 and not r.stdout
print("RR-11 read-only cgroup capability probe, real filesystem type and fake path refusal PASS")
