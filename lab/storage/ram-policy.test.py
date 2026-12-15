"""Production gate on real tmpfs; synthetic procfs/sysfs and block-device metadata."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
src = (root / "lab/luci/cache-policy.sh").read_text()
real_stat = shutil.which("stat")
assert real_stat
shells = [["sh"]]
if shutil.which("busybox"):
    shells.append(["busybox", "ash"])

with tempfile.TemporaryDirectory(dir="/dev/shm") as shm, tempfile.TemporaryDirectory() as work:
    ram = Path(shm)
    persistent = Path(work)
    disk = next(p for p in (persistent, Path("/usr")) if subprocess.check_output(
        [real_stat, "-f", "-c", "%t", p]).strip() != b"1021994")
    cache = ram / "rr-diagnostics-view"
    cache.mkdir()
    swap = ram / "swaps"
    sysfs, dev, binpath = (ram / p for p in ("sys", "dev", "bin"))
    for d in (sysfs / "devices/virtual/block", sysfs / "block", sysfs / "dev/block", dev, binpath):
        d.mkdir(parents=True)
    policy = ram / "policy.sh"
    h = "Filename\tType\tSize\tUsed\tPriority\n"

    def row(index, *, size=247804, used=0, kind="partition"):
        return f"{dev}/zram{index}\t{kind}\t{size}\t{used}\t100\n"

    # Translate only fixed absolute paths and, if requested, the kernel
    # block-node predicate. No production paths or test switches are changed.
    for name in ("ls", "stat"):
        p = binpath / ("rr_fixture_" + name)
        p.write_text("""#!/bin/sh
set -eu
""" + (f"""
case "$*" in
  "-f -c %t {swap}") [ -f "{swap}" ]; echo "${{RR_PROC_MAGIC:-9fa0}}"; exit;;
  "-f -c %t {sysfs}"|"-f -c %t {sysfs}/devices/virtual/block/"*)
    [ -d "$4" ]; echo "${{RR_SYS_MAGIC:-62656572}}"; exit;;
  "-c %t:%T {dev}/zram0") echo "${{RR_RDEV:-fe:0}}"; exit;;
  "-c %t:%T {dev}/zram1") echo fe:1; exit;;
esac
exec {real_stat} "$@"
""" if name == "stat" else f"""
if [ "${{RR_LIST_FAIL:-0}}" = 1 ]; then exit 1; fi
exec {shutil.which("ls")} "$@"
"""))
        p.chmod(0o755)
    cases = 0

    def run(label, rc, anchor=ram, *, fake_block=True, **knobs):
        global cases
        code = (src.replace("/tmp", str(anchor))
                .replace("/proc/swaps", str(swap))
                .replace("/sys", str(sysfs))
                .replace("/dev/zram", f"{dev}/zram"))
        # Some BusyBox builds prefer builtin applets over PATH. Use unique
        # fixture command names so the synthetic metadata cannot be bypassed.
        code = code.replace("$(stat ", "$(rr_fixture_stat ").replace("$(ls -A ", "$(rr_fixture_ls -A ")
        if fake_block:
            block_check = '[ -b "$rr_node" ]'
            assert code.count(block_check) == 1
            code = code.replace(block_check, '[ -f "$rr_node" ]')
        policy.write_text(code)
        env = dict(os.environ, PATH=f"{binpath}:{os.environ['PATH']}", LC_ALL="C", **knobs)
        for shell in shells:
            args = ['-c', '. "$1"; rr_ram_ready', "sh", str(policy)]
            r = subprocess.run(shell + ['-efu'] + args, env=env, capture_output=True, timeout=3)
            if r.returncode != rc:
                traced = subprocess.run(shell + ['-efux'] + args, env=env, capture_output=True, timeout=3)
                raise AssertionError((label, shell, r.returncode, traced.stderr.decode(errors="replace")))
        cases += 1

    common = dict(initstate="1", disksize="253755392", dev="254:0",
                  mm_stat="  4096 46 4096 0 4096 0 0 0 0", io_stat=" 0 0 0 0",
                  comp_algorithm="lzo lzo-rle [lz4] zstd")
    wb = dict(backing_dev="none", writeback="", writeback_limit="0",
              writeback_limit_enable="0", bd_stat="   0 0 0")

    def attrs(path, values):
        for k, v in values.items():
            (path / k).write_text(v + "\n")

    def device(i):
        d = sysfs / f"devices/virtual/block/zram{i}"
        d.mkdir()
        (sysfs / "block" / d.name).symlink_to(d)
        (sysfs / "dev/block" / f"254:{i}").symlink_to(d)
        (dev / d.name).touch()
        attrs(d, common | {"dev": f"254:{i}"})
        return d

    swap.write_text(h)
    run("empty swap", 0)
    run("persistent path", 1, disk)
    run("not procfs", 1, RR_PROC_MAGIC="1021994")
    cache.rmdir(); cache.symlink_to(disk)
    run("cache symlink", 1); cache.unlink(); cache.mkdir()
    swap.write_text(h + "/overlay/.swap file 1 1 0\n")
    run("disk swapfile", 1)
    swap.write_text(h + "/dev/sda2 partition 1 0 -2\n")
    run("disk swap partition", 1)
    swap.write_text(h + row(0))
    run("no zram in sysfs", 1)
    d = device(0)
    run("RR-4.6.0 layout without writeback", 0)
    run("not block node", 1, fake_block=False)
    run("wrong rdev", 1, RR_RDEV="fd:0")
    run("wrong filesystem magic", 1, RR_SYS_MAGIC="1021994")
    run("cannot enumerate sysfs", 1, RR_LIST_FAIL="1")
    temp = ram / "hidden-sysfs"; sysfs.rename(temp)
    run("sysfs absent", 1); temp.rename(sysfs)
    link = sysfs / "dev/block/254:0"
    link.unlink(); link.symlink_to(d / "dev")
    run("wrong sysfs device mapping", 1); link.unlink(); link.symlink_to(d)
    node = dev / d.name
    node.unlink(); node.symlink_to(d / "dev")
    run("symlinked device node", 1); node.unlink(); node.touch()
    for key in common:
        (d / key).unlink()
        run(f"missing {key}", 1)
        attrs(d, {key: common[key]})
    for key, value in dict(dev="253:0", initstate="0", disksize="4096",
                           mm_stat="0 broken", io_stat="0 0 -3 0",
                           comp_algorithm="[lz4] [zstd]").items():
        attrs(d, {key: value})
        run(f"contradictory {key}", 1)
        attrs(d, {key: common[key]})
    swap.write_text(h + row(0, used=247805)); run("used exceeds capacity", 1)
    swap.write_text(h + row(0, size=1, kind="file")); run("zram-like swapfile", 1)
    swap.write_text(h + row("00")); run("noncanonical index", 1)
    swap.write_text(h + row(0))
    for key in wb:
        attrs(d, {key: wb[key]})
        run(f"only {key} present", 1)
        (d / key).unlink()
    attrs(d, wb)
    (d / "writeback").chmod(0o200)
    run("writeback-capable but unbacked", 0)
    for key in wb:
        (d / key).unlink()
        run(f"writeback group missing {key}", 1)
        attrs(d, {key: wb[key]})
    for key, value in dict(backing_dev="/dev/mmcblk0p2", bd_stat="0 0 1",
                           writeback_limit="oops", writeback_limit_enable="2").items():
        attrs(d, {key: value})
        run(f"bad {key}", 1)
        attrs(d, {key: wb[key]})
    (d / "backing_dev").unlink()
    (d / "backing_dev").symlink_to(d / "missing")
    run("dangling writeback attribute", 1)
    (d / "backing_dev").unlink()
    attrs(d, {"backing_dev": "none"})
    d1 = device(1)
    swap.write_text(h + row(0) + row(1)); run("two safe devices, mixed feature layout", 0)
    attrs(d1, {"backing_dev": "none"}); run("second zram has partial attributes", 1)
    (d1 / "backing_dev").unlink()
    swap.write_text(h + row(0) + row(0)); run("duplicate device", 1)
    swap.write_text(h + row(0) + "/dev/sda2 partition 1 0 0\n")
    run("any disk swap rejects entire set", 1)
    swap.write_text(h + row(0))
    swap.unlink(); run("missing proc swaps", 1); swap.write_text(h + row(0))
    for i in range(8):
        (ram / f"rr-inventory.{i}").mkdir()
    run("orphan cap", 1)
    (ram / "rr-inventory.0").rmdir(); run("within orphan cap", 0)
print(f"RAM policy PASS: {cases} cases on {len(shells)} shells; no swap or mount changes")
