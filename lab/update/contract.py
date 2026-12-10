"""RR-11 offline reference contract. Not an installer or router executable."""
import hashlib
import pathlib
import re
import subprocess
import tempfile

PACKAGE="rr-diagnostics-v3"
ARCH="aarch64_cortex-a53"
TARGET="mediatek/filogic"
CHANNEL="rr-diagnostics-stable"
MAX_PACKAGE=2*1024*1024
MAX_MANIFEST=2048
MAX_AGE=30*86400
FIELDS=("schema","channel","package","version","sequence","issued","expires",
        "firmware","openwrt","target","arch","manager","asset","size","sha256","commit")
PROFILES={"3.12.4":("24.10.8","opkg","ipk"),"4.6.4":("25.12.6","apk","apk")}
def version(v):
    if not isinstance(v,str) or not re.fullmatch(r"(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})\.(0|[1-9][0-9]{0,3})-(0|[1-9][0-9]{0,3})",v):
        raise ValueError("invalid_version")
    return tuple(map(int,re.split(r"[.-]",v)))
def decimal(v,lo,hi):
    if not re.fullmatch(r"0|[1-9][0-9]{0,15}",v):raise ValueError("invalid_number")
    n=int(v)
    if not lo<=n<=hi:raise ValueError("invalid_number")
    return n
def manifest(raw):
    # Fixed canonical ASCII line grammar; duplicate keys, unknown fields and extra
    # bytes fail closed. No URL/path/command from a remote release is accepted.
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_MANIFEST or not raw.endswith(b"\n"):
        raise ValueError("invalid_manifest")
    try:lines=raw.decode("ascii").split("\n")
    except UnicodeError:raise ValueError("invalid_manifest")
    if len(lines)!=len(FIELDS)+1 or lines[-1]!="":raise ValueError("invalid_manifest")
    m={}
    for k,line in zip(FIELDS,lines[:-1]):
        if not line.startswith(k+"="):raise ValueError("invalid_manifest")
        v=line[len(k)+1:]
        if not v or not re.fullmatch(r"[A-Za-z0-9._/-]+",v):raise ValueError("invalid_manifest")
        m[k]=v
    if m["schema"]!="1" or m["channel"]!=CHANNEL or m["package"]!=PACKAGE:raise ValueError("invalid_identity")
    version(m["version"])
    m["sequence"]=decimal(m["sequence"],1,2147483647)
    m["issued"]=decimal(m["issued"],1700000000,4102444800)
    m["expires"]=decimal(m["expires"],1700000000,4102444800)
    if not 0<m["expires"]-m["issued"]<=MAX_AGE:raise ValueError("invalid_validity")
    profile=PROFILES.get(m["firmware"])
    if profile is None or (m["openwrt"],m["manager"])!=profile[:2] or m["arch"]!=ARCH or m["target"]!=TARGET:
        raise ValueError("incompatible_profile")
    # Asset name is a channel convention, not a package manager filename convention.
    name=PACKAGE+"-"+m["version"]+"-"+m["firmware"]+"-"+ARCH+"."+profile[2]
    if m["asset"]!=name:raise ValueError("invalid_asset")
    m["size"]=decimal(m["size"],1,MAX_PACKAGE)
    if not re.fullmatch(r"[0-9a-f]{64}",m["sha256"]) or not re.fullmatch(r"[0-9a-f]{40}",m["commit"]):
        raise ValueError("invalid_digest")
    return m
def verify(raw,sig,pubkey,usign):
    # Host test only. Caller supplies an independently trusted public key file.
    # No key downloads, no keyring changes, no private keys on a router.
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_MANIFEST or not isinstance(sig,bytes) or not 1<=len(sig)<=512:
        raise ValueError("invalid_signature_input")
    with tempfile.TemporaryDirectory(prefix="rr-usign-fixture-") as d:
        p=pathlib.Path(d);(p/"manifest").write_bytes(raw);(p/"signature").write_bytes(sig)
        result=subprocess.run([usign,"-V","-q","-p",str(pubkey),"-m",str(p/"manifest"),"-x",str(p/"signature")],
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
        if result.returncode!=0:raise ValueError("bad_signature")
    return manifest(raw)
def select(m,local,now,highwater):
    # Local state and clock trust must be obtained independently, never from release.
    required={"firmware","openwrt","target","arch","manager","package","installed_version","clock_trusted"}
    if type(local)!=dict or set(local)!=required or local["clock_trusted"] is not True:raise ValueError("local_state_unverified")
    if type(now)!=int or not 1700000000<=now<=4102444800 or not m["issued"]<=now<m["expires"]:raise ValueError("invalid_clock_or_expiry")
    for k in ("firmware","openwrt","target","arch","manager","package"):
        if local[k]!=m[k]:raise ValueError("incompatible_device")
    if type(highwater)!=int or not 0<=highwater<=2147483647:raise ValueError("invalid_highwater")
    if m["sequence"]<=highwater:raise ValueError("replay_or_old_sequence")
    if version(m["version"])<=version(local["installed_version"]):raise ValueError("not_an_upgrade")
    return {"asset":m["asset"],"sequence":m["sequence"],"version":m["version"],"size":m["size"],"sha256":m["sha256"]}
def check_payload(selected,raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_PACKAGE or len(raw)!=selected["size"]:
        raise ValueError("size_mismatch")
    if hashlib.sha256(raw).hexdigest()!=selected["sha256"]:raise ValueError("hash_mismatch")
    return True
