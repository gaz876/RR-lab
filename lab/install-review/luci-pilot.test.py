"""Disposable root fixtures for the four-file read-only LuCI pilot."""
import os,pathlib,subprocess,tempfile
assert os.geteuid()==0
root=pathlib.Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="rr-luci-pilot-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    etc=d/"etc";tmp=d/"tmp";mock=d/"bin"
    for p in (etc,tmp,mock):p.mkdir(mode=0o755)
    tmp.chmod(0o1777)
    conf=etc/"rr-diagnostics";conf.mkdir(mode=0o750);os.chown(conf,0,65534)
    for name,value in (("v3-enabled","1\n"),("v3-cloud-enabled","0\n")):
        p=conf/name;p.write_text(value);os.chown(p,0,65534);p.chmod(0o640)
    cache=tmp/"rr-diagnostics-view";cache.mkdir(mode=0o700)
    snap=cache/"snapshot.json";snap.write_text("{}\n");snap.chmod(0o600)
    idcmd=mock/"id";idcmd.write_text('#!/bin/sh\ncase "$*" in "-u") echo 0;; "-g rrdiag") echo 65534;; *) exit 1;; esac\n');idcmd.chmod(0o755)
    base=d/"usr/libexec/rr-diagnostics-v3/lab/luci/root"
    paths=["usr/share/rpcd/ucode/rr.diagnostics","usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json",
        "usr/share/luci/menu.d/luci-app-rr-diagnostics.json","www/luci-static/resources/view/status/rr-diagnostics.js"]
    for rel in paths:
        p=base/rel;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes((root/"lab/luci/root"/rel).read_bytes());p.chmod(0o644)
        (d/rel).parent.mkdir(parents=True,exist_ok=True)
    s=(root/"lab/pilot/luci-pilot.sh").read_text()
    # Fixed paths only, do not recursively rewrite already substituted paths.
    s=s.replace("source=/usr/libexec/rr-diagnostics-v3/lab/luci/root","source="+str(base))
    s=s.replace("/tmp/rr-diagnostics-view",str(cache)).replace("! -L /tmp","! -L "+str(tmp)).replace("'%u:%g:%a' /tmp","'%u:%g:%a' "+str(tmp))
    s=s.replace("/etc/rr-diagnostics",str(conf)).replace("/etc/rr-install-in-progress",str(etc/"rr-install-in-progress")).replace("vendor_parent / && vendor_parent /etc ||", "vendor_parent "+str(d)+" && vendor_parent "+str(etc)+" ||")
    # Destinations need prefix, source must use the original relative path.
    s=s.replace('src="$source$dst"','src="$source${dst#'+str(d)+'}"'.replace("\\$","$"))
    for rel in paths:s=s.replace("        /"+rel,"        "+str(d/rel))
    # Fixture root is itself trusted; /tmp ancestor is deliberately outside it.
    s=s.replace('while [ "$p" != / ]; do','while [ "$p" != '+str(d)+' ]; do').replace("    safe_dir /\\n","    safe_dir "+str(d)+"\n")
    s=s.replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(mock)+":/usr/sbin:/usr/bin:/sbin:/bin")
    p=d/"pilot.sh";p.write_text(s)
    def run(rc,*args,out=None):
        r=subprocess.run(["/bin/sh",str(p),*args],capture_output=True,timeout=10)
        assert r.returncode==rc,(args,r.returncode,r.stdout,r.stderr)
        if out is not None:assert r.stdout.decode().strip()==out
    run(0,"--check",out="readonly_paths_available")
    assert not any((d/rel).exists() for rel in paths)
    bad=d/paths[-1];bad.write_text("owner file\n")
    run(3,"--activate-readonly")
    assert bad.read_text()=="owner file\n" and not any((d/rel).exists() for rel in paths[:-1])
    bad.unlink()
    run(0,"--activate-readonly",out="readonly_files_installed_rpc_reload_pending")
    run(0,"--verify",out="readonly_files_verified")
    run(3,"--activate-readonly")
    assert all((d/rel).read_bytes()==(base/rel).read_bytes() for rel in paths)
    bad.write_text("changed\n");run(3,"--verify")
    (conf/"v3-cloud-enabled").write_text("1\n");run(3,"--check")
    run(2,"--reload")
print("RR pilot read-only LuCI fixed four-file activation, collision and verification PASS")
