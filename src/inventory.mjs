// Offline, opt-in inventory contract. Not connected to the telemetry endpoint.
export const PACKAGE_NAMES = Object.freeze([
  'apk-tools','opkg','busybox','curl','procd','podkop','luci-app-podkop',
  'sing-box','tailscale','dnsmasq','dnsmasq-full','firewall4'
]);
export const R6_PACKAGE_NAMES=Object.freeze([...PACKAGE_NAMES,...['apk-mbedtls','zeroblock','zapret2','sing-box-rr','xray-core','tailscale-lite']]);
const MANAGERS = new Set(['apk','opkg','unknown','ambiguous']);
const VERSION = /^[0-9][0-9A-Za-z.+~_-]{0,47}(?![\s\S])/;
const exact = (obj,keys) => obj !== null && typeof obj === 'object' &&
  !Array.isArray(obj) && Object.getPrototypeOf(obj) === Object.prototype &&
  Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj,k));

export function classifyManager(apkPresent,opkgPresent) {
  if(typeof apkPresent !== 'boolean' || typeof opkgPresent !== 'boolean') return 'unknown';
  return apkPresent ? (opkgPresent ? 'ambiguous' : 'apk') : (opkgPresent ? 'opkg' : 'unknown');
}

export function validateInventory(value) {
  if(!exact(value,['v','manager','packages']) || (value.v !== 1 && value.v !== 2) ||
      !MANAGERS.has(value.manager)) return false;
  const names=value.v===1?PACKAGE_NAMES:R6_PACKAGE_NAMES;
  if(!exact(value.packages,names)) return false;
  return names.every(name => {
    const item = value.packages[name];
    if(!item || typeof item !== 'object') return false;
    if(item.state === 'installed') {
      return (value.manager === 'apk' || value.manager === 'opkg') &&
        ((value.v===2&&exact(item,['state'])) ||
         (exact(item,['state','version']) && typeof item.version === 'string' &&
          item.version.length <= (value.v===2?18:48) && VERSION.test(item.version)));
    }
    if(item.state === 'absent') return (value.manager === 'apk' || value.manager === 'opkg') && exact(item,['state']);
    return item.state === 'unknown' && exact(item,['state']);
  });
}
