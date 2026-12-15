#!/usr/bin/env python3
"""CI-only native manager adapter. Synthetic r7, real SDK r6 rollback target.

Runs exclusively in a disposable SDK root. Service states, owner approval and
native acceptance evidence are fixtures, not production trust. Never deployed.
"""
import fcntl,hashlib,json,os,pathlib,re,subprocess,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"update"))
from contract import FIELDS,PACKAGE,ARCH,TARGET,CHANNEL
from supervisor_fixture import run_fixture
from install_journal import status_fixture
from recovery_review import binding

def require(ok):
    if not ok:raise ValueError("invalid_native_fixture")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_new(path,raw):
    with path.open("xb") as f:
        os.fchmod(f.fileno(),0o600);f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(fd)
    finally:os.close(fd)

def main():
    require(len(sys.argv)==3 and os.environ.get("GITHUB_ACTIONS")=="true" and os.geteuid()!=0)
    runner=pathlib.Path(os.environ["RUNNER_TEMP"]).resolve(strict=True)
    lab=pathlib.Path(sys.argv[1])
    require(lab.is_absolute() and lab.resolve(strict=True)==lab and lab.parent==runner and lab.name.startswith("rr-package-test."))
    ext=sys.argv[2];require(ext in ("ipk","apk"))
    root=lab/"root";require(root.is_dir() and root.resolve()==root)
    base=root/"usr/libexec/rr-diagnostics-v3"
    require(base.is_dir() and base.resolve()==base)
    host=runner/"sdk/staging_dir/host/bin"
    previous=list((runner/"package-artifact").glob("*."+ext));require(len(previous)==1)
    old=previous[0];require(old.is_file() and not old.is_symlink())
    if ext=="ipk":
        fw,ow,manager="3.12.4","24.10.8","opkg"
        candidate=lab/"rr-diagnostics-v3_0.1.0-r7_aarch64_cortex-a53.ipk"
        require((lab/"opkg.conf").read_bytes()==b"")
        native=["/usr/bin/fakeroot",str(host/"opkg"),"-f",str(lab/"opkg.conf"),"--offline-root",str(root),"--force-postinstall","--add-dest","root:/","--add-arch","all:100","--add-arch",ARCH+":200"]
        query=native+["list-installed"]
        install=native+["install",str(candidate)]
        rollback_cmd=native+["--force-downgrade","install",str(old)]
        env=dict(os.environ,IPKG_NO_SCRIPT="1",IPKG_INSTROOT=str(root),TMPDIR=str(root/"tmp"))
    else:
        fw,ow,manager="4.6.4","25.12.6","apk"
        candidate=lab/"rr-diagnostics-v3-r7.apk"
        require((root/"etc/apk/repositories").read_bytes()==b"")
        native=[str(host/"apk"),"--root",str(root),"--no-network","--arch",ARCH]
        query=native+["list","-I"]
        # These unsigned synthetic dependency fixtures require the lab-only flag.
        install=native+["--no-scripts","--no-logfile","--allow-untrusted","add",str(candidate)]
        rollback_cmd=native+["--no-scripts","--no-logfile","--allow-untrusted","add",str(old)]
        env=os.environ.copy()
    require(candidate.is_file() and not candidate.is_symlink() and candidate.resolve()==candidate)
    # Compile native metadata helpers for THIS disposable SDK root only.
    # Substitute owner checks to the non-root CI runner; production source and
    # ARM64 binaries retain their root-only contract.
    meta=lab/"native-meta";meta.mkdir(mode=0o700)
    etc=meta/"etc";etc.mkdir(mode=0o755)
    native_journal=etc/"rr-install-journal";native_journal.mkdir(mode=0o700)
    source_dir=pathlib.Path(__file__).resolve().parent
    for name in ("rr-install-gate","rr-install-journal"):
        source=(source_dir/(name+".c")).read_text()
        require(source.count('"/etc"')==1 and "getuid()||geteuid()" in source)
        source=source.replace('"/etc"','"'+str(etc)+'"')
        source=source.replace("getuid()||geteuid()","!getuid()||getuid()!=geteuid()||getgid()!=getegid()")
        source=source.replace("!s.st_uid&&!s.st_gid","s.st_uid==geteuid()&&s.st_gid==getegid()")
        source=source.replace("s.st_uid||s.st_gid","s.st_uid!=geteuid()||s.st_gid!=getegid()")
        c=meta/(name+".c");c.write_text(source)
        subprocess.run(["cc","-std=c11","-O2","-Wall","-Wextra","-Werror",str(c),"-o",str(meta/name)],check=True,timeout=30)
    session=os.open(native_journal,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    fcntl.flock(session,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def call(args):
        # The real package-manager child receives the same locked description.
        return subprocess.run(args,env=env,check=True,capture_output=True,timeout=60,pass_fds=(session,)).stdout
    def native_meta(name,*args):
        return call([str(meta/name),*args]).decode("ascii").strip()
    def locked_session():
        fd=os.open(native_journal,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return True
            return False
        finally:os.close(fd)
    require(locked_session())
    def listing():
        rows=call(query).decode("ascii").splitlines()
        package=[x for x in rows if x.startswith(PACKAGE+(" - " if ext=="ipk" else "-"))]
        require(len(package)==1)
        if ext=="ipk":
            match=re.fullmatch(PACKAGE+r" - (0\.1\.0-r[67])",package[0])
        else:
            match=re.fullmatch(PACKAGE+r"-(0\.1\.0-r[67]) "+ARCH+r"(?: .*)?",package[0])
        require(match is not None)
        return match[1],sorted(x for x in rows if x!=package[0])
    before,others=listing();require(before=="0.1.0-r6")
    prior_dirs={p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_dir() and not p.is_symlink()}
    payload=candidate.read_bytes();require(0<len(payload)<=2*1024*1024)
    rollback=sha(old);digest=sha(candidate)
    # Independent host verifier, temporary test keys. No release artifact emitted.
    usign=str(runner/"rr-native-usign/usign")
    keydir=lab/"supervisor-keys";keydir.mkdir(mode=0o700)
    pub=keydir/"public";sec=keydir/"secret"
    call([usign,"-G","-p",str(pub),"-s",str(sec)])
    m=dict(schema="1",channel=CHANNEL,package=PACKAGE,version="0.1.0-7",sequence="7",
        issued="1800000000",expires="1800000300",firmware=fw,openwrt=ow,target=TARGET,
        arch=ARCH,manager=manager,asset=f"{PACKAGE}-0.1.0-7-{fw}-{ARCH}.{ext}",
        size=str(len(payload)),sha256=digest,commit="a"*40)
    raw="".join(f"{key}={m[key]}\n" for key in FIELDS).encode()
    mf=keydir/"manifest";sf=keydir/"signature";write_new(mf,raw)
    call([usign,"-S","-s",str(sec),"-m",str(mf),"-x",str(sf)])
    local=dict(firmware=fw,openwrt=ow,target=TARGET,arch=ARCH,manager=manager,package=PACKAGE,
               installed_version="0.1.0-6",clock_trusted=True)
    evidence=dict(manager=manager,package=PACKAGE,version="0.1.0-r7",arch=ARCH,sha256=digest,
        signature_verified=True,layout_verified=True,dependencies_satisfied=True,other_changes=[],
        rollback_sha256=rollback,rollback_version="0.1.0-r6") # SYNTHETIC acceptance only
    approval=dict(manifest_sha256=hashlib.sha256(raw).hexdigest(),payload_sha256=digest,
                  rollback_sha256=rollback,firmware=fw,installed_version="0.1.0-6",sequence=7)
    floor=dict(firmware=fw,sequence=7,version="0.1.0-7",manifest_sha256=approval["manifest_sha256"])
    gate=root/"etc/rr-install-in-progress"
    def owners_unchanged():
        return all((root/"etc"/name/"owner-fixture").read_bytes()==b"synthetic\n" for name in ("rr-update","rr-diagnostics"))
    class Adapter:
        calls=0
        def services(self):return {"rr-update":"absent","rr-diagnostics-v3":"absent"}
        def prepare(self,token,tx,before):
            require(locked_session())
            native_meta("rr-install-gate","--hold",token)
            native_meta("rr-install-journal","--prepare",token,"0","0")
            self.token=token
            gate.mkdir(mode=0o700)
            fd=os.open(gate.parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:os.fsync(fd)
            finally:os.close(fd)
            write_new(gate/"transaction.sha256",(token+"\n").encode())
            write_new(lab/"supervisor-prior.json",json.dumps(before,sort_keys=True).encode()+b"\n")
            return True
        def gate(self,t):
            return gate.is_dir() and not gate.is_symlink() and (gate/"transaction.sha256").read_bytes()==(t+"\n").encode()
        def stop(self,n):raise AssertionError("no service was started in SDK root")
        def locks_clear(self):return True # no target processes in SDK root
        def independent(self):return True
        def revalidate(self,t,tx,f):
            return self.gate(t) and t==binding(tx) and listing()==("0.1.0-r6",others) and sha(old)==rollback and sha(candidate)==digest and owners_unchanged() and f==floor
        def install(self,t,tx,blob):
            require(self.calls==0 and self.gate(t) and blob==candidate.read_bytes() and locked_session())
            require(native_meta("rr-install-journal","--status",t)=="manager_started 0 0")
            self.calls+=1
            call(install)
            return True
        def installed(self):return listing()[0]
        def preflight(self,t,tx,f):
            # opkg's remove_obsolesced_files skips directories; allow only
            # preexisting empty directory paths, never extra files or links.
            found=set();dirs=set();unsafe=[]
            for p in base.rglob("*"):
                rel=p.relative_to(base).as_posix()
                if p.is_symlink():unsafe.append(rel)
                elif p.is_dir():dirs.add(rel)
                elif p.is_file():found.add(rel)
                else:unsafe.append(rel)
            marker=base/"fixture-r7"
            helper=root/"usr/sbin/rr-vendor-parent"
            checks=dict(gate=self.gate(t),binding=t==binding(tx),installed=listing()==("0.1.0-r7",others),
                obsolete_helper_removed=not helper.exists() and not helper.is_symlink(),
                exact_files=found=={"fixture-r7"} and not unsafe,
                known_dirs=dirs<=prior_dirs if ext=="ipk" else not dirs,
                marker=marker.is_file() and not marker.is_symlink() and marker.read_bytes()==b"synthetic-successor\n",
                owners=owners_unchanged(),rollback=sha(old)==rollback,floor=f==floor)
            print("Native post-install checks:",json.dumps(checks,sort_keys=True),flush=True)
            if not all(checks.values()):
                print("Fixture tree:",json.dumps(dict(files=sorted(found),dirs=sorted(dirs),unsafe=sorted(unsafe)),sort_keys=True),flush=True)
            return all(checks.values())
    with tempfile.TemporaryDirectory(prefix="rr-install-fixture-",dir="/tmp") as rawroot:
        journal=pathlib.Path(rawroot);journal.chmod(0o700)
        write_new(journal/".disposable",b"disposable")
        adapter=Adapter()
        def checkpoint(phase):
            require(locked_session())
            if phase=="services_stopped":
                native_meta("rr-install-journal","--advance",adapter.token,"stop_started")
                native_meta("rr-install-journal","--advance",adapter.token,"services_stopped")
            elif phase in ("manager_started","manager_finished","health_verified"):
                native_meta("rr-install-journal","--advance",adapter.token,phase)
        result=run_fixture(journal,raw,sf.read_bytes(),payload,local,evidence,approval,1800000001,floor,pub,usign,adapter,checkpoint)
        require(adapter.calls==1 and status_fixture(journal)=="recorded_complete" and adapter.gate(result["binding"]))
        require(result["state"]=="eligible_for_owner_release_review")
        # Retain exact journal in disposable SDK lab for subsequent rollback check.
        target=lab/"supervisor-journal";target.mkdir(mode=0o700)
        for record in sorted(journal.glob("*.json")):write_new(target/record.name,record.read_bytes())
        require(len(list(target.iterdir()))==5)
        token=result["binding"]
        require(native_meta("rr-install-journal","--status",token)=="health_verified 0 0")
        require(len(list((native_journal/token).iterdir()))==6)
        require(native_meta("rr-install-gate","--check",token)=="")
        require(locked_session() and adapter.gate(token) and sha(old)==rollback)
        # Explicit test-only rollback while still holding the same session.
        # Production recovery requires independent owner review; no automatic
        # rollback policy or gate archive is implied by this fixture.
        call(rollback_cmd)
        require(listing()==("0.1.0-r6",others) and owners_unchanged() and adapter.gate(token))
        restored=set()
        for p in base.rglob("*"):
            require(not p.is_symlink() and (p.is_dir() or p.is_file()))
            if p.is_file():
                restored.add((p.relative_to(base).as_posix(),sha(p)))
        original=set()
        for line in (lab/"r6-files.sha256").read_text().splitlines():
            digest,path=line.split("  ./",1);original.add((path,digest))
        require(restored==original and len(restored)==60 and locked_session())
        native_meta("rr-install-gate","--check",token)
        write_new(lab/"native-cycle-complete",b"fixture-upgrade-rollback-verified\n")
    os.close(session)
    print("Signed supervisor invoked native SDK manager exactly once; six native journal records and exact rollback verified in one locked fixture session")
if __name__=="__main__":main()
