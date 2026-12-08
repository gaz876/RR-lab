# Package candidate

The package recipe is shared by OpenWrt 24.10 (ipk) and 25.12 (apk). Both upstream SDK families have passed laboratory builds and disposable-root install/remove tests on prior commits. This does not establish vendor runtime compatibility. The staging check additionally exercises the exact recipe using a minimal make harness. Release 2 adds the isolated inventory collector; the new build and staging results are pending.

The SDK must use a supported target and matching release; for final validation use the vendor firmware's SDK/feed if available. Stage the recipe at the package root alongside src/ and openwrt/ from the same reviewed commit. The Makefile is kept in packaging/ in this repository. SDK downloads and synthetic dependency fixtures are confined to CI. No device installations or production trust exceptions are authorized.

OpenWrt default package installation can enable init scripts found in /etc/init.d; this candidate instead places a non-executable template in /usr/share/rr-diagnostics. It has no installation hooks, no default enable marker, no account provisioning and no secrets. Activation and deactivation are separate owner-controlled steps, still to be tested. Removal of an activated service needs a verified local stop and removal procedure before package uninstall; do not install the candidate on hardware yet.

References:
- https://openwrt.org/docs/guide-user/additional-software/apk
- https://openwrt.org/ru/doc/devel/packages
- https://github.com/openwrt/openwrt/blob/main/package/base-files/files/lib/functions.sh

## SDK download reliability

Run 48073018970: IPK job 147500584724 passed including install/remove; APK job 147500585174 failed before compilation, downloading 166723584 and 243269632 of 252756332 bytes before separate 900 s timeouts. CI now uses three bounded 600 s resume attempts on the same HTTPS object and checks the pinned SHA-256 before extraction; an ignored range or completed corrupt archive is discarded. No checksum bypass, no alternate unverified SDK. New run pending. Vendor runtime remains unverified.

## Current verified checkpoint (2026-12-08)

Both v2 0.1.0-1 SDK packages passed build and disposable-root installation/removal (48081990905). The latest lifecycle code is not yet packaged. See [development checkpoint](development-log.md) for precise artifact links and remaining work.

## v2 revision 0.1.0-2 staging candidate

The loop, pure delay policy and non-executable procd template are included in the exact recipe after lifecycle run 48092745639 passed both pinned interpreters. Ten files, all under /usr/libexec/rr-diagnostics-v2; the template is lab/snapshot/rr-diagnostics-v2.init (0644), never installed in /etc/init.d. No hooks, user creation, credentials or activation markers. Old 0.1.0-1 binaries do not include these files. Stage/parser CI before updating SDK installation assertions and rebuilding. Do not install on actual hardware; timeout, non-root privileges, procd behavior and dependencies still require vendor acceptance.

Staging/parser run 48097627660 passed on both upstream families. SDK workflow now checks all ten installed paths and modes, shell syntax and no active init/config; verifies removal leaves owner fixture intact; uploads only after successful disposable-root install/remove. Pinned upstream SDK hashes and synthetic dependency policy unchanged. New revision SDK run pending; no installation on a real device.
