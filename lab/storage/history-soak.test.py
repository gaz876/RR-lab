"""Accelerated 12h of minute samples. Actual ucode ring on actual tmpfs."""
import json, os, resource, subprocess, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[2]
ucode=os.environ["RR_UCODE"]
snapshot={"v":3,"telemetry":{"v":1,"uptime_s":1,"mem_total_kib":524288,"mem_available_kib":262144,"load1_milli":500},
          "inventory":None,"services":None,"network":None}
source=(root/"lab/luci/history-append.uc").read_text()
with tempfile.TemporaryDirectory(dir="/dev/shm") as scratch, tempfile.TemporaryDirectory() as sentinel_dir:
    ram=Path(scratch)
    hist=ram/"history.json"
    proc=ram/"append.uc"
    fallback=Path(sentinel_dir)
    (fallback/"marker").write_text("unchanged")
    proc.write_text(source.replace("/tmp/rr-diagnostics-view/history.json",str(hist)).replace("s.uid!==0","s.uid!=="+str(os.getuid())))
    temp=ram/".next"
    def step(body, cap=None):
        def limit():
            resource.setrlimit(resource.RLIMIT_FSIZE,(cap,cap))
        with temp.open("wb") as fd:
            os.chmod(temp,0o600)
            r=subprocess.run([ucode,str(proc)],stdout=fd,input=body,stderr=subprocess.DEVNULL,
                             preexec_fn=limit if cap else None,timeout=4)
        if r.returncode==0:
            assert 0<temp.stat().st_size<=132000
            os.replace(temp,hist)
        else:
            temp.unlink()
        return r.returncode
    for i in range(720):
        snapshot["telemetry"]["uptime_s"]=i
        raw=json.dumps(snapshot).encode()
        assert step(raw)==0
        if i%61==0:
            before=hist.read_bytes()
            assert step(b"{broken")!=0 and hist.read_bytes()==before
            assert step(raw,32)!=0 and hist.read_bytes()==before
    rows=json.loads(hist.read_text())["samples"]
    assert len(rows)==60 and [x["snapshot"]["telemetry"]["uptime_s"] for x in rows]==list(range(660,720))
    assert {x.name for x in ram.iterdir()}=={"history.json","append.uc"}
    assert list(fallback.iterdir())==[fallback/"marker"] and (fallback/"marker").read_text()=="unchanged"
print("720 accelerated minutes, 60-sample cap, parser faults and output exhaustion are atomic")
