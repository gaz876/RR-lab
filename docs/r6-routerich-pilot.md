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
