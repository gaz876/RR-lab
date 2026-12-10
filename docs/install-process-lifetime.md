# Independent supervisor: descendant process verification

Confirmed SDK run 48586436170: real IPK/APK integrated manager call and rollback PASS on disposable roots, all post-install checks true. Both independent C binaries compiled for ARM64. No target service was active in these tests.

The procd observation only proves the expected entries are absent and known locks are clear. A child process may outlive its parent. Do not treat this observation alone as installation permission.

Linux cgroup v2 exposes hierarchical population in cgroup.events: populated 0 means no live process in that cgroup or its descendants. Upstream procd main documents per-instance cgroups; this is not evidence that either Routerich vendor build has that exact implementation. Verify actual kernel config, cgroup2 mount, procd version/source, service instance membership and lifecycle on both vendor profiles. References:
- https://docs.kernel.org/admin-guide/cgroup-v2.html
- https://github.com/openwrt/procd/blob/main/README.md

Candidate: independently supervised, exclusively owned service cgroups established before launch, with verified process enrollment and no untrusted ability to migrate tasks. Keep verified cgroup handles/identity through stop and observe populated 0 before installation. If a cgroup disappears, changes identity, cannot be verified or is unsupported, refuse automatic installation. Never infer quiescence from a missing path. Do not write to cgroup.kill, change mounts, send broad signals, or touch unrelated services. Preserve old installed code until gate and process lifecycle are confirmed. If vendor support is absent, investigate a separately controlled process-lifetime mechanism; no silent fallback to PID polling.

The new cgroup-events.c only parses bounded input and rejects unknown/missing/duplicate/malformed fields or populated/frozen groups. It does not open a kernel path or prove provenance, enroll processes, authorize installation or control services. Host fixtures test parser semantics. Not built into package r4. Actual cgroup lifecycle, target compilation, and stop adapter pending.
