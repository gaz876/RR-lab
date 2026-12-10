#!/usr/bin/env python3
"""Create only a synthetic successor for SDK rollback fixture. Never release it."""
import io, pathlib, sys, tarfile
if len(sys.argv)!=3:raise SystemExit(2)
root,out=map(pathlib.Path,sys.argv[1:])
assert root.name=="successor" and root.parent.name.startswith("rr-package-test.")
assert out.parent==root.parent and out.name=="rr-diagnostics-v3_0.1.0-r4_aarch64_cortex-a53.ipk"
relative="usr/libexec/rr-diagnostics-v3/fixture-r4"
assert (root/relative).read_bytes()==b"synthetic-successor\n"
def pack(entries):
    b=io.BytesIO()
    with tarfile.open(fileobj=b,mode="w:gz",format=tarfile.GNU_FORMAT) as t:
        for name,data,mode in entries:
            m=tarfile.TarInfo(name);m.mode=mode;m.uid=m.gid=0
            if data is None:m.type=tarfile.DIRTYPE;t.addfile(m)
            else:m.size=len(data);t.addfile(m,io.BytesIO(data))
    return b.getvalue()
control=b"Package: rr-diagnostics-v3\nVersion: 0.1.0-r4\nArchitecture: aarch64_cortex-a53\nSection: utils\nInstalled-Size: 20\nDescription: disposable rollback fixture only\n"
data=[("./",None,0o755)]
parts=relative.split("/")
data.extend(("./"+"/".join(parts[:i]),None,0o755) for i in range(1,len(parts)))
data.append(("./"+relative,(root/relative).read_bytes(),0o644))
with out.open("xb") as f:
    f.write(pack([("./debian-binary",b"2.0\n",0o644),("./control.tar.gz",pack([("./control",control,0o644)]),0o644),("./data.tar.gz",pack(data),0o644)]))
