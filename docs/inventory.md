# Offline package inventory collector candidate

RR-01/02: independent read-only shell candidate, included in laboratory package release 2, not wired to the sender. Fixed local PATH, fixed read-only manager commands, no arguments accepted, no network operations or configuration changes. Uses a private temporary directory, bounded command duration (5 seconds) and bounded listing (128 KiB accepted maximum; shell file-size limit also applied). Missing timeout, failed query, malformed/empty listing, duplicate names, or missing busybox metadata yields unknown rather than false absence claims. Non-allowlisted packages never enter output. Unsupported versions are unknown.

Tests use fake managers and synthetic package metadata, never actual installed software. Query format references: https://github.com/ansible-collections/community.openwrt/blob/2f568ae3032e30fa8b9535ea7b0fc637babdf4ac/plugins/modules/package_facts.uc and https://openwrt.org/docs/guide-user/additional-software/apk . Independently implemented shell collector; no upstream code copied.

Initial synthetic CI 48070668606 passed. Additional BusyBox shell, applet, timeout and package staging tests are now required; results pending. Pending: vendor command output compatibility, package database read permissions under rrdiag, actual device resource measurement, explicit schema integration. Not a production release.
