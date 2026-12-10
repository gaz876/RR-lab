"""Host-only journal: no package execution or authorization to install."""
import contextlib,fcntl,hashlib,json,os,pathlib,re,stat
from contract import PROFILES,version
PHASES=("prepared","services_stopped","manager_started","manager_finished","health_verified")
MAX=2048
def encode(r):
    return json.dumps(r,sort_keys=True,separators=(",",":")).encode()+b"\n"
def digest(b):return hashlib.sha256(b).hexdigest()
def fail():raise ValueError("transaction_requires_review")
def read(fd,name,limit):
    f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(f,"rb") as s:
        st=os.fstat(s.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.geteuid() or stat.S_IMODE(st.st_mode)!=0o600 or st.st_nlink!=1 or not 1<=st.st_size<=limit:fail()
        b=s.read(limit+1)
        if len(b)!=st.st_size:fail()
        return b
@contextlib.contextmanager
def locked(root):
    root=pathlib.Path(root)
    if root.parent!=pathlib.Path("/tmp") or not root.name.startswith("rr-install-fixture-"):fail()
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        if s.st_uid!=os.geteuid() or stat.S_IMODE(s.st_mode)!=0o700:fail()
        if read(fd,".disposable",10)!=b"disposable":fail()
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield fd
    finally:os.close(fd)
def identity(t):
    if type(t)!=dict or set(t)!={"firmware","manager","from_version","to_version","sequence","manifest_sha256","payload_sha256","rollback_sha256"}:fail()
    if t["firmware"] not in PROFILES or PROFILES[t["firmware"]][1]!=t["manager"]:fail()
    if version(t["from_version"])>=version(t["to_version"]):fail()
    if type(t["sequence"])!=int or not 1<=t["sequence"]<=2147483647:fail()
    vals=[t[k] for k in ("manifest_sha256","payload_sha256","rollback_sha256")]
    if any(type(x)!=str or not re.fullmatch(r"[a-f0-9]{64}",x) or x=="0"*64 for x in vals) or vals[1]==vals[2]:fail()
    return t
def scan(fd):
    names=set(os.listdir(fd))- {".disposable"}
    expected={f"{i:02}.json" for i in range(len(names))}
    if len(names)>len(PHASES) or names!=expected:fail()
    prev="0"*64; tx=None; last=None
    for i,phase in enumerate(PHASES[:len(names)]):
        raw=read(fd,f"{i:02}.json",MAX)
        r=json.loads(raw)
        if type(r)!=dict or set(r)!={"v","phase","previous","transaction"} or type(r["v"])!=int or r["v"]!=1 or r["phase"]!=phase or r["previous"]!=prev or encode(r)!=raw:fail()
        current=identity(r["transaction"])
        if tx is not None and tx!=current:fail()
        tx=current;prev=digest(raw);last=phase
    return len(names),prev,tx,last
def append_fixture(root,phase,transaction,checkpoint=lambda x:None):
    identity(transaction)
    with locked(root) as fd:
        n,prev,tx,last=scan(fd)
        if n>=len(PHASES) or phase!=PHASES[n] or (tx is not None and tx!=transaction):fail()
        raw=encode({"v":1,"phase":phase,"previous":prev,"transaction":transaction})
        if len(raw)>MAX:fail()
        name=f"{n:02}.json"
        new=os.open(".next",os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            checkpoint("created")
            with os.fdopen(new,"wb",closefd=False) as out:
                out.write(raw);out.flush();os.fsync(new)
            os.fsync(fd);checkpoint("prepared")
            os.link(".next",name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
            os.fsync(fd);checkpoint("linked")
            os.unlink(".next",dir_fd=fd);os.fsync(fd)
            checkpoint("committed")
        finally:os.close(new)
def status_fixture(root):
    try:
        with locked(root) as fd:
            _,_,_,last=scan(fd)
            if last is None:return "empty"
            if last=="health_verified":return "recorded_complete"
            return "owner_review_required"
    except (OSError,ValueError,TypeError,KeyError):return "owner_review_required"
