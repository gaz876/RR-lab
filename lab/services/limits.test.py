"""Real kernel RLIMIT_FSIZE semantics. No router, daemon, keys or LocalAPI."""
import os
import resource
import signal
import subprocess
import sys
import tempfile

def limits():
    resource.setrlimit(resource.RLIMIT_FSIZE,(512,4096))

code="import os,signal; signal.signal(signal.SIGXFSZ,signal.SIG_DFL); os.write(1,b'x'*512); os.write(1,b'y'*512)"
with tempfile.TemporaryFile() as out:
    x=subprocess.run([sys.executable,'-c',code],stdout=out,preexec_fn=limits,timeout=4)
    assert x.returncode==-signal.SIGXFSZ and out.tell()==512
x=subprocess.run([sys.executable,'-c',code],capture_output=True,preexec_fn=limits,timeout=4)
assert x.returncode==0 and len(x.stdout)==1024
with tempfile.TemporaryDirectory() as d:
    code=code.replace("os.write(1,", "os.write(fd,").replace("os.write(fd,b'x'","fd=os.open('isolate',os.O_CREAT|os.O_WRONLY,0o600); os.write(fd,b'x'")
    x=subprocess.run([sys.executable,'-c',code],cwd=d,capture_output=True,preexec_fn=limits,timeout=4)
    assert x.returncode==-signal.SIGXFSZ and not x.stdout
print("SIGXFSZ: regular file and internal write reproduce; pipe does not")
