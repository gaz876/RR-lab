#!/usr/bin/env python3
"""Real pinned ucode, 60-snapshot rolling RAM history in disposable root fixture."""
import os,pathlib,tempfile,subprocess,pwd,json
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-history-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"lab";here.mkdir()
    cfg=d/"conf";cfg.mkdir(mode=0o750);os.chown(cfg,0,u.pw_gid)
    cache=d/"cache";cache.mkdir(mode=0o700);(cache/".tick-lock").mkdir(mode=0o700)
    bin=d/"bin";bin.mkdir();(bin/"ucode").symlink_to(os.environ["RR_UCODE"])
    marker=cfg/"v3-enabled";marker.write_text("1\n");os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    for name in ("history-append.sh","history-append.uc","cache-policy.sh"):
        (here/name).write_text((ROOT/name).read_text().replace("    rr_ram_ready || return 1\n","").replace("/tmp/rr-diagnostics-view",str(cache)).replace("/etc/rr-diagnostics",str(cfg)).replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    dst=cache/"history.json"
    snap={"v":3,"telemetry":{"v":1,"uptime_s":0,"mem_total_kib":524288,"mem_available_kib":250000,"load1_milli":250},"inventory":None,"services":None,"network":None}
    def call(x,expect=0):
        r=subprocess.run(["sh",str(here/"history-append.sh")],input=json.dumps(x),text=True,capture_output=True,timeout=6)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert not r.stdout
    for i in range(65):
        snap["telemetry"]["uptime_s"]=i
        call(snap)
    rows=json.loads(dst.read_bytes())["samples"]
    assert len(rows)==60 and [r["snapshot"]["telemetry"]["uptime_s"] for r in rows]==list(range(5,65))
    assert all(type(r["observed_wall_s"]) is int for r in rows)
    assert dst.stat().st_mode&0o777==0o600 and dst.stat().st_size<=132000
    prior=dst.read_bytes()
    call({**snap,"raw":"SECRET_FIXTURE"},3);assert dst.read_bytes()==prior
    marker.write_text("0\n");call(snap,2);assert dst.read_bytes()==prior
    marker.write_text("1\n")
    staging=cache/".history-next";staging.write_text("abandoned")
    call(snap,3);assert staging.read_text()=="abandoned" and dst.read_bytes()==prior
    staging.unlink()
    dst.write_text('{"v":1,"samples":[{"raw":"SECRET_FIXTURE"}]}');dst.chmod(0o600)
    corrupt=dst.read_bytes();call(snap,3);assert dst.read_bytes()==corrupt
    dst.unlink();outside=d/"outside";outside.write_text("untouched");dst.symlink_to(outside)
    call(snap,3);assert outside.read_text()=="untouched"
    print("60-sample RAM history rotation, invalid/disabled/staging/symlink refusal PASS")
