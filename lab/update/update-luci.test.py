#!/usr/bin/env python3
"""Actual pinned ucode, disposable policy and status fixture only."""
import os,pathlib,pwd,tempfile,subprocess,shutil,json
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-update-ui-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    tmp=d/"protected";tmp.mkdir(mode=0o700)
    store=conf/"store";store.mkdir(mode=0o700)
    marker=conf/"enabled"
    build=pathlib.Path(os.environ["RR_UCODE_BUILD"])
    helper=d/"rr-update-policy"
    source=(ROOT/"rr-update-policy.c").read_text().replace('"/etc/rr-update"','"'+str(conf)+'"').replace('"rrupdate"','"nobody"')
    (d/"policy.c").write_text(source)
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(d/"policy.c"),"-o",str(helper)],check=True)
    src=(ROOT/"luci/root/usr/share/rpcd/ucode/rr.update.control").read_text().replace("'/etc/rr-update'",json.dumps(str(conf))).replace("'/tmp/rr-update-protected'",json.dumps(str(tmp))).replace("/usr/libexec/rr-diagnostics-v3/lab/update/rr-update-policy",str(helper))
    src=src[:src.rindex("return {'rr.update.control'")]+"""
import { stdin } from 'fs';
let request=json(stdin.read(2048));
printf('%J\\n',request===null?status():setPolicy(request));
"""
    script=d/"test.uc";script.write_text(src)
    def call(x=None):
        env=dict(os.environ,LD_LIBRARY_PATH=str(build))
        r=subprocess.run([str(build/"ucode"),"-L",str(build/"*.so"),str(script)],input=json.dumps(x),text=True,capture_output=True,timeout=4,env=env)
        assert r.returncode==0,(r.returncode,r.stderr)
        return json.loads(r.stdout)
    assert call()["policy"]=="unavailable"
    marker.write_text("0\n");os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    floor=store/"floor";floor.write_text("fixture\n");floor.chmod(0o600)
    assert call()==dict(policy="disabled",storage="empty",clock="anchor_missing")
    for x in [{"enabled":"true"},{"enabled":1},{"enabled":True,"cmd":"fixture"},{},[]]:
        assert call(x)==dict(ok=False,state="invalid_request")
    assert call({"enabled":True})==dict(ok=True,state="enabled")
    assert marker.read_bytes()==b"1\n" and marker.stat().st_gid==u.pw_gid
    assert call({"enabled":False})==dict(ok=True,state="disabled")
    (store/"ready").mkdir(mode=0o700);assert call()["storage"]=="staged_unverified"
    (store/".pending").mkdir(mode=0o700);assert call()["storage"]=="review_required"
    (store/"ready").rmdir();assert call()["storage"]=="pending_unverified"
    anchor=tmp/"clock";anchor.write_text("fixture\n");anchor.chmod(0o600)
    assert call()["clock"]=="anchor_present"
    nextfile=conf/".enabled-next";nextfile.write_text("interrupted")
    assert call()["policy"]=="review_required"
    assert call({"enabled":True})==dict(ok=False,state="review_required")
    assert nextfile.read_text()=="interrupted";nextfile.unlink()
    assert not (conf/".policy-value").exists() and not nextfile.exists()
    # Abandoned transaction cannot be silently resumed or overwritten.
    (conf/".policy-value").write_text("interrupted")
    assert call()["policy"]=="review_required"
    assert call({"enabled":True})==dict(ok=False,state="review_required")
    (conf/".policy-value").unlink()
    assert subprocess.run([str(helper),"--enable"],user=u.pw_uid,group=u.pw_gid,extra_groups=[],capture_output=True).returncode==2
    assert subprocess.run([str(helper),"--unknown"],capture_output=True).returncode==2
    assert call({"enabled":False})==dict(ok=True,state="disabled")
    marker.chmod(0o644);assert call({"enabled":True})==dict(ok=False,state="unavailable")
    marker.unlink();outside=d/"outside";outside.write_text("unchanged");marker.symlink_to(outside)
    assert call({"enabled":True})==dict(ok=False,state="unavailable") and outside.read_text()=="unchanged"
print("RR-11 separate update RPC policy and non-authoritative status PASS")
