#!/usr/bin/env python3
"""Synthetic log strings only. No actual router logs or network."""
import os,pathlib,subprocess,json
script=pathlib.Path(__file__).with_name("vpn-log-classify.uc")
def run(body,expect=0):
    r=subprocess.run([os.environ["RR_UCODE"],str(script)],input=body,text=True,capture_output=True,timeout=4)
    assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
    assert "SECRET_FIXTURE" not in r.stdout+r.stderr
    if expect:assert not r.stdout;return None
    return json.loads(r.stdout)
def line(tag,msg,level="err"):
    return "Sun Aug 23 20:01:31 2026 daemon."+level+" "+tag+": "+msg+"\n"
raw="".join([
    line("podkop[12]","Package 'sing-box' is not installed. Aborted."),
    line("podkop[12]","Package 'sing-box' version (1.0) is lower than the required minimum (2.0). Aborted."),
    line("podkop","Outbound section not found. SECRET_FIXTURE"),
    line("podkop[12]","Detected https-dns-proxy in DHCP config. Edit /etc/config/dhcp"),
    line("podkop[12]","Download https://SECRET_FIXTURE.invalid list failed"),
    line("sing-box[13]","ERROR[1] router: missing fakeip record, try enable experimental.cache_file"),
    line("sing-box[13]","ERROR dns: exchange failed for SECRET_FIXTURE.invalid"),
    line("sing-box[13]","ERROR outbound: x509: certificate signed by unknown authority SECRET_FIXTURE"),
    line("sing-box[13]","ERROR outbound: i/o timeout SECRET_FIXTURE"),
    line("sing-box[13]","ERROR outbound: connection refused SECRET_FIXTURE"),
    line("podkop[12]","unrecognized SECRET_FIXTURE"),
    line("sing-box[13]","unrecognized SECRET_FIXTURE"),
    line("dnsmasq[5]","ERROR dns: exchange failed"),
    line("sing-box[13]","ERROR dns: exchange failed","info"),
    "SECRET_FIXTURE continuation fake log\n",
])
r=run(raw)
assert r["matched_lines"]==12,r
assert len(r["counts"])==12 and all(v==1 for v in r["counts"].values()),r
assert run(line("podkop[12]","hello","info"))["matched_lines"]==0
assert run(line("sing-box[13]","ERROR dns: exchange failed")*300)["matched_lines"]==300
run(line("sing-box[13]","ERROR dns: exchange failed")*301,3)
run("x"*65537,3)
run("x"*2049,3)
print("bounded VPN log pattern classification, fixed aggregate and secret omission PASS")
