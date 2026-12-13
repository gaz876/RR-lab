"""Offline release assembly model. No publication, filesystem writes or signing."""
from dataclasses import dataclass
import hashlib
import re

from contract import (
    ARCH, CHANNEL, FIELDS, MAX_PACKAGE, PACKAGE, PROFILES, TARGET,
    check_payload, manifest, verify, version,
)


@dataclass(frozen=True)
class SDKArtifact:
    source_commit: bytes
    checksums: bytes
    payload: bytes


def native_name(firmware, release_version):
    """Fixed upstream SDK output names, independent of signed asset names."""
    version(release_version)
    _, manager, _ = PROFILES[firmware]
    base, revision = release_version.split("-")
    native = f"{base}-r{revision}"
    if manager == "apk":
        return f"{PACKAGE}-{native}.apk"
    return f"{PACKAGE}_{native}_{ARCH}.ipk"


def _profiles(mapping):
    if type(mapping) != dict or set(mapping) != set(PROFILES):
        raise ValueError("two_exact_profiles_required")


def prepare(artifacts, *, commit, release_version, sequence, issued, expires, reviewed_sha256):
    """Return canonical unsigned manifest/package pairs after evidence checks.

    Reviewed digests must have been obtained independently of the artifact inputs.
    The inputs are from reviewed laboratory SDK outputs; this code does not inspect
    native package headers, prove build provenance, or validate native signatures.
    """
    _profiles(artifacts)
    _profiles(reviewed_sha256)
    if type(commit) != str or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("invalid_source_commit")
    version(release_version)
    if any(type(x) != int for x in (sequence, issued, expires)):
        raise ValueError("invalid_release_numbers")
    files = {}
    for firmware, (openwrt, manager, ext) in PROFILES.items():
        artifact = artifacts[firmware]
        if type(artifact) != SDKArtifact or artifact.source_commit != (commit + "\n").encode():
            raise ValueError("wrong_artifact_source")
        package_bytes = artifact.payload
        if type(package_bytes) != bytes or not 1 <= len(package_bytes) <= MAX_PACKAGE:
            raise ValueError("invalid_artifact_size")
        digest = hashlib.sha256(package_bytes).hexdigest()
        if reviewed_sha256[firmware] != digest:
            raise ValueError("reviewed_digest_mismatch")
        filename = native_name(firmware, release_version)
        # Match the complete SHA256SUMS produced by the SDK job (one package).
        if artifact.checksums != f"{digest}  {filename}\n".encode():
            raise ValueError("sdk_checksum_mismatch")
        asset = f"{PACKAGE}-{release_version}-{firmware}-{ARCH}.{ext}"
        fields = dict(
            schema="1", channel=CHANNEL, package=PACKAGE, version=release_version,
            sequence=sequence, issued=issued, expires=expires, firmware=firmware,
            openwrt=openwrt, target=TARGET, arch=ARCH, manager=manager, asset=asset,
            size=len(package_bytes), sha256=digest, commit=commit,
        )
        raw = "".join(f"{key}={fields[key]}\n" for key in FIELDS).encode("ascii")
        manifest(raw)
        files[f"manifest-{firmware}.txt"] = raw
        files[asset] = package_bytes
    return files


def finalize(prepared, signatures, pubkey, usign):
    """Return the six exact release asset bytes after detached signature checks.

    The caller must pass the independently trusted public key. The bundle stays
    in memory and remains unpublished. Every package is rechecked here so a
    modified prepared mapping cannot bypass signature/metadata binding.
    """
    _profiles(signatures)
    if type(prepared) != dict or len(prepared) != 4:
        raise ValueError("invalid_prepared_bundle")
    result = {}
    release_identity = None
    for firmware in PROFILES:
        name = f"manifest-{firmware}.txt"
        if name not in prepared:
            raise ValueError("invalid_prepared_bundle")
        raw, sig = prepared[name], signatures[firmware]
        signed = verify(raw, sig, pubkey, usign)
        if signed["firmware"] != firmware or signed["asset"] not in prepared:
            raise ValueError("prepared_profile_mismatch")
        identity = tuple(signed[k] for k in ("commit", "version", "sequence", "issued", "expires"))
        if release_identity is not None and release_identity != identity:
            raise ValueError("mixed_release_identity")
        release_identity = identity
        asset = signed["asset"]
        payload = prepared[asset]
        check_payload(signed, payload)
        result[name], result[name + ".sig"], result[asset] = raw, sig, payload
    if set(prepared) != {k for k in result if not k.endswith(".sig")}:
        raise ValueError("unexpected_prepared_asset")
    return f"{CHANNEL}-{release_identity[2]}", result
