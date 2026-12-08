# Package candidate

The package recipe is shared by OpenWrt 24.10 (ipk) and 25.12 (apk). Both upstream SDK families have passed laboratory builds and disposable-root install/remove tests on prior commits. This does not establish vendor runtime compatibility. The staging check additionally exercises the exact recipe using a minimal make harness. Release 2 adds the isolated inventory collector; the new build and staging results are pending.

The SDK must use a supported target and matching release; for final validation use the vendor firmware's SDK/feed if available. Stage the recipe at the package root alongside src/ and openwrt/ from the same reviewed commit. The Makefile is kept in packaging/ in this repository. SDK downloads and synthetic dependency fixtures are confined to CI. No device installations or production trust exceptions are authorized.

OpenWrt default package installation can enable init scripts found in /etc/init.d; this candidate instead places a non-executable template in /usr/share/rr-diagnostics. It has no installation hooks, no default enable marker, no account provisioning and no secrets. Activation and deactivation are separate owner-controlled steps, still to be tested. Removal of an activated service needs a verified local stop and removal procedure before package uninstall; do not install the candidate on hardware yet.

References:
- https://openwrt.org/docs/guide-user/additional-software/apk
- https://openwrt.org/ru/doc/devel/packages
- https://github.com/openwrt/openwrt/blob/main/package/base-files/files/lib/functions.sh
