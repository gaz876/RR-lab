# Independent supervisor: descendant process verification

Confirmed SDK run 48586436170: real IPK/APK integrated manager call and rollback PASS on disposable roots, all post-install checks true. Both independent C binaries compiled for ARM64. No target service was active in these tests.

The procd observation only proves the expected entries are absent and known locks are clear. A child process may outlive its parent. Do not treat this observation alone as installation permission.

Linux cgroup v2 exposes hierarchical population in cgroup.events: populated 0 means no live process in that cgroup or its descendants. Upstream procd main documents per-instance cgroups; this is not evidence that either Routerich vendor build has that exact implementation. Verify actual kernel config, cgroup2 mount, procd version/source, service instance membership and lifecycle on both vendor profiles. References:
- https://docs.kernel.org/admin-guide/cgroup-v2.html
- https://github.com/openwrt/procd/blob/main/README.md

Candidate: independently supervised, exclusively owned service cgroups established before launch, with verified process enrollment and no untrusted ability to migrate tasks. Keep verified cgroup handles/identity through stop and observe populated 0 before installation. If a cgroup disappears, changes identity, cannot be verified or is unsupported, refuse automatic installation. Never infer quiescence from a missing path. Do not write to cgroup.kill, change mounts, send broad signals, or touch unrelated services. Preserve old installed code until gate and process lifecycle are confirmed. If vendor support is absent, investigate a separately controlled process-lifetime mechanism; no silent fallback to PID polling.

The new cgroup-events.c only parses bounded input and rejects unknown/missing/duplicate/malformed fields or populated/frozen groups. It does not open a kernel path or prove provenance, enroll processes, authorize installation or control services. Host fixtures test parser semantics. Not built into package r4. Actual cgroup lifecycle, target compilation, and stop adapter pending.

## Exact upstream release source review (not vendor proof)

- OpenWrt v24.10.8 procd Makefile pins `c59f2d801f6a1b3740a8f08b2fcfe3cfb274699a`.
- OpenWrt v25.12.6 procd Makefile pins `58eb263d5abe03f8c1280bdfa65a3b052614215d`.
- Both pinned `service/instance.c` files inspected via GitHub: `instance_add_cgroup` uses `/sys/fs/cgroup/services/<service>/<instance>` if `cgroup.subtree_control` exists. Missing subtree_control returns success without enrollment. Parent launch proceeds even when helper reports an error (warning only); write result is not checked. `instance_stop` signals the main process. Therefore do not infer subtree containment or full descendant stop from procd success. The newer main-branch README is not the release behavior contract.
- Sources: https://github.com/openwrt/openwrt/blob/v24.10.8/package/system/procd/Makefile ; https://github.com/openwrt/openwrt/blob/v25.12.6/package/system/procd/Makefile ; https://github.com/openwrt/procd/blob/c59f2d801f6a1b3740a8f08b2fcfe3cfb274699a/service/instance.c ; https://github.com/openwrt/procd/blob/58eb263d5abe03f8c1280bdfa65a3b052614215d/service/instance.c .

`cgroup-capability.c` is a root-only standalone read-only probe, no runtime input paths. It checks cgroup2 filesystem magic, trusted metadata, bounded reads of root files, and fixed RR group paths. Emits only coarse capability statuses; containment always unverified. Missing mount/group or untrusted metadata is not evidence of emptiness. Host fixture checks actual filesystem and a fake directory. Next enforce verified enrollment before any service work and confirm stable group identity through stop. Vendor build identity, actual kernel configuration, runtime membership, target build and physical device validation still pending.


## Native enrollment preflight

Host capability 48590234797 and contract 48590234905 PASS. Added independent cgroup-enrollment.c, exact fixed RR service name only, root-only read-only. Compares calling process's cgroup namespace to PID1, verifies real procfs/cgroup2 magic and trusted metadata, matches exact /proc/<self>/cgroup record and own PID in fixed group cgroup.procs; repeats membership read. Bounded input, refuses missing, unexpected, duplicate PID or hybrid hierarchy. Based on https://docs.kernel.org/admin-guide/cgroup-v2.html (membership, fork inheritance and migration semantics). A successful observation is not permanent containment: privileged migration, mount/group replacement, launch/stop races and actual child lifecycle remain unresolved. Host unit tests positive parser fixtures and actual non-enrolled host refusal; no actual service enrollment test or target execution. Standalone candidate not packaged or deployed, no signal/exec/migration or network action. New CI pending. Next independently controlled service launcher and stable group identity through stop, only after real vendor runtime capability validation. No router/cloud changes.


## Independent guarded service launcher candidate

Enrollment CI 48592094019 PASS. Refactor native membership check into reusable same-process function and add rr-service-launch.c with exactly two fixed shell commands, root-only, trusted package path metadata, shared nonblocking /etc lock compatible with gate writer, explicit refusal on any active gate entry, fixed environment and actual enrollment check before exec. Same PID becomes shell; no arbitrary commands/paths. Host root fixtures compile actual launcher and verify non-enrolled refusal; positive exec uses test-only source substitution bypassing membership, exercises fixed commands, gate/lock/nonroot/path/argument refusal. This is not lifetime containment: shared lock releases at exec, actual cgroup enrollment/descendant drain still must be observed under independent supervisor. Procd init and classifier not changed; existing r4 package unchanged. No target execution, actual stop, activation or deployment. CI pending. Next stable group handle/identity and stop adapter; validate vendor runtime before any activation.
