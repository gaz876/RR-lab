import os,pathlib,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"update"))
from install_journal import append_fixture,status_fixture,PHASES
for fw,manager in [("3.12.4","opkg"),("4.6.4","apk")]:
    tx=dict(firmware=fw,manager=manager,from_version="0.1.0-2",to_version="0.1.0-3",sequence=3,
            manifest_sha256="a"*64,payload_sha256="b"*64,rollback_sha256="c"*64)
    def root(raw):
        p=pathlib.Path(raw);p.chmod(0o700)
        m=p/".disposable";m.write_bytes(b"disposable");m.chmod(0o600)
        return p
    with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as raw:
        p=root(raw)
        assert status_fixture(p)=="empty"
        for phase in PHASES:
            append_fixture(p,phase,tx)
            assert status_fixture(p)==("recorded_complete" if phase==PHASES[-1] else "owner_review_required")
        try:append_fixture(p,"prepared",tx)
        except ValueError:pass
        else:raise AssertionError("replay accepted")
        (p/"02.json").unlink()
        assert status_fixture(p)=="owner_review_required"
    for point in ("created","prepared","linked","committed"):
        with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as raw:
            p=root(raw)
            append_fixture(p,"prepared",tx)
            append_fixture(p,"services_stopped",tx)
            child=os.fork()
            if child==0:
                append_fixture(p,"manager_started",tx,lambda x:os._exit(91) if x==point else None)
                os._exit(99)
            assert os.waitstatus_to_exitcode(os.waitpid(child,0)[1])==91
            assert status_fixture(p)=="owner_review_required"
            try:append_fixture(p,"manager_started",tx)
            except (ValueError,OSError):pass
            else:raise AssertionError("ambiguous retry accepted")
    with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as raw:
        p=root(raw);append_fixture(p,"prepared",tx)
        for phase,other in [("manager_started",tx),("services_stopped",{**tx,"sequence":4})]:
            try:append_fixture(p,phase,other)
            except ValueError:pass
            else:raise AssertionError("out-of-order or changed transaction accepted")
        (p/"01.json").symlink_to(p/"00.json")
        assert status_fixture(p)=="owner_review_required"
print("RR-11 durable host journal, interrupted process and ambiguous outcome refusal PASS")
