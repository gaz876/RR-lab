# Local lifecycle candidate

Outbound aggregate telemetry only. No remote commands, configuration updates, package installation, or access to router credentials.

- Disabled by default; enable marker and boot symlink are not supplied.
- Explicit local owner enablement required. Removing the marker stops telemetry at the next check; use local service stop for immediate shutdown.
- Dedicated non-root rrdiag account must exist; provisioning and file permissions are pending. No root fallback.
- One synchronous sample and send at a time; no persistence or offline queue. Successful sends wait 60 seconds; temporary errors wait 120, 240, 480, then 900 seconds. Configuration/auth failures wait 900 seconds.
- Sender timeout 12 seconds. Candidate procd stop timeout 20 seconds, core dumps disabled, descriptor limit 64. No routing, DNS, VPN or firewall changes. CPU/memory constraints require measurements on hardware.
- Candidate init script is not an installed package. Actual procd user handling, respawn, signal delivery, permissions and curl compatibility must be verified on each firmware. Removing the marker may cause bounded procd restart attempts, but no further telemetry.
- CI exercises delay policy, prolonged transport failure, recovery, authorization failure, local restart and TERM during sleep on Linux and BusyBox. The loop reaps its sleeping child before exiting. Init parameter tests use a mocked supervisor. Actual procd supervision, termination during a send, and TLS on a router remain unverified.
