import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync, chmodSync, rmSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { validateInventory } from '../src/inventory.mjs';

const busybox=process.env.RR_TEST_BUSYBOX==='1' ? spawnSync('/bin/sh',['-c','command -v busybox'],{encoding:'utf8'}).stdout.trim() : null;
if(process.env.RR_TEST_BUSYBOX==='1') assert.ok(busybox,'BusyBox required for this CI job');
const script=readFileSync(new URL('../src/inventory.sh',import.meta.url),'utf8');
function run({apk,opkg,timeout=true,fail=false,oversize=false,hang=false}={}) {
  const d=mkdtempSync(join(tmpdir(),'rr-inventory-test-'));
  try {
    // Replace only the fixed command search path in a temporary test copy.
    // No real host package manager or device is used.
    const bin=join(d,'collector.sh');
    writeFileSync(bin,script.replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+d));
    for(const name of ['mktemp','rm','wc','awk','cat']) {
      const result=spawnSync('/bin/sh',['-c','command -v '+name],{encoding:'utf8'});
      assert.equal(result.status,0);
      symlinkSync(busybox || result.stdout.trim(),join(d,name));
    }
    if(timeout) symlinkSync(busybox || '/usr/bin/timeout',join(d,'timeout'));
    for(const [name,fixture] of Object.entries({apk,opkg})) {
      if(fixture===undefined) continue;
      const data=join(d,name+'.txt');
      writeFileSync(data,oversize?'x'.repeat(300000):fixture);
      const check=name==='apk'
        ? '[ "$*" = "--no-network query --fields name,version --installed *" ] || exit 2'
        : '[ "$*" = "list-installed" ] || exit 2';
      writeFileSync(join(d,name),'#!/bin/sh\n'+check+(hang?'\nwhile :; do :; done\n':'')+'\ncat "'+data+'"\nexit '+(fail?1:0)+'\n');
      chmodSync(join(d,name),0o700);
    }
    const result=spawnSync(busybox || '/bin/sh',busybox?['sh',bin]:[bin],{encoding:'utf8',timeout:15000});
    assert.equal(result.status,0,result.stderr);
    const value=JSON.parse(result.stdout);
    assert.equal(validateInventory(value),true);
    assert.ok(result.stdout.length<2048);
    return value;
  } finally { rmSync(d,{recursive:true,force:true}); }
}
const apk='Name: busybox\nVersion: 1.37.0-r1\n\nName: curl\nVersion: 8.12.0-r1\n\nName: unrelated\nVersion: 2.0\n';
const opkg='busybox - 1.36.1-r1\ncurl - 8.12.0-r1\nunrelated - 2.0\n';
function allUnknown(x) {assert.ok(Object.values(x.packages).every(p=>p.state==='unknown'));}
test('apk and opkg list installed packages; emit only allowlisted metadata',()=>{
  for(const [manager,fixture] of Object.entries({apk,opkg})) {
    const x=run({[manager]:fixture});
    assert.equal(x.manager,manager);
    assert.deepEqual(x.packages.curl,{state:'installed',version:'8.12.0-r1'});
    assert.deepEqual(x.packages.podkop,{state:'absent'});
    assert.equal(Object.hasOwn(x.packages,'unrelated'),false);
  }
});
test('unknown or ambiguous managers never assert package state',()=>{
  for(const [options,manager] of [[{},'unknown'],[{apk,opkg},'ambiguous']]) {
    const x=run(options);assert.equal(x.manager,manager);allUnknown(x);
  }
});
test('failed, missing timeout, oversized or empty listing is unknown',()=>{
  for(const options of [{apk,fail:true},{opkg,timeout:false},{apk,oversize:true},{apk:''},{opkg:'curl - 1.0\n'}]) allUnknown(run(options));
});
test('malformed, incomplete or duplicate listing is unknown',()=>{
  for(const options of [{apk:apk+'Name: procd\n'},{apk:apk+'unexpected\n'},{opkg:opkg+'curl - 2.0\n'},{opkg:opkg+'bad line\n'}]) allUnknown(run(options));
});
test('invalid version is unknown and never echoed',()=>{
  const x=run({opkg:opkg+'podkop - 1.2/SECRET_FIXTURE\n'});
  assert.deepEqual(x.packages.podkop,{state:'unknown'});
  assert.deepEqual(x.packages.curl,{state:'installed',version:'8.12.0-r1'});
  assert.equal(JSON.stringify(x).includes('SECRET_FIXTURE'),false);
});

test('unresponsive package manager is bounded and returns unknown',()=>{
  const start=Date.now();allUnknown(run({apk,hang:true}));assert.ok(Date.now()-start<14000);
});
