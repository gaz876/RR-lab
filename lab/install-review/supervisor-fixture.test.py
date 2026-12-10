import hashlib,os,pathlib,subprocess,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"update"))
from contract import FIELDS,PACKAGE,ARCH,TARGET,CHANNEL,PROFILES
from install_journal import status_fixture
from supervisor_fixture import run_fixture

usign=os.environ["RR_USIGN"]
with tempfile.TemporaryDirectory(prefix="rr-supervisor-key-") as rawkey:
    k=pathlib.Path(rawkey);pub=k/"public";sec=k/"secret"
    subprocess.run([usign,"-G","-p",str(pub),"-s",str(sec)],check=True)
    for fw,(ow,manager,ext) in PROFILES.items():
        payload=b"synthetic manager input";sha=hashlib.sha256(payload).hexdigest()
        m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-4",sequence="4",
            issued="1800000000",expires="1800000300",firmware=fw,openwrt=ow,target=TARGET,
            arch=ARCH,manager=manager,asset=f"{PACKAGE}-0.1.0-4-{fw}-{ARCH}.{ext}",
            size=str(len(payload)),sha256=sha,commit="a"*40)
        raw="".join(f"{key}={m[key]}\n" for key in FIELDS).encode()
        mf=k/"manifest";sf=k/"signature";mf.write_bytes(raw)
        sf.unlink(missing_ok=True)
        subprocess.run([usign,"-S","-s",str(sec),"-m",str(mf),"-x",str(sf)],check=True)
        sig=sf.read_bytes()
        local=dict(firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,
                   package=PACKAGE,installed_version="0.1.0-3",clock_trusted=True)
        native=dict(manager=manager,package=PACKAGE,version="0.1.0-r4",arch=ARCH,sha256=sha,
            signature_verified=True,layout_verified=True,dependencies_satisfied=True,other_changes=[],
            rollback_sha256="b"*64,rollback_version="0.1.0-r3")
        approval=dict(manifest_sha256=hashlib.sha256(raw).hexdigest(),payload_sha256=sha,
                      rollback_sha256="b"*64,firmware=fw,installed_version="0.1.0-3",sequence=4)
        floor=dict(firmware=fw,sequence=4,version="0.1.0-4",manifest_sha256=approval["manifest_sha256"])
        class Adapter:
            def __init__(self,fail=""):
                self.s={"rr-update":"running","rr-diagnostics-v3":"running"}
                self.calls=[];self.token=None;self.v="0.1.0-r3";self.fail=fail
            def services(self):return dict(self.s)
            def prepare(self,token,tx,before):
                self.calls.append("hold");self.token=token;return self.fail!="hold"
            def gate(self,t):return self.token==t and self.fail!="gate"
            def stop(self,n):
                self.calls.append(n);self.s[n]="absent";return self.fail!="stop"
            def locks_clear(self):return self.fail!="lock"
            def independent(self):return self.fail!="independent"
            def revalidate(self,*args):return self.fail!="revalidate"
            def install(self,t,tx,blob):
                self.calls.append("install");self.v="0.1.0-r4";return self.fail!="install"
            def installed(self):return self.v
            def preflight(self,*args):return self.fail!="health"
        def fixture(p):
            p=pathlib.Path(p);p.chmod(0o700);f=p/".disposable";f.write_bytes(b"disposable");f.chmod(0o600);return p
        def run(p,a,checkpoint=lambda phase:None,**overrides):
            args=dict(root=p,raw=raw,sig=sig,payload=payload,local=local,native=native,
                approval=approval,now=1800000001,floor=floor,pubkey=pub,usign=usign,adapter=a,checkpoint=checkpoint)
            return run_fixture(**{**args,**overrides})
        with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as p:
            p=fixture(p);a=Adapter();r=run(p,a)
            assert r["state"]=="eligible_for_owner_release_review"
            assert a.calls==["hold","rr-update","rr-diagnostics-v3","install"] and a.token
            assert status_fixture(p)=="recorded_complete"
            try:run(p,a)
            except ValueError:pass
            else:raise AssertionError("replay")
        for fail in ("hold","gate","stop","lock","independent","revalidate","install","health"):
            with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as p:
                p=fixture(p);a=Adapter(fail)
                try:run(p,a)
                except ValueError:pass
                else:raise AssertionError(fail)
                assert a.calls.count("install")==int(fail in ("install","health"))
                assert a.token and status_fixture(p)!="recorded_complete"
        for phase in ("gate_held","prepared","services_stopped","manager_started","manager_returned","manager_finished","health_verified"):
            with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as p:
                p=fixture(p)
                child=os.fork()
                if child==0:
                    run(p,Adapter(),lambda step:os._exit(91) if step==phase else None)
                    os._exit(99)
                assert os.waitstatus_to_exitcode(os.waitpid(child,0)[1])==91
                expected="empty" if phase=="gate_held" else ("recorded_complete" if phase=="health_verified" else "owner_review_required")
                assert status_fixture(p)==expected
        for override in ({"sig":b"invalid"},{"floor":{**floor,"sequence":3}},{"approval":{**approval,"sequence":3}}):
            with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as p:
                p=fixture(p);a=Adapter()
                try:run(p,a,**override)
                except ValueError:pass
                else:raise AssertionError("bad acceptance")
                assert not a.calls
print("RR-11 signed supervisor fixture, failure ordering, process interruption and replay refusal PASS")
