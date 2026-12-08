# Local lifecycle candidate

Outbound aggregate telemetry only. No remote commands, configuration updates, package installation, or access to router credentials.

- Disabled by default; enable marker and boot symlink are not supplied.
- Explicit local owner enablement required. Removing the marker stops telemetry at the next check; use local service stop to interrupt idle sleep; a synchronous send in progress may finish before exit.
- Dedicated non-root rrdiag account must exist; provisioning and file permissions are pending. No root fallback.
- One synchronous sample and send at a time; no persistence or offline queue. Successful sends wait 60 seconds; temporary errors wait 120, 240, 480, then 900 seconds. Configuration/auth failures wait 900 seconds.
- Sender timeout 12 seconds. Candidate procd stop timeout 20 seconds, core dumps disabled, descriptor limit 64. No routing, DNS, VPN or firewall changes. CPU/memory constraints require measurements on hardware.
- Candidate init script is not an installed package. Actual procd user handling, respawn, signal delivery, permissions and curl compatibility must be verified on each firmware. Removing the marker may cause bounded procd restart attempts, but no further telemetry.
- CI exercises delay policy, prolonged transport failure, recovery, authorization failure, local restart and TERM during sleep on Linux and BusyBox. The loop reaps its sleeping child before exiting. Init parameter tests use a mocked supervisor. A separate synthetic bounded-send test checks TERM during an in-flight send and prevents a subsequent send or delay. Actual procd supervision, real HTTPS transfer shutdown, and TLS on a router remain unverified.

- The loopback HTTPS integration test uses real host curl and a temporary certificate, synthetic credentials, no external traffic, and verifies trust, hostname, redirects, authorization, rate limiting and the transfer timeout. This does not establish vendor curl/procd compatibility or production Worker readiness.

## V2 checkpoint (2026-12-08)

Separate v2 lifecycle candidate 53c5494 uses non-root procd template and bounded backoff. Its latest CI is not fully confirmed and it is not included in 0.1.0-1. See [development checkpoint](development-log.md). No runtime activation.
