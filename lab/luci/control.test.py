#!/usr/bin/env python3
"""Real pinned ucode policy mutation against isolated root-owned fixture only."""
import os, json, pathlib, tempfile, subprocess
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix="rr-policy-") as raw:
    d=pathlib.Path(raw);d.chmod(0o750);os.chown(d,0,65534)
    marker=d/"v3-enabled";nextfile=d/".v3-policy-next"
    source=(ROOT/"root/usr/share/rpcd/ucode/rr.diagnostics.control").read_text().replace("const directory='/etc/rr-diagnostics';","const directory="+json.dumps(raw)+";")
    source=source[:source.rindex("return {'rr.diagnostics.control'")]+"""
import { stdin } from 'fs';
let request=json(stdin.read(2048));
printf('%J\\n',request===null?status():setPolicy(request));
"""
    script=d/"test.uc";script.write_text(source)
    def call(x=None):
        r=subprocess.run([os.environ["RR_UCODE"],str(script)],input=json.dumps(x),text=True,capture_output=True,timeout=4)
        assert r.returncode==0,(r.returncode,r.stderr)
        return json.loads(r.stdout)
    assert call()=={"state":"unavailable"}
    marker.write_text("0\n");os.chown(marker,0,65534);marker.chmod(0o640)
    assert call()=={"state":"disabled"}
    for x in [{"enabled":"true"},{"enabled":1},{"enabled":True,"cmd":"SECRET_FIXTURE"},{},[]]:
        assert call(x)=={"ok":False,"state":"invalid_request"}
    assert marker.read_text()=="0\n"
    result=call({"enabled":True});assert result=={"ok":True,"state":"enabled"},result
    assert marker.read_text()=="1\n" and marker.stat().st_mode&0o777==0o640 and marker.stat().st_gid==65534
    result=call({"enabled":False});assert result=={"ok":True,"state":"disabled"},result
    (d/"v2-enabled").touch()
    assert call({"enabled":True})=={"ok":False,"state":"legacy_conflict"}
    assert marker.read_text()=="0\n"
    (d/"v2-enabled").unlink()
    nextfile.write_text("interrupted")
    assert call()=={"state":"review_required"} and call({"enabled":True})=={"ok":False,"state":"review_required"}
    assert nextfile.read_text()=="interrupted"
    nextfile.unlink()
    marker.chmod(0o644);assert call({"enabled":True})=={"ok":False,"state":"unavailable"}
    marker.unlink();target=d/"outside";target.write_text("UNCHANGED");marker.symlink_to(target)
    assert call({"enabled":True})=={"ok":False,"state":"unavailable"} and target.read_text()=="UNCHANGED"
    print("local policy exact boolean, atomic update, conflict and fail-closed staging PASS")
