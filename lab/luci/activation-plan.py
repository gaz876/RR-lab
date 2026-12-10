#!/usr/bin/env python3
"""Offline activation/rollback planning only. Never mutates the input filesystem."""
import hashlib
import json
import os
import pathlib
import stat
import sys

BASE = "usr/libexec/rr-diagnostics-v3"
MANIFEST = [
    ("lab/luci/rr-diagnostics-v3.init","etc/init.d/rr-diagnostics-v3",0o755),
]
for name in ("rr.diagnostics","rr.diagnostics.control","rr.diagnostics.cloud"):
    path="usr/share/rpcd/ucode/"+name
    MANIFEST.append(("lab/luci/root/"+path,path,0o644))
for name in ("luci-app-rr-diagnostics","luci-app-rr-diagnostics-control","luci-app-rr-diagnostics-cloud"):
    for folder in ("usr/share/rpcd/acl.d","usr/share/luci/menu.d"):
        path=folder+"/"+name+".json"
        MANIFEST.append(("lab/luci/root/"+path,path,0o644))
for name in ("rr-diagnostics","rr-diagnostics-control","rr-diagnostics-cloud"):
    path="www/luci-static/resources/view/status/"+name+".js"
    MANIFEST.append(("lab/luci/root/"+path,path,0o644))

def secure_path(root,relative,missing=False):
    """Reject symlink/non-directory/writable or non-root parent, including fixture root."""
    p=root
    for part in pathlib.PurePosixPath(relative).parts[:-1]:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or s.st_mode&0o022:
            raise ValueError("unsafe_parent")
        p=p/part
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=0 or s.st_mode&0o022:
        raise ValueError("unsafe_parent")
    p=p/pathlib.PurePosixPath(relative).name
    try:s=p.lstat()
    except FileNotFoundError:
        if missing:return p,None
        raise
    if not stat.S_ISREG(s.st_mode) or s.st_uid!=0 or s.st_nlink!=1 or s.st_mode&0o022:
        raise ValueError("unsafe_file")
    return p,s

def digest(p,s):
    if s.st_size>65536:raise ValueError("oversize_template")
    with p.open("rb") as f:raw=f.read(65537)
    if len(raw)!=s.st_size:raise ValueError("changed_file")
    return hashlib.sha256(raw).hexdigest()

def plan(root):
    root=pathlib.Path(root)
    rows=[]
    for src,dst,mode in MANIFEST:
        p,s=secure_path(root,BASE+"/"+src)
        if stat.S_IMODE(s.st_mode)!=0o644:raise ValueError("unsafe_source_mode")
        sha=digest(p,s)
        q,t=secure_path(root,dst,missing=True)
        if t is not None:raise ValueError("destination_exists")
        rows.append({"source":BASE+"/"+src,"destination":dst,"mode":format(mode,"04o"),"sha256":sha})
    # Explicitly no automatic overwrite, rollback deletion or service command.
    return {"v":1,"state":"new_paths_only","files":rows,"activation_performed":False}

def rollback_preview(root,rows):
    """Only mark unchanged installed files eligible; never delete."""
    if type(rows)!=list or len(rows)!=len(MANIFEST):raise ValueError("invalid_manifest")
    out=[]
    for row,(src,dst,mode) in zip(rows,MANIFEST):
        if type(row)!=dict or set(row)!={"source","destination","mode","sha256"} or row["source"]!=BASE+"/"+src or row["destination"]!=dst or row["mode"]!=format(mode,"04o") or not isinstance(row["sha256"],str) or len(row["sha256"])!=64 or any(c not in "0123456789abcdef" for c in row["sha256"]):
            raise ValueError("invalid_manifest")
        try:
            q,s=secure_path(pathlib.Path(root),dst,missing=True)
            state="absent" if s is None else "unchanged" if stat.S_IMODE(s.st_mode)==mode and digest(q,s)==row["sha256"] else "review_required"
        except (OSError,ValueError):
            state="review_required"
        out.append({"destination":dst,"state":state})
    return {"v":1,"files":out,"rollback_performed":False}

if __name__=="__main__":
    # Explicit offline root only; never inspect a live router or arbitrary owner secrets.
    if len(sys.argv)!=3 or sys.argv[1]!="--offline-plan" or not sys.argv[2].startswith("/tmp/rr-activation-fixture-"):
        sys.exit(2)
    try:print(json.dumps(plan(sys.argv[2]),sort_keys=True))
    except (OSError,ValueError):sys.exit(3)
