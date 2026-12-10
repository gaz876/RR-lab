#!/usr/bin/env python3
"""Real pinned ucode, mocked procd response; no live service interaction."""
import os,pathlib,subprocess,json
root=pathlib.Path(__file__).resolve().parent
build=pathlib.Path(os.environ["RR_UCODE_BUILD"])
env=dict(os.environ,LD_LIBRARY_PATH=str(build))
def run(name,data,rc=0,out=""):
    raw=json.dumps(data).encode() if not isinstance(data,bytes) else data
    r=subprocess.run([str(build/"ucode"),"-L",str(build/"*.so"),"--",str(root/"procd-state.uc"),name],
        input=raw,capture_output=True,env=env,timeout=4)
    assert r.returncode==rc,(r.returncode,rc,r.stderr,r.stdout)
    assert r.stdout.decode().strip()==out
for name,loop in [("rr-update","lab/update/update-loop.sh"),("rr-diagnostics-v3","lab/luci/unified-loop.sh")]:
    instance=dict(running=True,pid=123,command=["/bin/sh","/usr/libexec/rr-diagnostics-v3/"+loop])
    def wrap(i):return {name:{"instances":{"instance1":i}}}
    run(name,{},0,"absent");run(name,wrap(instance),0,"running")
    run(name,wrap({**instance,"running":False}),0,"registered")
    for bad in [wrap({**instance,"running":"true"}),wrap({**instance,"pid":1}),wrap({**instance,"command":["/bin/sh","wrong"]}),{name:{"instances":{}}},{name:{"instances":{"instance1":instance,"instance2":instance}}}, {"network":{}},[],b"not-json",b" "*8193]:
        run(name,bad,3)
run("network",{},3)
print("RR-11 pinned procd state parser: absent, running, registered, malformed and foreign service refusal PASS")
