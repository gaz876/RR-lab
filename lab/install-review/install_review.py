"""Host-only installation acceptance model. No commands, network or device I/O.

Inputs are evidence from independently verified native inspection and owner
approval, not assertions accepted from a remote release. Never call this model
as a production authorization oracle. Native inspection adapter is pending.
"""
import re
import hashlib
from contract import PACKAGE,ARCH,PROFILES,manifest,version,check_payload

def native_version(v):
    version(v)
    major,rev=v.rsplit("-",1)
    return major+"-r"+rev

def plan(raw,payload,local,native,approval,now):
    m=manifest(raw)
    check_payload(m,payload)
    if type(local)!=dict or set(local)!={"firmware","openwrt","target","arch","manager","package","installed_version","clock_trusted"}:
        raise ValueError("local_state_unverified")
    if local["clock_trusted"] is not True or type(now)!=int or not m["issued"]<=now<m["expires"]:
        raise ValueError("clock_or_expiry")
    for field in ("firmware","openwrt","target","arch","manager","package"):
        if local[field]!=m[field]:raise ValueError("device_mismatch")
    if version(m["version"])<=version(local["installed_version"]):raise ValueError("not_upgrade")
    digest=hashlib.sha256(raw).hexdigest()
    if type(native)!=dict or set(native)!={"manager","package","version","arch","sha256","signature_verified","layout_verified","dependencies_satisfied","other_changes","rollback_sha256","rollback_version"}:
        raise ValueError("native_evidence_missing")
    for k,value in {"manager":m["manager"],"package":PACKAGE,"version":native_version(m["version"]),"arch":ARCH,"sha256":m["sha256"],"rollback_version":native_version(local["installed_version"])}.items():
        if native[k]!=value:raise ValueError("native_identity_mismatch")
    for k in ("signature_verified","layout_verified","dependencies_satisfied"):
        if native[k] is not True:raise ValueError("native_evidence_unverified")
    if type(native["other_changes"])!=list or native["other_changes"]:
        raise ValueError("unrelated_package_changes")
    rollback=native["rollback_sha256"]
    if type(rollback)!=str or not re.fullmatch(r"[a-f0-9]{64}",rollback) or rollback in ("0"*64,m["sha256"]):
        raise ValueError("rollback_missing")
    expected={"manifest_sha256":digest,"payload_sha256":m["sha256"],"rollback_sha256":rollback,
              "firmware":m["firmware"],"installed_version":local["installed_version"],"sequence":m["sequence"]}
    if type(approval)!=dict or set(approval)!=set(expected) or type(approval["sequence"])!=int or approval!=expected:
        raise ValueError("owner_approval_mismatch")
    # This is deliberately not permission to execute a manager or install.
    return {"state":"eligible_for_installation_review","firmware":m["firmware"],"manager":m["manager"],
            "version":m["version"],"sequence":m["sequence"],"manifest_sha256":digest,
            "payload_sha256":m["sha256"],"rollback_sha256":rollback}

def reconcile(prepared,installed,health,completed):
    """Classify after interrupted or completed native operation; never retry."""
    if type(prepared)!=dict or prepared.get("state")!="eligible_for_installation_review":
        raise ValueError("unknown_transaction")
    version(prepared["version"])
    if type(completed)!=bool:raise ValueError("unknown_result")
    if installed==native_version(prepared["version"]) and health is True and completed:
        return "post_install_verified"
    return "owner_review_required"
