#!/usr/bin/env python3
"""Real privilege drop, one collection, same cache bytes, no external traffic."""
import json, os, pathlib, pwd, subprocess, tempfile, shutil
ROOT=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
u=pwd.getpwnam("nobody")
with tempfile.TemporaryDirectory(prefix="rr-unified-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    here=d/"lab"/"luci";here.mkdir(parents=True)
    sv=here.parent/"snapshot-v3";sv.mkdir()
    cfg=d/"config";cfg.mkdir(mode=0o750);os.chown(cfg,0,u.pw_gid)
    cache=d/"cache";cache.mkdir(mode=0o700)
    sync=d/"sync";sync.mkdir(mode=0o700);os.chown(sync,u.pw_uid,u.pw_gid)
    bin=d/"bin";bin.mkdir();runtime=d/"runtime";runtime.mkdir()
    build=pathlib.Path(os.environ["RR_UCODE"]).parent.parent/"ucode-build"
    shutil.copy2(build/"ucode",runtime/"ucode")
    for lib in build.glob("*.so*"):
        if lib.is_file():shutil.copy2(lib,runtime/lib.name)
    (bin/"ucode").write_text('#!/bin/sh\nexport LD_LIBRARY_PATH="'+str(runtime)+'"\nexec "'+str(runtime/'ucode')+'" -L "'+str(runtime/'*.so')+'" "$@"\n');(bin/"ucode").chmod(0o755)
    def put(name,value):
        p=cfg/name;p.write_text(value);os.chown(p,0,u.pw_gid);p.chmod(0o640)
    put("v3-enabled","1\n");put("v3-cloud-enabled","1\n")
    put("v3-endpoint","https://telemetry.invalid/v3/telemetry\n");put("v3-token","0"*64+"\n")
    for name in ["cache-policy.sh","collect-unprivileged.sh","unified-tick.sh","publish.sh","publish.uc","history-append.sh","history-append.uc","unified-loop.sh"]:
        text=(ROOT/name).read_text().replace("    rr_ram_ready || return 1\n","").replace("/usr/libexec/rr-diagnostics-v3/lab/luci",str(here)).replace("/tmp/rr-diagnostics-view",str(cache)).replace("/etc/rr-diagnostics",str(cfg)).replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin")
        (here/name).write_text(text)
    (sv/"send-snapshot.sh").write_text((ROOT.parent/"snapshot-v3/send-snapshot.sh").read_text().replace("/etc/rr-diagnostics",str(cfg)).replace("rrdiag","nobody").replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin","PATH="+str(bin)+":/usr/sbin:/usr/bin:/sbin:/bin"))
    source=(ROOT/"drop-privileges.c").read_text().replace("/usr/libexec/rr-diagnostics-v3/lab/luci",str(here)).replace("/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3",str(sv)).replace('getpwnam("rrdiag")','getpwnam("nobody")').replace('getgrnam("rrdiag")','getgrnam("'+__import__("grp").getgrgid(u.pw_gid).gr_name+'")')
    c=d/"drop.c";c.write_text(source)
    helper=here/"drop-privileges";subprocess.run(["cc","-Wall","-Wextra","-Werror","-O2",str(c),"-o",str(helper)],check=True);helper.chmod(0o755)
    count=sync/"count";sent=sync/"sent";response=sync/"response";response.write_text("200");response.chmod(0o644)
    snap={"v":3,"telemetry":{"v":1,"uptime_s":123,"mem_total_kib":524288,"mem_available_kib":250000,"load1_milli":250},"inventory":None,"services":None,"network":None}
    active={**snap,"network":{"v":2,"wan":"up","wan6":"unknown","tailscale_backend":"unknown",
        "dns_listener":"unknown","proxy_listener":"unknown","dns":"resolved","internet":"http_ok",
        "tailnet_peer":"not_tested","client_vpn":"not_tested"}}
    (sv/"collect.sh").write_text(f"""#!/bin/sh
[ "$(id -u)" = {u.pw_uid} ] || exit 99
[ "$#" = 2 ] && [ "$1:$2" = "--network:--active-local" ] || exit 98
# Real non-root nested capture: the final JSON limit must not cap raw replies.
(
    ulimit -S -f 8 && (
        ulimit -f 256 &&
        dd if=/dev/zero of='{sync / 'limit-test'}' bs=1024 count=16 2>/dev/null
    )
) || exit 97
[ "$(wc -c <'{sync / 'limit-test'}')" = 16384 ] || exit 96
if (ulimit -f 257) 2>/dev/null; then exit 95; fi
. '{here / 'cache-policy.sh'}'
printf x >>'{count}'
if rr_active_probe_enabled; then
    printf '%s\\n' '{json.dumps(active)}'
else
    printf '%s\\n' '{json.dumps(snap)}'
fi
""")
    mock=bin/"curl"
    mock.write_text("#!/bin/sh\n[ \"$(id -u)\" = "+str(u.pw_uid)+" ] || exit 99\nIFS= read -r hdr\n[ \"$hdr\" = 'header = \"Authorization: Bearer "+("0"*64)+"\"' ] || exit 98\nwhile [ \"$#\" -gt 0 ]; do if [ \"$1\" = '--data-binary' ]; then printf '%s\\n' \"$2\" >>"+str(sent)+";break;fi;shift;done\ncat "+str(response)+"\n")
    mock.chmod(0o755)
    def tick(mode,code):
        r=subprocess.run(["sh",str(here/"unified-tick.sh"),mode],capture_output=True,timeout=15)
        assert r.returncode==code,(r.returncode,code,r.stderr,r.stdout)
        assert not r.stdout
    tick("--allow-cloud",0);assert count.read_text()=="x"
    assert (cache/"snapshot.json").read_bytes()==sent.read_bytes()
    tick("--local-only",0);assert count.read_text()=="xx" and len(sent.read_text().splitlines())==1
    response.write_text("429");tick("--allow-cloud",7);assert count.read_text()=="xxx"
    assert json.loads((cache/"snapshot.json").read_text())==snap
    put("v3-cloud-enabled","0\n");tick("--allow-cloud",0);assert count.read_text()=="xxxx" and len(sent.read_text().splitlines())==2
    put("v3-enabled","0\n");tick("--allow-cloud",2);assert count.read_text()=="xxxx"
    history=json.loads((cache/"history.json").read_text())
    assert len(history["samples"])==4 and all(r["snapshot"]==snap for r in history["samples"])
    put("v3-enabled","1\n");put("v3-cloud-enabled","1\n");put("v3-active-probe-enabled","1\n")
    response.write_text("200");tick("--allow-cloud",0)
    assert json.loads((cache/"snapshot.json").read_text())==active
    assert (cache/"snapshot.json").read_bytes()==sent.read_bytes().splitlines(keepends=True)[-1]
    assert json.loads((cache/"history.json").read_text())["samples"][-1]["snapshot"]==active
    marker=cfg/"v3-active-probe-enabled"
    def passive():
        tick("--local-only",0)
        assert json.loads((cache/"snapshot.json").read_text())==snap
    staging=cfg/".v3-active-probe-next";staging.touch();passive();staging.unlink()
    marker.chmod(0o644);passive();marker.chmod(0o640)
    hard=cfg/"linked-active";os.link(marker,hard);passive();hard.unlink()
    marker.unlink();marker.symlink_to(cfg/"v3-enabled");passive()
    assert len(sent.read_text().splitlines())==3
    print("unified single collection, identical cache/transport bytes and local cache on cloud failure PASS")
