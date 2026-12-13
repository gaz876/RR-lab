# Project goal and acceptance contract

Baseline: 2026-12-13. This is the canonical scope and continuation checklist for the generic RR-lab project. Historical logs describe past work, not new requirements. A passing laboratory test is not a hardware acceptance result.

## Goal

Deliver an independent, low-overhead OpenWrt add-on that observes router health, provides actionable diagnostics and owner-controlled software maintenance without replacing vendor firmware or disturbing existing networking. An authorized analyst can retrieve reports, investigate failures and prepare fixes. The router remains autonomous if the external services or analyst are unavailable.

## Required deliverables

| ID | Deliverable | Acceptance criterion | Baseline status |
|---|---|---|---|
| G01 | Device compatibility | Identify actual firmware, architecture, ABI, package manager, dependencies and trusted package installation; validate on hardware | [r5 upstream SDK APK/IPK PASS](https://github.com/gaz876/RR-lab/actions/runs/49049758355); vendor runtime and trust unverified |
| G02 | Autonomous local diagnostics | Periodic bounded collection of resources, package versions, WAN and service states; no credentials or raw configuration; no cloud dependency | Local collector/scheduler fixtures PASS |
| G03 | Connectivity diagnosis | Distinguish router DNS, HTTPS reachability, VPN/service state, and actual direct/tunneled client paths; report unknown/not tested honestly | r5 router-origin DNS A and HTTPS integrated with separate local consent; host and SDK laboratory checks PASS; Routerich and client paths pending |
| G04 | Local LuCI | Status, recent history and separate controls for local collection, report delivery and updates; ACL and real browser tests | r5 read-only status/history tests PASS; vendor ACL and browser checks pending |
| G05 | Report delivery and retrieval | Authorized retrieval of recent hour/day/week reports including gaps, latest service state and resource trends; private report archive/export, bounded retention, no public data | Passive/active summaries and [private aggregate export staging lab PASS](https://github.com/gaz876/RR-lab/actions/runs/49051222179); authorized live read, private archive policy and delivery pending |
| G06 | Independent software updater | Download signed versioned RR add-on packages from GitHub Releases; reject mismatches/replay, install only after explicit owner authorization of the transaction; verify installed files, rollback and prior service state | [Offline six-asset assembly and signature-first acquisition PASS](https://github.com/gaz876/RR-lab/actions/runs/49051222092); SDK install/rollback fixtures PASS; publication, native trust, owner authorization and hardware pending |
| G07 | Recovery and independence | Reboot recreation of runtime state, safe interruption handling, continued local network operation when cloud/update fails; verify stop/start and reboot on device | Host recovery fixtures PASS; hardware acceptance pending |
| G08 | Network-wide ad filtering | Owner-selectable independent DNS filter compatible with existing direct/VPN segments; safe disable/rollback, bounded resource use | [Loopback dnsmasq and DNS overlap guard PASS](https://github.com/gaz876/RR-lab/actions/runs/49052019908); device topology and candidate selection pending |
| G09 | Release and handover | Reproducible tested package, installation/rollback guide, private configuration, real device acceptance and end-to-end report/update demonstration | Pending |

G01-G09 are scope identifiers, not replacements for historical RR task numbers. Completion means accepted deliverables on the intended device, not number of commits, test count or percentage estimate.

## Handover checkpoint: 2026-12-13

See the [final laboratory matrix and installation kit guide](lab-handover.md) and [development log](development-log.md). The r5 kit is ready for a **conditional, supervised, local-only pilot**. Laboratory acceptance is sufficient for that handover, not for production. The network, private report archive, production update/rollback path and full end-to-end acceptance remain open. No install or configuration changes without the matching owner authorization. Development is paused at this checkpoint.

## Architecture and decisions

- One RR add-on package with independent diagnostic and update modules/services. Use standard OpenWrt procd and LuCI. A local-only pilot can be installed and tested before cloud delivery or updates are enabled.
- Target profiles: upstream OpenWrt 24.10.8/opkg and 25.12.6/apk, AArch64 Cortex-A53, mediatek/filogic. Actual vendor ABI and capabilities must be observed before selecting a package.
- GitHub Actions builds reproducible packages; verified GitHub Releases distribute signed artifacts. The updater can discover and download automatically when enabled. Installation requires explicit owner authorization bound to the exact candidate and rollback target. Do not equate automatic download with unattended installation.
- Cloudflare Worker + D1 + GitHub + LuCI is the later agreed integration architecture. The existing Worker/D1 are a candidate transport and history implementation, not a deployed solution. Private GitHub report retrieval/archive remains in scope. Direct private GitHub reporting was also discussed earlier; the exact cloud-to-private-GitHub export cadence, retention and credential scope are not yet fixed. Resolve these before implementing production export; do not silently make D1 the sole permanent archive or create another service.
- Preserve network behavior and existing vendor remote-management features. In particular do not break Podkop, sing-box, Tailscale, DNS, DHCP, IPv4/IPv6, direct/VPN routing or Wi-Fi segmentation. Service status is not proof of client reachability. Active diagnostics must not rewrite routes or firewall.
- Ad filtering is an independent optional component of the deliverable, not an operating dependency. Select AdGuard Home or adblock-fast only after device/DNS inventory and acceptance testing. See ad-blocking.md.
- Public repository: generic code, tests, synthetic fixtures, English technical documentation only. Private setup and report data are handled separately; no account identifiers, credentials, actual reports, private endpoints or device-specific secrets in this repo. Do not deploy or provision resources merely to make a laboratory test pass.

## Boundaries

Not a firmware replacement, remote root administration system, arbitrary command mailbox, automatic router firmware upgrade, router credential collection or public SSH/LuCI exposure. The analyst may read authorized diagnostics and prepare reviewed software changes, not arbitrarily administer the device. Owner retains credentials and final control. No forced native signature bypass or unrelated package changes. Preserve working network on cloud/transport failure; no cloud-required boot. Prefer bounded resource usage and owner-local disable/rollback. Do not collect raw DNS query logs or secrets. No automatic changes to stock settings.

The original design and lifecycle documents describe earlier diagnostic-only stages: their no-installation rule applies to the diagnostic module and inert lab builds, not the later explicitly authorized RR updater. All lab restrictions still apply until actual device acceptance. Old journal entries must remain intact.

## Execution priorities

1. Close the practical local pilot: verify the actual device/profile/package trust, one real sample, read-only LuCI, periodic collection, reboot and stop behavior. Do not delay this with more speculative installer work.
2. Complete actual report delivery/retrieval, authorized private GitHub report archive/export and active DNS/HTTPS/client-path diagnostics. Use existing infrastructure; verify the storage/export decision before production changes.
3. Complete independently controlled updater, signed release pipeline, owner-approved install and rollback on hardware. Reuse tested primitives; add further hardening only for a demonstrated blocker.
4. Integrate and validate ad filtering as an independent component.
5. Run end-to-end acceptance against G01-G09 and document limitations/remaining failures. A release must have verified package trust and actual device results.

Work on steps can overlap when independent. No live changes without the applicable owner authorization and prerequisites. Hardware acceptance is blocked until local device access and actual profile/trust are available; continue useful offline work but do not claim device acceptance.

## Continuation rule

At the start of every development continuation read this document, current HEAD, latest development-log checkpoint and actual CI results. Select a pending G item, identify its concrete acceptance criterion, and keep the change within that scope. Record the G item, change, actual evidence, remaining blockers and next action in development-log.md. Do not invent progress or mark a result PASS before checking the relevant test. Update this document when the owner changes requirements or an acceptance state is confirmed; do not redefine the project silently. If a proposed change does not close an acceptance gap, defer it.
