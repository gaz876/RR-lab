# Network-wide ad blocking — optional, not activated

Owner requested network-wide advertising blocking on 2026-12-10. Keep it a separate optional service, not a dependency of the RR diagnostics/updater. There is no ad filter in the RR package and no automatic provisioning.

## Candidate

AdGuard Home, with DNS-only filtering, local web administration, block/allow lists and aggregate local statistics. Alternative: adblock-fast with dnsmasq if memory or vendor compatibility makes AGH unsuitable. Select only after actual Routerich inventory, memory/load checks and DNS topology review. No installation or DNS changes yet.

## Compatibility

Preserve existing Podkop routing, FakeIP, DHCP, IPv4/IPv6 and VPN/direct policy for both requested Wi-Fi segments. Official Podkop guidance documents AGH as an upstream (separate loopback, e.g. 127.0.0.10:53) or as client DNS forwarding to Podkop. Podkop documents `127.0.0.10:53` as an example, not a selected port, and warns against using the reserved addresses `127.0.0.42` and `127.0.0.53`. Choose topology after checking actual listener addresses, Podkop version and service configuration; never form a DNS forwarding loop. Per-client statistics are desirable, not a reason to break existing routing.

## Acceptance

- Verify DNS resolution, direct and tunneled destinations, FakeIP and LAN names on each segment before/after any change.
- Verify representative advertising/tracker domains are blocked and ordinary sites work; allowlist and quick disable/rollback.
- Test restart, loss of upstream resolver, stale filter update and missing SSD. No automatic changes to firewall or VPN without reviewed plan.
- Bound cache, filter size and log retention; measure RAM and CPU on 512 MB router, use SSD for optional bounded history only when mounted. No remote DNS query log collection or upload; aggregate health metrics only, without hostnames or credentials.
- No public DNS/admin listener; local trusted management only.
- DNS filtering cannot reliably remove ads served from the same hostname as desired content, including many YouTube video ads; client-side encrypted DNS can bypass it.
- Do not make filtering a hard dependency of diagnostics, updater or ordinary routing. Test an explicitly configured recovery path before enabling.

References: https://podkop.net/docs/adguard/ ; https://podkop.net/docs/client-dns/ ; https://openwrt.org/docs/guide-user/services/dns/adguard-home ; https://github.com/AdguardTeam/AdGuardHome ; https://git.openwrt.org/feed/packages/tree/net/adblock-fast/README.md

## Laboratory conformance

Run `python3 lab/adblock/dnsmasq.test.py` with a host `dnsmasq` binary
(e.g. Ubuntu's binary-only `dnsmasq-base` package; `RR_DNSMASQ` can point at
a locally built binary). It starts disposable loopback DNS processes, uses
synthetic names and upstream replies, and does not read or write device DNS
configuration. It exercises the real dnsmasq backend with the
[adblock-fast servers-file rule format](https://github.com/openwrt/packages/blob/master/net/adblock-fast/files/lib/adblock-fast/adblock-fast.uc).
It does not run the adblock-fast service or AdGuard Home.

- A scoped list suppresses an ad domain and its subdomain for A/AAAA over
  UDP and TCP without forwarding them; a more-specific ordinary exception
  resolves. Ordinary, local LAN and synthetic split DNS remain reachable. A
  second modelled segment retains its independent upstream behavior.
- When one synthetic default upstream stops answering, the other segment,
  explicit split route and locally served LAN record remain independent.
- Rollback replaces only the fixture list and signals only the child
  resolver; the pre-filter resolver behavior is restored.
- An allow entry `server=/name/#` selects the normal upstream. In the
  fixture, a more-specific allow entry inside a managed split zone
  overrides that zone's server. Do not treat an allow entry as intrinsically
  routing-neutral. Block and allow lists must both be checked for overlap
  with real split DNS, FakeIP, LAN and reverse zones before trying this backend.

DNS response families are exercised across the same loopback transport; the
suite does **not** prove Routerich IPv6 listener reachability, actual VPN
egress or Podkop compatibility. No package installation, selected candidate
or production configuration.

## Owner-approved pilot, after read-only inventory

1. **Map actual DNS paths.** Record listener address/port/transport, per-segment
   DHCP and IPv6 DNS advertisement, split/FakeIP zones and their resolver,
   normal/bootstrap/fallback paths, and vendor services. Draw both client-to-
   upstream paths; stop on a cycle, unknown redirect, port collision, or
   undocumented public/plain fallback across the VPN/direct boundary. Identify
   the actual dnsmasq instances; two radios need not imply two DNS daemons.
2. **Choose conditionally.** The adblock-fast DNS-only backend is a candidate
   only if it can target the correct dnsmasq instance or instances without
   changing routing. Its documented `force_dns` default is on and can add
   firewall interception; a reviewed pilot must not use that mode. AdGuard
   Home is an alternative if the observed topology safely fits one of
   Podkop's documented chains; use separate DNS sockets, preserve router
   DHCP/RA, and do not install both directions at once. Check any AGH
   bootstrap/fallback independently. Do not use client-level statistics as
   justification to change DHCP, listener bindings or VPN policy.
3. **Prove rollback first.** Archive the existing config locally and record
   the exact revert procedure for the selected service, resolver config and
   any staged differences. Have a wired local management path not reliant on
   the filter. Review the enable/disable plan with the owner before changing
   anything. Avoid installer defaults that perform automatic changes.
4. **Run a short supervised comparison.** On each configured segment, compare
   ordinary and blocked A/AAAA responses over UDP/TCP, LAN resolution and the
   actual direct/tunneled paths before, during and after the pilot. Verify
   IPv6 DNS/RA separately. Run resolver restart, unavailable upstream, failed
   list update, missing SSD and bypass/rollback cases on an isolated bench or
   in an owner-approved window. Record peak and steady RAM, CPU and flash
   writes and bound list/cache/log sizes before leaving it enabled. Stop on
   DNS loss, split path changes, config drift or memory pressure. No raw
   client query logs leave the device.

Candidate decision, installation and live acceptance remain pending.

Hosted [loopback dnsmasq CI](https://github.com/gaz876/RR-lab/actions/runs/49051222135) passed for the laboratory fixture. It does not select an ad-blocking backend or certify any live device topology.

### Static overlap screen (laboratory inputs only)

`node --test lab/adblock/dns-overlap.test.mjs` exercises a pure host-side
review function on synthetic normalized domain lists. It rejects a rule at,
inside, or covering any protected suffix for both block and allow rules.
DNS label boundaries prevent false matches such as `notsplit.test` for
`split.test`. Exact contradictory allow/block entries also refuse. The
result contains counts only. Invalid domains, unsupported rule syntax,
empty protected inventory and oversized inputs refuse rather than pass.

This is not a DNS configuration parser, an installer, or a substitute for
checking real resolver topology. Protected zones are supplied explicitly to
the fixture; the function has no defaults that claim to cover a router.
It does not read router files, handle lists from a live device, modify DNS,
choose a backend, or run network traffic.
