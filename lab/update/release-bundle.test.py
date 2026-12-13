#!/usr/bin/env python3
"""Real usign, no GitHub/network/production signing or install."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from contract import CHANNEL, PROFILES, manifest
from download import API, acquire
from release_bundle import SDKArtifact, finalize, native_name, prepare

usign = os.environ["RR_USIGN"]
source = "a" * 40
now = 1800000000
version = "0.1.0-5"
artifacts = {}
digests = {}


def rejects(error, callback):
    try:
        callback()
    except ValueError as exc:
        assert str(exc) == error, (str(exc), error)
    else:
        raise AssertionError(f"accepted invalid release: {error}")


for fw, (_, _, extension) in PROFILES.items():
    payload = f"synthetic {fw} {extension} SDK".encode()
    digest = hashlib.sha256(payload).hexdigest()
    filename = native_name(fw, version)
    artifacts[fw] = SDKArtifact(f"{source}\n".encode(), f"{digest}  {filename}\n".encode(), payload)
    digests[fw] = digest

assert native_name("3.12.4", version) == "rr-diagnostics-v3_0.1.0-r5_aarch64_cortex-a53.ipk"
assert native_name("4.6.4", version) == "rr-diagnostics-v3-0.1.0-r5.apk"


def build(data=artifacts, hashes=digests, **kwargs):
    opts = dict(commit=source, release_version=version, sequence=5, issued=now - 60, expires=now + 3600)
    opts.update(kwargs)
    return prepare(data, **opts, reviewed_sha256=hashes)


prepared = build()
assert prepared == build(dict(reversed(list(artifacts.items()))))
fw = "4.6.4"
name = f"manifest-{fw}.txt"
asset = manifest(prepared[name])["asset"]


def changed(**kwargs):
    return {**artifacts, fw: replace(artifacts[fw], **kwargs)}


rejects("two_exact_profiles_required", lambda: build({"4.6.4": artifacts[fw]}))
rejects("wrong_artifact_source", lambda: build(changed(source_commit=b"c" * 40 + b"\n")))
rejects("invalid_artifact_size", lambda: build(changed(payload=b"")))
rejects("reviewed_digest_mismatch", lambda: build(changed(payload=b"x" * len(artifacts[fw].payload))))
rejects("reviewed_digest_mismatch", lambda: build({**artifacts, fw: artifacts["3.12.4"]}))
rejects("sdk_checksum_mismatch", lambda: build(changed(checksums=artifacts[fw].checksums * 2)))
rejects("sdk_checksum_mismatch", lambda: build(changed(checksums=artifacts[fw].checksums.replace(b".apk", b".ipk"))))
rejects("invalid_release_numbers", lambda: build(sequence=True))
rejects("invalid_validity", lambda: build(expires=now - 61))


def sign(directory, raw, secret):
    (directory / "manifest").write_bytes(raw)
    subprocess.run(
        [usign, "-S", "-s", str(secret), "-m", str(directory / "manifest"), "-x", str(directory / "signature")],
        check=True, capture_output=True, timeout=5,
    )
    return (directory / "signature").read_bytes()


with tempfile.TemporaryDirectory(prefix="rr-release-bundle-") as dirname:
    tmp = Path(dirname)
    pub, secret = tmp / "pub", tmp / "key"
    subprocess.run([usign, "-G", "-p", str(pub), "-s", str(secret)], check=True, capture_output=True, timeout=5)
    sigs = {profile: sign(tmp, prepared[f"manifest-{profile}.txt"], secret) for profile in PROFILES}
    tag, Signed = finalize(prepared, sigs, pub, usign)
    assert tag == f"{CHANNEL}-5" and len(Signed) == 6
    rejects("bad_signature", lambda: finalize(prepared, {**sigs, fw: sigs["3.12.4"]}, pub, usign))
    rejects("hash_mismatch", lambda: finalize({**prepared, asset: b"x" * len(prepared[asset])}, sigs, pub, usign))
    stale = build(sequence=4)[name]
    rejects(
        "mixed_release_identity",
        lambda: finalize({**prepared, name: stale}, {**sigs, fw: sign(tmp, stale, secret)}, pub, usign),
    )
    other_pub = tmp / "other.pub"
    subprocess.run([usign, "-G", "-p", str(other_pub), "-s", str(tmp / "other.key")], check=True, capture_output=True, timeout=5)
    rejects("bad_signature", lambda: finalize(prepared, sigs, other_pub, usign))

    pairs = list(Signed.items())
    release = dict(id=19, draft=False, prerelease=False, immutable=True, tag_name=tag, assets=[
        dict(id=i + 1, name=n, size=len(b), state="uploaded") for i, (n, b) in enumerate(pairs)
    ])
    calls = []

    def fixture(url, headers, limit):
        calls.append(url)
        assert not any(key.lower() == "authorization" for key in headers)
        if url == API + "/releases/latest":
            return 200, {}, json.dumps(release).encode()
        i = int(url.removeprefix(API + "/releases/assets/")) - 1
        assert 0 <= i < len(pairs) and limit == len(pairs[i][1])
        return 200, {}, pairs[i][1]

    for profile in PROFILES:
        m = manifest(prepared[f"manifest-{profile}.txt"])
        local = {key: m[key] for key in ("firmware", "openwrt", "target", "arch", "manager", "package")}
        local.update(installed_version="0.1.0-4", clock_trusted=True)
        calls.clear()
        selected, raw, signature, payload = acquire(fixture, local, now, 4, pub, usign)
        assert selected["asset"] == m["asset"] and raw == prepared[f"manifest-{profile}.txt"]
        assert signature == sigs[profile] and payload == artifacts[profile].payload
        assert len(calls) == 4  # metadata, manifest, signature, package; no second-profile fetch
        calls.clear()
        rejects("replay_or_old_sequence", lambda: acquire(fixture, local, now, 5, pub, usign))
        assert len(calls) == 1

print("G06 SDK evidence, canonical six-asset assembly, usign, both updater profiles and replay refusal PASS")
