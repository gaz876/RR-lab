# Compatibility and security decisions

Scope: read-only aggregate diagnostics, no incoming connections or cloud configuration changes. Public lab uses synthetic data only.

References:
- https://openwrt.org/docs/guide-developer/procd-init-scripts
- https://openwrt.org/docs/guide-user/additional-software/apk
- https://curl.se/docs/manpage.html
- https://developers.cloudflare.com/workers/platform/limits/
- https://developers.cloudflare.com/d1/platform/limits/
- https://docs.routerich.ru/home
- https://podkop.net/docs/faq/

Design: POSIX shell and awk; no automatic package installation, network/firewall changes, command execution from cloud, or automatic firmware updates. Use native procd later, service disabled by default, unprivileged user and protected local configuration. Endpoint and token files are owner-provisioned and must be excluded from Git, diagnostics, logs and public artifacts. Only HTTPS, normal CA verification, TLS 1.2 or newer, no redirect, no proxy environment, bounded request duration and payload. The response is discarded and only HTTP status interpreted. No durable offline queue; later scheduler should sample fresh data and back off on failure.

Compatibility targets: OpenWrt 24.10 (legacy opkg) and 25.12 (apk). Actual vendor firmware, curl options, CA bundle, service identity, filesystem permissions, routing and Podkop/Tailscale coexistence must be tested on hardware. Bypassing proxy environment does not bypass policy routing. Do not change routing automatically. Installation packaging remains pending. Offline mock tests are not live HTTPS/TLS tests. No production endpoint or credentials are included here.


## Current scope

See [project goal and acceptance contract](project-goal.md) for the current consolidated requirements. The design above is a historical diagnostic-only baseline, not a prohibition on the separate later owner-authorized RR add-on updater. Production storage/export and hardware acceptance remain unresolved. Historical constraints against remote root access, arbitrary commands and network changes remain in force.
