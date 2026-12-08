include $(TOPDIR)/rules.mk

PKG_NAME:=rr-diagnostics-v2
PKG_VERSION:=0.1.0
PKG_RELEASE:=2

include $(INCLUDE_DIR)/package.mk

define Package/rr-diagnostics-v2
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Opt-in extended diagnostic snapshot
  DEPENDS:=+curl +ca-bundle +ucode +ucode-mod-fs +ubus
  PKGARCH:=all
endef

define Package/rr-diagnostics-v2/description
  Extended diagnostic client and opt-in lifecycle template. No automatic startup.
endef

define Build/Prepare
endef

define Build/Configure
endef

define Build/Compile
endef

# Preserve lab relative paths so the same reviewed collector can run unchanged.
# No install hooks, active init scripts, credentials, or /etc configuration.
# The service template is non-executable and remains outside /etc/init.d.
define Package/rr-diagnostics-v2/install
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v2/src
	$(INSTALL_BIN) ./src/sample.sh $(1)/usr/libexec/rr-diagnostics-v2/src/sample.sh
	$(INSTALL_BIN) ./src/inventory.sh $(1)/usr/libexec/rr-diagnostics-v2/src/inventory.sh
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v2/lab/services
	$(INSTALL_BIN) ./lab/services/collect.sh $(1)/usr/libexec/rr-diagnostics-v2/lab/services/collect.sh
	$(INSTALL_DATA) ./lab/services/status.uc $(1)/usr/libexec/rr-diagnostics-v2/lab/services/status.uc
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot
	$(INSTALL_BIN) ./lab/snapshot/collect.sh $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/collect.sh
	$(INSTALL_BIN) ./lab/snapshot/send.sh $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/send.sh
	$(INSTALL_DATA) ./lab/snapshot/encode.uc $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/encode.uc
	$(INSTALL_BIN) ./lab/snapshot/loop.sh $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/loop.sh
	$(INSTALL_DATA) ./lab/snapshot/delay.sh $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/delay.sh
	$(INSTALL_DATA) ./lab/snapshot/rr-diagnostics-v2.init $(1)/usr/libexec/rr-diagnostics-v2/lab/snapshot/rr-diagnostics-v2.init
endef

$(eval $(call BuildPackage,rr-diagnostics-v2))
