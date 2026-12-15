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
test('r7 collector publishes bounded comm evidence, never makes procd calls',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr7-service-'));
 try{
   writeFileSync(join(d,'collect.sh'),readFileSync(collect,'utf8'));
   const binary=join(d,'rr-process-observe');
   const run=()=>spawnSync('/bin/sh',[join(d,'collect.sh')],{encoding:'utf8',timeout:4500});
   for(const [reply,result] of [['31',31],['32',0],['9',9],['080',0],['31 SECRET_FIXTURE',0]]){
     writeFileSync(binary,'#!/bin/sh\nprintf "%s\\n" "'+reply+'"\n',{mode:0o700});
     const r=run();assert.equal(r.status,0,r.stderr);
     const x=JSON.parse(r.stdout);
     assert.equal(x.v,3);assert.equal(x.observed,result);
     assert.equal(Object.keys(x.services).length,7);
     assert.ok(Object.values(x.services).every(s=>s==='unknown'));
     assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   }
 }finally{rmSync(d,{recursive:true,force:true});}
});
