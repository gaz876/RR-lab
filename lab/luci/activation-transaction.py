#!/usr/bin/env python3
"""CI-only transaction model. No command-line installer or router dependencies.

Assumes a trusted local root, no concurrent owner/service/package changes, and
one filesystem supporting fsync and hard links. No service is started/reloaded.
"""
import hashlib
import importlib.util
import json
import os
import pathlib
import stat

spec=importlib.util.spec_from_file_location("activation_plan",pathlib.Path(__file__).with_name("activation-plan.py"))
planmod=importlib.util.module_from_spec(spec);spec.loader.exec_module(planmod)
JOURNAL=".rr-v3-transaction"
FIXTURE=".rr-disposable-test"

def guard(root):
    root=pathlib.Path(root)
    if os.geteuid()!=0 or root.parent!=pathlib.Path("/tmp") or not root.name.startswith("rr-activation-fixture-"):
        raise ValueError("fixture_only")
    s=root.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError("unsafe_fixture")
    p,s=planmod.secure_path(root,FIXTURE)
    if stat.S_IMODE(s.st_mode)!=0o600 or s.st_size!=10 or p.read_bytes()!=b"disposable":
        raise ValueError("fixture_only")
    return root

def syncdir(p):
    fd=os.open(p,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def write_new(p,data,mode):
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    with os.fdopen(fd,"wb") as stream:
        os.fchmod(stream.fileno(),mode)
        stream.write(data);stream.flush();os.fsync(stream.fileno())
    syncdir(p.parent)

def journal_dir(root):
    p=root/JOURNAL;s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError("unsafe_journal")
    return p

def safe_parent(root,dst):
    # Reuse the planner's directory checks, but allow a temporary two-link target.
    p=root
    for part in pathlib.PurePosixPath(dst).parts[:-1]:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or s.st_mode&0o022:
            raise ValueError("unsafe_parent")
        p=p/part
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or s.st_mode&0o022:
        raise ValueError("unsafe_parent")
    return root/dst

def owned(p,row):
    try:s=p.lstat()
    except FileNotFoundError:return False
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=0 or stat.S_IMODE(s.st_mode)!=int(row["mode"],8) or s.st_nlink not in (1,2):
        raise ValueError("review_required")
    if (s.st_dev,s.st_ino)!=(row["dev"],row["ino"]) or planmod.digest(p,s)!=row["sha256"]:
        raise ValueError("review_required")
    return True

def read_journal(root):
    j=journal_dir(root)
    p,s=planmod.secure_path(root,JOURNAL+"/manifest.json")
    if stat.S_IMODE(s.st_mode)!=0o600 or s.st_size>16384:raise ValueError("unsafe_manifest")
    data=json.loads(p.read_bytes())
    if type(data)!=dict or set(data)!={"v","files"} or data["v"]!=1 or type(data["files"])!=list or len(data["files"])!=len(planmod.MANIFEST):
        raise ValueError("invalid_manifest")
    for row,(src,dst,mode) in zip(data["files"],planmod.MANIFEST):
        if type(row)!=dict or set(row)!={"source","destination","mode","sha256","dev","ino"}:
            raise ValueError("invalid_manifest")
        if row["source"]!=planmod.BASE+"/"+src or row["destination"]!=dst or row["mode"]!=format(mode,"04o"):
            raise ValueError("invalid_manifest")
        sha=row["sha256"]
        if type(sha)!=str or len(sha)!=64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("invalid_manifest")
        if type(row["dev"])!=int or row["dev"]<0 or type(row["ino"])!=int or row["ino"]<=0:
            raise ValueError("invalid_manifest")
    return j,data["files"]

def activate_fixture(root,checkpoint=lambda phase,i:None):
    root=guard(root)
    rows=planmod.plan(root)["files"]
    j=root/JOURNAL
    j.mkdir(mode=0o700);syncdir(root) # exclusive; no automatic retry
    for i,row in enumerate(rows):
        p,s=planmod.secure_path(root,row["source"])
        raw=p.read_bytes()
        if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise ValueError("source_changed")
        stage=j/("stage-%02d"%i)
        write_new(stage,raw,int(row["mode"],8))
        st=stage.lstat();row.update(dev=st.st_dev,ino=st.st_ino)
    # Durable intent precedes ALL destination changes.
    write_new(j/"manifest.json",json.dumps({"v":1,"files":rows},sort_keys=True).encode(),0o600)
    checkpoint("prepared",-1)
    for i,row in enumerate(rows):
        dst=safe_parent(root,row["destination"]);stage=j/("stage-%02d"%i)
        if not owned(stage,row):raise ValueError("stage_missing")
        # Hard link is a no-replace publish; EXDEV/collision fails without overwrite.
        os.link(stage,dst,follow_symlinks=False);syncdir(dst.parent)
        checkpoint("linked",i)
        if not owned(dst,row):raise ValueError("publish_failed")
        stage.unlink();syncdir(j)
        checkpoint("published",i)
    # Recheck the whole fixed set before writing commit marker.
    for row in rows:
        dst=safe_parent(root,row["destination"])
        if not owned(dst,row) or dst.lstat().st_nlink!=1:raise ValueError("publish_failed")
    write_new(j/"committed",b"1\n",0o600)
    return {"state":"committed","count":len(rows)}

def rollback_fixture(root,checkpoint=lambda phase,i:None):
    root=guard(root);j,rows=read_journal(root)
    # Fail closed on any unexpected target or stage before deleting ANY file.
    # Trusted local root must not concurrently edit paths; no live usage.
    paths=[]
    for i,row in enumerate(rows):
        dst=safe_parent(root,row["destination"]);stage=j/("stage-%02d"%i)
        a,b=owned(dst,row),owned(stage,row)
        expected=int(a)+int(b)
        for p,present in ((dst,a),(stage,b)):
            if present and p.lstat().st_nlink!=expected:raise ValueError("review_required")
        paths.append((dst,stage,a,b,row))
    for i,(dst,stage,a,b,row) in enumerate(paths):
        if a:
            if not owned(dst,row):raise ValueError("review_required")
            dst.unlink();syncdir(dst.parent)
            checkpoint("removed",i)
        if b:
            if not owned(stage,row):raise ValueError("review_required")
            stage.unlink();syncdir(j)
    marker=j/"rolled-back"
    try:write_new(marker,b"1\n",0o600)
    except FileExistsError:
        p,s=planmod.secure_path(root,JOURNAL+"/rolled-back")
        if stat.S_IMODE(s.st_mode)!=0o600 or s.st_size!=2 or p.read_bytes()!=b"1\n":raise ValueError("review_required")
    return {"state":"rolled_back","count":len(rows)}

# Deliberately no CLI entrypoint or integration in the target package.
