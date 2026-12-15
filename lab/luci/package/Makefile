include $(TOPDIR)/rules.mk

PKG_NAME:=rr-diagnostics-v3
PKG_VERSION:=0.1.0
PKG_RELEASE:=8
PKG_BUILD_DIR:=$(BUILD_DIR)/$(PKG_NAME)-$(PKG_VERSION)

include $(INCLUDE_DIR)/package.mk

define Package/rr-diagnostics-v3
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Inert local and cloud diagnostics v3 candidate
  DEPENDS:=+libc +curl +libcurl +ca-bundle +ucode +ucode-mod-fs +ucode-mod-resolv +ubus +usign +coreutils-stat +coreutils-timeout +coreutils-od
endef

define Package/rr-diagnostics-v3/description
  Architecture-specific native helpers, inactive diagnostics and signed update staging.
  No native package installer or service activation.
  No automatic activation, account creation or configuration.
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
	$(CP) ./lab/services/rr-process-observe.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/pilot/rr-vendor-parent.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/luci/drop-privileges.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-fetch.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-protect.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-state-sync.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-update-drop.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-update-boot.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-update-policy.c $(PKG_BUILD_DIR)/
	$(CP) ./lab/update/rr-time-fetch.c $(PKG_BUILD_DIR)/
endef

define Build/Configure
endef

define Build/Compile
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-process-observe.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-process-observe
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-vendor-parent.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-vendor-parent
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/drop-privileges.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/drop-privileges
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-fetch.c $(TARGET_LDFLAGS) -lcurl -o $(PKG_BUILD_DIR)/rr-fetch
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-protect.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-protect
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-state-sync.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-state-sync
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-update-drop.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-update-drop
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-update-boot.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-update-boot
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-update-policy.c $(TARGET_LDFLAGS) -o $(PKG_BUILD_DIR)/rr-update-policy
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_CPPFLAGS) -std=c11 -Wall -Wextra -Werror $(PKG_BUILD_DIR)/rr-time-fetch.c $(TARGET_LDFLAGS) -lcurl -o $(PKG_BUILD_DIR)/rr-time-fetch
endef

# LuCI/rpcd/init templates stay under libexec until owner approval.
# The passive vendor-parent check has a fixed bare-system path for pilot wrappers.
define Package/rr-diagnostics-v3/install
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/services
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-process-observe $(1)/usr/libexec/rr-diagnostics-v3/lab/services/rr-process-observe
	$(INSTALL_DIR) $(1)/usr/sbin
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-vendor-parent $(1)/usr/sbin/rr-vendor-parent
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/src
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/services
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/network
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/luci
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/update
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/ucode
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/acl.d
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/luci/menu.d
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/www/luci-static/resources/view/status
	$(INSTALL_DATA) ./src/sample.sh $(1)/usr/libexec/rr-diagnostics-v3/src/sample.sh
	$(INSTALL_DATA) ./src/inventory.sh $(1)/usr/libexec/rr-diagnostics-v3/src/inventory.sh
	$(INSTALL_DATA) ./lab/services/collect.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/services/collect.sh
	$(INSTALL_DATA) ./lab/services/status.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/services/status.uc
	$(INSTALL_DATA) ./lab/snapshot/collect.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot/collect.sh
	$(INSTALL_DATA) ./lab/snapshot/encode.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot/encode.uc
	$(INSTALL_DATA) ./lab/network/collect.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/network/collect.sh
	$(INSTALL_DATA) ./lab/network/status.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/network/status.uc
	$(INSTALL_DATA) ./lab/network/listeners.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/network/listeners.sh
	$(INSTALL_DATA) ./lab/network/probe.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/network/probe.sh
	$(INSTALL_DATA) ./lab/network/dns.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/network/dns.uc
	$(INSTALL_DATA) ./lab/snapshot-v3/collect.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3/collect.sh
	$(INSTALL_DATA) ./lab/snapshot-v3/encode.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3/encode.uc
	$(INSTALL_DATA) ./lab/snapshot-v3/send-snapshot.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/snapshot-v3/send-snapshot.sh
	$(INSTALL_DATA) ./lab/luci/cache-policy.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/cache-policy.sh
	$(INSTALL_DATA) ./lab/luci/collect-unprivileged.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/collect-unprivileged.sh
	$(INSTALL_DATA) ./lab/luci/publish.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/publish.sh
	$(INSTALL_DATA) ./lab/luci/publish.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/publish.uc
	$(INSTALL_DATA) ./lab/luci/unified-tick.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/unified-tick.sh
	$(INSTALL_DATA) ./lab/luci/unified-loop.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/unified-loop.sh
	$(INSTALL_DATA) ./lab/luci/rr-diagnostics-v3.init $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/rr-diagnostics-v3.init
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics.control $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics.control
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics.cloud $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/ucode/rr.diagnostics.cloud
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json
	$(INSTALL_DATA) ./lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics.json
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics-control.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics-control.json
	$(INSTALL_DATA) ./lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics-control.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics-control.json
	$(INSTALL_DATA) ./lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics-cloud.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/rpcd/acl.d/luci-app-rr-diagnostics-cloud.json
	$(INSTALL_DATA) ./lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics-cloud.json $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/usr/share/luci/menu.d/luci-app-rr-diagnostics-cloud.json
	$(INSTALL_DATA) ./lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics.js $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics.js
	$(INSTALL_DATA) ./lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics-control.js $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics-control.js
	$(INSTALL_DATA) ./lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics-cloud.js $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/root/www/luci-static/resources/view/status/rr-diagnostics-cloud.js
	$(INSTALL_DATA) ./lab/luci/history-append.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/history-append.sh
	$(INSTALL_DATA) ./lab/luci/history-append.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/history-append.uc
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-fetch $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-fetch
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/drop-privileges $(1)/usr/libexec/rr-diagnostics-v3/lab/luci/drop-privileges
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/rpcd/ucode
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/rpcd/acl.d
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/luci/menu.d
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/www/luci-static/resources/view/status
	$(INSTALL_DATA) ./lab/update/acquire.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/acquire.sh
	$(INSTALL_DATA) ./lab/update/protect.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/protect.sh
	$(INSTALL_DATA) ./lab/update/recover.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/recover.sh
	$(INSTALL_DATA) ./lab/update/verify-manifest.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/verify-manifest.sh
	$(INSTALL_DATA) ./lab/update/manifest.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/update/manifest.uc
	$(INSTALL_DATA) ./lab/update/discover.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/update/discover.uc
	$(INSTALL_DATA) ./lab/update/facts-board.uc $(1)/usr/libexec/rr-diagnostics-v3/lab/update/facts-board.uc
	$(INSTALL_DATA) ./lab/update/update-loop.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/update-loop.sh
	$(INSTALL_DATA) ./lab/update/update-tick.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/update-tick.sh
	$(INSTALL_DATA) ./lab/update/rr-update.init $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-update.init
	$(INSTALL_DATA) ./lab/update/rr-time-anchor.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-time-anchor.sh
	$(INSTALL_DATA) ./lab/update/rr-time-refresh.sh $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-time-refresh.sh
	$(INSTALL_DATA) ./lab/update/luci/root/usr/share/rpcd/ucode/rr.update.control $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/rpcd/ucode/rr.update.control
	$(INSTALL_DATA) ./lab/update/luci/root/usr/share/rpcd/acl.d/luci-app-rr-update-control.json $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/rpcd/acl.d/luci-app-rr-update-control.json
	$(INSTALL_DATA) ./lab/update/luci/root/usr/share/luci/menu.d/luci-app-rr-update-control.json $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/usr/share/luci/menu.d/luci-app-rr-update-control.json
	$(INSTALL_DATA) ./lab/update/luci/root/www/luci-static/resources/view/status/rr-update-control.js $(1)/usr/libexec/rr-diagnostics-v3/lab/update/luci/root/www/luci-static/resources/view/status/rr-update-control.js
	$(INSTALL_BIN) ./lab/update/rr-update-facts $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-update-facts
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-protect $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-protect
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-state-sync $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-state-sync
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-update-drop $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-update-drop
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-update-boot $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-update-boot
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-update-policy $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-update-policy
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/rr-time-fetch $(1)/usr/libexec/rr-diagnostics-v3/lab/update/rr-time-fetch
endef

$(eval $(call BuildPackage,rr-diagnostics-v3))
