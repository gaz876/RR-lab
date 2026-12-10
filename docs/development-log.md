# Development checkpoint — 2026-12-08

Source HEAD before this documentation-only checkpoint: `53c549445ac20d5a08afb485af9d87926da4e19c`. Recheck current HEAD and actual CI job results at every continuation.

## Confirmed builds and tests

- [SDK v2 build 48081990905](https://github.com/gaz876/RR-lab/actions/runs/48081990905), source e4dba103a6e448c7c5f6d2b13309c7e41170e4eb: both APK (25.12.6, job 147532255603) and IPK (24.10.8, job 147532256100) passed compilation and disposable-root install/remove checks with synthetic dependencies. Version 0.1.0-1; seven files; no automatic service activation.
- [APK artifact](https://github.com/gaz876/RR-lab/actions/runs/48081990905/artifacts/16177667770) and [IPK artifact](https://github.com/gaz876/RR-lab/actions/runs/48081990905/artifacts/16179069522) exist and were not expired when checked; expire 2026-12-15. Artifacts include source commit and checksums. Not vendor-certified or approved for real installation.
- [Parser/collector/TLS/package staging 48081991143](https://github.com/gaz876/RR-lab/actions/runs/48081991143) passed both upstream versions.
- v1 APK passed job 147523116029; v1 IPK previously passed job 147500584724. Subsequent v1 IPK download attempt failed on transport (147523115461), not compilation. Pinned checksum and bounded resume remain mandatory.

## Latest source versus built binary

53c5494 adds isolated v2 loop, backoff policy and non-root procd template under lab/snapshot. These are NOT included in the already-built seven-file 0.1.0-1 package. Successful send is followed by 60-second wait, not exact fixed-rate sampling. Temporary failures back off 120/240/480/900 s; config/auth failures 900 s. v1 enable marker blocks v2 startup, but this is not a general interprocess lock. Explicit owner provisioning and stopping v1 are required.

Lifecycle CI [48087231285](https://github.com/gaz876/RR-lab/actions/runs/48087231285) had a cancelled attempt and is now rerunning; latest observed 25.12.6 job 147563489045 passed, 24.10.8 job 147563486774 still running during interpreter build. Check live results, do not treat as complete.

## Next steps

1. Confirm lifecycle CI on both versions; inspect failures before changing code.
2. Integrate tested lifecycle into a new package revision, including only a non-active init template; extend staging and disposable-root checks, rebuild once needed.
3. Validate actual device dependencies, non-root privileges, stopping, resource use and network independence before activation.
4. Add narrowly scoped read-only DNS and connectivity diagnostics; service running state is not proof of working VPN. No changes to routing or firewall during diagnostics.

Public repository contains generic lab code only. No credentials, real diagnostic samples, installation on a router or production deployment. Preserve existing source and artifacts; avoid needless rebuilds. Documentation-only checkpoint does not change workflows.

## Lifecycle runner infrastructure follow-up — 2026-12-08

Run 48087231285 attempt 2: 25.12.6 PASS; 24.10.8 cancelled at the eight-minute job limit while apt was still acquiring runner dependencies. No compiler or lifecycle test failure was observed for that job. Log shows repeated regional EC2 mirror stalls and successful archive.ubuntu.com fallback downloads. Adjust only CI: skip apt when dependencies are already present, normalize EC2 mirror entries in the ephemeral runner's apt mirror list to official HTTPS archive, bound fetch retries/timeouts and raise job limit to 15 minutes. Keep both pinned interpreter SHAs, all test steps and security checks unchanged. Fresh CI pending; do not promote the package until both matrix jobs pass. No SDK rebuild or deployment.

## Lifecycle package staging candidate — 2026-12-08

Run 48092745639: both 24.10.8 and 25.12.6 PASS. Integrate already-tested loop.sh, delay.sh and non-executable procd template into v2 0.1.0-2 recipe; exactly ten files under the isolated package root. Extend staging mode, content, syntax and no-activation assertions. New parser/staging run pending. SDK workflow remains unchanged for this commit and must be updated for ten files before a deliberate rebuild. Old artifacts remain 0.1.0-1 only. No deployment, no device changes.

## SDK v2 0.1.0-2 candidate

Parser/staging run 48097627660 PASS both (24.10.8 job 147587950711, 25.12.6 job 147587951250). Updated SDK workflow to check all ten files, inactive template permissions and owner-file preservation, with artifacts retained only after successful disposable-root install/remove. Deliberate new APK/IPK build once. Await actual CI results before claiming binaries available. Previous 0.1.0-1 artifacts remain unchanged. No deployment.

## SDK download blocker — 2026-12-08

Run 48097984334 failed both jobs before compilation: 25.12.6 job 147589230238 three curl 18 truncated transfers (232833388 bytes still missing on last attempt); 24.10.8 job 147589231083 curl 28/18/28 (40894464 bytes of last 127713000 received). No evidence of recipe/compiler failure; staging 48097627660 remains PASS. Use bounded alternate origins announced by OpenWrt maintainers (https://lists.openwrt.org/pipermail/openwrt-adm/2026-January/002911.html): RWTH Aachen, primary downloads, Tetaneutral. Exact SDK object availability on mirrors is not yet confirmed. Preserve the two original pinned SHA-256 values, HTTPS only, bounded resume and verify before cache/extraction. Pin official actions/cache v5.0.4 commit 668228422ae6a00e4ad889ee87cd7109ec5666a7 (Node24), exact OS/hash key, no restore-prefix, cache only verified upstream archive, rehash before use. Cache size about 477 MB for both archives, not actual usage; no secrets or unverified partial archives. New SDK CI pending. No changes to router or package source.

## Verified revision 0.1.0-2 — 2026-12-08

SDK run 48106190247 completed successfully for both upstream versions, including disposable-root installation/removal of ten files and inactive procd template checks. IPK 24.10.8 job 147618466799, artifact 16186799810 expires 2026-12-15 16:35:38 UTC. APK 25.12.6 job 147618466184, artifact 16189622815 expires 2026-12-15 16:46:09 UTC. Source 3541c76. Download from https://github.com/gaz876/RR-lab/actions/runs/48106190247. No additional SDK rebuild needed for unchanged source. This does not establish Routerich vendor runtime compatibility, account provisioning, device safety or authorization to install. No public release or deployment created.


## v3 revision 0.1.0-2 SDK candidate — 2026-12-10
Native rr-fetch host CI 48534235288 job 149109245685 PASS including real loopback TLS, previous signed contract and state reference. Package revision 2 adds exactly three files to the previous 32-file v3 package: two inactive history writer files (0644) and AArch64 native HTTPS transport (0755), explicit libcurl dependency, existing LuCI history projection and read-only ACL, init prerequisite validation of history code. No Python on target, no updater scheduler/manifest verifier or real staging yet. Manual VPN log observation remains outside package until integrated. SDK matrix uses same pinned archive SHA-256, adds libcurl synthetic dependency fixture, verifies exact 35 files, ELF machine/interpreter/NEEDED libcurl and absence of test TLS override strings. Host fixture offline install/remove only, never on router, no scripts/active init/ACL paths or release. Actual SDK compilation and device ABI need confirmation; do not use host libcurl dev headers for target. See official OpenWrt flags https://openwrt.org/docs/guide-developer/packages.flags. Native APK version may use -r2; normalize manager-specific version only after checking actual metadata, do not assume manifest convention matches native version. No actual update or install. CI pending.


## v3 revision 2 SDK fixture correction
Both 48535379081 jobs compiled the candidate (APK output rr-diagnostics-v3-0.1.0-r2.apk 24021 bytes, sha256 0bcddce4875f7611ba4a2504230e2391c3a0c51a4fb0431dc291fe09cd4575a4; IPK compilation also completed); offline installation failed because both real package managers require libcurl4, while the synthetic fixture used libcurl. Verified upstream openwrt/packages net/curl/Makefile on openwrt-24.10 and openwrt-25.12 has ABI_VERSION:=4. Fix synthetic dependency names to libcurl4, create empty opkg info lists for fixture dependencies to avoid spurious missing-list errors. No target recipe or compiled source change, no downgrade of checks. Retry both SDKs; prior artifacts were not retained because install test failed. Target signature verifier cd69631 CI 48536212175 both PASS and native/host CI 48536212284 PASS, not in this revision's package. No deployment.


## Target durable recovery candidate — 2026-12-10

Manual root-only recover.sh and fixed-path rr-state-sync.c extend protected .pending into floor-first ready publication. Owner-provisioned 0600 store/floor is one ASCII line `firmware sequence canonical-version manifest-sha256`; no auto-provision/reset. Shared existing /tmp lock, exclusive trusted root assumption, no cleanup of abandoned lock in same boot; boot provisioner not implemented. Recheck consent, signature, exact slot, current trusted local facts, expiry, SHA256 and length before transition. Accept exact same-floor identity only for recovery, not a different release at the same sequence. Fsync files and directories, commit floor via .floor-next rename before ready rename. Partial/missing/conflicting state fails closed; no installer, network, service, LuCI change or target package integration. Test extends pinned usign/ucode fixture for both profiles: pending/prepared/committed restart states, idempotent ready, corruption, expiry, disabled and missing floor. These are simulated restart states, not actual power-loss/overlay proof. CI pending. Actual device local facts, clock trust, secure owner provisioning, lifecycle and ACLs remain required. Reference https://man7.org/linux/man-pages/man2/fsync.2.html and https://openwrt.org/docs/guide-developer/procd-init-scripts. No device change.


## Target recovery permission-check correction
Run 48540048645 failed in both matrix jobs at the first idle recovery; all preceding target signature/acquisition/protection tests and host run 48540048664 passed. Reproduced locally with a root-owned 0600 single-link floor: `stat` emits four fields `0:0:600:1`, but rootfile compared against three. Correct comparison to all four fields, retain strict link-count validation and extend fixture for hard-linked and incorrect-mode floors. No relaxation of policy. Fresh target CI required; no device change or installer activation.


## Independent update service candidate — 2026-12-10

Recovery CI 48541445648 and host 48541445823 PASS. Separate inert procd template, sequential scheduler, root tick and fixed privilege-drop launcher added. Recovery first, ready stops acquisition, independent consent, nonroot transport, fresh independently supplied local facts before protection and final recovery. Proposed poll cadence 3600s success/review, 900s error, 60s disabled; no restart storm, no persistent polling writes. No shared diagnostic/cloud/VPN service or settings. Missing rr-update-facts intentionally blocks init/tick: live device identity, installed version and trustworthy clock provider NOT implemented, no fabricated trust. Root-only cooperative supervisor, no manual concurrent root operations, preprovisioned directories, abandoned lock review, no cleanup or installation. Native launcher fixed path/argv, clears groups and inherited descriptors, no-new-privs. CI disposable mocked orchestration and compilation/privilege refusal, not real procd or real nonroot acquisition integration. No runtime package changes, activation, real release or device deployment. Official procd reference https://openwrt.org/docs/guide-developer/procd-init-scripts and https://git.openwrt.org/openwrt/openwrt/tree/package/system/procd/files/procd.sh. Next actual fact provider, boot provisioning, loop stop tests, LuCI read-only status and separate consent control.


## Live local facts candidate — 2026-12-10

Independent service CI 48542417424 and host 48542417631 PASS. Root-only rr-update-facts reads fixed ubus system board, exact owner-attested board_name/revision/profile, aarch64 kernel and expected native manager's installed package version. Strict target/release check; no guessed vendor board identifiers, no eval, no diagnostics dependency. Owner must separately verify actual firmware and ABI; upstream fields may differ in vendor firmware, which fails closed. Proposed root-only 0600 /etc/rr-update/profile single line `firmware board_name revision`. No creation or modification by helper. Boot-scoped root-only /tmp/rr-update-protected/clock line `boot_uuid independently_verified_epoch uptime_seconds`; compare boot ID and elapsed uptime with local wall clock, maximum 24h and 5s drift, no renewal by helper. This is a conservative MANUAL owner attestation model, not automatic authenticated time or proof against compromised root; no claim that sysntpd running makes time trusted. On reboot/expiry no downloads until valid independent attestation. Actual autonomous trust source and boot provisioning still open. APK/OPKG output fixtures based on OpenWrt LuCI read-only commands; actual vendor output and opkg architecture still require device verification. CI both pinned ucode, mocked board/manager/time, wrong target, clock jump, reboot, expiry, missing and unsafe anchor. No package integration, real release, install, device change or LuCI change. References https://git.openwrt.org/project/luci/tree/modules/luci-base/root/usr/share/rpcd/ucode/luci and https://git.openwrt.org/web/tree/docs/ubus.txt. Next read-only LuCI update status and explicit owner provisioning, authenticated time design.


## Independent LuCI update page candidate — 2026-12-10

Local facts target CI 48544772532 and host 48544772478 PASS. Added inactive LuCI tree under lab/update/luci/root, separate menu/ACL/rpcd object rr.update.control, exact boolean consent and explicit UI confirmation, read-only status projection with manual refresh. No command execution, arbitrary paths, install method, service start or changes to existing diagnostic/cloud/VPN settings. Status reports only presence of pending/ready and clock anchor, never verified trust or service running. Policy marker uses exclusive .enabled-next and atomic rename, preserving ambiguous staging for owner review; does not yet prove power-loss durability of policy (no fsync in this implementation). Runtime rechecks independent consent; in-flight request may finish. CI tests real pinned ucode and mocked UI, not installed rpcd or actual device browser. No package integration, activation or real deployment. Upstream example structure https://git.openwrt.org/project/luci/tree/applications/luci-app-example/structure.md and ACL reference https://git.openwrt.org/project/luci/tree/modules/luci-base/root/usr/share/rpcd/acl.d/luci-base.json. Next durable consent, boot provisioning, autonomous trusted time and complete target packaging.
