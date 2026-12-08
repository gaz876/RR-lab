include $(TOPDIR)/rules.mk

PKG_NAME:=rr-diagnostics
PKG_VERSION:=0.1.0
PKG_RELEASE:=2

include $(INCLUDE_DIR)/package.mk

define Package/rr-diagnostics
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=Read-only aggregate diagnostics
  DEPENDS:=+curl +ca-bundle
  PKGARCH:=all
endef

define Package/rr-diagnostics/description
 Offline-installable aggregate telemetry client. Disabled by default.
endef

define Build/Prepare
endef

define Build/Configure
endef

define Build/Compile
endef

# Deliberately do not install into /etc/init.d or /etc/rc.d.
# Do not create credentials or enable the service during package installation.
define Package/rr-diagnostics/install
	$(INSTALL_DIR) $(1)/usr/libexec/rr-diagnostics
	$(INSTALL_BIN) ./src/inventory.sh $(1)/usr/libexec/rr-diagnostics/inventory.sh
	$(INSTALL_BIN) ./src/sample.sh $(1)/usr/libexec/rr-diagnostics/sample.sh
	$(INSTALL_BIN) ./src/send.sh $(1)/usr/libexec/rr-diagnostics/send.sh
	$(INSTALL_BIN) ./src/loop.sh $(1)/usr/libexec/rr-diagnostics/loop.sh
	$(INSTALL_DATA) ./src/delay.sh $(1)/usr/libexec/rr-diagnostics/delay.sh
	$(INSTALL_DIR) $(1)/usr/share/rr-diagnostics
	$(INSTALL_DATA) ./openwrt/rr-diagnostics.init $(1)/usr/share/rr-diagnostics/rr-diagnostics.init
endef

$(eval $(call BuildPackage,rr-diagnostics))
