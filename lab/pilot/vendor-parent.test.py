"""Disposable native policy checks: no access to the host account database."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile

assert os.geteuid() == 0
with tempfile.TemporaryDirectory(prefix="rr-vendor-parent-") as directory:
    root = Path(directory)
    source = Path(__file__).with_name("rr-vendor-parent.c")
    subprocess.run(["cc", "-static", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(source), "-o", str(root / "helper")], check=True)
    (root / "etc").mkdir()
    (root / "usr/libexec").mkdir(parents=True)
    root.chmod(0o755)
    etc = root / "etc"
    base_group = "root:x:0:\nrrdiag:x:1234:\n"
    base_passwd = "root:x:0:0:root:/root:/bin/ash\nrrdiag:x:1234:1234::/:/bin/false\n"
    (etc / "group").write_text(base_group)
    (etc / "passwd").write_text(base_passwd)
    etc.chmod(0o775)
    (root / "usr/libexec").chmod(0o775)

    def invoke(path, rc, nonroot=False):
        def setup():
            os.chroot(root)
            os.chdir("/")
            if nonroot:
                os.setgroups([])
                os.setgid(1234)
                os.setuid(1234)

        p = subprocess.run(["/helper", path], preexec_fn=setup, capture_output=True, timeout=5)
        assert p.returncode == rc and not p.stdout and not p.stderr, (rc,p)

    invoke("/etc",0)
    root.chmod(0o775)
    invoke("/",0)
    root.chmod(0o755)
    invoke("/usr/libexec",0)
    invoke("/etc",2,nonroot=True)
    invoke("/usr",2)
    (etc / "group").write_text("root:x:0:rrdiag\n")
    invoke("/etc",3)
    (etc / "group").write_text(base_group + "other:x:0:\n")
    invoke("/etc",3)
    (etc / "group").write_text(base_group)
    (etc / "passwd").write_text(base_passwd + "other:x:1235:0::/:/bin/false\n")
    invoke("/etc",3)
    (etc / "passwd").write_text(base_passwd)
    (root / "usr/libexec").chmod(0o777)
    invoke("/usr/libexec",3)
    (root / "usr/libexec").rmdir()
    (root / "usr/libexec").symlink_to("/etc")
    invoke("/usr/libexec",3)
    # Linux POSIX named ACL can keep stat mode at 0775 while granting a writer.
    entries=[(1,7,0xffffffff),(2,7,1234),(4,7,0xffffffff),(16,7,0xffffffff),(32,5,0xffffffff)]
    acl=struct.pack("<I",2)+b"".join(struct.pack("<HHI",*entry) for entry in entries)
    os.setxattr(etc,"system.posix_acl_access",acl)
    assert etc.stat().st_mode & 0o777 == 0o775
    invoke("/etc",3)
    os.removexattr(etc,"system.posix_acl_access")
    os.setxattr(etc,"system.posix_acl_default",acl)
    invoke("/etc",3)
print("vendor parents 0775 strict ownership, GID 0 isolation, no ACL, no symlinks PASS")
