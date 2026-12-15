"""Host-only IPK archive inspection. Never extracts or executes package files.

Requires a separately reviewed exact path/mode allowlist. Archive checks are
not a signature, package-manager transaction, or authorization to install.
"""
import gzip,hashlib,io,re,tarfile

PREFIX="usr/libexec/rr-diagnostics-v3/"
HOOKS={"postinst":"61511dd6dcc9e5ae9038f7ea8b0ecdf3bdd17612af012c3d9536e9aca03691df",
       "prerm":"41e62438f65308026184be1d4d931ae9100923e5ae97b146fb678e5b6cd0fc6c"}
DEPS={"libc","curl","libcurl4","ca-bundle","ucode","ucode-mod-fs","ubus","usign"}
def tar_entries(blob,cap):
    if not isinstance(blob,bytes) or not blob.startswith(b"\x1f\x8b"):raise ValueError("not_gzip")
    with gzip.GzipFile(fileobj=io.BytesIO(blob)) as stream:
        raw=stream.read(cap+1)
    if len(raw)>cap:raise ValueError("expanded_limit")
    result={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as t:
        for member in t:
            name=member.name
            if name.startswith("./"):name=name[2:]
            if name==".":name=""
            if name and (not re.fullmatch(r"[A-Za-z0-9._/-]+",name) or any(x in ("",".","..") for x in name.split("/"))):
                raise ValueError("unsafe_path")
            if name in result or len(result)>=256:raise ValueError("duplicate_or_count")
            if member.uid!=0 or member.gid!=0 or member.pax_headers:raise ValueError("unsafe_metadata")
            if member.isdir():
                if member.mode!=0o755 or member.size!=0:raise ValueError("unsafe_directory")
                result[name]=(member.mode,None)
            elif member.isfile() and name:
                if member.mode not in (0o644,0o755) or member.size>cap:raise ValueError("unsafe_file")
                data=t.extractfile(member).read()
                if len(data)!=member.size:raise ValueError("truncated")
                result[name]=(member.mode,data)
            else:raise ValueError("unsafe_type")
    return result
def regular(entries):
    return {k:v for k,v in entries.items() if v[1] is not None}
def recipe_paths(recipe):
    paths={}
    for line in recipe.splitlines():
        m=re.fullmatch(r"\t\$\(INSTALL_(DATA|BIN)\) \S+ \$\(1\)/("+re.escape(PREFIX)+r"[A-Za-z0-9._/-]+|usr/sbin/rr-vendor-parent)",line)
        if m:
            path=m[2]
            if path in paths:raise ValueError("duplicate_recipe")
            paths[path]=0o644 if m[1]=="DATA" else 0o755
    if not paths:raise ValueError("empty_recipe")
    return paths
def inspect(blob,expected,version):
    if len(blob)>2*1024*1024 or not re.fullmatch(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}-r[0-9]{1,4}",version):
        raise ValueError("bad_input")
    outer=tar_entries(blob,3*1024*1024)
    if set(outer)!={"debian-binary","control.tar.gz","data.tar.gz"}:raise ValueError("outer_layout")
    if outer["debian-binary"][1]!=b"2.0\n":raise ValueError("format")
    control=tar_entries(outer["control.tar.gz"][1],65536)
    c=regular(control)
    if set(control)-set(c) not in (set(),{""}) or set(c)!={"control",*HOOKS}:raise ValueError("unexpected_control")
    for name,digest in HOOKS.items():
        if c[name][0]!=0o755 or hashlib.sha256(c[name][1]).hexdigest()!=digest:raise ValueError("unknown_hook")
    if c["control"][0]!=0o644:raise ValueError("control_mode")
    fields={}
    for line in c["control"][1].decode("ascii").splitlines():
        if line.startswith(" "):
            if last!="Description":raise ValueError("unexpected_continuation")
            continue
        key,sep,value=line.partition(": ")
        if not sep or key in fields:raise ValueError("bad_control")
        fields[key]=value;last=key
    if set(fields)-{"Package","Version","Architecture","Depends","Source","SourceName","Section","SourceDateEpoch","Installed-Size","Description","Maintainer","License","Homepage"}:raise ValueError("unknown_field")
    if (fields.get("Package"),fields.get("Version"),fields.get("Architecture"))!=("rr-diagnostics-v3",version,"aarch64_cortex-a53"):raise ValueError("identity")
    deps=DEPS|({"ucode-mod-resolv"} if version in {"0.1.0-r5","0.1.0-r6","0.1.0-r7","0.1.0-r8"} else set())
    if version in {"0.1.0-r6","0.1.0-r7","0.1.0-r8"}:deps|={"coreutils-stat","coreutils-timeout","coreutils-od"}
    if set(fields.get("Depends","").split(", "))!=deps:raise ValueError("dependencies")
    data=tar_entries(outer["data.tar.gz"][1],8*1024*1024)
    files=regular(data)
    if {k:v[0] for k,v in files.items()}!=expected:raise ValueError("file_layout")
    dirs={""}
    for path in expected:
        parts=path.split("/")
        dirs.update("/".join(parts[:i]) for i in range(1,len(parts)))
    if set(data)-set(files)!=dirs:raise ValueError("directory_layout")
    return {"package":fields["Package"],"version":version,"arch":fields["Architecture"],
            "files":len(files),"sha256":hashlib.sha256(blob).hexdigest(),
            "sdk_hooks":"reviewed_exact","signature":"not_checked"}
if __name__=="__main__":
    import argparse,json,pathlib
    cli=argparse.ArgumentParser()
    cli.add_argument("ipk",type=pathlib.Path);cli.add_argument("recipe",type=pathlib.Path);cli.add_argument("version")
    args=cli.parse_args()
    with args.ipk.open("rb") as f:raw=f.read(2*1024*1024+1)
    print(json.dumps(inspect(raw,recipe_paths(args.recipe.read_text()),args.version),sort_keys=True))
