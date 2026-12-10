#!/usr/bin/env python3
"""Actual shell observer and pinned ucode, mocked ubus/gate, root disposable paths."""
import json,os,pathlib,subprocess,tempfile
assert os.geteuid()==0
src=pathlib.Path(__file__).resolve().parent
build=pathlib.Path(os.environ["RR_UCODE_BUILD"]).resolve()
with tempfile.TemporaryDirectory(prefix="rr-observe-fixture-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    usr=d/"usr";lib=usr/"libexec";here=lib/"rr-install-supervisor"
    for p in (usr,lib,here):p.mkdir(mode=0o755)
    tmp=d/"tmp";tmp.mkdir();tmp.chmod(0o1777)
    for n in ("rr-update-protected","rr-diagnostics-view"):(tmp/n).mkdir(mode=0o700)
    parser=here/"procd-state.uc";parser.write_bytes((src/"procd-state.uc").read_bytes());parser.chmod(0o644)
    gate=here/"rr-install-gate";gate.write_text("#!/bin/sh\n[ \"$#\" = 2 ] && [ \"$1\" = --check ] && [ \"$2\" = "+("a"*64)+" ]\n");gate.chmod(0o755)
    mock=d/"bin";mock.mkdir(mode=0o755)
    uc=mock/"ucode";uc.write_text("#!/bin/sh\nexport LD_LIBRARY_PATH='"+str(build)+"'\nexec '"+str(build/"ucode")+"' -L '"+str(build/"*.so")+"' \"$@\"\n");uc.chmod(0o755)
    ub=mock/"ubus"
    ub.write_text("#!/bin/sh\n[ \"$#\" = 7 ] || exit 4\ncase \"$7\" in *rr-update*) cat '"+str(d/"update")+"' ;; *rr-diagnostics-v3*) cat '"+str(d/"diag")+"' ;; *) exit 4;; esac\n")
    # ubus -t 1 call service list <json> is six args.
    ub.write_text(ub.read_text().replace('"$#" = 7','"$#" = 6').replace('"$7"','"$6"'));ub.chmod(0o755)
    source=(src/"observe-quiescence.sh").read_text()
    # Replace fixed production /tmp references before inserting fixture paths.
    source=source.replace("/tmp",str(tmp))
    source=source.replace("/usr/libexec/rr-install-supervisor",str(here)).replace("for dir in /usr /usr/libexec",f"for dir in {usr} {lib}")
    source=source.replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(mock)+":/usr/sbin:/usr/bin:/sbin:/bin")
    exe=d/"observe.sh";exe.write_text(source)
    token="a"*64
    def run(rc,*args):
        r=subprocess.run(["/bin/sh",str(exe),*(args or (token,))],capture_output=True,timeout=10)
        if r.returncode!=rc:
            # Trace only synthetic paths and data; never repeat a live operation.
            trace=subprocess.run(["/bin/sh","-x",str(exe),*(args or (token,))],capture_output=True,timeout=10)
            raise AssertionError((r.returncode,rc,r.stderr,r.stdout,trace.stderr[-8000:]))
        assert r.stdout==(b'{"state":"observed_quiescent"}\n' if rc==0 else b"")
        assert not list((tmp/"rr-update-protected").glob(".observe.*"))
    def responses(u=b"{}",v=b"{}"):
        (d/"update").write_bytes(u);(d/"diag").write_bytes(v)
    responses();run(0)
    run(3,"b"*64);run(2,"short")
    lock=tmp/"rr-update-protected/.service-lock";lock.mkdir();run(6);lock.rmdir()
    lock.symlink_to(d/"missing");run(6);lock.unlink()
    responses(b" "*200000);run(3)
    responses(b"bad");run(3)
    responses(json.dumps({"rr-update":{"instances":{"instance1":{"running":True,"pid":123,"command":["/bin/sh","/usr/libexec/rr-diagnostics-v3/lab/update/update-loop.sh"]}}}}).encode());run(6)
    responses();parser.chmod(0o666);run(3);parser.chmod(0o644)
    run(0)
print("RR-11 bounded shell procd observation, gate check, malformed output and lock refusal PASS")
