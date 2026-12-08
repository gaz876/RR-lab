import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync,copyFileSync,symlinkSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {PACKAGE_NAMES} from '../../src/inventory.mjs';
const ucode=process.env.RR_UCODE;
assert.ok(ucode);
const metrics={v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:250000,load1_milli:250};
const inventory={v:1,manager:'unknown',packages:Object.fromEntries(PACKAGE_NAMES.map(n=>[n,{state:'unknown'}]))};
const services={v:1,services:{podkop:'unknown','sing-box':'running',tailscale:'partial',dnsmasq:'stopped'}};
test('real shell envelope collector and pinned ucode with synthetic child collectors',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-collect-v2-'));
 try{
   for(const p of ['bin','src','lab','lab/services','lab/snapshot'])mkdirSync(join(d,p));
   symlinkSync(ucode,join(d,'bin/ucode'));
   const script=readFileSync(new URL('./collect.sh',import.meta.url),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+join(d,'bin')+':/usr/sbin:/usr/bin:/sbin:/bin');
   writeFileSync(join(d,'lab/snapshot/collect.sh'),script);
   copyFileSync(new URL('./encode.uc',import.meta.url),join(d,'lab/snapshot/encode.uc'));
   const files=['src/sample.sh','src/inventory.sh','lab/services/collect.sh'];
   for(const [n,p] of files.entries())writeFileSync(join(d,p),"printf '%s\\n' '"+JSON.stringify([metrics,inventory,services][n])+"'\n");
   const run=()=>spawnSync('/bin/sh',[join(d,'lab/snapshot/collect.sh')],{encoding:'utf8',timeout:45000});
   let r=run();assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{v:2,telemetry:metrics,inventory,services});
   writeFileSync(join(d,files[1]),"printf '%s\\n' 'SECRET_FIXTURE'\nexit 1\n");
   writeFileSync(join(d,files[2]),"printf '%s\\n' '{\"raw\":\"SECRET_FIXTURE\"}'\n");
   r=run();assert.equal(r.status,0,r.stderr);assert.deepEqual(JSON.parse(r.stdout),{v:2,telemetry:metrics,inventory:null,services:null});
   assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   writeFileSync(join(d,files[0]),"exit 1\n");r=run();assert.equal(r.status,3);assert.equal(r.stdout,'');
 }finally{rmSync(d,{recursive:true,force:true});}
});
