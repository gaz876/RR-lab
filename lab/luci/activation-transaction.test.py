#!/usr/bin/env python3
"""Real process exits at every publish boundary, disposable Linux fixture only."""
import importlib.util, pathlib, os, tempfile, shutil
ROOT=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("transaction",ROOT/"activation-transaction.py")
tx=importlib.util.module_from_spec(spec);spec.loader.exec_module(tx)
assert os.geteuid()==0
def fixture():
    tmp=tempfile.TemporaryDirectory(prefix="rr-activation-fixture-",dir="/tmp")
    root=pathlib.Path(tmp.name)
    (root/tx.FIXTURE).write_bytes(b"disposable");(root/tx.FIXTURE).chmod(0o600)
    for src,dst,mode in tx.planmod.MANIFEST:
        p=root/tx.planmod.BASE/src;p.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT.parent.parent/src,p);p.chmod(0o644)
        (root/dst).parent.mkdir(parents=True,exist_ok=True)
    (root/"etc/owner-fixture").write_bytes(b"untouched")
    return tmp,root
def crash(call,phase,index):
    pid=os.fork()
    if pid==0:
        try:
            def point(p,i):
                if (p,i)==(phase,index):os._exit(77)
            call(point)
        except BaseException:os._exit(99)
        os._exit(98)
    _,status=os.waitpid(pid,0)
    assert os.waitstatus_to_exitcode(status)==77,(phase,index,status)
def absent(root):
    assert all(not (root/dst).exists() for _,dst,_ in tx.planmod.MANIFEST)
    assert (root/"etc/owner-fixture").read_bytes()==b"untouched"
n=len(tx.planmod.MANIFEST)
# Each actual process exit after durable intent, link, and stage removal.
for phase,index in [("prepared",-1)]+[(p,i) for i in range(n) for p in ("linked","published")]:
    tmp,root=fixture()
    with tmp:
        crash(lambda point:tx.activate_fixture(root,point),phase,index)
        assert tx.rollback_fixture(root)["state"]=="rolled_back"
        absent(root)
        assert tx.rollback_fixture(root)["state"]=="rolled_back"
# Interrupt rollback itself and resume without touching unrelated data.
for i in range(n):
    tmp,root=fixture()
    with tmp:
        assert tx.activate_fixture(root)["state"]=="committed"
        crash(lambda point:tx.rollback_fixture(root,point),"removed",i)
        assert tx.rollback_fixture(root)["state"]=="rolled_back"
        absent(root)
# Never overwrite even if another trusted writer creates a destination after plan.
tmp,root=fixture()
with tmp:
    target=root/tx.planmod.MANIFEST[1][1]
    def collision(phase,index):
        if phase=="published" and index==0:target.write_bytes(b"owner")
    try:tx.activate_fixture(root,collision)
    except FileExistsError:pass
    else:raise AssertionError("overwritten")
    assert target.read_bytes()==b"owner"
    first=root/tx.planmod.MANIFEST[0][1]
    try:tx.rollback_fixture(root)
    except ValueError:pass
    else:raise AssertionError("ambiguous rollback accepted")
    assert first.exists() and target.read_bytes()==b"owner"
# Modified target and identical replacement inode are both review conditions.
for replacement in (False,True):
    tmp,root=fixture()
    with tmp:
        tx.activate_fixture(root)
        p=root/tx.planmod.MANIFEST[-1][1]
        if replacement:
            # Keep original inode alive so the test cannot reuse it.
            q=p.with_name("owner-copy");p.rename(q);shutil.copyfile(q,p);p.chmod(0o644)
        else:p.write_bytes(b"owner edit")
        first=root/tx.planmod.MANIFEST[0][1]
        try:tx.rollback_fixture(root)
        except ValueError:pass
        else:raise AssertionError("modified target removed")
        assert p.exists() and first.exists()
print("activation transaction: 27 process-crash publish boundaries, 13 rollback interruptions, collision and ownership checks PASS")
