import test from 'node:test';
import assert from 'node:assert/strict';
import { PACKAGE_NAMES, classifyManager, validateInventory } from '../src/inventory.mjs';
function fixture(manager='apk') {
  return {v:1,manager,packages:Object.fromEntries(PACKAGE_NAMES.map(n=>[n,{state:'unknown'}]))};
}
test('manager classification fails closed on uncertain or ambiguous input',()=>{
  assert.equal(classifyManager(true,false),'apk');
  assert.equal(classifyManager(false,true),'opkg');
  assert.equal(classifyManager(true,true),'ambiguous');
  assert.equal(classifyManager(false,false),'unknown');
  assert.equal(classifyManager(true,undefined),'unknown');
});
test('both supported managers and explicit package states',()=>{
  for(const manager of ['apk','opkg']) {
    const x=fixture(manager);
    x.packages['sing-box']={state:'installed',version:'1.12.0-r1'};
    x.packages.podkop={state:'absent'};
    assert.equal(validateInventory(x),true);
  }
  for(const manager of ['unknown','ambiguous']) {
    const x=fixture(manager);
    assert.equal(validateInventory(x),true);
    x.packages.curl={state:'absent'};
    assert.equal(validateInventory(x),false);
  }
});
test('strict schema rejects unlisted fields, names and incomplete snapshots',()=>{
  for(const mutate of [
    x=>x.token='synthetic',
    x=>x.packages.extra={state:'unknown'},
    x=>delete x.packages.curl,
    x=>x.packages.curl={state:'unknown',log:'synthetic'},
    x=>x.packages.curl={state:'absent',version:'1'},
    x=>x.packages.curl={state:'installed'},
    x=>x.packages.curl={state:'error'},
    x=>x.manager='shell',
    x=>x.v=2
  ]) {const x=fixture();mutate(x);assert.equal(validateInventory(x),false);}
});
test('version field rejects URLs, separators, controls, excess size and nonstrings',()=>{
  for(const version of ['https://example.invalid','1.2/secret','1.2:abc','1.2\n','1.2 token','1'+ 'a'.repeat(48),123,null,'']) {
    const x=fixture();
    x.packages.curl={state:'installed',version};
    assert.equal(validateInventory(x),false);
  }
  const x=fixture();
  x.packages.curl={state:'installed',version:'2026.01+git~rc1-r2'};
  assert.equal(validateInventory(x),true);
});
test('malformed inputs do not become accepted data',()=>{
  for(const x of [null,undefined,[],{},'{}',0]) assert.equal(validateInventory(x),false);
  const x=fixture('unknown');x.packages.curl={state:'installed',version:'1.0'};
  assert.equal(validateInventory(x),false);
});
