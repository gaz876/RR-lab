import test from 'node:test';
import assert from 'node:assert/strict';
import {checkDnsOverlap} from './dns-overlap.mjs';

const protectedZones = ['vpn.split.test', 'home.arpa', 'in-addr.arpa', 'ip6.arpa', 'lan'];

test('rejects reviewed split/FakeIP, LAN and reverse lookup intersections in both directions', () => {
  const block = ['split.test', 'pc.home.arpa', '192.in-addr.arpa', 'printer.lan', 'other.test'];
  const allow = ['cdn.vpn.split.test', 'VPN.SPLIT.TEST.', 'vpn.split.test', 'a.ip6.arpa'];
  assert.deepEqual(checkDnsOverlap({protectedZones, block, allow}), {
    ok:false, protectedZoneCount:5, blockOverlap:4, allowOverlap:3, exactContradictions:0
  });
});

test('enforces domain boundaries and returns no domain names', () => {
  assert.deepEqual(checkDnsOverlap({protectedZones, block:['notsplit.test','xn--example.test'],
    allow:['vpn.split.test.other.test','not-home.arpa']}), {
    ok:true, protectedZoneCount:5, blockOverlap:0, allowOverlap:0, exactContradictions:0
  });
  const result = checkDnsOverlap({protectedZones, allow:['x.test'], block:['X.TEST.']});
  assert.equal(result.exactContradictions,1);
  assert.equal(result.ok,false);
  assert(!JSON.stringify(result).includes('x.test'));
});

test('fails closed on absent zones, unsupported syntax and oversized inputs', () => {
  for (const domain of ['*.ads.test','a..test','-x.test','x.test-','::1','127.0.0.1',
      '/ads.test/#','a.test\n',' ads.test','é.test','x'.repeat(64)+'.test','test',undefined]) {
    assert.throws(() => checkDnsOverlap({protectedZones, block:[domain], allow:[]}), /^Error: invalid_domain$/);
  }
  for(const input of [{protectedZones:[],block:[],allow:[]}, {protectedZones,block:[]},
    {protectedZones,block:[],allow:[],upstream:'irrelevant'}, {protectedZones,block:new Array(100001),allow:[]}])
    assert.throws(() => checkDnsOverlap(input), /^Error: invalid_fixture$/);
});

test('bounded large synthetic list counts each normalized rule once', () => {
  const block = Array.from({length:20000},(_,i) => `h${i}.ads.test`);
  block.push('r.vpn.split.test','R.VPN.SPLIT.TEST.');
  const result=checkDnsOverlap({protectedZones:[...protectedZones,'split.test'],allow:[],block});
  assert.equal(result.blockOverlap,1);
  assert.equal(result.allowOverlap,0);
});
