#!/usr/bin/env python3
"""Actual usign and refresh wrapper, isolated transport fixture."""
import os,pathlib,pwd,tempfile,subprocess
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-refresh-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    conf=d/"conf";conf.mkdir(mode=0o750);os.chown(conf,0,u.pw_gid)
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    p=tmp/"protected";p.mkdir(mode=0o700)
    here=d/"code";here.mkdir()
    bin=d/"bin";bin.mkdir()
    signer=os.environ["RR_USIGN"]
    (bin/"usign").symlink_to(signer)
    date=bin/"date";date.write_text("#!/bin/sh\necho 1800000001\n");date.chmod(0o755)
    boot="01234567-0123-4567-89ab-0123456789ab"
    (d/"boot").write_text(boot+"\n");(d/"uptime").write_text("100.1 0\n")
    subprocess.run([signer,"-G","-p",str(conf/"time.pub"),"-s",str(d/"key")],check=True,capture_output=True)
    (conf/"time.pub").chmod(0o600)
    endpoint=conf/"time.endpoint";endpoint.write_text("fixture.lab.workers.dev\n");endpoint.chmod(0o600)
    marker=conf/"enabled"
    def enable(v):
        marker.write_text(v+"\n");marker.chmod(0o640);os.chown(marker,0,u.pw_gid)
    enable("1")
    def patch(name):
        s=(ROOT/name).read_text().replace("/usr/libexec/rr-diagnostics-v3/lab/update",str(here)).replace("/etc/rr-update",str(conf)).replace("/tmp/rr-update-protected",str(p)).replace("[ ! -L /tmp ]",'[ ! -L "'+str(tmp)+'" ]').replace("'%u:%g:%a' /tmp","'%u:%g:%a' "+str(tmp)).replace("/proc/sys/kernel/random/boot_id",str(d/"boot")).replace("/proc/uptime",str(d/"uptime")).replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin").replace("id -g rrupdate","id -g nobody")
        dest=here/name;dest.write_text(s);dest.chmod(0o644);return dest
    patch("rr-time-anchor.sh");script=patch("rr-time-refresh.sh")
    fetch=here/"rr-time-fetch"
    def fixture(mode):
        body='[ "$1" = fixture.lab.workers.dev ] || exit 3\n'
        if mode=="fail":body+="exit 3\n"
        else:
            body+='printf "rr-time-v1 %s 1800000000\\n" "$2" >"'+str(d/"msg")+'"\n'
            body+='"'+signer+'" -S -s "'+str(d/"key")+'" -m "'+str(d/"msg")+'" -x "'+str(d/"sig")+'"\n'
            body+='cat "'+str(d/"msg")+'"\nprintf "untrusted comment: rr-time-v1\\n"\ntail -n 1 "'+str(d/"sig")+'"\n'
            if mode=="extra":body+='echo extra\n'
        fetch.write_text("#!/bin/sh\nset -eu\n"+body);fetch.chmod(0o755)
    def run(expect):
        r=subprocess.run(["sh",str(script)],capture_output=True,timeout=8)
        assert r.returncode==expect,(r.returncode,expect,r.stdout,r.stderr)
        assert not any((p/n).exists() for n in ["time.challenge","time.body","time.response","time.sig",".time-cycle",".time-lock"])
    fixture("fail");run(3);assert not (p/"clock").exists()
    fixture("extra");run(3);assert not (p/"clock").exists()
    fixture("ok");run(0);assert (p/"clock").read_text()==boot+" 1800000000 100\n"
    enable("0");run(2);enable("1")
    fixture("fail");run(3);assert (p/"clock").read_text()==boot+" 1800000000 100\n"
print("RR-11 signed refresh transaction, bounded failure cleanup, preserved anchor and consent PASS")
