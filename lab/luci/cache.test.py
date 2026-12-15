#!/usr/bin/env python3
"""Root harness on ephemeral CI only; real native privilege drop to nobody, synthetic collector."""
import json, os, pathlib, pwd, shutil, subprocess, tempfile
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
ucode=os.environ["RR_UCODE"]
user=pwd.getpwnam("nobody")
assert user.pw_uid>0 and user.pw_gid>0
snapshot={"v":3,"telemetry":{"v":1,"uptime_s":123,"mem_total_kib":524288,"mem_available_kib":250000,"load1_milli":250},"inventory":None,"services":None,"network":None}
with tempfile.TemporaryDirectory(prefix="rr-cache-fixture-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"lab"/"luci";here.mkdir(parents=True)
    (d/"lab"/"snapshot-v3").mkdir()
    config=d/"config";config.mkdir(mode=0o750);os.chown(config,0,user.pw_gid)
    cache=d/"cache";cache.mkdir(mode=0o700)
    bin=d/"bin";bin.mkdir();(bin/"ucode").symlink_to(ucode)
    marker=config/"v3-enabled"
    def enable(value="1\n"):
        marker.write_text(value);os.chown(marker,0,user.pw_gid);marker.chmod(0o640)
    enable()
    for name in ["cache-policy.sh","collect-unprivileged.sh","cache-tick.sh","publish.sh","publish.uc","cache-loop.sh"]:
        text=(ROOT/name).read_text().replace("    rr_ram_ready || return 1\n","").replace("/usr/libexec/rr-diagnostics-v3/lab/luci",str(here)).replace("/tmp/rr-diagnostics-view",str(cache)).replace("/etc/rr-diagnostics",str(config)).replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin")
        (here/name).write_text(text)
    # Build the actual helper; fixture changes fixed path and dedicated account only.
    source=(ROOT/'drop-privileges.c').read_text().replace('/usr/libexec/rr-diagnostics-v3/lab/luci',str(here)).replace('getpwnam("rrdiag")','getpwnam("nobody")').replace('getgrnam("rrdiag")','getgrnam("'+__import__('grp').getgrgid(user.pw_gid).gr_name+'")')
    c=d/'drop.c';c.write_text(source)
    helper=here/'drop-privileges'
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O2',str(c),'-o',str(helper)],check=True)
    helper.chmod(0o755)
    collector=d/"lab"/"snapshot-v3"/"collect.sh"
    collector.write_text("#!/bin/sh\n[ \"$(id -u)\" = "+str(user.pw_uid)+" ] || exit 99\n[ \"$(id -g)\" = "+str(user.pw_gid)+" ] || exit 98\nprintf '%s\\n' '"+json.dumps(snapshot)+"'\n")
    dst=cache/"snapshot.json"
    def tick(expect):
        r=subprocess.run(["sh",str(here/"cache-tick.sh")],capture_output=True,timeout=12)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert not r.stdout
    # Helper accepts no user-supplied arguments, and direct root collector invocation is refused.
    assert subprocess.run([str(helper),"extra"],capture_output=True,timeout=3).returncode==2
    # Direct root invocation must never run the collector.
    r=subprocess.run(["sh",str(here/"collect-unprivileged.sh")],capture_output=True,timeout=3)
    assert r.returncode==3 and not r.stdout
    helper.chmod(0o4755);tick(3);assert not dst.exists();helper.chmod(0o755)
    tick(0);assert json.loads(dst.read_text())==snapshot
    assert dst.stat().st_uid==0 and dst.stat().st_mode&0o777==0o600
    before=dst.stat().st_ino
    enable("0\n");tick(2);assert dst.stat().st_ino==before
    enable();(config/"v2-enabled").touch();tick(2);(config/"v2-enabled").unlink()
    (cache/".tick-lock").mkdir();tick(6);(cache/".tick-lock").rmdir()
    # Synchronize with actual non-root child start.
    sync=d/"sync";sync.mkdir(mode=0o700);os.chown(sync,user.pw_uid,user.pw_gid)
    started=sync/"started"
    collector.write_text("#!/bin/sh\n[ \"$(id -u)\" = "+str(user.pw_uid)+" ] || exit 99\n[ \"$(awk '/^NoNewPrivs:/ {print $2}' /proc/self/status)\" = 1 ] || exit 97\n[ \"$(awk '/^Groups:/ {print NF}' /proc/self/status)\" = 1 ] || exit 96\ntouch "+str(started)+"\nsleep 2\nprintf '%s\\n' '"+json.dumps(snapshot)+"'\n")
    before=dst.stat().st_ino
    p=subprocess.Popen(["sh",str(here/"cache-tick.sh")],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    import time
    end=time.monotonic()+3
    while not started.exists() and time.monotonic()<end:time.sleep(.02)
    assert started.exists()
    enable("0\n")
    p.communicate(timeout=10);assert p.returncode==2,p.returncode
    assert dst.stat().st_ino==before
    enable()
    collector.write_text("#!/bin/sh\nprintf '%s\\n' 'SECRET_FIXTURE'\n")
    tick(3);assert dst.stat().st_ino==before
    assert sorted(x.name for x in cache.iterdir())==["snapshot.json"]
    print("privilege drop, fixed IPC, policy gate, overlap and invalid snapshot PASS")
