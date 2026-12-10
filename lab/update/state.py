"""RR-11 durable replay floor reference, disposable host filesystem only.

Trusted exclusive owner/worker, no concurrent uncooperative writers. Never runs
a package or changes a live device. No CLI. Power-loss/overlay acceptance separate.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import pathlib
import re
import stat
from contract import PROFILES,MAX_PACKAGE,MAX_MANIFEST,version,verify,select,check_payload
from download import acquire,strict_json,syncdir,write_new

FILES={"manifest.txt":MAX_MANIFEST,"manifest.sig":512,"package.bin":MAX_PACKAGE}
FLOOR_FIELDS={"v","firmware","sequence","version","manifest_sha256"}
def present(p):return os.path.lexists(p)
def directory(p):
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError("unsafe_directory")
def bounded_read(p,limit):
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        s=os.fstat(stream.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1 or not 1<=s.st_size<=limit:
            raise ValueError("unsafe_state_file")
        b=stream.read(limit+1)
        if len(b)!=s.st_size:raise ValueError("changed_state_file")
        return b
def guard(root):
    root=pathlib.Path(root)
    if root.parent!=pathlib.Path("/tmp") or not root.name.startswith("rr-update-fixture-"):
        raise ValueError("fixture_only")
    directory(root)
    if bounded_read(root/".disposable",10)!=b"disposable":raise ValueError("fixture_only")
    return root
def encode(r):
    return json.dumps(r,sort_keys=True,separators=(",",":")).encode()+b"\n"
def read_floor(path,fw):
    raw=bounded_read(path,512)
    r=strict_json(raw)
    if type(r)!=dict or set(r)!=FLOOR_FIELDS or type(r["v"])!=int or r["v"]!=1 or r["firmware"]!=fw or fw not in PROFILES or type(r["sequence"])!=int or not 0<=r["sequence"]<=2147483647:
        raise ValueError("invalid_floor")
    version(r["version"])
    if type(r["manifest_sha256"])!=str or not re.fullmatch(r"[a-f0-9]{64}",r["manifest_sha256"]) or encode(r)!=raw:
        raise ValueError("invalid_floor")
    return r
@contextlib.contextmanager
def locked(root):
    root=guard(root)
    fd=os.open(root/"lock",os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s=os.fstat(fd)
        if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o600 or s.st_nlink!=1 or s.st_size!=0:
            raise ValueError("unsafe_lock")
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise ValueError("busy")
        yield root
    finally:os.close(fd)
def provision_fixture(root,fw,installed,sequence):
    """Test-only trusted owner baseline. Never called by update/recovery."""
    root=guard(root)
    if fw not in PROFILES or type(sequence)!=int or not 0<=sequence<=2147483647:raise ValueError("invalid_baseline")
    version(installed)
    if any(p.name!=".disposable" for p in root.iterdir()):raise ValueError("already_provisioned")
    # Failure between provisioning files is review-only; never reset floor silently.
    write_new(root/"lock",b"")
    write_new(root/"floor.json",encode({"v":1,"firmware":fw,"sequence":sequence,"version":installed,"manifest_sha256":"0"*64}))
    syncdir(root)
def identity(signed,raw):
    return {"v":1,"firmware":signed["firmware"],"sequence":signed["sequence"],
            "version":signed["version"],"manifest_sha256":hashlib.sha256(raw).hexdigest()}
def validate_slot(path,local,now,pubkey,usign):
    directory(path)
    if {p.name for p in path.iterdir()}!=set(FILES):raise ValueError("incomplete_slot")
    data={name:bounded_read(path/name,limit) for name,limit in FILES.items()}
    signed=verify(data["manifest.txt"],data["manifest.sig"],pubkey,usign)
    # Revalidate signature, local profile, expiry, installed version and payload
    # independently of the floor; same-floor recovery is a separate exact match.
    selected=select(signed,local,now,0)
    check_payload(selected,data["package.bin"])
    return identity(signed,data["manifest.txt"]),selected
def advance_floor(root,floor,candidate,checkpoint):
    if candidate["sequence"]<=floor["sequence"] or version(candidate["version"])<=version(floor["version"]):
        raise ValueError("replay_or_downgrade")
    path=root/".floor-next"
    if present(path):
        # A previous interrupted write may be resumed only if byte-exact and valid.
        if read_floor(path,candidate["firmware"])!=candidate:raise ValueError("floor_requires_review")
    else:
        write_new(path,encode(candidate));syncdir(root)
    checkpoint("floor_prepared")
    os.replace(path,root/"floor.json");syncdir(root)
    checkpoint("floor_committed")
def finish(root,local,now,pubkey,usign,checkpoint):
    floor=read_floor(root/"floor.json",local["firmware"])
    path=root/".incoming"
    candidate,selected=validate_slot(path,local,now,pubkey,usign)
    if candidate!=floor:
        advance_floor(root,floor,candidate,checkpoint)
    elif present(root/".floor-next"):
        raise ValueError("floor_requires_review")
    if present(root/"ready"):raise ValueError("slot_requires_review")
    path.rename(root/"ready");syncdir(root)
    checkpoint("ready_committed")
    return {"state":"staged","version":selected["version"],"sequence":selected["sequence"]}
def update_fixture(root,get,local,now,pubkey,usign,checkpoint=lambda phase:None):
    with locked(root) as root:
        floor=read_floor(root/"floor.json",local["firmware"])
        if any(present(root/n) for n in ("ready",".incoming",".floor-next")):raise ValueError("slot_requires_review")
        # No writes to staging/floor on transport or signature error. Retry from
        # scratch, never concatenate an unverified partial HTTP response.
        selected,raw,sig,payload=acquire(get,local,now,floor["sequence"],pubkey,usign)
        if version(selected["version"])<=version(floor["version"]):raise ValueError("replay_or_downgrade")
        pending=root/".incoming";pending.mkdir(mode=0o700);syncdir(root)
        checkpoint("incoming_created")
        for name,data in (("manifest.txt",raw),("manifest.sig",sig),("package.bin",payload)):
            write_new(pending/name,data);syncdir(pending)
            checkpoint(name)
        checkpoint("slot_prepared")
        return finish(root,local,now,pubkey,usign,checkpoint)
def recover_fixture(root,local,now,pubkey,usign,checkpoint=lambda phase:None):
    with locked(root) as root:
        floor=read_floor(root/"floor.json",local["firmware"])
        ready,pending=root/"ready",root/".incoming"
        if present(ready):
            if present(pending) or present(root/".floor-next"):raise ValueError("slot_requires_review")
            candidate,selected=validate_slot(ready,local,now,pubkey,usign)
            if candidate!=floor:raise ValueError("floor_mismatch")
            return {"state":"staged","version":selected["version"],"sequence":selected["sequence"]}
        if present(pending):return finish(root,local,now,pubkey,usign,checkpoint)
        if present(root/".floor-next"):raise ValueError("floor_requires_review")
        return {"state":"idle","sequence":floor["sequence"]}
# No deletion, install, floor reset, automatic trust-key provisioning or live entrypoint.
