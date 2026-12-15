#!/usr/bin/env python3
"""Root-only disposable fixtures. Actual shell signals; procd registration mocked."""
import os, pathlib, pwd, subprocess, tempfile, time, signal
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-life-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    base=d/"pkg";here=base/"lab"/"luci";here.mkdir(parents=True)
    for p in (base,base/"lab",here):p.chmod(0o755)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    cache=d/"cache";cache.mkdir(mode=0o700)
    bin=d/"bin";bin.mkdir();(bin/"ucode").symlink_to(os.environ["RR_UCODE"])
    def patch(s):
        return s.replace("/usr/libexec/rr-diagnostics-v3",str(base)).replace("/etc/rr-diagnostics",str(conf)).replace("/tmp/rr-diagnostics-view",str(cache)).replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin")
    for name in ["unified-loop.sh","cache-policy.sh","publish.sh","publish.uc","unified-tick.sh","history-append.sh","history-append.uc"]:
        p=here/name;p.write_text(patch((ROOT/name).read_text().replace("    rr_ram_ready || return 1\n","")));p.chmod(0o644)
    helper=here/"drop-privileges";helper.write_text("fixture\n");helper.chmod(0o755)
    marker=conf/"v3-enabled"
    def setmarker(value):
        marker.write_text(value+"\n");os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    init=d/"init";init.write_text(patch((ROOT/"rr-diagnostics-v3.init").read_text()))
    harness=d/"harness"
    harness.write_text("""#!/bin/sh
. "$1"
shift
procd_open_instance(){ printf 'open\\n'; }
procd_set_param(){ printf 'param %s\\n' "$*"; }
procd_close_instance(){ printf 'close\\n'; }
start_service "$@"
""")
    def start(expect,*args):
        r=subprocess.run(["sh",str(harness),str(init),*args],env={**os.environ,"PATH":str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"},capture_output=True,text=True,timeout=4)
        assert r.returncode==expect,(r.returncode,r.stdout,r.stderr)
        if expect:assert r.stdout==""
        return r.stdout
    start(1)
    setmarker("0")
    expected="open\nparam command /bin/sh "+str(here/"unified-loop.sh")+"\nparam term_timeout 145\nparam limits core=0 0 nofile=64 64\nparam nice 10\nclose\n"
    assert start(0)==expected # disabled service can idle; no collection or upload
    setmarker("1");assert start(0)==expected
    start(1,"extra")
    (conf/"v2-enabled").touch();start(1);(conf/"v2-enabled").unlink()
    (conf/".v3-policy-next").touch();start(1);(conf/".v3-policy-next").unlink()
    (cache/".tick-lock").mkdir();start(1);(cache/".tick-lock").rmdir()
    helper.chmod(0o4755);start(1);helper.chmod(0o755)
    (here/"publish.uc").chmod(0o666);start(1);(here/"publish.uc").chmod(0o644)
    (here/"history-append.uc").chmod(0o666);start(1);(here/"history-append.uc").chmod(0o644)
    cache.chmod(0o777);start(1);cache.chmod(0o700)
    print("v3 inert init registration and unsafe prerequisite rejection PASS")

    calls=d/"calls";started=d/"started";resume=d/"resume";finished=d/"finished";sleeper=d/"sleeper";delays=d/"delays"
    tick=here/"unified-tick.sh"
    tick.write_text("#!/bin/sh\nprintf '%s\\n' \"$1\" >>"+str(calls)+"\ntouch "+str(started)+"\nwhile [ ! -f "+str(resume)+" ]; do /bin/sleep .05; done\ntouch "+str(finished)+"\nexit 0\n")
    mock=bin/"sleep";mock.write_text("#!/bin/sh\nprintf '%s\\n' \"$1\" >>"+str(delays)+"\nprintf '%s\\n' \"$$\" >"+str(sleeper)+"\nexec /bin/sleep 120\n");mock.chmod(0o755)
    def until(path):
        end=time.monotonic()+5
        while not path.exists() and time.monotonic()<end:time.sleep(.02)
        assert path.exists(),path
    def launch():
        return subprocess.Popen(["sh",str(here/"unified-loop.sh")],stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    def finish(p):
        try:
            out,err=p.communicate(timeout=6);assert p.returncode==0,(p.returncode,out,err)
        finally:
            if p.poll() is None:os.killpg(p.pid,signal.SIGKILL);p.communicate()
    setmarker("1")
    proc=launch()
    try:
        until(started);proc.send_signal(signal.SIGTERM)
        time.sleep(.15);assert proc.poll() is None and not finished.exists()
        resume.touch();finish(proc)
        assert finished.exists() and calls.read_text()=="--allow-cloud\n" and not delays.exists()
    finally:
        if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.communicate()
    # While idle, TERM must cancel and reap sleep, without beginning a further tick.
    calls.unlink();started.unlink();finished.unlink()
    proc=launch()
    try:
        until(sleeper);pid=int(sleeper.read_text())
        proc.send_signal(signal.SIGTERM);finish(proc)
        assert calls.read_text()=="--allow-cloud\n" and delays.read_text()=="60\n"
        try:os.kill(pid,0)
        except ProcessLookupError:pass
        else:raise AssertionError("idle sleeper survived")
    finally:
        if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.communicate()
    calls.unlink();sleeper.unlink();delays.unlink();setmarker("0")
    proc=launch()
    try:
        until(sleeper);proc.send_signal(signal.SIGTERM);finish(proc)
        assert not calls.exists() and delays.read_text()=="15\n"
    finally:
        if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL);proc.communicate()
    print("TERM drains active tick, cancels idle sleep, disabled gate PASS")
