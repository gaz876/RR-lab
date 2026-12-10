#!/usr/bin/env python3
"""Real usign, process exits, restart and durable state in disposable fixtures."""
import os,pathlib,tempfile,subprocess,hashlib,json
from contract import *
from download import API,CDN
from state import *
usign=os.environ["RR_USIGN"];now=1800000000
def rejects(fn):
    try:fn()
    except (ValueError,OSError):return
    raise AssertionError("unsafe state accepted")
with tempfile.TemporaryDirectory(prefix="rr-state-key-") as raw:
    keys=pathlib.Path(raw)
    subprocess.run([usign,"-G","-p",str(keys/"pub"),"-s",str(keys/"key")],check=True,capture_output=True,timeout=5)
    assets=[];bodies={}
    def release(seq=2,ver="0.1.0-2"):
        assets.clear();bodies.clear()
        for fw,(ow,manager,ext) in PROFILES.items():
            payload=("fixture "+fw+ver).encode()
            m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version=ver,sequence=str(seq),issued=str(now-60),
              expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
              asset=PACKAGE+"-"+ver+"-"+fw+"-"+ARCH+"."+ext,size=str(len(payload)),sha256=hashlib.sha256(payload).hexdigest(),commit="a"*40)
            text="".join(k+"="+m[k]+"\n" for k in FIELDS).encode();(keys/"m").write_bytes(text)
            subprocess.run([usign,"-S","-s",str(keys/"key"),"-m",str(keys/"m"),"-x",str(keys/"sig")],check=True,capture_output=True,timeout=5)
            for name,b in [("manifest-"+fw+".txt",text),("manifest-"+fw+".txt.sig",(keys/"sig").read_bytes()),(m["asset"],payload)]:
                i=len(assets)+1;assets.append({"id":i,"name":name,"size":len(b),"state":"uploaded"});bodies[i]=b
        return {"id":42,"draft":False,"prerelease":False,"immutable":True,"tag_name":CHANNEL+"-"+str(seq),"assets":assets}
    doc=release()
    local=dict(firmware="4.6.4",openwrt="25.12.6",target=TARGET,arch=ARCH,manager="apk",package=PACKAGE,installed_version="0.1.0-1",clock_trusted=True)
    calls=[]
    def mock(url,h,limit):
        calls.append(url)
        if url==API+"/releases/latest":return 200,{},json.dumps(doc).encode()
        i=int(url.rsplit("/",1)[1]);return 200,{},bodies[i]
    def fixture():
        t=tempfile.TemporaryDirectory(prefix="rr-update-fixture-",dir="/tmp");p=pathlib.Path(t.name)
        (p/".disposable").write_bytes(b"disposable");(p/".disposable").chmod(0o600)
        provision_fixture(p,"4.6.4","0.1.0-1",1);return t,p
    def update(p,checkpoint=lambda x:None,get=mock):
        return update_fixture(p,get,local,now,keys/"pub",usign,checkpoint)
    def recover(p,when=now):
        return recover_fixture(p,local,when,keys/"pub",usign)
    def crash(p,phase):
        pid=os.fork()
        if pid==0:
            try:
                def cut(x):
                    if x==phase:os._exit(77)
                update(p,cut)
            except BaseException:os._exit(99)
            os._exit(98)
        _,status=os.waitpid(pid,0)
        assert os.waitstatus_to_exitcode(status)==77,(phase,status)
    for phase in ("incoming_created","manifest.txt","manifest.sig","package.bin","slot_prepared","floor_prepared","floor_committed","ready_committed"):
        t,p=fixture()
        with t:
            crash(p,phase)
            if phase in ("incoming_created","manifest.txt","manifest.sig"):
                rejects(lambda:recover(p));assert not (p/"ready").exists()
                assert read_floor(p/"floor.json","4.6.4")["sequence"]==1
            else:
                assert recover(p)=={"state":"staged","version":"0.1.0-2","sequence":2}
                assert recover(p)["sequence"]==2
                assert read_floor(p/"floor.json","4.6.4")["sequence"]==2
                assert not present(p/".floor-next") and not present(p/".incoming")
    t,p=fixture()
    with t:
        def fail(url,h,limit):
            if url.endswith("/assets/6"):raise OSError("network interrupted")
            return mock(url,h,limit)
        rejects(lambda:update(p,get=fail));assert recover(p)=={"state":"idle","sequence":1}
        assert update(p)["sequence"]==2
        rejects(lambda:recover(p,now+86400))
        (p/"ready/package.bin").write_bytes(b"bad")
        rejects(lambda:recover(p))
    t,p=fixture()
    with t:
        update(p)
        # Simulate reviewed owner removal of staging, but retain durable floor.
        import shutil
        shutil.rmtree(p/"ready")
        calls.clear();rejects(lambda:update(p));assert len(calls)==1
        doc=release(3,"0.1.0-2");rejects(lambda:update(p))
        doc=release(3,"0.1.0-3");assert update(p)["sequence"]==3
        (p/"floor.json").unlink();calls.clear();rejects(lambda:update(p));assert not calls
        rejects(lambda:provision_fixture(p,"4.6.4","0.1.0-1",1))
    doc=release()
    t,p=fixture()
    with t:
        crash(p,"floor_prepared");(p/".floor-next").write_bytes(b"corrupt")
        rejects(lambda:recover(p));assert not (p/"ready").exists()
    t,p=fixture()
    with t:
        with locked(p):
            rejects(lambda:update(p))
        assert update(p)["sequence"]==2
print("RR-11 durable sequence/version floor, 8 process-exit boundaries, retry and exact recovery PASS")
