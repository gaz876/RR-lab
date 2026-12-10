"""Host parser fixtures only. No cgroup creation or service manipulation."""
import pathlib,subprocess,tempfile
src=pathlib.Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(prefix="rr-cgroup-parser-") as raw:
    exe=pathlib.Path(raw)/"parse"
    subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(src/"cgroup-events.c"),"-o",str(exe)],check=True)
    def run(data,rc,out=b"",args=()):
        r=subprocess.run([str(exe),*args],input=data,capture_output=True,timeout=4)
        assert (r.returncode,r.stdout)==(rc,out),(data,r.returncode,r.stdout,r.stderr)
    run(b"populated 0\nfrozen 0\n",0,b"observed_empty\n")
    run(b"frozen 0\npopulated 0\n",0,b"observed_empty\n")
    for p,f in ((0,1),(1,0),(1,1)):
        run(f"populated {p}\nfrozen {f}\n".encode(),6,b"not_quiescent\n")
    for bad in (b"",b"populated 0\n",b"frozen 0\n",b"populated 0\nfrozen 0",
        b"populated 0\nfrozen 0\npopulated 0\n",b"populated 2\nfrozen 0\n",
        b"populated 0\nfrozen 0\nextra 0\n",b"populated 0\nfrozen 0\n\0",
        b" "*257,b"populated 00\nfrozen 0\n"):
        run(bad,3)
    run(b"populated 0\nfrozen 0\n",2,args=("extra",))
print("RR-11 cgroup events bounded parser, populated/frozen and malformed refusal PASS")
