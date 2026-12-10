#!/usr/bin/env python3
import importlib.util
import pathlib
import tempfile
import os
import shutil
import stat
import json

ROOT=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("activation",ROOT/"activation-plan.py")
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix="rr-activation-fixture-") as raw:
    root=pathlib.Path(raw)
    for src,dst,mode in a.MANIFEST:
        p=root/a.BASE/src;p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT.parent.parent/src,p);p.chmod(0o644)
        (root/dst).parent.mkdir(parents=True,exist_ok=True)
    before=sorted(str(p.relative_to(root)) for p in root.rglob("*"))
    result=a.plan(root)
    assert result["activation_performed"] is False and len(result["files"])==13
    assert sorted(str(p.relative_to(root)) for p in root.rglob("*"))==before
    assert all(x["state"]=="absent" for x in a.rollback_preview(root,result["files"])["files"])
    # Model installation by the owner in disposable fixture only.
    for row in result["files"]:
        p=root/row["destination"];shutil.copyfile(root/row["source"],p);p.chmod(int(row["mode"],8))
    assert all(x["state"]=="unchanged" for x in a.rollback_preview(root,result["files"])["files"])
    try:a.plan(root)
    except ValueError as e:assert str(e)=="destination_exists"
    else:raise AssertionError("overwrite accepted")
    p=root/result["files"][0]["destination"];p.write_text("owner modification")
    assert a.rollback_preview(root,result["files"])["files"][0]["state"]=="review_required"
    p.unlink();p.symlink_to(root/"outside")
    assert a.rollback_preview(root,result["files"])["files"][0]["state"]=="review_required"
    forged=json.loads(json.dumps(result["files"]));forged[0]["destination"]="etc/passwd"
    try:a.rollback_preview(root,forged)
    except ValueError:pass
    else:raise AssertionError("arbitrary path accepted")
    assert p.is_symlink()
    print("read-only activation plan, collision refusal, digest-bound rollback preview PASS")
