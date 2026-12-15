"""Non-root run of the actual nested collector, against fixed local fixture replies."""
import json
import os
from pathlib import Path
import resource
import shlex
import shutil
import subprocess
import tempfile
import time

assert os.geteuid() != 0, "test the real unprivileged ceiling, not root"
root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="rr-r6-full-") as temp:
    d = Path(temp)
    commands = d / "commands"
    commands.mkdir()
    ucode = Path(os.environ["RR_UCODE"]).resolve()
    (commands / "ucode").symlink_to(ucode)
    suite = d / "suite"
    paths = ["src/sample.sh", "src/inventory.sh", "lab/snapshot/collect.sh",
             "lab/snapshot/encode.uc", "lab/snapshot-v3/collect.sh",
             "lab/snapshot-v3/encode.uc", "lab/services/collect.sh",
             "lab/services/status.uc", "lab/network/collect.sh", "lab/network/status.uc",
             "lab/network/listeners.sh"]
    for relative in paths:
        p = suite / relative
        p.parent.mkdir(parents=True, exist_ok=True)
        s = (root / relative).read_text()
        if relative.endswith("listeners.sh"):
            s = s.replace("netstat", "rr-fixture-netstat")
        # Fixed test copy, not a production command override. No host managers or network.
        p.write_text(s.replace("PATH=/usr/sbin:/usr/bin:/sbin:/bin", f"PATH={commands}"))
    for name in ("awk", "cat", "cut", "date", "dirname", "head", "mktemp", "rm", "sed",
                 "timeout", "tr", "wc", "id"):
        path = shutil.which(name)
        assert path, name
        (commands / name).symlink_to(path)

    def exe(name, body):
        f = commands / name
        f.write_text("#!/bin/sh\n" + body)
        f.chmod(0o700)

    versions = {"busybox":"1.37.0-r6","apk-mbedtls":"3.0.6-r1","zeroblock":"0.8.5-r121",
                "zapret2":"1.0.8-r1","sing-box-rr":"1.14.1.2.7.2-r3","xray-core":"26.0.1",
                "tailscale-lite":"1.102.2-r2","podkop":"1."+"9"*30}
    apk_data = "\n\n".join(f"Name: {k}\nVersion: {v}" for k,v in versions.items())
    # Larger than the inherited soft limit (4 KiB) and not leaked.
    apk_data += "".join(f"\n\nName: fixture{i}\nVersion: 1.2.3-r0" for i in range(500))
    (d / "apk.out").write_text(apk_data+"\n")

    exe("apk", f"""[ "$*" = '--no-network query --fields name,version --installed *' ] || exit 98
[ "$(id -u)" -ne 0 ] || exit 97
cat {d/'apk.out'}
""")
    (d / "wan.out").write_text(json.dumps(dict(up=True,pending=False,available=True,data="SECRET_FIXTURE"*950)))
    (d / "dns.out").write_text(json.dumps(dict(dnsmasq=dict(instances=dict(dns=dict(running=True,env="SECRET_FIXTURE"*1300))))))
    exe("ubus", f"""case "$*" in
'-t 2 call network.interface.wan status') cat {d/'wan.out'} ;;
'-t 2 call network.interface.wan6 status') exit 4 ;;
'-t 1 call service list {{"name":"dnsmasq"}}') cat {d/'dns.out'} ;;
'-t 1 call service list {{"name":"zeroblock"}}') printf '%s\\n' '{{"zeroblock":{{"instances":{{"z":{{"running":true}}}}}}}}' ;;
'-t 1 call service list {{"name":"zapret2"}}') exit 6 ;;
'-t 1 call service list {{"name":"xray"}}') printf '%s\\n' '{{' ;;
'-t 1 call service list {{"name":"sing-box"}}') printf '%s\\n' '{{"sing-box":{{"instances":{{"m":{{"running":false}}}}}}}}' ;;
'-t 1 call service list {{"name":"podkop"}}'|'-t 1 call service list {{"name":"tailscale"}}') printf '%s\\n' '{{}}' ;;
*) exit 99 ;;
esac
""")
    exe("tailscale", """[ "$*" = 'status --json --peers=false' ] || exit 98
printf '%s\n' '{"BackendState":"Running","Self":"SECRET_FIXTURE"}'
""")
    exe("rr-fixture-netstat", """[ "$*" = '-ln' ] || exit 98
printf '%s\n' 'Proto Recv-Q Send-Q Local Address Foreign Address State' 'udp 0 0 127.0.0.42:53 0.0.0.0:*'
""")
    # Use the caller's shell to exercise its file-size semantics at both levels.
    shell = shlex.split(os.environ.get("RR_TEST_SHELL", "/bin/sh"))
    for p in (suite / "lab").rglob("*.sh"):
        if shell != ["/bin/sh"]:
            # /bin/sh is an ash symlink on OpenWrt. Emulate it in fixture copies only.
            s = p.read_text().replace("/bin/sh \"$here/", shlex.join(shell) + ' "$here/').replace("/bin/sh \"$root/", shlex.join(shell) + ' "$root/')
            p.write_text(s)

    def collect():
        def limits():
            resource.setrlimit(resource.RLIMIT_FSIZE, (4096, 131072))
        start=time.monotonic()
        r=subprocess.run([*shell,str(suite/"lab/snapshot-v3/collect.sh"),"--network"], preexec_fn=limits, capture_output=True, timeout=15)
        assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
        assert b"SECRET_FIXTURE" not in r.stdout+r.stderr
        assert len(r.stdout)<=2049
        return json.loads(r.stdout),time.monotonic()-start,len(r.stdout)

    snap, elapsed, size = collect()
    assert snap["inventory"]["packages"]["apk-mbedtls"] == {"state":"installed","version":"3.0.6-r1"}, snap
    assert snap["inventory"]["packages"]["podkop"] == {"state":"installed"}, snap
    assert snap["inventory"]["packages"]["apk-tools"] == {"state":"absent"}, snap
    assert snap["services"]["services"] == {"podkop":"not_registered","sing-box":"stopped","tailscale":"not_registered","dnsmasq":"running",
                                            "zeroblock":"running","zapret2":"denied","xray":"invalid_reply"}, snap
    assert snap["network"]["wan"]=="up" and snap["network"]["wan6"]=="not_visible", snap
    assert snap["network"]["tailscale_backend"]=="running" and snap["network"]["dns_listener"]=="udp_only", snap
    # Failed or oversized listings cannot manufacture a valid absence.
    (d/"apk.out").write_text("x"*150000)
    snap2, _, _ = collect()
    assert all(v["state"]=="unknown" for v in snap2["inventory"]["packages"].values()),snap2
    print(f"RR r6 uid={os.geteuid()} shell={shell[-1]} actual nested capture PASS: {size} B JSON, {elapsed:.3f}s host wall time")
