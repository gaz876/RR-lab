#!/usr/bin/env python3
"""Real pinned usign and ucode on host, real non-root UID, disposable keys only."""
import os,pathlib,pwd,tempfile,subprocess,shutil,json
from contract import FIELDS,PROFILES,PACKAGE,ARCH,TARGET,CHANNEL
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
now=1800000000
with tempfile.TemporaryDirectory(prefix="rr-target-verify-") as raw:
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
    source=d/"input";source.mkdir(mode=0o700);os.chown(source,u.pw_uid,u.pw_gid)
    secrets=d/"keys";secrets.mkdir(mode=0o700)
    for n in ("trusted","other"):
        subprocess.run([str(bin/"usign"),"-G","-p",str(secrets/(n+".pub")),"-s",str(secrets/(n+".key"))],check=True,capture_output=True,timeout=5)
    pub=conf/"trusted.pub";shutil.copyfile(secrets/"trusted.pub",pub);os.chown(pub,0,u.pw_gid);pub.chmod(0o640)
    shutil.copyfile(ROOT/"manifest.uc",here/"manifest.uc")
    (here/"verify-manifest.sh").write_text((ROOT/"verify-manifest.sh").read_text().replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-work/.incoming",str(source)).replace("rrupdate","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    def put(name,b):
        p=source/name
        if p.is_symlink():p.unlink()
        p.write_bytes(b);os.chown(p,u.pw_uid,u.pw_gid);p.chmod(0o600)
    def sign(raw,key="trusted"):
        (secrets/"m").write_bytes(raw)
        subprocess.run([str(bin/"usign"),"-S","-s",str(secrets/(key+".key")),"-m",str(secrets/"m"),"-x",str(secrets/"sig")],check=True,capture_output=True,timeout=5)
        put("manifest.txt",raw);put("manifest.sig",(secrets/"sig").read_bytes())
    def run(args,expect=0,root=False):
        r=subprocess.run(["sh",str(here/"verify-manifest.sh"),"--verify",*args],user=0 if root else u.pw_uid,group=0 if root else u.pw_gid,extra_groups=[],capture_output=True,timeout=12)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert b"SECRET_FIXTURE" not in r.stdout+r.stderr
        if expect:assert not r.stdout;return None
        return json.loads(r.stdout)
    for fw,(ow,manager,ext) in PROFILES.items():
        m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-2",sequence="2",issued=str(now-60),
            expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
            asset=PACKAGE+"-0.1.0-2-"+fw+"-"+ARCH+"."+ext,size="12345",sha256="b"*64,commit="a"*40)
        def encode(x):return "".join(k+"="+x[k]+"\n" for k in FIELDS).encode()
        raw=encode(m)
        args=[fw,ow,TARGET,ARCH,manager,"0.1.0-r1" if manager=="apk" else "0.1.0-1","1","0.1.0-1",str(now),"2","trusted-clock"]
        sign(raw);assert run(args)=={"asset":m["asset"],"sequence":2,"version":m["version"],"size":12345,"sha256":"b"*64}
        run(args,2,root=True)
        for i,v in [(0,"unknown"),(2,"other"),(3,"aarch64_generic"),(4,"other"),(5,"0.1.0-r10" if manager=="apk" else "0.1.0-10"),
                    (6,"2"),(7,"0.1.0-2"),(8,str(now+86400)),(9,"3"),(10,"unverified")]:
            a=args.copy();a[i]=v;run(a,3)
        a=args.copy();a[5]="0.1.0-1" if manager=="apk" else "0.1.0-r1";run(a,3)
        for k,v in [("size","2097153"),("asset","../SECRET_FIXTURE.apk"),("sequence","02"),("version","0.1.00-2"),("sha256","b"*63),("commit","x"*40),("expires",str(now+31*86400)),("channel","other"),("sha256","b"*64+"\x00x")]:
            sign(encode({**m,k:v}));run(args,3)
        for invalid in [raw+b"extra=SECRET_FIXTURE\n",raw.replace(b"\n",b"\r\n"),raw[:-1],raw.replace(b"schema=1\n",b"schema=1\nschema=1\n")]:
            sign(invalid);run(args,3)
        sign(raw,"other");run(args,3)
        sign(raw);put("manifest.txt",raw+b"\n");run(args,3)
        sign(raw);pub.chmod(0o644);run(args,3);pub.chmod(0o640)
        (source/"manifest.txt").unlink();(source/"manifest.txt").symlink_to(pub);run(args,3)
    print("RR-11 target ucode/usign exact manifest, native APK/IPK versions, non-root and hostile inputs PASS")
