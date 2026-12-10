"""RR-11 host reference for discovery, download and inert fixture staging.

No CLI, live installation, account/token access, or target packaging.
"""
import hashlib
import http.client
import json
import os
import pathlib
import re
import ssl
import stat
from urllib.parse import urlsplit
from contract import PACKAGE,ARCH,CHANNEL,PROFILES,MAX_PACKAGE,MAX_MANIFEST,verify,select,check_payload

# Proposed dedicated public release channel; not created or enabled by this code.
REPO="gaz876/rr-diagnostics-releases"
API="https://api.github.com/repos/"+REPO
METADATA_LIMIT=65536
CDN="release-assets.githubusercontent.com"
HEADERS={"User-Agent":"rr-update-reference/1","Accept-Encoding":"identity"}
API_HEADERS={"X-GitHub-Api-Version":"2026-03-10"}
def strict_json(data):
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("duplicate_json_key")
            d[k]=v
        return d
    def invalid(_):raise ValueError("invalid_json")
    return json.loads(data.decode("utf-8"),object_pairs_hook=pairs,parse_constant=invalid)
def positive(n,max_n=9007199254740991):
    return type(n)==int and 1<=n<=max_n
def url_parts(url,host):
    if not isinstance(url,str) or not 1<=len(url)<=8192 or not url.isascii() or any(ord(c)<=32 or ord(c)==127 or c=="\\" for c in url):
        raise ValueError("unsafe_url")
    p=urlsplit(url)
    if p.scheme!="https" or p.netloc!=host or p.fragment or not p.path.startswith("/") or p.path.startswith("//"):
        raise ValueError("unsafe_url")
    return p
def https_get(url,headers,limit):
    """Host reference single HTTPS request, TLS/hostname verified, no proxy or follow.
    Timeout is per socket operation, not a hard wall deadline (DNS also external).
    Target implementation must add a hard subprocess deadline before deployment.
    """
    host=urlsplit(url).netloc
    if host not in ("api.github.com",CDN):raise ValueError("unsafe_url")
    p=url_parts(url,host)
    if type(limit)!=int or not 1<=limit<=MAX_PACKAGE:raise ValueError("invalid_limit")
    if set(headers)-{"User-Agent","Accept-Encoding","X-GitHub-Api-Version","Accept"}:raise ValueError("unsafe_headers")
    conn=http.client.HTTPSConnection(host,443,timeout=8,context=ssl.create_default_context())
    try:
        conn.request("GET",p.path+("?" + p.query if p.query else ""),headers=headers)
        r=conn.getresponse()
        h={}
        for k,v in r.getheaders():
            k=k.lower()
            if k in ("location","content-length","content-encoding"):
                if k in h:raise ValueError("duplicate_header")
                h[k]=v
        if r.status!=200:return r.status,h,b""
        if h.get("content-encoding","identity")!="identity":raise ValueError("unexpected_encoding")
        if "content-length" in h and (not re.fullmatch(r"[0-9]{1,12}",h["content-length"]) or int(h["content-length"])>limit):
            raise ValueError("download_too_large")
        body=r.read(limit+1)
        if len(body)>limit:raise ValueError("download_too_large")
        return r.status,h,body
    finally:conn.close()

def request(get,url,limit,api=True,binary=False):
    headers={**HEADERS,**(API_HEADERS if api else {}),"Accept":"application/octet-stream" if binary else "application/vnd.github+json"}
    status,h,b=get(url,headers,limit)
    if not isinstance(b,bytes) or len(b)>limit:raise ValueError("download_too_large")
    return status,h,b
def discover(get):
    status,h,raw=request(get,API+"/releases/latest",METADATA_LIMIT)
    if status!=200:raise ValueError("release_unavailable")
    doc=strict_json(raw)
    if not isinstance(doc,dict) or doc.get("draft") is not False or doc.get("prerelease") is not False or doc.get("immutable") is not True or not positive(doc.get("id")):
        raise ValueError("unapproved_release")
    tag=doc.get("tag_name")
    if not isinstance(tag,str):raise ValueError("wrong_channel")
    m=re.fullmatch(re.escape(CHANNEL)+r"-([1-9][0-9]{0,9})",tag)
    if not m or int(m[1])>2147483647:raise ValueError("wrong_channel")
    sequence=int(m[1])
    # Exactly two firmware-specific manifest/signature/package triples.
    # Never trust API-provided browser_download_url, API URLs or filenames as paths.
    rows=doc.get("assets")
    if not isinstance(rows,list) or len(rows)!=6:raise ValueError("invalid_asset_inventory")
    assets={};ids=set()
    for a in rows:
        if not isinstance(a,dict) or not positive(a.get("id")) or a["id"] in ids or a.get("state")!="uploaded" or not positive(a.get("size"),MAX_PACKAGE):
            raise ValueError("invalid_asset_inventory")
        name=a.get("name")
        if not isinstance(name,str) or len(name)>128 or not re.fullmatch(r"[A-Za-z0-9._-]+",name) or name in assets:
            raise ValueError("invalid_asset_inventory")
        ids.add(a["id"]);assets[name]={"id":a["id"],"size":a["size"]}
    for fw,(_,_,ext) in PROFILES.items():
        name="manifest-"+fw+".txt"
        if name not in assets or name+".sig" not in assets:raise ValueError("invalid_asset_inventory")
        if not 1<=assets[name]["size"]<=MAX_MANIFEST or not 1<=assets[name+".sig"]["size"]<=512:raise ValueError("invalid_asset_inventory")
        pattern=re.escape(PACKAGE)+r"-[0-9.]+-[0-9]+-"+re.escape(fw+"-"+ARCH+"."+ext)
        if sum(bool(re.fullmatch(pattern,k)) for k in assets)!=1:raise ValueError("invalid_asset_inventory")
    return sequence,assets
def get_asset(get,a,cap):
    if not positive(a["size"],cap):raise ValueError("invalid_asset_size")
    status,h,raw=request(get,API+"/releases/assets/"+str(a["id"]),a["size"],binary=True)
    if status==302:
        location=h.get("location")
        # Only one explicit HTTPS hop to the fixed asset CDN, no token/API headers.
        url_parts(location,CDN)
        status,h,raw=request(get,location,a["size"],api=False,binary=True)
    if status!=200 or len(raw)!=a["size"]:raise ValueError("asset_unavailable")
    return raw
def acquire(get,local,now,highwater,pubkey,usign):
    if type(local)!=dict or local.get("clock_trusted") is not True or local.get("firmware") not in PROFILES:
        raise ValueError("local_state_unverified")
    sequence,assets=discover(get)
    if type(highwater)!=int or not 0<=highwater<=2147483647 or sequence<=highwater:raise ValueError("replay_or_old_sequence")
    name="manifest-"+local["firmware"]+".txt"
    raw=get_asset(get,assets[name],MAX_MANIFEST)
    sig=get_asset(get,assets[name+".sig"],512)
    signed=verify(raw,sig,pubkey,usign)
    if signed["sequence"]!=sequence:raise ValueError("release_sequence_mismatch")
    selected=select(signed,local,now,highwater)
    a=assets.get(selected["asset"])
    if not a or a["size"]!=selected["size"]:raise ValueError("asset_metadata_mismatch")
    payload=get_asset(get,a,MAX_PACKAGE)
    check_payload(selected,payload)
    return selected,raw,sig,payload

def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)
def write_new(path,data):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        os.fchmod(stream.fileno(),0o600);stream.write(data);stream.flush();os.fsync(stream.fileno())

def stage_fixture(root,get,local,now,highwater,pubkey,usign):
    """Single disposable host slot. No replacement/removal, no installer.
    Assumes exclusive trusted local writer; interrupted slot needs review.
    """
    root=pathlib.Path(root)
    s=root.lstat()
    if root.parent!=pathlib.Path("/tmp") or not root.name.startswith("rr-update-fixture-") or not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o700:
        raise ValueError("fixture_only")
    marker=root/".disposable"
    ms=marker.lstat()
    if not stat.S_ISREG(ms.st_mode) or ms.st_uid!=os.geteuid() or ms.st_nlink!=1 or stat.S_IMODE(ms.st_mode)!=0o600 or ms.st_size!=10 or marker.read_bytes()!=b"disposable":
        raise ValueError("fixture_only")
    if os.path.lexists(root/"ready") or os.path.lexists(root/".incoming"):raise ValueError("slot_requires_review")
    # Exclusive directory admission precedes network and binds this writer.
    pending=root/".incoming";pending.mkdir(mode=0o700);syncdir(root)
    selected,raw,sig,payload=acquire(get,local,now,highwater,pubkey,usign)
    write_new(pending/"manifest.txt",raw)
    write_new(pending/"manifest.sig",sig)
    write_new(pending/"package.bin",payload)
    # Only the verified package bytes and signature; no executable modes.
    syncdir(pending)
    if os.path.lexists(root/"ready"):raise ValueError("slot_requires_review")
    pending.rename(root/"ready");syncdir(root)
    return {"state":"staged","version":selected["version"],"sequence":selected["sequence"],"size":selected["size"]}

# Deliberately no __main__ or integration into a device package.
