// Host-only guard for synthetic DNS-filter policy fixtures. No I/O.
const MAX_RULES = 100000;
const MAX_ZONES = 128;
const KEYS = ['protectedZones', 'block', 'allow'];

function normalized(value, allowSingle) {
  if (typeof value !== 'string' || value.length > 254 || /[^A-Za-z0-9.-]/.test(value))
    throw new Error('invalid_domain');
  const name = value.toLowerCase().replace(/\.$/, '');
  const labels = name.split('.');
  if (name.length > 253 || (!allowSingle && labels.length < 2) ||
      /^\d+(?:\.\d+)*$/.test(name) ||
      labels.some(label => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label)))
    throw new Error('invalid_domain');
  return name;
}

function suffixes(name, visit) {
  for (let part = name; ; ) {
    if (visit(part)) return true;
    const dot = part.indexOf('.');
    if (dot === -1) return false;
    part = part.slice(dot + 1);
  }
}

// adblock-fast dnsmasq rules match domain boundaries, not string suffixes.
// Both a rule inside a protected zone and a rule covering that zone are unsafe.
// An "allow" rule may reroute a subdomain to a default upstream.
export function checkDnsOverlap(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input) ||
      Object.keys(input).length !== KEYS.length || !KEYS.every(k => Object.hasOwn(input, k)) ||
      !KEYS.every(k => Array.isArray(input[k])) ||
      input.protectedZones.length < 1 || input.protectedZones.length > MAX_ZONES ||
      input.block.length + input.allow.length > MAX_RULES)
    throw new Error('invalid_fixture');
  const normalizeList = (values, single) => new Set(Array.from(values, v => normalized(v, single)));
  const zones = normalizeList(input.protectedZones, true);
  const allow = normalizeList(input.allow, false);
  const block = normalizeList(input.block, false);
  const covered = new Set();
  for (const zone of zones) suffixes(zone, part => { covered.add(part); return false; });
  const conflicts = rules => {
    let count = 0;
    for (const rule of rules)
      if (covered.has(rule) || suffixes(rule, part => zones.has(part))) ++count;
    return count;
  };
  const blockOverlap = conflicts(block), allowOverlap = conflicts(allow);
  let exactContradictions = 0;
  for (const rule of allow) if (block.has(rule)) ++exactContradictions;
  return {ok: blockOverlap + allowOverlap + exactContradictions === 0,
    protectedZoneCount: zones.size, blockOverlap, allowOverlap, exactContradictions};
}
