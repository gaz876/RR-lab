# RR-lab r5: laboratory handover

**Decision:** hand over for a supervised, local-only Routerich pilot. Start with read-only checks. Installation is conditional on confirmed compatibility, normal vendor-supported package trust and separate owner approval. Do not treat this kit as an install authorization, a production release or acceptance of G01–G09 on the device.

## What to download and verify

The inert RR add-on is not a firmware image. Use only one package after matching the actual vendor board/revision, firmware/build, ABI, architecture, package manager, dependencies and available storage/RAM locally. Candidate profiles share the upstream mediatek/filogic, AArch64 Cortex-A53 target; a matching version label alone is insufficient.

| Upstream SDK / candidate Routerich family | Package | SHA-256 of package bytes |
|---|---|---|
| 25.12.6 / 4.6.4 | [APK artifact](https://github.com/gaz876/RR-lab/actions/runs/49051222090/artifacts/16649459110) | `8dac5b15e162913442c9e39078a38f5339a9c4af8c76af5b1b5b9141ef3fa5c8` |
| 24.10.8 / 3.12.4 | [IPK artifact](https://github.com/gaz876/RR-lab/actions/runs/49051222090/artifacts/16648879099) | `5e3a32527b18b731fee3db907e4d54fc5fbc0ded7ce3c52fdad76a78a19a284a` |

Both [SDK jobs](https://github.com/gaz876/RR-lab/actions/runs/49051222090) passed at `d6ae95f8883a0efcb366e360c1e2ef83f6a937e6`. The two original CI ZIPs contain `SOURCE_COMMIT` and `SHA256SUMS`; match both against this guide and run `sha256sum -c SHA256SUMS` inside the chosen unpacked ZIP on a workstation. The retained original ZIPs are also included in the handover attachment so it does not depend on Actions artifact expiry (2026-12-20 UTC). A checksum identifies bytes, not the package signer. The CI APK trust test used a separate fixture copy. Stop on any signature/dependency/ABI mismatch; do not use trust bypass flags or change the device's trusted keys to make the lab package install.

## Owner-run order and stop criteria

1. **Preflight without changes.** Use wired local access; verify the [vendor recovery path](https://routerich.ru/firmware). Keep the backup private and local. Verify normal package acceptance and removal/recovery in advance. If there is a pre-existing RR installation, stop: this guide is for a clean pilot, not an upgrade.
2. **Passive pilot only.** After explicit authorization, use the normal vendor-supported package manager and follow the [r5 checklist](first-device-pilot.md#r5-local-acceptance-checklist) with the four included owner-run helper files. Start with the dedicated account review and `--check`, then baseline sample, read-only LuCI/ACL, then optionally local scheduler, stop and reboot. No cloud, updater, ad filter or active probes in the baseline. Verify existing networking before and after each step.
3. **Separate active probe trial.** Only after the passive baseline and separate approval, test the fixed router DNS A and HTTPS HEAD checks and revoke the opt-in. Test direct and VPN client paths separately without editing network configuration. Never infer client-path success from a router-origin probe.
4. **Abort/rollback.** On lost local access, interference, trust mismatch, unexpected listeners/traffic, or partial activation, do not advance. Use wired recovery. Stop and disable only the RR pilot service if created. Remove only the four LuCI destinations created by this pilot, one at a time after verifying ownership/bytes against the inert package and your baseline; leave unknown or pre-existing files untouched. Remove only the pilot's separately copied init/loop files if unchanged, then remove only `rr-diagnostics-v3` through the same normal manager; do not autoremove dependencies or delete other configuration. Restore only recorded pilot-created policy/cache state as appropriate and verify unchanged vendor LuCI, WAN, DHCP/DNS and direct/VPN paths. No automatic recovery or firmware flash. If ownership, byte identity or prior state cannot be verified, stop for local review. Nothing in this kit automatically deploys, installs, enables or rolls back anything.

Read-only LuCI destinations: `/usr/share/rpcd/ucode/rr.diagnostics`, `/usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json`, `/usr/share/luci/menu.d/luci-app-rr-diagnostics.json`, `/www/luci-static/resources/view/status/rr-diagnostics.js`. Optional scheduler files: `/etc/init.d/rr-diagnostics-v3`, `/usr/libexec/rr-pilot/local-loop.sh`. The initial `--prepare-local` can create only absent RR config/cache; record what it creates. Remove only files attributable to the test; no blanket directory deletion.

## Acceptance matrix

| ID | Laboratory evidence | Still open for delivery |
|---|---|---|
| G01 | Upstream SDK APK/IPK compiled; native managers installed/removed both in disposable roots. | Actual Routerich profile, dependencies, trust and local install/remove. |
| G02 | Bounded local collector and local-only scheduler fixtures; legacy/unsafe state and concurrent sample refused. | Real samples, sustained resource use and autonomous operation on the device. |
| G03 | r5 fixed local-consent DNS A/HTTPS HEAD, passive/active cache/history/report contract and loopback tests. | Live opt-in/revocation and separate direct/VPN client-path acceptance. |
| G04 | Read-only status/history, isolated consent and ACL fixtures; pilot publication tested on fixtures. | Real browser/rpcd ACL and owner access; provision and demonstrate the separate controls before full release. |
| G05 | Receiver, bounded D1 read and hour/day/week summaries; synthetic aggregate-only ZIP restore matches the trusted digest and detects altered bytes. | Authorized Worker/D1 delivery/read, live query size, approved private GitHub archive, readers, retention and private restore. No public reports. |
| G06 | Both profile assemblies, signature-first acquisition and replay refusal; disposable native upgrade/rollback returns exact r5 bytes. | Production signing/trust and publication, and target installer supervision, trusted time and service restoration under exact owner authorization. The shipped/handover update components are not a production installer. |
| G07 | Host stop/recreate, interrupted-state and offline/transport boundary fixtures. | Actual procd/boot/stop, overlay recovery, service state and unchanged network during failure. |
| G08 | Real resolver on loopback; synthetic split-zone conflict guard, scope and rollback. | Select backend after authorized topology review, then verify both segments, Podkop/VPN, resources and rollback. Keep filter off in first pilot. |
| G09 | Frozen r5 pilot kit, installer/rollback runbook and evidence inventory. | Physical acceptance signed off, private setup and end-to-end report/update evidence; no production release. |

Final [pilot and archive-restore CI](https://github.com/gaz876/RR-lab/actions/runs/49054792636) PASS at `4c884a7495a1c0efba6ecec56eba66b1c763b447`. Other evidence: [SDK](https://github.com/gaz876/RR-lab/actions/runs/49051222090), [installation/report integration](https://github.com/gaz876/RR-lab/actions/runs/49051222179), [signed update contract](https://github.com/gaz876/RR-lab/actions/runs/49051222092), [DNS](https://github.com/gaz876/RR-lab/actions/runs/49052019908), [local scheduler](https://github.com/gaz876/RR-lab/actions/runs/48601909834). “Pass” in the lab is not acceptance on Routerich. No remaining standalone lab prerequisite for the *conditional local pilot*. Later targeted lab/integration work should be driven by the actual device and the approved private deployment design, not speculative changes to working code.

After the handover, stop development and background checks. Resume only on the owner's direction with evidence or authorization for the next gate. Do not ask for raw configuration, logs, production credentials or full backups in the public repository.
