#!/usr/bin/env python3
"""Real usign, disposable clock and challenge fixtures, no actual time change."""
import os,pathlib,tempfile,subprocess
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix="rr-time-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    conf=d/"conf";conf.mkdir(mode=0o750)
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    p=tmp/"protected";p.mkdir(mode=0o700)
    bin=d/"bin";bin.mkdir()
    signer=os.environ["RR_USIGN"]
    (bin/"usign").symlink_to(signer)
    date=bin/"date";date.write_text("#!/bin/sh\necho 1800000001\n");date.chmod(0o755)
    boot="01234567-0123-4567-89ab-0123456789ab"
    (d/"boot").write_text(boot+"\n");up=d/"uptime";up.write_text("100.1 0\n")
    subprocess.run([signer,"-G","-p",str(conf/"time.pub"),"-s",str(d/"key")],check=True,capture_output=True)
    (conf/"time.pub").chmod(0o600)
    body=(ROOT/"rr-time-anchor.sh").read_text().replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-protected",str(p)).replace("[ ! -L /tmp ]",'[ ! -L "'+str(tmp)+'" ]').replace("'%u:%g:%a' /tmp","'%u:%g:%a' "+str(tmp)).replace("/proc/sys/kernel/random/boot_id",str(d/"boot")).replace("/proc/uptime",str(up)).replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin")
    script=d/"anchor";script.write_text(body)
    def run(action,expect):
        r=subprocess.run(["sh",str(script),action],capture_output=True,timeout=8)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        return r.stdout.decode().strip()
    def response(nonce,epoch=1800000000):
        m=p/"time.response";m.write_text("rr-time-v1 "+nonce+" "+str(epoch)+"\n");m.chmod(0o600)
        sig=p/"time.sig";sig.unlink(missing_ok=True)
        subprocess.run([signer,"-S","-s",str(d/"key"),"-m",str(m),"-x",str(sig)],check=True,capture_output=True)
        sig.chmod(0o600)
    nonce=run("--challenge",0);assert len(nonce)==64
    run("--challenge",6)
    response("0"*64);run("--accept",3);assert not (p/"clock").exists()
    response(nonce);up.write_text("103.0 0\n");run("--accept",3)
    up.write_text("101.0 0\n")
    response(nonce,1800000100);run("--accept",3)
    response(nonce);(p/"time.sig").write_text("bad");run("--accept",3)
    response(nonce);assert run("--accept",0)=='{"state":"anchor_accepted"}'
    assert (p/"clock").read_text()==boot+" 1800000000 101\n"
    run("--accept",3)
    n2=run("--challenge",0);assert n2!=nonce
    response(nonce);run("--accept",3)
    assert (p/"clock").read_text()==boot+" 1800000000 101\n"
print("RR-11 signed time challenge, wrong nonce, expiry, bad signature and replay refusal PASS")
