#!/usr/bin/env python3
"""Actual root copy primitive, real target-version usign/ucode, disposable filesystem."""
import os,pathlib,pwd,tempfile,subprocess,shutil,json,hashlib
from contract import FIELDS,PROFILES,PACKAGE,ARCH,TARGET,CHANNEL
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody");now=1800000000
with tempfile.TemporaryDirectory(prefix="rr-protect-test-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"code";here.mkdir()
    bin=d/"bin";bin.mkdir();runtime=d/"runtime";runtime.mkdir()
    build=pathlib.Path(os.environ["RR_UCODE_BUILD"])
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    (bin/"ucode").write_text('#!/bin/sh\nexport LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"\n');(bin/"ucode").chmod(0o755)
    shutil.copy2(os.environ["RR_USIGN"],bin/"usign")
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    store=conf/"store";store.mkdir(mode=0o700)
    work=tmp/"rr-update-work";work.mkdir(mode=0o700);os.chown(work,u.pw_uid,u.pw_gid)
    protected=tmp/"rr-update-protected";protected.mkdir(mode=0o700)
    candidate=work/"candidate";candidate.mkdir(mode=0o700);os.chown(candidate,u.pw_uid,u.pw_gid)
    secrets=d/"keys";secrets.mkdir(mode=0o700)
    for n in ("trusted","other"):
        subprocess.run([str(bin/"usign"),"-G","-p",str(secrets/(n+".pub")),"-s",str(secrets/(n+".key"))],check=True,capture_output=True,timeout=5)
    pub=conf/"trusted.pub";shutil.copyfile(secrets/"trusted.pub",pub);os.chown(pub,0,u.pw_gid);pub.chmod(0o640)
    marker=conf/"enabled"
    def enable(b=b"1\n"):
        marker.write_bytes(b);os.chown(marker,0,u.pw_gid);marker.chmod(0o640)
    enable()
    for name in ("manifest.uc","discover.uc"):
        shutil.copyfile(ROOT/name,here/name);(here/name).chmod(0o644)
    source=(ROOT/"rr-protect.c").read_text().replace('#define TMP "/tmp"','#define TMP "'+str(tmp)+'"').replace('"/etc/rr-update"','"'+str(conf)+'"').replace('"rrupdate"','"nobody"')
    (here/"fixture.c").write_text(source)
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(here/"fixture.c"),"-o",str(here/"rr-protect")],check=True)
    (here/"protect.sh").write_text((ROOT/"protect.sh").read_text().replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-protected",str(protected)).replace("[ ! -L /tmp ]", '[ ! -L "'+str(tmp)+'" ]').replace("'%u:%a' /tmp","'%u:%a' "+str(tmp)).replace("rrupdate","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    def put(name,b):
        p=candidate/name
        if p.is_symlink():p.unlink()
        p.write_bytes(b);os.chown(p,u.pw_uid,u.pw_gid);p.chmod(0o600)
    def prepare(fw="4.6.4",key="trusted"):
        ow,manager,ext=PROFILES[fw];payload=("fixture "+fw).encode()
        m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-2",sequence="2",issued=str(now-60),
            expires=str(now+86400),firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
            asset=PACKAGE+"-0.1.0-2-"+fw+"-"+ARCH+"."+ext,size=str(len(payload)),sha256=hashlib.sha256(payload).hexdigest(),commit="a"*40)
        text="".join(k+"="+m[k]+"\n" for k in FIELDS).encode();(secrets/"m").write_bytes(text)
        subprocess.run([str(bin/"usign"),"-S","-s",str(secrets/(key+".key")),"-m",str(secrets/"m"),"-x",str(secrets/"sig")],check=True,capture_output=True,timeout=5)
        for n,b in [("manifest.txt",text),("manifest.sig",(secrets/"sig").read_bytes()),("package.bin",payload)]:put(n,b)
        return [fw,ow,TARGET,ARCH,manager,"0.1.0-r1","1","0.1.0-1",str(now),"trusted-clock"],payload
    def run(args,expect=0,user=0):
        r=subprocess.run(["sh",str(here/"protect.sh"),"--protect",*args],user=user,group=0 if user==0 else u.pw_gid,extra_groups=[],capture_output=True,timeout=30)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        if expect:assert not r.stdout
        else:assert json.loads(r.stdout)=={"state":"protected_pending"}
    def clear():
        # Test fixture only; production never discards ambiguous protected state.
        for p in (protected/"capture",store/".pending"):
            if p.exists():shutil.rmtree(p)
    def not_persisted():assert not (store/".pending").exists() and not (store/"ready").exists()
    for fw in PROFILES:
        args,payload=prepare(fw);run(args)
        pending=store/".pending";assert pending.stat().st_uid==0 and pending.stat().st_mode&0o777==0o700
        assert {p.name for p in pending.iterdir()}=={"manifest.txt","manifest.sig","package.bin"}
        assert all(p.stat().st_uid==0 and p.stat().st_gid==0 and p.stat().st_mode&0o777==0o600 for p in pending.iterdir())
        put("package.bin",b"mutated");assert (pending/"package.bin").read_bytes()==payload
        assert not (store/"ready").exists();run(args,6);clear()
    args,payload=prepare();run(args,2,user=u.pw_uid);not_persisted()
    enable(b"0\n");run(args,2);not_persisted();enable()
    enable(b"1\0");run(args,2);not_persisted();enable()
    args,_=prepare(key="other");run(args,3);not_persisted();clear()
    args,payload=prepare();put("package.bin",b"x"*len(payload));run(args,3);not_persisted();clear()
    args,payload=prepare();a=args.copy();a[6]="2";run(a,3);not_persisted();clear()
    args,payload=prepare();(candidate/"package.bin").unlink();(candidate/"package.bin").symlink_to(pub);run(args,3);not_persisted();clear()
    args,payload=prepare();link=candidate/"hard";os.link(candidate/"package.bin",link)
    run(args,3);not_persisted();link.unlink();clear()
    args,payload=prepare();(candidate/"package.bin").unlink();os.mkfifo(candidate/"package.bin",0o600);os.chown(candidate/"package.bin",u.pw_uid,u.pw_gid)
    run(args,3);not_persisted();(candidate/"package.bin").unlink();clear()
    args,payload=prepare();put("package.bin",b"x"*2097153);run(args,3);not_persisted();clear()
    args,payload=prepare();(store/".pending").mkdir(mode=0o700);run(args,6);clear()
    args,payload=prepare();(protected/".lock").mkdir(mode=0o700);run(args,6);(protected/".lock").rmdir()
    print("RR-11 root protected copy, reverified signed bytes, persistent pending and unsafe input refusal PASS")

    # Durable recovery uses the same isolated store and pinned real verifiers.
    source=(ROOT/"rr-state-sync.c").read_text().replace('"/etc/rr-update"','"'+str(conf)+'"').replace('"rrupdate"','"nobody"')
    (here/"state.c").write_text(source)
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(here/"state.c"),"-o",str(here/"rr-state-sync")],check=True)
    (here/"recover.sh").write_text((ROOT/"recover.sh").read_text().replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-protected",str(protected)).replace("[ ! -L /tmp ]",'[ ! -L "'+str(tmp)+'" ]').replace("'%u:%a' /tmp","'%u:%a' "+str(tmp)).replace("rrupdate","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    def record(name,value):
        p=store/name;p.write_text(value+"\n");p.chmod(0o600)
    def baseline(fw):
        for n in ("ready",".pending"):
            if (store/n).exists():shutil.rmtree(store/n)
        for n in ("floor",".floor-next"):
            (store/n).unlink(missing_ok=True)
        if (protected/"capture").exists():shutil.rmtree(protected/"capture")
        record("floor",fw+" 1 0.1.0-1 "+"0"*64)
    def recover(args,expect=0,state="ready"):
        a=args[:6]+args[8:]
        r=subprocess.run(["sh",str(here/"recover.sh"),"--recover",*a],capture_output=True,timeout=40)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        if expect:assert not r.stdout
        else:assert json.loads(r.stdout)=={"state":state}
    for fw in PROFILES:
        for phase in ("pending","prepared","committed"):
            baseline(fw);args,payload=prepare(fw);recover(args,state="idle");run(args)
            p=store/".pending"
            expected=fw+" 2 0.1.0-2 "+hashlib.sha256((p/"manifest.txt").read_bytes()).hexdigest()
            if phase!="pending":record(".floor-next",expected)
            if phase=="committed":
                subprocess.run([str(here/"rr-state-sync"),"--floor"],check=True)
            # Simulated reboot loses volatile capture, but not the durable store.
            shutil.rmtree(protected/"capture")
            recover(args);recover(args)
            assert (store/"floor").read_text()==expected+"\n"
            assert (store/"ready/package.bin").read_bytes()==payload
            assert not (store/".pending").exists() and not (store/".floor-next").exists()
        baseline(fw);args,payload=prepare(fw);run(args)
        record(".floor-next",fw+" 3 0.1.0-3 "+"a"*64)
        recover(args,6);assert not (store/"ready").exists()
        (store/".floor-next").unlink()
        enable(b"0\n");recover(args,2);enable()
        (store/".pending/package.bin").write_bytes(b"corrupt")
        recover(args,3);assert not (store/"ready").exists()
        baseline(fw);args,payload=prepare(fw);run(args)
        expired=args.copy();expired[8]=str(now+86400)
        recover(expired,3)
        # Verify the exact ownership/mode/link-count check does not regress.
        hard=store/"floor-hardlink";os.link(store/"floor",hard)
        recover(args,3);hard.unlink()
        (store/"floor").chmod(0o644);recover(args,3);(store/"floor").chmod(0o600)
        recover(args)
        (store/"floor").unlink();recover(args,3)
    print("RR-11 root durable recovery, prepared/committed interruption states and refusal PASS")
