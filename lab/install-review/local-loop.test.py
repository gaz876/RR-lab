"""Disposable fixture for local-only scheduler and boot cache recreation."""
import os,pathlib,subprocess,tempfile,time,signal,shutil
assert os.geteuid()==0
root=pathlib.Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="rr-boot-pilot-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";usr=d/"usr";tmp=d/"tmp";mock=d/"bin"
    base=usr/"libexec/rr-diagnostics-v3";here=base/"lab/luci"
    for p in (etc,usr,usr/"libexec",base,base/"lab",here,tmp,mock):p.mkdir(mode=0o755)
    tmp.chmod(0o1777)
    conf=etc/"rr-diagnostics";conf.mkdir(mode=0o750);os.chown(conf,0,65534)
    for name,value in (("v3-enabled","1\n"),("v3-cloud-enabled","0\n")):
        p=conf/name;p.write_text(value);os.chown(p,0,65534);p.chmod(0o640)
    cache=tmp/"rr-diagnostics-view"
    for name in ("unified-tick.sh","cache-policy.sh","publish.sh","publish.uc","history-append.sh","history-append.uc","drop-privileges"):
        p=here/name;p.write_text("exit 0\n");p.chmod(0o755 if name=="drop-privileges" else 0o644)
    (here/"cache-policy.sh").write_text("rr_ram_ready() { return 0; }\n")
    idcmd=mock/"id";idcmd.write_text('#!/bin/sh\ncase "$*" in "-u") echo 0;; "-u rrdiag"|"-g rrdiag") echo 65534;; *) exit 1;; esac\n');idcmd.chmod(0o755)
    s=(root/"lab/pilot/local-loop.sh").read_text()
    s=s.replace("/tmp",str(tmp)).replace("/etc",str(etc)).replace("/usr/libexec",str(usr/"libexec")).replace(" /usr "," "+str(usr)+" ").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(mock)+":/usr/sbin:/usr/bin:/sbin:/bin")
    s=s.replace('sleep "$delay" &','sleep 0.1 &')
    p=d/"loop.sh";p.write_text(s)
    def run(rc,*args):
        r=subprocess.run(["/bin/sh",str(p),*args],capture_output=True,timeout=5)
        assert r.returncode==rc,(args,r.returncode,r.stdout,r.stderr)
    run(0,"--prepare-boot");assert cache.stat().st_mode&0o777==0o700
    run(0,"--prepare-boot")
    shutil.rmtree(cache);run(0,"--prepare-boot");assert cache.is_dir()
    lock=cache/".tick-lock";lock.mkdir();run(3,"--prepare-boot");lock.rmdir()
    gate=etc/"rr-install-in-progress";gate.symlink_to(d/"missing");run(3,"--prepare-boot");gate.unlink()
    cloud=conf/"v3-cloud-enabled";cloud.write_text("1\n");run(3,"--prepare-boot");cloud.write_text("0\n")
    stamp=d/"ticks";started=d/"started";finished=d/"finished"
    tick=here/"unified-tick.sh"
    tick.write_text("test \"$#\" = 1 && test \"$1\" = --local-only || exit 2\nprintf '%s\\n' \"$1\" >> '"+str(stamp)+"'\ntouch '"+str(started)+"'\nsleep 0.3\ntouch '"+str(finished)+"'\n")
    proc=subprocess.Popen(["/bin/sh",str(p),"--run"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        until=time.monotonic()+3
        while not started.exists() and time.monotonic()<until:time.sleep(.01)
        assert started.exists()
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=3)==0 and finished.exists()
        assert stamp.read_text()=="--local-only\n"
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    # Init template intentionally uses fixed local runner, not unified cloud loop.
    init=(root/"lab/pilot/rr-diagnostics-v3.local.init").read_text()
    assert 'procd_set_param command /bin/sh "$runner" --run' in init and '--prepare-boot' in init
print("RR pilot boot cache recreation, local-only loop and graceful drain PASS")
