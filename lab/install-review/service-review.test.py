from service_review import stop_plan,manager_allowed,restore_plan
from itertools import product
names=("rr-update","rr-diagnostics-v3")
absent=dict.fromkeys(names,"absent")
for a,b in product(("running","absent"),repeat=2):
    before=dict(zip(names,(a,b)))
    assert stop_plan(before,True)==[n for n in names if before[n]=="running"]
    assert manager_allowed(absent,True,True,True)
    assert not manager_allowed(absent,False,True,True)
    assert not manager_allowed(absent,True,False,True)
    assert not manager_allowed(absent,True,True,False)
    if before!=absent:assert not manager_allowed(before,True,True,True)
    for result in ("verified_install","verified_rollback"):
        kw=dict(native_result=result,identity_verified=True,health_preflight=True,owner_policy_unchanged=True)
        assert restore_plan(before,absent,**kw)==list(reversed(stop_plan(before,True)))
        for key,bad in [("native_result","ambiguous"),("identity_verified",False),("health_preflight",False),("owner_policy_unchanged",False)]:
            try:restore_plan(before,absent,**{**kw,key:bad})
            except ValueError:pass
            else:raise AssertionError(key)
    try:stop_plan(before,False)
    except ValueError:pass
    else:raise AssertionError("missing persistent gate")
for bad in ({"rr-update":"registered","rr-diagnostics-v3":"absent"},{"network":"running"}):
    try:stop_plan(bad,True)
    except ValueError:pass
    else:raise AssertionError("unknown service state")
print("RR-11 service stop/restore model: exact allowlist, prior state preservation, independent supervisor and gate PASS")
