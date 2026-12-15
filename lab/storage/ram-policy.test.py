"""Real tmpfs versus persistent path with synthetic swap/mount fault fixtures."""
from pathlib import Path
import tempfile, subprocess, os

root=Path(__file__).resolve().parents[2]
src=(root/"lab/luci/cache-policy.sh").read_text()
with tempfile.TemporaryDirectory(dir="/dev/shm") as shm, tempfile.TemporaryDirectory() as work:
    ram=Path(shm)
    persistent=Path(work)
    # Choose a truly non-tmpfs existing directory, never write at that path.
    disk=next(p for p in [persistent,Path("/usr")] if subprocess.check_output(["stat","-f","-c","%t",p]).strip()!=b"1021994")
    cache=ram/"rr-diagnostics-view"
    cache.mkdir()
    swap=ram/"swaps"
    zram=ram/"zram0"
    zram.mkdir()
    backing=zram/"backing_dev"
    policy=ram/"policy.sh"
    h="Filename Type Size Used Priority\n"
    def run(rc,anchor=ram):
        code=src.replace("/tmp",str(anchor)).replace("/proc/swaps",str(swap)).replace("/sys/block/",str(ram)+"/")
        policy.write_text(code)
        r=subprocess.run(['sh','-f','-c','. "$1"; rr_ram_ready', "sh", str(policy)],capture_output=True,timeout=3)
        assert r.returncode==rc,(r.returncode,r.stderr,anchor)
    swap.write_text(h)
    run(0);run(1,disk)
    cache.rmdir();cache.symlink_to(disk)
    run(1);cache.unlink();cache.mkdir()
    swap.write_text(h+"/overlay/.swap file 1 1 0\n")
    run(1)
    swap.write_text(h+"/dev/zram0 partition 1 0 0\n")
    run(1)
    backing.write_text("none\n");run(0)
    backing.write_text("253:0\n");run(1)
    backing.write_text("none\n")
    swaps=ram/"orphan-swap";swap.rename(swaps);run(1);swaps.rename(swap)
    for i in range(8):(ram/f"rr-inventory.{i}").mkdir()
    run(1)
    (ram/"rr-inventory.0").rmdir();run(0)
print("actual tmpfs, no store fallback, swap gate and orphan budget PASS")
