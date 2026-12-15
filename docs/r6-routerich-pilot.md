# Routerich r6 compatibility work — 2026-12-15

Status: development branch only; not a release or installation authorization.
Baseline: frozen r5 main 142a65b46157729d41dc1d94d6c052f745c879ce.

## Hardware evidence (sanitized)

- Routerich AX3000 v1, RR-4.6.0 / upstream 25.12.6, aarch64_cortex-a53. Native apk accepted the owner-re-signed r5 package with a transaction-specific key directory. Vendor trust store unchanged. Owner signing key remains off the router and repository.
- Native package install succeeded. ucode-mod-resolv, shadow account tools and stat/timeout/od were added from vendor repositories. Dedicated non-root account created. No service activation, cloud delivery or active probes.
- Vendor /etc and /usr/libexec are root:root 0775; RR package directories 0755, /tmp 1777. No vendor chmod/chown. Local owner-reviewed wrapper accepted these two parent modes after group isolation inspection; first passive JSON generated. This local adjustment is not an upstream security policy yet.
- Telemetry and manager detected. All package/service/passive network entries unknown as non-root. Root-only diagnostic comparisons returned package inventory, WAN up, DNS service running. WAN6 object absent. Root observations do not prove non-root access or active internet reachability.
- Nested ulimit -f 8 lowered both soft and hard limits; root can raise them, unlike an unprivileged collector. Initial r6 fix sets a bounded hard ceiling of 256 shell file-size units and uses soft-only limits for intermediate captures. Leaf limits remain bounded, final size validation unchanged. Real unprivileged regression added; CI/device acceptance pending.
- Vendor package identifiers include apk-mbedtls, zeroblock, zapret2, sing-box-rr, xray-core and tailscale-lite. Existing Podkop-specific listener layout is not evidence about ZeroBlock. WAN and Tailscale reply sizes below existing leaf caps when queried separately.

## Remaining gates

1. Validate real non-root inventory/service/network collection with corrected limits; differentiate ACL denial, unavailable objects and parse errors without exposing raw output.
2. Review exact parent path trust policy for vendor 0775 (root-only group ownership/membership and no non-root writers); negative tests, no vendor permission changes. Apply to all three pilot wrappers as appropriate.
3. Declare target-specific required utilities; do not silently replace vendor components or install unnecessary tools. Review reversible account provisioning.
4. Extend explicit vendor package/service allowlists end-to-end. Preserve unknown versus absent/not_registered and versioned schema compatibility across collector, validators, history, LuCI, cloud/report and tests. Verify actual service identifiers; no arbitrary commands, ACL widening, root collector conversion or raw logs.
5. Version r6 consistently, build and test both supported profiles, record SHA and rollback path. Owner signs the exact tested APK locally. Separate approval before installation, with local access. Main and live r5 remain unchanged until acceptance.

No device secrets, private configuration, addresses, raw reports or keys belong in this public branch. No cloud/updater/autostart activation in the current pilot.

## r6 lab implementation

- Continued only on `lab/r6-routerich-compat`. No live router/cloud, private repo, trust store, settings, stock ACL or signing key was accessed. The package is still inert.
- Hard capture ceiling remains finite; inner captures raise only the soft limit. Covered the unified and legacy cache ticks and managed sender. Final snapshot/Cloudflare body limit unchanged (2048 B without the local trailing LF).
- The public RR-4.6.4 AX3000 SquashFS (published download, matching the existing pinned SHA-256) has stock `/`, `/etc` and `/usr/libexec` at 0775 root:root, and `/usr`, `/usr/sbin` at 0755. This is static public image evidence, not a check of the owner's live overlay. Only those three known parents can use 0775. The native checker rejects named/default POSIX ACLs, symlinks, non-root ownership, and non-root GID 0 membership. Package-owned paths and caches keep exact r5 modes. Do not execute a wrapper sourced from an untrusted overlay; checks are a preflight for an already trusted stock system with exclusive local administration, not attestation against privileged tampering.
- Fixed allowlisted packages: `apk-mbedtls`, `zeroblock`, `zapret2`, `sing-box-rr`, `xray-core`, `tailscale-lite`. Checked visible procd registrations for `zeroblock`, `zapret2`, `sing-box` (also shipped by sing-box-rr), `xray` (upstream standalone), and `tailscale` (stock firmware procd wrapper). Lite is a package variant, not a separate confirmed procd service. Xray as a child process is not identified by the standalone query. No stock configuration, raw process arguments or endpoints are read. Podkop checks remain unchanged; its listener ports are not interpreted as evidence about ZeroBlock.
- Native APK read-only query format was exercised as UID 1000 against a disposable non-writable APK v3 installed DB. No ACL bypass: inaccessible DB replies remain unknown. A successful empty procd reply means the exact name was not registered *in the visible list*, not that a child process is absent. Ubus status 6 means denied, 4 for WAN/WAN6 means not visible (missing or hidden), successful malformed replies are invalid. No need to create WAN6.
- Inventory/services inner v2 use strict allowlists; v1 is still accepted by the new validators. v2 package versions at most 18 characters are emitted, longer validated versions are omitted without misreporting installation; this keeps the existing hard wire limit. LuCI exposes states without package versions, projected history remains 60 samples, and the 132000-byte stored history bound is unchanged. The updated offline Cloudflare receiver and analyst accept both r5 and r6 on the existing route and D1 schema; the deployed receiver has not been tested or changed.
- Build/profile, migration, remaining gates: [Переход с r5 на r6](r6-migration-ru.md).

Primary sources: [Routerich firmware](https://routerich.ru/firmware), [vendor package feed](https://packages.routerich.ru/25.12/mediatek/filogic/routerich/), [OpenWrt apk package](https://github.com/openwrt/openwrt/blob/v25.12.6/package/system/apk/Makefile), [APK query source](https://gitlab.alpinelinux.org/alpine/apk-tools/-/blob/v3.0.5/src/app_query.c), [procd service list](https://lxr.openwrt.org/source/procd/service/service.c#L621), [ubus exit codes](https://github.com/openwrt/ubus/blob/master/ubusmsg.h), [Xray upstream OpenWrt package](https://github.com/openwrt/packages/blob/master/net/xray-core/Makefile).
