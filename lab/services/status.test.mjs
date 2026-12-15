import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,writeFileSync,readFileSync,copyFileSync,symlinkSync,chmodSync,rmSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const ucode=process.env.RR_UCODE;
assert.ok(ucode,'RR_UCODE must point to a real pinned ucode interpreter');
const parser=new URL('./status.uc',import.meta.url);
const collect=new URL('./collect.sh',import.meta.url);
function parse(name,input) {
  const r=spawnSync(ucode,[parser.pathname,name],{input,encoding:'utf8',timeout:3000});
  assert.equal(r.status,0,r.stderr); return r.stdout.trim();
}
const reply=instances=>JSON.stringify({dnsmasq:{instances}});
test('actual ucode parser classifies finite procd states',()=>{
  for(const [input,expected] of [
    ['{}','not_registered'],['{"dnsmasq":{}}','no_instances'],
    [reply({}),'no_instances'],[reply({a:{running:true}}),'running'],
    [reply({a:{running:false}}),'stopped'],
    [reply({a:{running:true},b:{running:false}}),'partial'],
    [reply({a:{running:1}}),'invalid_reply'],[reply({a:{}}),'invalid_reply'],
    ['{"dnsmasq":{"instances":[]}}','invalid_reply'],['{','invalid_reply'],
    [reply(Object.fromEntries(Array.from({length:33},(_,i)=>[i,{running:true}]))),'invalid_reply']
  ]) assert.equal(parse('dnsmasq',input),expected,input);
  assert.equal(parse('unexpected','{}'),'invalid_reply');
});
test('collector emits only fixed names and enumerated states; failed queries are unknown',()=>{
  const dir=mkdtempSync(join(tmpdir(),'rr-services-fixture-'));
  try {
    const script=readFileSync(collect,'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+dir);
    writeFileSync(join(dir,'collect.sh'),script);
    copyFileSync(parser,join(dir,'status.uc'));
    for(const cmd of ['dirname','mktemp','rm','wc','timeout']) {
      const r=spawnSync('/bin/sh',['-c','command -v '+cmd],{encoding:'utf8'});
      assert.equal(r.status,0);symlinkSync(r.stdout.trim(),join(dir,cmd));
    }
    symlinkSync(ucode,join(dir,'ucode'));
    const mock=join(dir,'ubus');
    writeFileSync(mock,'#!/bin/sh\n[ "$#" -eq 5 ] && [ "$1 $2 $3 $4" = "-t 1 call service" ] && exit 99\n'+
      '[ "$#" -eq 6 ] && [ "$1 $2 $3 $4 $5" = "-t 1 call service list" ] || exit 2\n'+
      'case "$6" in\n'+
      '\'{"name":"dnsmasq"}\') printf \'%s\\n\' \'{"dnsmasq":{"instances":{"SECRET_FIXTURE":{"running":true,"command":["SECRET_FIXTURE"],"env":{"TOKEN":"SECRET_FIXTURE"}}}}}\' ;;\n'+
      '\'{"name":"podkop"}\') printf \'%s\\n\' \'{}\' ;;\n'+
      '\'{"name":"sing-box"}\') printf \'%s\\n\' \'{"sing-box":{"instances":{"x":{"running":true}}}}\' ; exit 1 ;;\n'+
      '\'{"name":"tailscale"}\') printf \'%s\\n\' \'{\' ;;\n\'{"name":"zeroblock"}\') exit 6 ;;\n\'{"name":"zapret2"}\') printf \'%s\\n\' \'{}\' ;;\n*) exit 2;;\nesac\n');
    chmodSync(mock,0o700);
    const r=spawnSync('/bin/sh',[join(dir,'collect.sh')],{encoding:'utf8',timeout:20000});
    assert.equal(r.status,0,r.stderr);
    assert.deepEqual(JSON.parse(r.stdout),{v:2,services:{podkop:'not_registered','sing-box':'unknown',tailscale:'invalid_reply',dnsmasq:'running',zeroblock:'denied',zapret2:'not_registered',xray:'unknown'}});
    assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
  } finally {rmSync(dir,{recursive:true,force:true});}
});
