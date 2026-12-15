#!/usr/bin/env python3
"""Root-only disposable fixtures for orchestration; no network or device."""
import os,pathlib,pwd,tempfile,subprocess
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-loop-test-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"code";here.mkdir()
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    store=conf/"store";store.mkdir(mode=0o700)
    marker=conf/"enabled";floor=store/"floor"
    calls=d/"calls";calls.write_text("")
    def enable(value):
        marker.write_text(value+"\n");marker.chmod(0o640);os.chown(marker,0,u.pw_gid)
    enable("1");floor.write_text("4.6.4 1 0.1.0-1 "+"0"*64+"\n");floor.chmod(0o600)
    def script(name,body,mode):
        p=here/name;p.write_text("#!/bin/sh\n"+body+"\n");p.chmod(mode)
    facts="4.6.4 25.12.6 mediatek/filogic aarch64_cortex-a53 apk 0.1.0-r1 1800000000 trusted-clock"
    script("rr-update-facts",'echo facts >>"'+str(calls)+'"; echo "'+facts+'"',0o755)
    script("rr-update-drop",'echo acquire >>"'+str(calls)+'"; [ "$#" = 10 ] && [ "$7" = 1 ] && [ "$8" = 0.1.0-1 ]',0o755)
    script("acquire.sh","exit 99",0o644)
    script("protect.sh",'echo protect >>"'+str(calls)+'"; [ "$#" = 11 ] && [ "$1" = --protect ]',0o644)
    def recovery(state):
        script("recover.sh",'echo recover >>"'+str(calls)+'"; printf \'%s\\n\' \'{"state":"'+state+'"}\'',0o644)
    recovery("idle")
    script("rr-time-refresh.sh","exit 99",0o644)
    tick=here/"update-tick.sh"
    tick.write_text((ROOT/"update-tick.sh").read_text().replace("exit 2 # RR_R7_NAND: no automatic update staging\n","").replace("/usr/libexec/rr-diagnostics-v3/lab/update",str(here)).replace("/etc/rr-update",str(conf)).replace("rrupdate","nobody"))
    # rr-update-facts/drop filenames are not changed by account substitution.
    def run(expect,order):
        calls.write_text("")
        r=subprocess.run(["sh",str(tick)],capture_output=True,timeout=10)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert calls.read_text().splitlines()==order,calls.read_text()
    run(0,["facts","recover","acquire","facts","protect","facts","recover"])
    recovery("ready");run(0,["facts","recover"])
    enable("0");run(2,[]);enable("1")
    recovery("idle");script("rr-update-drop",'echo acquire >>"'+str(calls)+'"; exit 6',0o755)
    run(6,["facts","recover","acquire"])
    (here/"rr-update-facts").unlink();run(3,[])
    script("rr-update-facts",'echo facts >>"'+str(calls)+'"; echo "'+facts.replace("trusted-clock","unverified")+'"',0o755)
    run(3,["facts"])
    # Clock-only failure triggers exactly one refresh and a new facts check.
    clock=d/"clock"
    script("rr-update-facts",'echo facts >>"'+str(calls)+'"; [ -f "'+str(clock)+'" ] || exit 4; echo "'+facts+'"',0o755)
    script("rr-time-refresh.sh",'echo refresh >>"'+str(calls)+'"; touch "'+str(clock)+'"',0o644)
    recovery("ready");run(0,["facts","refresh","facts","recover"])
    clock.unlink()
    script("rr-time-refresh.sh",'echo refresh >>"'+str(calls)+'"; exit 3',0o644)
    run(3,["facts","refresh"])
    enable("0");run(2,[]);enable("1")
    # Native launcher compiles and refuses an unprivileged caller and extra arguments.
    target=d/"rr-update-drop"
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(ROOT/"rr-update-drop.c"),"-o",str(target)],check=True)
    assert subprocess.run([str(target)],capture_output=True).returncode==2
    assert subprocess.run([str(target)]+["x"]*10,user=u.pw_uid,group=u.pw_gid,extra_groups=[],capture_output=True).returncode==2
print("RR-11 independent tick sequencing, disabled/missing facts and privilege guard PASS")
