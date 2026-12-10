"""Host-only service transition plan. No commands or package execution."""
NAMES=("rr-update","rr-diagnostics-v3")
def states(s):
    if type(s)!=dict or set(s)!=set(NAMES) or any(v not in ("running","absent") for v in s.values()):
        raise ValueError("service_state_unknown")
    return s
def stop_plan(before,gate):
    states(before)
    if gate is not True:raise ValueError("persistent_install_gate_missing")
    return [n for n in NAMES if before[n]=="running"]
def manager_allowed(after,locks_clear,gate,supervisor_independent):
    return states(after)==dict.fromkeys(NAMES,"absent") and locks_clear is True and gate is True and supervisor_independent is True
def restore_plan(before,after,*,native_result,identity_verified,health_preflight,owner_policy_unchanged):
    states(before);states(after)
    if native_result not in ("verified_install","verified_rollback") or any(x is not True for x in (identity_verified,health_preflight,owner_policy_unchanged)):
        raise ValueError("owner_review_required")
    if any(v!="absent" for v in after.values()):raise ValueError("unexpected_service")
    # Start diagnostics first, updater last. Never start previously absent service.
    return [n for n in reversed(NAMES) if before[n]=="running"]
