# Network-wide ad blocking requirement — planned, not activated

Owner requested network-wide advertising blocking on 2026-12-10. Keep it a separate optional service, not a dependency of the RR diagnostics/updater. Do not interrupt current updater development.

## Candidate

AdGuard Home, with DNS-only filtering, local web administration, block/allow lists and aggregate local statistics. Alternative: adblock-fast with dnsmasq if memory or vendor compatibility makes AGH unsuitable. Select only after actual Routerich inventory, memory/load checks and DNS topology review. No installation or DNS changes yet.

## Compatibility

Preserve existing Podkop routing, FakeIP, DHCP, IPv4/IPv6 and VPN/direct policy for both requested Wi-Fi segments. Official Podkop guidance documents AGH as an upstream (separate loopback, e.g. 127.0.0.10:53) or as client DNS forwarding to Podkop. Do not use 127.0.0.42/53 for AGH. Choose topology after checking actual listener addresses, Podkop version and service configuration; never form a DNS forwarding loop. Per-client statistics are desirable, not a reason to break existing routing.

## Acceptance

- Verify DNS resolution, direct and tunneled destinations, FakeIP and LAN names on each segment before/after any change.
- Verify representative advertising/tracker domains are blocked and ordinary sites work; allowlist and quick disable/rollback.
- Test restart, loss of upstream resolver, stale filter update and missing SSD. No automatic changes to firewall or VPN without reviewed plan.
- Bound cache, filter size and log retention; measure RAM and CPU on 512 MB router, use SSD for optional bounded history only when mounted. No remote DNS query log collection or upload; aggregate health metrics only, without hostnames or credentials.
- No public DNS/admin listener; local trusted management only.
- DNS filtering cannot reliably remove ads served from the same hostname as desired content, including many YouTube video ads; client-side encrypted DNS can bypass it.
- Do not make filtering a hard dependency of diagnostics, updater or ordinary routing. Test an explicitly configured recovery path before enabling.

References: https://podkop.net/docs/adguard/ ; https://podkop.net/docs/client-dns/ ; https://openwrt.org/docs/guide-user/services/dns/adguard-home ; https://github.com/AdguardTeam/AdGuardHome ; https://git.openwrt.org/feed/packages/tree/net/adblock-fast/README.md

Status: requirement only; no implementation, deployment, selected ports or production configuration.
