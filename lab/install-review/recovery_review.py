"""Read-only host recovery classifier, not a live installer or gate releaser.

A journal is consistent evidence, not proof of package integrity or current
health. Independent supervisor must obtain every observation and owner intent.
"""
from install_journal import locked,scan,identity
from install_review import native_version
import hashlib,json

def binding(tx):
    identity(tx)
    return hashlib.sha256(json.dumps(tx,sort_keys=True,separators=(",",":")).encode()+b"\n").hexdigest()

def recovery_fixture(root,obs):
    """Never executes a manager, starts services, clears gate, or resets floor."""
    try:
        with locked(root) as fd:
            _,_,tx,phase=scan(fd)
            if tx is None or phase is None:return "owner_review_required"
            required={"gate_binding","installed_version","package_identity_verified",
                      "installed_files_verified","dependencies_unchanged","services_quiescent",
                      "owner_policy_unchanged","floor_preserved","owner_review_binding",
                      "rollback_artifact_verified"}
            if type(obs)!=dict or set(obs)!=required:return "owner_review_required"
            token=binding(tx)
            if obs["gate_binding"]!=token or obs["owner_review_binding"]!=token:
                return "owner_review_required"
            checks=("package_identity_verified","installed_files_verified","dependencies_unchanged",
                    "services_quiescent","owner_policy_unchanged","floor_preserved")
            if any(obs[k] is not True for k in checks):return "owner_review_required"
            before=native_version(tx["from_version"])
            after=native_version(tx["to_version"])
            installed=obs["installed_version"]
            # Even a complete journal never authorizes gate removal by itself.
            if phase=="health_verified" and installed==after:
                return "eligible_for_owner_release_review"
            # Manager has never been recorded as started. Recheck old bytes;
            # operator can review abandonment, but not silently clear or retry.
            if phase in ("prepared","services_stopped") and installed==before:
                return "eligible_for_owner_abandon_review"
            # A manager invocation may have partly mutated state. Only offer a
            # rollback review with independently verified old artifact, never run it.
            if phase in ("manager_started","manager_finished","health_verified") and installed in (before,after) and obs["rollback_artifact_verified"] is True:
                return "eligible_for_owner_rollback_review"
            return "owner_review_required"
    except (OSError,ValueError,TypeError,KeyError):
        return "owner_review_required"
