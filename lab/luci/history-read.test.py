#!/usr/bin/env python3
"""Root-owned fixtures; actual pinned ucode RPC method body, no live rpcd."""
import pathlib,os,tempfile,subprocess,json
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix="rr-history-read-") as raw:
    d=pathlib.Path(raw);d.chmod(0o700)
    cache=d/"cache";cache.mkdir(mode=0o700)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,65534)
    marker=conf/"v3-enabled";marker.write_text("1\n");os.chown(marker,0,65534);marker.chmod(0o640)
    src=(ROOT/"root/usr/share/rpcd/ucode/rr.diagnostics").read_text().replace("const directory='/tmp/rr-diagnostics-view';","const directory="+json.dumps(str(cache))+";").replace("const policyDirectory='/etc/rr-diagnostics';","const policyDirectory="+json.dumps(str(conf))+";").replace("return {'rr.diagnostics':methods};","printf('%J\\n',methods.history.call({}));")
    script=d/"test.uc";script.write_text(src)
    dst=cache/"history.json"
    snap={"v":3,"telemetry":{"v":1,"uptime_s":123,"mem_total_kib":524288,"mem_available_kib":250000,"load1_milli":250},"inventory":None,"services":None,"network":None}
    def call():
        r=subprocess.run([os.environ["RR_UCODE"],str(script)],capture_output=True,text=True,timeout=4)
        assert r.returncode==0,(r.returncode,r.stderr)
        return json.loads(r.stdout)
    def put(samples):
        dst.write_text(json.dumps({"v":1,"samples":samples}));dst.chmod(0o600)
    assert call()=={"state":"unavailable"}
    rows=[{"observed_wall_s":1700000000+i,"snapshot":snap} for i in range(60)]
    rows[-1]["snapshot"]={**snap,"network":{"v":2,"wan":"up","wan6":"unknown","tailscale_backend":"unknown",
        "dns_listener":"unknown","proxy_listener":"unknown","dns":"resolved","internet":"http_response",
        "tailnet_peer":"not_tested","client_vpn":"not_tested"}}
    put(rows);result=call()
    assert result["state"]=="available" and result["clock"]=="unverified" and len(result["samples"])==60,result
    assert result["samples"][0]["uptime_s"]==123
    assert result["samples"][0]["dns"]=="not_tested"
    assert result["samples"][-1]["dns"]=="resolved" and result["samples"][-1]["internet"]=="http_response"
    assert all("snapshot" not in row and "inventory" not in row for row in result["samples"])
    assert len(json.dumps(result))<=32768
    marker.write_text("0\n");assert call()=={"state":"disabled"}
    marker.write_text("1\n")
    (conf/".v3-policy-next").touch();assert call()=={"state":"disabled"};(conf/".v3-policy-next").unlink()
    put(rows+[rows[0]]);assert call()=={"state":"unavailable"}
    put([{"observed_wall_s":1700000000,"snapshot":{**snap,"raw":"SECRET_FIXTURE"}}]);assert call()=={"state":"unavailable"}
    put(rows);dst.chmod(0o644);assert call()=={"state":"unavailable"}
    dst.unlink();outside=d/"outside";outside.write_text("SECRET_FIXTURE");dst.symlink_to(outside)
    assert call()=={"state":"unavailable"}
    print("read-only 60-sample local history projection and policy gate PASS")
