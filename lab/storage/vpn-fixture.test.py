"""Run the VPN log fixture with stable empty swap metadata, not runner state."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "network" / "vpn-log-collect.test.py"
source = p.read_text()
needle = '    (luci/"cache-policy.sh").write_text((ROOT.parent/"luci/cache-policy.sh").read_text().replace("/etc/rr-diagnostics",str(conf)))'
assert source.count(needle) == 1
fixture = """    swaps=d/"swaps";swaps.write_text("Filename Type Size Used Priority\\n")
    policy=(ROOT.parent/"luci/cache-policy.sh").read_text().replace("/etc/rr-diagnostics",str(conf))
    probe="stat -f -c '%t' /proc/swaps"
    assert policy.count(probe)==1
    policy=policy.replace(probe, 'test -r "'+str(swaps)+'" && printf 9fa0').replace("/proc/swaps",str(swaps))
    (luci/"cache-policy.sh").write_text(policy)
"""
# The collector still checks the real private tmpfs; only /proc/swaps is a fixture.
exec(compile(source.replace(needle, fixture.rstrip()), str(p), "exec"), {"__file__": str(p)})
