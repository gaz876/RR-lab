#!/usr/bin/env python3
"""Real pinned ucode, actual non-root sender, synthetic local curl only."""
import os, json, pathlib, tempfile, subprocess, pwd, shutil, time
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-cloud-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    cfg=d/"config";cfg.mkdir(mode=0o750);os.chown(cfg,0,u.pw_gid)
    def put(name,value):
        p=cfg/name;p.write_text(value);os.chown(p,0,u.pw_gid);p.chmod(0o640)
    put("v3-enabled","1\n");put("v3-cloud-enabled","0\n")
    put("v3-endpoint","https://telemetry.invalid/v3/telemetry\n");put("v3-token","0"*64+"\n")
    src=(ROOT/"root/usr/share/rpcd/ucode/rr.diagnostics.cloud").read_text().replace("const directory='/etc/rr-diagnostics';","const directory="+json.dumps(str(cfg))+";")
    src=src[:src.rindex("return {'rr.diagnostics.cloud'")]+"""
import { stdin } from 'fs';
let request=json(stdin.read(2048));
printf('%J\\n',request===null?status():setPolicy(request));
"""
    control=d/"control.uc";control.write_text(src)
    def call(x=None):
        r=subprocess.run([os.environ["RR_UCODE"],str(control)],input=json.dumps(x),text=True,capture_output=True,timeout=4)
        assert r.returncode==0,r.stderr
        return json.loads(r.stdout)
    assert call()=={"state":"disabled"}
    assert call({"enabled":True})=={"ok":True,"state":"enabled"}
    put("v3-enabled","0\n");assert call()=={"state":"local_disabled"}
    assert call({"enabled":False})=={"ok":True,"state":"disabled"}
    assert call({"enabled":True})=={"ok":False,"state":"local_disabled"}
    put("v3-enabled","1\n");assert call({"enabled":True})=={"ok":True,"state":"enabled"}
    lab=d/"lab";lab.mkdir();lc=lab/"luci";lc.mkdir();sv=lab/"snapshot-v3";sv.mkdir()
    bin=d/"bin";bin.mkdir()
    # Copy only public CI-built interpreter/modules into disposable accessible fixture.
    # Never chmod the runner home or change production privileges.
    wrapper=pathlib.Path(os.environ["RR_UCODE"])
    build=wrapper.parent.parent/"ucode-build"
    runtime=d/"runtime";runtime.mkdir(mode=0o755)
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    (bin/"ucode").write_text('#!/bin/sh\nexport LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"\n')
    (bin/"ucode").chmod(0o755)
    probe=subprocess.run([str(bin/"ucode"),"-e","import { stdin } from 'fs'; print('ok');"],user=u.pw_uid,group=u.pw_gid,extra_groups=[],capture_output=True,timeout=4)
    assert probe.returncode==0 and probe.stdout==b"ok",(probe.returncode,probe.stdout,probe.stderr)
    sync=d/"sync";sync.mkdir(mode=0o700);os.chown(sync,u.pw_uid,u.pw_gid)
    hit=sync/"hit";started=sync/"started";resume=sync/"resume"
    for srcp,dst in [(ROOT/"cache-policy.sh",lc/"cache-policy.sh"),(ROOT/"publish.uc",lc/"publish.uc"),(ROOT.parent/"snapshot-v3/managed-send.sh",sv/"managed-send.sh")]:
        dst.write_text(srcp.read_text().replace("    rr_ram_ready || return 1\n","").replace("/etc/rr-diagnostics",str(cfg)).replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    # Actual ucode runtime must be readable by the fixture user; check explicitly.
    snapshot={"v":3,"telemetry":{"v":1,"uptime_s":123,"mem_total_kib":524288,"mem_available_kib":250000,"load1_milli":250},"inventory":None,"services":None,"network":None}
    collector=lc/"collect-unprivileged.sh"
    collector.write_text("#!/bin/sh\nprintf '%s\\n' '"+json.dumps(snapshot)+"'\n")
    mock=bin/"curl"
    mock.write_text("#!/bin/sh\ncase \"$*\" in *"+("0"*64)+"*) exit 99;; esac\nIFS= read -r hdr\n[ \"$hdr\" = 'header = \"Authorization: Bearer "+("0"*64)+"\"' ] || exit 98\nprintf hit >>"+str(hit)+"\nprintf 200\n")
    mock.chmod(0o755)
    def start():
        return subprocess.Popen(["sh",str(sv/"managed-send.sh"),"--network"],user=u.pw_uid,group=u.pw_gid,extra_groups=[],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def check(code):
        p=start();out,err=p.communicate(timeout=10);assert p.returncode==code,(p.returncode,out,err);assert not out
    check(0);assert hit.read_text()=="hit"
    put("v3-cloud-enabled","0\n");check(2);assert hit.read_text()=="hit"
    put("v3-cloud-enabled","1\n");put("v3-enabled","0\n");check(2)
    put("v3-enabled","1\n")
    collector.write_text("#!/bin/sh\ntouch "+str(started)+"\nwhile [ ! -f "+str(resume)+" ]; do sleep 0.1; done\nprintf '%s\\n' '"+json.dumps(snapshot)+"'\n")
    p=start()
    end=time.monotonic()+4
    while not started.exists() and time.monotonic()<end:time.sleep(.02)
    assert started.exists()
    assert call({"enabled":False})=={"ok":True,"state":"disabled"}
    resume.touch();out,err=p.communicate(timeout=10);assert p.returncode==2,(p.returncode,out,err)
    assert hit.read_text()=="hit"
    assert call({"enabled":True})=={"ok":True,"state":"enabled"}
    collector.write_text("#!/bin/sh\nprintf '%s\\n' 'SECRET_FIXTURE'\n")
    check(3);assert hit.read_text()=="hit"
    print("separate cloud consent and mid-collection revocation before transport PASS")
