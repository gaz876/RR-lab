# First hardware pilot (local only)

Use the verified inert r4 SDK package from run [48596136622](https://github.com/gaz876/RR-lab/actions/runs/48596136622). IPK 3.12.4: artifact 16430150633; APK 4.6.4: artifact 16428473128. Expiry 2026-12-17. These are upstream SDK lab artifacts, not signed production releases or confirmed vendor ABI matches. Keep the vendor recovery procedure and wired local access available. Check actual device firmware/version/arch, dependencies and package trust before manual installation. Do not bypass APK signature checks or force dependencies. If package acceptance is not possible with normal vendor mechanisms, stop; no install yet.

Scope: first sample only. No Cloudflare, updater, autostart, RPC changes, Podkop, VPN, DNS, firewall, UCI, network or stock LuCI modifications. Use local console as root and a reviewed dedicated rrdiag account with nonzero UID/GID, no login and no administrative groups. The pilot does not create accounts. Existing configuration must already be local-only and free of legacy markers; it will never overwrite a cloud-enabled or unknown configuration.

After owner-approved package installation, copy the reviewed lab/pilot/local-pilot.sh locally. Run in order:

    sh local-pilot.sh --check
    sh local-pilot.sh --prepare-local
    sh local-pilot.sh --sample

First command read-only, second creates only absent /etc/rr-diagnostics (local=1, cloud=0) and private /tmp/rr-diagnostics-view; third uses actual packaged privilege-dropped local collector and produces /tmp/rr-diagnostics-view/snapshot.json. A partial initial preparation is deliberately not auto-repaired. Do not send raw system logs, credentials or backups. Review the sanitized snapshot locally. A sample is not a claim that active DNS/Internet/client VPN probes are implemented (currently not_tested). Existing registered RR services, gate, unsafe files and cloud-on state refuse. No package signature verification in this helper; owner acceptance is an external prerequisite.

After first successful hardware sample, activate only four read-only LuCI files (RPC, ACL, menu and JS) through a separately reviewed local procedure, test status/history, and add boot cache recreation and scheduler. Then validate cloud delivery and separate signed updater. Do not make any of those prerequisites for the initial local sample. Ads remain a separate later stage. Host fixtures use synthetic managers/ubus and fake collector; they do not prove vendor compatibility or real data collection.
