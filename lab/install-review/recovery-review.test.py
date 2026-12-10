import pathlib,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"update"))
from install_journal import append_fixture,PHASES
from recovery_review import binding,recovery_fixture
for fw,manager in [("3.12.4","opkg"),("4.6.4","apk")]:
    tx=dict(firmware=fw,manager=manager,from_version="0.1.0-3",to_version="0.1.0-4",sequence=4,
            manifest_sha256="a"*64,payload_sha256="b"*64,rollback_sha256="c"*64)
    token=binding(tx)
    obs=dict(gate_binding=token,installed_version="0.1.0-r3",
             package_identity_verified=True,installed_files_verified=True,
             dependencies_unchanged=True,services_quiescent=True,owner_policy_unchanged=True,
             floor_preserved=True,owner_review_binding=token,rollback_artifact_verified=True)
    with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as raw:
        p=pathlib.Path(raw);p.chmod(0o700)
        m=p/".disposable";m.write_bytes(b"disposable");m.chmod(0o600)
        assert recovery_fixture(p,obs)=="owner_review_required"
        for phase in PHASES:
            append_fixture(p,phase,tx)
            old="eligible_for_owner_abandon_review" if phase in PHASES[:2] else "eligible_for_owner_rollback_review"
            assert recovery_fixture(p,obs)==old
            new={**obs,"installed_version":"0.1.0-r4"}
            expected="owner_review_required" if phase in PHASES[:2] else ("eligible_for_owner_release_review" if phase==PHASES[-1] else "eligible_for_owner_rollback_review")
            assert recovery_fixture(p,new)==expected
            for key in ("package_identity_verified","installed_files_verified","dependencies_unchanged","services_quiescent","owner_policy_unchanged","floor_preserved"):
                assert recovery_fixture(p,{**new,key:False})=="owner_review_required"
            for key in ("gate_binding","owner_review_binding"):
                assert recovery_fixture(p,{**new,key:"0"*64})=="owner_review_required"
            assert recovery_fixture(p,{**new,"installed_version":"unknown"})=="owner_review_required"
            if phase in ("manager_started","manager_finished"):
                assert recovery_fixture(p,{**new,"rollback_artifact_verified":False})=="owner_review_required"
        (p/"02.json").unlink()
        assert recovery_fixture(p,new)=="owner_review_required"
print("RR-11 read-only recovery review, exact transaction binding, no automatic retry or gate release PASS")
