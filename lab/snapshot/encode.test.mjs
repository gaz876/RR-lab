import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {PACKAGE_NAMES,validateInventory} from '../../src/inventory.mjs';
const ucode=process.env.RR_UCODE;
assert.ok(ucode);
const parser=new URL('./encode.uc',import.meta.url);
const metrics={v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:250000,load1_milli:250};
const inventory={v:1,manager:'apk',packages:Object.fromEntries(PACKAGE_NAMES.map(n=>[n,{state:'installed',version:'1'+'x'.repeat(47)}]))};
const services={v:1,services:{podkop:'unknown','sing-box':'running',tailscale:'partial',dnsmasq:'stopped'}};
function run(t,i,s){
 const d=mkdtempSync(join(tmpdir(),'rr-envelope-'));
 try{
   const files=[t,i,s].map((x,n)=>{const p=join(d,String(n));writeFileSync(p,typeof x==='string'?x:JSON.stringify(x));return p;});
   return spawnSync(ucode,[parser.pathname,...files],{encoding:'utf8',timeout:5000});
 }finally{rmSync(d,{recursive:true,force:true});}
}
test('real ucode emits strict v2 envelope including max allowed versions',()=>{
 const r=run(metrics,inventory,services);
 assert.equal(r.status,0,r.stderr);assert.ok(Buffer.byteLength(r.stdout.trim())<=2048);
 const x=JSON.parse(r.stdout);
 assert.deepEqual(x,{v:2,telemetry:metrics,inventory,services});
 assert.ok(validateInventory(x.inventory));
});
test('failed or contaminated optional collectors become null; no raw output',()=>{
 for(const bad of [{...inventory,raw:'SECRET_FIXTURE'},'{','x'.repeat(2049),{...inventory,manager:'unknown'}]){
   const r=run(metrics,bad,{...services,raw:'SECRET_FIXTURE'});
   assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{v:2,telemetry:metrics,inventory:null,services:null});
   assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
 }
});
test('bad mandatory metrics fail closed without output',()=>{
 for(const bad of [{...metrics,raw:'SECRET_FIXTURE'}, {...metrics,mem_available_kib:524289},'{','x'.repeat(1025)]){
   const r=run(bad,inventory,services);
   assert.notEqual(r.status,0);assert.equal(r.stdout,'');
 }
});
