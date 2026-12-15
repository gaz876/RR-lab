"""Root disposable pilot fixtures: no real package manager, network or device."""
import os,pathlib,subprocess,tempfile
assert os.geteuid()==0
src=pathlib.Path(__file__).resolve().parents[1]/"pilot/local-pilot.sh"
with tempfile.TemporaryDirectory(prefix="rr-pilot-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";usr=d/"usr";tmp=d/"tmp";mock=d/"bin"
    base=usr/"libexec/rr-diagnostics-v3";here=base/"lab/luci"
    for p in (etc,usr,usr/"libexec",base,base/"lab",here,tmp,mock):p.mkdir(mode=0o755)
    tmp.chmod(0o1777)
    conf=etc/"rr-diagnostics";cache=tmp/"rr-diagnostics-view"
    for name in ("unified-tick.sh","cache-policy.sh","publish.sh","publish.uc","history-append.sh","history-append.uc","drop-privileges"):
        p=here/name;p.write_text("exit 0\n");p.chmod(0o755 if name=="drop-privileges" else 0o644)
    (here/"cache-policy.sh").write_text("rr_ram_ready() { return 0; }\n")
    def cmd(name,body):
        p=mock/name;p.write_text("#!/bin/sh\n"+body+"\n");p.chmod(0o755)
    cmd("id",'case "$*" in "-u") echo 0;; "-u rrdiag"|"-g rrdiag") echo 65534;; *) exit 1;; esac')
    cmd("uname","echo aarch64")
    cmd("opkg","echo 'rr-diagnostics-v3 - 0.1.0-r8'")
    cmd("ucode","exit 0")
    cmd("ubus","printf '{}\\n'")
    # Test-only fixed paths and mock PATH; no real /etc or /tmp changes.
    s=src.read_text().replace("/tmp",str(tmp)).replace("/etc",str(etc)).replace("/usr/libexec",str(usr/"libexec")).replace(" /usr "," "+str(usr)+" ").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(mock)+":/usr/sbin:/usr/bin:/sbin:/bin")
    p=d/"pilot.sh";p.write_text(s)
    def run(rc,*args,out=None):
        r=subprocess.run(["/bin/sh",str(p),*args],capture_output=True,timeout=8)
        assert r.returncode==rc,(args,r.returncode,r.stdout,r.stderr)
        if out is not None:assert r.stdout.decode().strip()==out
    run(0,"--check",out="manager=opkg package=r8 configuration=absent cache=absent")
    assert not conf.exists() and not cache.exists()
    for wrong in ("0.1.0-r4","0.1.0-r5","0.1.0-r7"):
        cmd("opkg",f"echo 'rr-diagnostics-v3 - {wrong}'");run(3,"--check")
    (mock/"opkg").unlink()
    cmd("apk","echo 'rr-diagnostics-v3-0.1.0-r8 aarch64_cortex-a53 {rr-diagnostics-v3} (MIT) [installed]'")
    run(0,"--check",out="manager=apk package=r8 configuration=absent cache=absent")
    cmd("apk","echo 'rr-diagnostics-v3-0.1.0-r8 x86_64 [installed]'");run(3,"--check")
    (mock/"apk").unlink()
    cmd("opkg","echo 'rr-diagnostics-v3 - 0.1.0-r8'")
    run(3,"--sample")
    run(0,"--prepare-local",out="local_pilot_prepared")
    assert (conf/"v3-enabled").read_bytes()==b"1\n"
    assert (conf/"v3-cloud-enabled").read_bytes()==b"0\n"
    assert conf.stat().st_gid==65534 and cache.stat().st_mode&0o777==0o700
    run(0,"--prepare-local")
    tick=here/"unified-tick.sh"
    tick.write_text("test \"$#\" = 1 && test \"$1\" = --local-only || exit 2\numask 077\nprintf '{}\\n' > '"+str(cache/"snapshot.json")+"'\n")
    run(0,"--sample",out="local_sample_ready")
    for name in ("v3-active-probe-enabled",".v3-active-probe-next"):
        active=conf/name;active.symlink_to(d/"missing")
        run(3,"--check");run(3,"--sample");active.unlink()
    (conf/"v3-cloud-enabled").write_text("1\n");run(3,"--sample")
    assert (conf/"v3-cloud-enabled").read_text()=="1\n"
    (conf/"v3-cloud-enabled").write_text("0\n")
    cmd("ubus","printf '{\"rr-update\":{}}\\n'");run(3,"--sample")
    cmd("ubus","printf '{}\\n'")
    gate=etc/"rr-install-in-progress";gate.symlink_to(d/"missing");run(3,"--sample");gate.unlink()
    lock=cache/".tick-lock";lock.mkdir();run(3,"--sample");lock.rmdir()
    run(2,"--allow-cloud")
print("RR pilot local-only checks, exclusive initial provisioning and fixed sample invocation PASS")
