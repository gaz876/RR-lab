"""Disposable host integration of installation acceptance, journal and service plan.

No real manager/service calls: injected fixture adapter only. No production
authorization or gate release. A failed operation is never retried here.
"""
import copy
from contract import verify,select
from install_review import plan,reconcile,native_version
from install_journal import locked,scan,append_fixture,identity
from service_review import states,stop_plan,manager_allowed
from recovery_review import binding

def run_fixture(root,raw,sig,payload,local,native,approval,now,floor,pubkey,usign,adapter,checkpoint=lambda phase:None):
    # The fixture directory guard runs before any adapter calls.
    with locked(root) as fd:
        n,_,_,_=scan(fd)
        if n:raise ValueError("existing_transaction")
    signed=verify(raw,sig,pubkey,usign)
    # This models a *ready* candidate: its replay floor was already advanced.
    # Exact same floor binding is required; do not lower or reset the floor.
    selected=select(signed,local,now,0)
    accepted=plan(raw,payload,local,native,approval,now)
    expected_floor={"sequence":selected["sequence"],"version":selected["version"],
                    "manifest_sha256":accepted["manifest_sha256"],"firmware":local["firmware"]}
    if type(floor)!=dict or type(floor.get("sequence"))!=int or floor!=expected_floor:
        raise ValueError("ready_floor_mismatch")
    tx=identity({"firmware":accepted["firmware"],"manager":accepted["manager"],
          "from_version":local["installed_version"],"to_version":accepted["version"],
          "sequence":accepted["sequence"],"manifest_sha256":accepted["manifest_sha256"],
          "payload_sha256":accepted["payload_sha256"],"rollback_sha256":accepted["rollback_sha256"]})
    token=binding(tx)
    before=copy.deepcopy(states(adapter.services()))
    # Capture intended prior state before creating gate; adapter is fixture-only.
    if adapter.prepare(token,copy.deepcopy(tx),copy.deepcopy(before)) is not True:
        raise ValueError("prepare_failed")
    checkpoint("gate_held")
    append_fixture(root,"prepared",tx)
    checkpoint("prepared")
    for name in stop_plan(before,adapter.gate(token)):
        if adapter.stop(name) is not True:raise ValueError("stop_failed")
    if not manager_allowed(adapter.services(),adapter.locks_clear(),adapter.gate(token),adapter.independent()):
        raise ValueError("not_quiescent")
    append_fixture(root,"services_stopped",tx)
    checkpoint("services_stopped")
    # Revalidate immediately before recording invocation intent. The independent
    # adapter must serialize external writers; these observations are not locks.
    if adapter.revalidate(token,copy.deepcopy(tx),copy.deepcopy(expected_floor)) is not True:
        raise ValueError("stale_evidence")
    if not manager_allowed(adapter.services(),adapter.locks_clear(),adapter.gate(token),adapter.independent()):
        raise ValueError("not_quiescent")
    append_fixture(root,"manager_started",tx)
    checkpoint("manager_started")
    if adapter.install(token,copy.deepcopy(tx),payload) is not True:
        raise ValueError("manager_result_ambiguous")
    checkpoint("manager_returned")
    append_fixture(root,"manager_finished",tx)
    checkpoint("manager_finished")
    # Preflight without restarting any service; gate must remain held.
    health=adapter.preflight(token,copy.deepcopy(tx),copy.deepcopy(expected_floor))
    if reconcile(accepted,adapter.installed(),health,True)!="post_install_verified":
        raise ValueError("post_install_unverified")
    if not manager_allowed(adapter.services(),adapter.locks_clear(),adapter.gate(token),adapter.independent()):
        raise ValueError("post_install_not_quiescent")
    append_fixture(root,"health_verified",tx)
    checkpoint("health_verified")
    # Explicit owner evidence/receipt/archive and service restart remain separate.
    return {"state":"eligible_for_owner_release_review","transaction":tx,"binding":token,
            "prior_services":before,"installed_version":native_version(tx["to_version"])}

# No CLI, no default adapter, no root/target install path.
