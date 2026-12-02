# Local credential provisioning and package acceptance criteria

No credential is generated, collected or published by CI. The owner provisions the diagnostic device key locally and separately in the receiving service. The key authenticates telemetry only and is never a router administrator password.

Proposed filesystem layout (must be verified on device before enabling):
- /etc/rr-diagnostics: root-owned directory, group rrdiag, mode 0750.
- endpoint and token: root-owned regular files, group rrdiag, mode 0640; no symlinks. Parent path must not be writable by the service user. The token must contain exactly one 64-character lowercase hex line.
- enabled: owner-controlled local marker. Absent on initial install.
- /usr/libexec/rr-diagnostics: root-owned scripts, not writable by the service account.
- dedicated non-root rrdiag user/group; no access to router administration or secrets of other services.

The installer must not request or embed production credentials. No automatic enablement, package download, firewall change or remote code execution. Package removal must preserve owner-managed credentials unless the owner explicitly requests removal. Sysupgrade backup behavior must be assessed so that diagnostic credentials are not accidentally shared.

Acceptance on both target firmware families: verify the actual package manager and vendor feed, account/group provisioning, path ownership and permissions, procd user/group and stop behavior, installed curl TLS backend and trust store, clock validity, memory/CPU usage, WAN-loss recovery, independence from Podkop and official remote management. Test package install and uninstall in isolation. No production package release until these checks are complete.

The public lab contains synthetic fixtures only. The candidate init script checks directory/file ownership and exact modes before startup and explicitly selects the dedicated group. Actual provisioning, firmware support for stat and procd group selection, and device state remain unverified.
