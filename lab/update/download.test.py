#!/usr/bin/env python3
"""Real usign verification with mocked GitHub responses. No external traffic."""
import hashlib,json,os,pathlib,tempfile,subprocess
from contract import *
from download import *
usign=os.environ["RR_USIGN"]
now=1800000000
def rejects(fn):
    try:fn()
    except (ValueError,FileNotFoundError):return
    raise AssertionError("unsafe input accepted")
with tempfile.TemporaryDirectory(prefix="rr-download-keys-") as raw:
    keys=pathlib.Path(raw)
    subprocess.run([usign,"-G","-p",str(keys/"pub"),"-s",str(keys/"key")],check=True,capture_output=True,timeout=5)
    assets=[];bodies={};locals={}
    for fw,(ow,manager,ext) in PROFILES.items():
        data=("synthetic "+fw).encode()
        m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-2",sequence="2",issued=str(now-60),
               expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
               asset=PACKAGE+"-0.1.0-2-"+fw+"-"+ARCH+"."+ext,size=str(len(data)),sha256=hashlib.sha256(data).hexdigest(),commit="a"*40)
        local={k:m[k] for k in ("firmware","openwrt","target","arch","manager","package")}
        local.update(installed_version="0.1.0-1",clock_trusted=True);locals[fw]=local
        text="".join(k+"="+m[k]+"\n" for k in FIELDS).encode()
        (keys/"m").write_bytes(text)
        subprocess.run([usign,"-S","-s",str(keys/"key"),"-m",str(keys/"m"),"-x",str(keys/"sig")],check=True,capture_output=True,timeout=5)
        for name,body in [("manifest-"+fw+".txt",text),("manifest-"+fw+".txt.sig",(keys/"sig").read_bytes()),(m["asset"],data)]:
            i=len(assets)+1;assets.append({"id":i,"name":name,"size":len(body),"state":"uploaded","browser_download_url":"http://evil.invalid/"});bodies[i]=body
    doc={"id":42,"draft":False,"prerelease":False,"immutable":True,"tag_name":CHANNEL+"-2","assets":assets}
    calls=[]
    def mock(url,h,limit):
        calls.append(url)
        assert not any(k.lower()=="authorization" for k in h)
        if url==API+"/releases/latest":return 200,{},json.dumps(doc).encode()
        if url.startswith(API+"/releases/assets/"):
            i=int(url.rsplit("/",1)[1])
            assert limit==len(bodies[i])
            if i%3==0:return 302,{"location":"https://"+CDN+"/fixture/"+str(i)+"?opaque=1"},b""
            return 200,{},bodies[i]
        if url.startswith("https://"+CDN+"/fixture/"):
            assert "X-GitHub-Api-Version" not in h
            i=int(urlsplit(url).path.rsplit("/",1)[1]);return 200,{},bodies[i]
        raise AssertionError("unexpected request")
    def run(fw="4.6.4",get=mock,high=1):
        return acquire(get,locals[fw],now,high,keys/"pub",usign)
    for fw in PROFILES:
        calls.clear();selected,text,sig,payload=run(fw)
        assert selected["asset"].endswith(PROFILES[fw][2])
        assert len(calls)==5 and payload==("synthetic "+fw).encode()
        assert all("evil.invalid" not in x for x in calls)
    calls.clear();rejects(lambda:run(high=2));assert len(calls)==1
    for field,value in [("immutable",False),("draft",True),("prerelease",True),("tag_name","other-2"),("tag_name",CHANNEL+"-3")]:
        original=doc[field];doc[field]=value;calls.clear();rejects(run);assert not any("fixture/" in x for x in calls);doc[field]=original
    original=doc["assets"];doc["assets"]=assets[:-1]+[assets[0]];rejects(run);doc["assets"]=original
    for target in ["http://"+CDN+"/file","https://evil.invalid/file","https://"+CDN+".evil.invalid/file","https://evil.invalid@"+CDN+"/file","https://"+CDN+":443/file","https://"+CDN+"/file#fragment","//"+CDN+"/file"]:
        def redirected(url,h,limit):
            result=mock(url,h,limit)
            return (302,{"location":target},b"") if result[0]==302 else result
        calls.clear();rejects(lambda:run(get=redirected));assert target not in calls
    def double(url,h,limit):
        if url.startswith("https://"+CDN+"/"):return 302,{"location":"https://"+CDN+"/second"},b""
        return mock(url,h,limit)
    rejects(lambda:run(get=double))
    def corrupt(url,h,limit):
        status,headers,b=mock(url,h,limit)
        return status,headers,b"x"*len(b) if url.startswith("https://"+CDN+"/") else b
    rejects(lambda:run(get=corrupt))
    def tamper(url,h,limit):
        status,headers,b=mock(url,h,limit)
        if url.endswith("/assets/5"):b=b"x"*len(b)
        return status,headers,b
    calls.clear();rejects(lambda:run(get=tamper));assert not any("fixture/" in x for x in calls)
    def fixture():
        t=tempfile.TemporaryDirectory(prefix="rr-update-fixture-",dir="/tmp");p=pathlib.Path(t.name)
        (p/".disposable").write_bytes(b"disposable");(p/".disposable").chmod(0o600)
        return t,p
    t,p=fixture()
    with t:
        result=stage_fixture(p,mock,locals["4.6.4"],now,1,keys/"pub",usign)
        assert result["state"]=="staged" and not (p/".incoming").exists()
        assert sorted(x.name for x in (p/"ready").iterdir())==["manifest.sig","manifest.txt","package.bin"]
        assert (p/"ready/package.bin").read_bytes()==b"synthetic 4.6.4"
        assert all(x.stat().st_mode&0o777==0o600 for x in (p/"ready").iterdir())
        calls.clear();rejects(lambda:stage_fixture(p,mock,locals["4.6.4"],now,1,keys/"pub",usign));assert not calls
    t,p=fixture()
    with t:
        rejects(lambda:stage_fixture(p,corrupt,locals["4.6.4"],now,1,keys/"pub",usign))
        assert not (p/"ready").exists() and (p/".incoming").exists()
        calls.clear();rejects(lambda:stage_fixture(p,mock,locals["4.6.4"],now,1,keys/"pub",usign));assert not calls
print("RR-11 immutable release discovery, signature-first asset selection, redirect and bounded inert staging PASS")
