#!/usr/bin/env python3
"""Real non-root process, pinned classifier, synthetic logread. No real log access."""
import pathlib,os,pwd,tempfile,subprocess,shutil,json
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-vpn-log-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"network";here.mkdir()
    luci=d/"luci";luci.mkdir()
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    marker=conf/"v3-enabled";marker.write_text("1\n");os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    bin=d/"bin";bin.mkdir()
    runtime=d/"runtime";runtime.mkdir()
    build=pathlib.Path(os.environ["RR_UCODE"]).parent.parent/"ucode-build"
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    (bin/"ucode").write_text('#!/bin/sh\nexport LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"\n');(bin/"ucode").chmod(0o755)
    (luci/"cache-policy.sh").write_text((ROOT.parent/"luci/cache-policy.sh").read_text().replace("/etc/rr-diagnostics",str(conf)))
    (here/"vpn-log-collect.sh").write_text((ROOT/"vpn-log-collect.sh").read_text().replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    shutil.copyfile(ROOT/"vpn-log-classify.uc",here/"vpn-log-classify.uc")
    mock=bin/"logread"
    def output(body,code=0):
        mock.write_text("#!/bin/sh\n[ \"$#\" = 4 ] && [ \"$1\" = -l ] && [ \"$2\" = 100 ] && [ \"$3\" = -e ] || exit 99\nprintf '%s\\n' '"+body+"'\nexit "+str(code)+"\n");mock.chmod(0o755)
    def run(code=0,root=False):
        r=subprocess.run(["sh",str(here/"vpn-log-collect.sh"),"--observe"],user=0 if root else u.pw_uid,group=0 if root else u.pw_gid,extra_groups=[],capture_output=True,text=True,timeout=10)
        assert r.returncode==code,(r.returncode,code,r.stderr,r.stdout)
        assert "SECRET_FIXTURE" not in r.stdout+r.stderr
        return json.loads(r.stdout) if r.stdout else None
    output("Sun Aug 23 20:01:31 2026 daemon.err sing-box[13]: ERROR dns: exchange failed SECRET_FIXTURE")
    assert run()["counts"]["dns_exchange_error"]==1
    assert run(2,root=True) is None
    output("Sun Aug 23 20:01:31 2026 daemon.err sing-box[13]: ERROR dns: exchange failed SECRET_FIXTURE",1)
    assert run()=={"v":1,"state":"unavailable"}
    output("x"*2049);assert run()=={"v":1,"state":"unavailable"}
    output("");assert run()["matched_lines"]==0
    marker.write_text("0\n");assert run(2) is None
    print("non-root bounded logread candidate, no raw output, error/policy refusal PASS")
