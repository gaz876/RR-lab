import io,tarfile,hashlib,pathlib
from ipk_inspect import inspect,recipe_paths,PREFIX
POST=b'#!/bin/sh\n[ "\x24{IPKG_NO_SCRIPT}" = "1" ] && exit 0\n[ -s \x24{IPKG_INSTROOT}/lib/functions.sh ] || exit 0\n. \x24{IPKG_INSTROOT}/lib/functions.sh\ndefault_postinst $0 $@\n'
PRE=b'#!/bin/sh\n[ -s \x24{IPKG_INSTROOT}/lib/functions.sh ] || exit 0\n. \x24{IPKG_INSTROOT}/lib/functions.sh\ndefault_prerm $0 $@\n'
def pack(entries):
    out=io.BytesIO()
    with tarfile.open(fileobj=out,mode="w:gz",format=tarfile.GNU_FORMAT) as t:
        for name,mode,raw in entries:
            m=tarfile.TarInfo(name);m.mode=mode
            if raw is None:m.type=tarfile.DIRTYPE;t.addfile(m)
            else:m.size=len(raw);t.addfile(m,io.BytesIO(raw))
    return out.getvalue()
recipe=pathlib.Path(__file__).resolve().parents[2]/"lab/luci/package/Makefile"
expected=recipe_paths(recipe.read_text())
assert len(expected)==62
dirs={"."}
for name in expected:
    parts=name.split("/")
    dirs.update("./"+"/".join(parts[:i]) for i in range(1,len(parts)))
data=[(n,0o755,None) for n in sorted(dirs)]+[("./"+n,m,b"fixture") for n,m in expected.items()]
control=b"Package: rr-diagnostics-v3\nVersion: 0.1.0-r7\nArchitecture: aarch64_cortex-a53\nDepends: libc, curl, libcurl4, ca-bundle, ucode, ucode-mod-fs, ucode-mod-resolv, ubus, usign, coreutils-stat, coreutils-timeout, coreutils-od\nDescription: Fixture\n"
def package(d=data,c=control,post=POST,extra=()):
    ctrl=pack([(".",0o755,None),("./control",0o644,c),("./postinst",0o755,post),("./prerm",0o755,PRE),*extra])
    return pack([("./debian-binary",0o644,b"2.0\n"),("./control.tar.gz",0o644,ctrl),("./data.tar.gz",0o644,pack(d))])
assert inspect(package(),expected,"0.1.0-r7")["files"]==62
legacy={k:v for k,v in expected.items() if k not in {PREFIX+"lab/network/probe.sh",PREFIX+"lab/network/dns.uc",PREFIX+"lab/services/rr-process-observe","usr/sbin/rr-vendor-parent"}}
legacy_data=[e for e in data if e[0]=="." or e[0][2:] in legacy or (e[2] is None and any(k.startswith(e[0][2:]+"/") for k in legacy))]
legacy_control=control.replace(b"0.1.0-r7",b"0.1.0-r4").replace(b", ucode-mod-resolv",b"").replace(b", coreutils-stat, coreutils-timeout, coreutils-od",b"")
assert inspect(package(d=legacy_data,c=legacy_control),legacy,"0.1.0-r4")["files"]==58
for invalid in [package(d=data+[("./etc/init.d/rr-update",0o755,b"x")]),
                package(d=data+[("./../bad",0o644,b"x")]),
                package(d=data+[data[-1]]),package(d=data[:-1]),
                package(post=POST+b"echo unexpected\n"),
                package(extra=[("./preinst",0o755,b"x")]),
                package(c=control.replace(b"0.1.0-r7",b"0.1.0-r8")),
                package(c=control.replace(b", ucode-mod-resolv",b"")),
                package(c=control+b"Conflicts: libc\n")]:
    try:inspect(invalid,expected,"0.1.0-r7")
    except ValueError:pass
    else:raise AssertionError("invalid package accepted")
print("RR-11 IPK exact layout, standard hooks, metadata and hostile archive refusal PASS")
