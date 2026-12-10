"""Actual C parser unit cases, host refusal outside verified service group."""
import os,pathlib,pwd,subprocess,tempfile
src=pathlib.Path(__file__).resolve().parent
assert os.geteuid()==0
with tempfile.TemporaryDirectory(prefix="rr-enrollment-") as raw:
    d=pathlib.Path(raw);d.chmod(0o755)
    exe=d/"probe"
    def compile(source,out):
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(source),"-o",str(out)],check=True)
    compile(src/"cgroup-enrollment.c",exe)
    def run(*args,**kw):
        return subprocess.run([str(exe),*args],capture_output=True,timeout=4,**kw)
    for service in ("rr-update","rr-diagnostics-v3"):
        r=run(service)
        # Standard hosted CI is not inside either dedicated RR service cgroup.
        assert r.returncode==3 and not r.stdout,(r.returncode,r.stdout)
    assert run("network").returncode==2
    u=pwd.getpwnam("nobody")
    assert run("rr-update",user=u.pw_uid,group=u.pw_gid,extra_groups=[]).returncode==2
    harness=d/"unit.c"
    harness.write_text('#define main probe_main\n#include "'+str(src/"cgroup-enrollment.c")+'"\n#undef main\n'+r'''
#include <assert.h>
#define M(s) membership(s,sizeof(s)-1,"rr-update")
#define P(s) contains_pid(s,sizeof(s)-1,123)
int main(void){
    assert(M("0::/services/rr-update/instance1\n"));
    assert(!M("0::/services/rr-update/instance10\n"));
    assert(!M("0::/services/rr-update/instance1 (deleted)\n"));
    assert(!M("0::/services/rr-diagnostics-v3/instance1\n"));
    assert(!M("0::/services/rr-update/instance1\n1:cpu:/\n"));
    assert(!M("0::/services/rr-update/instance1"));
    assert(P("1\n123\n4321\n"));
    assert(!P("1234\n"));
    assert(!P("123\n123\n"));
    assert(!P("0123\n"));
    assert(!P("123\nbad\n"));
    assert(!P("123"));
    assert(!P("123\n\n"));
    return 0;
}
''')
    unit=d/"unit";compile(harness,unit)
    subprocess.run([str(unit)],check=True,timeout=4)
print("RR-11 cgroup enrollment exact membership/PID fixtures and actual host refusal PASS")
