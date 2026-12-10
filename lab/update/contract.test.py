#!/usr/bin/env python3
"""Actual usign signing/verification with disposable keys and synthetic bytes."""
import hashlib,os,pathlib,subprocess,tempfile
from contract import *
usign=os.environ["RR_USIGN"]
now=1800000000
payload=b"synthetic inert package bytes; not an actual APK or IPK"
def fixture(fw="4.6.4"):
    ow,manager,ext=PROFILES[fw]
    m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-2",sequence="2",issued=str(now-60),
           expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
           asset=PACKAGE+"-0.1.0-2-"+fw+"-"+ARCH+"."+ext,size=str(len(payload)),sha256=hashlib.sha256(payload).hexdigest(),commit="a"*40)
    local={k:m[k] for k in ("firmware","openwrt","target","arch","manager","package")}
    local.update(installed_version="0.1.0-1",clock_trusted=True)
    return m,local
def encode(m):return "".join(k+"="+m[k]+"\n" for k in FIELDS).encode()
def rejects(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("unsafe input accepted")
with tempfile.TemporaryDirectory(prefix="rr-sign-test-") as d:
    p=pathlib.Path(d)
    for n in ("trusted","other"):
        subprocess.run([usign,"-G","-p",str(p/(n+".pub")),"-s",str(p/(n+".key"))],check=True,capture_output=True,timeout=5)
    def sign(raw,key="trusted"):
        (p/"m").write_bytes(raw)
        subprocess.run([usign,"-S","-s",str(p/(key+".key")),"-m",str(p/"m"),"-x",str(p/"sig")],check=True,capture_output=True,timeout=5)
        return (p/"sig").read_bytes()
    def valid(raw,sig):return verify(raw,sig,p/"trusted.pub",usign)
    for fw in PROFILES:
        m,local=fixture(fw);raw=encode(m);sig=sign(raw);parsed=valid(raw,sig)
        selected=select(parsed,local,now,1)
        assert check_payload(selected,payload)
        rejects(lambda:valid(raw+b"\n",sig))
        rejects(lambda:valid(raw,sign(raw,"other")))
        rejects(lambda:valid(raw,b"not a signature"))
        rejects(lambda:select(parsed,local,now,2))
        rejects(lambda:select(parsed,local,now+86400,1))
        rejects(lambda:select(parsed,local,now-61,1))
        rejects(lambda:select(parsed,{**local,"clock_trusted":False},now,1))
        rejects(lambda:select(parsed,{**local,"installed_version":"0.1.0-2"},now,1))
        rejects(lambda:select(parsed,{**local,"installed_version":"0.1.0-10"},now,1))
        for k,v in [("firmware","unknown"),("arch","aarch64_generic"),("manager","other"),("target","other")]:
            rejects(lambda:select(parsed,{**local,k:v},now,1))
        rejects(lambda:check_payload(selected,payload[:-1]))
        rejects(lambda:check_payload(selected,b"x"*len(payload)))
        for k,v in [("asset","../evil.apk"),("sequence","02"),("size","2097153"),("sha256","f"*63),("commit","x"*40),("expires",str(now+31*86400)),("version","0.1.00-2"),("package","busybox")]:
            bad=encode({**m,k:v});rejects(lambda:valid(bad,sign(bad)))
        for bad in [raw+b"size=1\n",raw.replace(b"\n",b"\r\n"),raw.replace(b"schema=1\n",b"schema=1\nschema=1\n"),raw[:-1]]:
            rejects(lambda:valid(bad,sign(bad)))
print("RR-11 actual usign signature, exact profile, version/sequence/expiry, payload digest and hostile manifest refusal PASS")
