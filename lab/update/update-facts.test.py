#!/usr/bin/env python3
"""Disposable local identity/time fixture using pinned actual ucode."""
import os,pathlib,pwd,tempfile,subprocess,shutil,json
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-facts-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"code";here.mkdir()
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    protected=tmp/"rr-update-protected";protected.mkdir(mode=0o700)
    bin=d/"bin";bin.mkdir();runtime=d/"runtime";runtime.mkdir()
    build=pathlib.Path(os.environ["RR_UCODE_BUILD"])
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    def script(name,body):
        p=bin/name;p.write_text("#!/bin/sh\n"+body+"\n");p.chmod(0o755)
    script("ucode",'export LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"')
    script("uname","echo aarch64")
    script("date","echo 1800000100")
    boot="01234567-0123-4567-89ab-0123456789ab"
    (d/"boot").write_text(boot+"\n");(d/"uptime").write_text("200.10 30.0\n")
    def record(p,value):
        p.write_text(value+"\n");p.chmod(0o600)
    record(protected/"clock",boot+" 1800000000 100")
    shutil.copyfile(ROOT/"facts-board.uc",here/"facts-board.uc")
    (here/"facts-board.uc").chmod(0o644)
    body=(ROOT/"rr-update-facts").read_text().replace("/usr/libexec/rr-diagnostics-v3/lab/update",str(here)).replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-protected",str(protected)).replace("[ ! -L /tmp ]",'[ ! -L "'+str(tmp)+'" ]').replace("'%u:%a' /tmp","'%u:%a' "+str(tmp)).replace("rrupdate","nobody").replace("/proc/sys/kernel/random/boot_id",str(d/"boot")).replace("/proc/uptime",str(d/"uptime")).replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin")
    p=here/"facts";p.write_text(body)
    def board(ow,target="mediatek/filogic"):
        doc=dict(board_name="fixture,ax3000",release=dict(version=ow,revision="r123-test",target=target))
        script("ubus","printf '%s\\n' '"+json.dumps(doc)+"'")
    def run(expect,output=""):
        r=subprocess.run(["sh",str(p)],capture_output=True,timeout=10)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert r.stdout.decode().strip()==output
    for fw,ow,manager in [("3.12.4","24.10.8","opkg"),("4.6.4","25.12.6","apk")]:
        for n in ("opkg","apk"):(bin/n).unlink(missing_ok=True)
        record(conf/"profile",fw+" fixture,ax3000 r123-test")
        board(ow)
        script(manager,"echo '"+("rr-diagnostics-v3 - 0.1.0-r2" if manager=="opkg" else "rr-diagnostics-v3-0.1.0-r2 aarch64_cortex-a53 {rr-diagnostics-v3} (MIT) [installed]")+"'")
        out=fw+" "+ow+" mediatek/filogic aarch64_cortex-a53 "+manager+" 0.1.0-r2 1800000100 trusted-clock"
        run(0,out)
        board(ow,"other");run(3);board(ow)
        script("date","echo 1800000200");run(3);script("date","echo 1800000100")
        (d/"boot").write_text("wrong\n");run(3);(d/"boot").write_text(boot+"\n")
        (protected/"clock").chmod(0o644);run(3);(protected/"clock").chmod(0o600)
        (d/"uptime").write_text("90000.0 0\n");run(3);(d/"uptime").write_text("200.10 30.0\n")
        run(0,out)
    (protected/"clock").unlink();run(3)
print("RR-11 pinned local identity and boot-scoped owner clock refusal PASS")
