#!/usr/bin/env python3
"""Real target ucode/usign and nonroot orchestration; mock fixed fetch, no network."""
import os,pathlib,pwd,tempfile,subprocess,shutil,json,hashlib
from contract import FIELDS,PROFILES,PACKAGE,ARCH,TARGET,CHANNEL
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody");now=1800000000
with tempfile.TemporaryDirectory(prefix="rr-acquire-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"code";here.mkdir()
    bin=d/"bin";bin.mkdir();runtime=d/"runtime";runtime.mkdir()
    build=pathlib.Path(os.environ["RR_UCODE_BUILD"])
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    (bin/"ucode").write_text('#!/bin/sh\nexport LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"\n');(bin/"ucode").chmod(0o755)
    shutil.copy2(os.environ["RR_USIGN"],bin/"usign")
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    work=d/"work";work.mkdir(mode=0o700);os.chown(work,u.pw_uid,u.pw_gid)
    secrets=d/"keys";secrets.mkdir(mode=0o700)
    for n in ("trusted","other"):
        subprocess.run([str(bin/"usign"),"-G","-p",str(secrets/(n+".pub")),"-s",str(secrets/(n+".key"))],check=True,capture_output=True,timeout=5)
    pub=conf/"trusted.pub";shutil.copyfile(secrets/"trusted.pub",pub);os.chown(pub,0,u.pw_gid);pub.chmod(0o640)
    marker=conf/"enabled"
    def enable(b=b"1\n"):
        marker.write_bytes(b);os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    enable()
    for name in ("manifest.uc","discover.uc"):shutil.copyfile(ROOT/name,here/name)
    for name in ("acquire.sh","verify-manifest.sh"):
        (here/name).write_text((ROOT/name).read_text().replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-work",str(work)).replace("rrupdate","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    files=d/"remote";files.mkdir()
    calls=d/"calls";calls.touch();os.chown(calls,u.pw_uid,u.pw_gid);calls.chmod(0o600)
    fetch=here/"rr-fetch"
    fetch.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> '"+str(calls)+"'\ncase \"$1\" in --latest) cat '"+str(files)+"/release';; --asset) cat '"+str(files)+"/'\"$2\"; [ ! -f '"+str(files)+"/fail' ] || [ \"$2\" != 6 ];; *) exit 2;; esac\n");fetch.chmod(0o755)
    assets=[];bodies={}
    for fw,(ow,manager,ext) in PROFILES.items():
        payload=("inert synthetic "+fw).encode()
        m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-2",sequence="2",issued=str(now-60),
            expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
            asset=PACKAGE+"-0.1.0-2-"+fw+"-"+ARCH+"."+ext,size=str(len(payload)),sha256=hashlib.sha256(payload).hexdigest(),commit="a"*40)
        text="".join(k+"="+m[k]+"\n" for k in FIELDS).encode();(secrets/"m").write_bytes(text)
        subprocess.run([str(bin/"usign"),"-S","-s",str(secrets/"trusted.key"),"-m",str(secrets/"m"),"-x",str(secrets/"sig")],check=True,capture_output=True,timeout=5)
        for name,b in [("manifest-"+fw+".txt",text),("manifest-"+fw+".txt.sig",(secrets/"sig").read_bytes()),(m["asset"],payload)]:
            i=len(assets)+1;assets.append({"id":i,"name":name,"size":len(b),"state":"uploaded","browser_download_url":"https://evil.invalid/SECRET_FIXTURE"});bodies[i]=b;(files/str(i)).write_bytes(b)
    doc={"id":42,"draft":False,"prerelease":False,"immutable":True,"tag_name":CHANNEL+"-2","assets":assets}
    def metadata(): (files/"release").write_text(json.dumps(doc))
    metadata()
    def run(fw="4.6.4",expect=0,floor="1",root=False):
        ow,manager,_=PROFILES[fw]
        args=[fw,ow,TARGET,ARCH,manager,"0.1.0-r1" if manager=="apk" else "0.1.0-1",floor,"0.1.0-1",str(now),"trusted-clock"]
        calls.write_text("")
        r=subprocess.run(["sh",str(here/"acquire.sh"),"--acquire",*args],user=0 if root else u.pw_uid,group=0 if root else u.pw_gid,extra_groups=[],capture_output=True,timeout=15)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert b"SECRET_FIXTURE" not in r.stdout+r.stderr
        if expect:assert not r.stdout
        else:assert json.loads(r.stdout)=={"state":"candidate_verified"}
        return calls.read_text().splitlines()
    def absent():assert not (work/"candidate").exists() and not (work/".incoming").exists()
    for fw,ids in [("3.12.4",[1,2,3]),("4.6.4",[4,5,6])]:
        seen=run(fw)
        assert seen==["--latest"]+["--asset "+str(i)+" "+str(len(bodies[i])) for i in ids],seen
        candidate=work/"candidate";assert {p.name for p in candidate.iterdir()}=={"manifest.txt","manifest.sig","package.bin"}
        assert (candidate/"package.bin").read_bytes()==bodies[ids[2]]
        assert all(p.stat().st_mode&0o777==0o600 for p in candidate.iterdir())
        assert not run(fw,6)
        shutil.rmtree(candidate)
    assert not run(expect=2,root=True);absent()
    enable(b"0\n");assert not run(expect=2);absent()
    enable(b"1\0");assert not run(expect=2);absent()
    enable()
    assert run(expect=3,floor="2")==["--latest"];absent()
    doc["immutable"]=False;metadata();assert run(expect=3)==["--latest"];absent();doc["immutable"]=True;metadata()
    (files/"5").write_bytes(b"x"*len(bodies[5]));seen=run(expect=3);assert len(seen)==3;absent();(files/"5").write_bytes(bodies[5])
    assets[5]["size"]+=1;metadata();assert len(run(expect=3))==3;absent();assets[5]["size"]-=1;metadata()
    (files/"6").write_bytes(b"x"*len(bodies[6]));assert len(run(expect=3))==4;absent();(files/"6").write_bytes(bodies[6])
    (files/"fail").touch();assert len(run(expect=3))==4;absent();(files/"fail").unlink()
    (work/".incoming").mkdir();assert not run(expect=6);(work/".incoming").rmdir()
    run();print("RR-11 target signature-first acquisition, separate consent, hash, failure cleanup and inert candidate PASS")
