import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync,copyFileSync,symlinkSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {summarize} from '../cloud/report.mjs';
import {PACKAGE_NAMES} from '../../src/inventory.mjs';
const ucode=process.env.RR_UCODE;
assert.ok(ucode);
const base={v:2,telemetry:{v:1,uptime_s:4294967295,mem_total_kib:16777216,mem_available_kib:16777216,load1_milli:1000000},
 inventory:{v:1,manager:'opkg',packages:Object.fromEntries(PACKAGE_NAMES.map(n=>[n,{state:'installed',version:'1'+'x'.repeat(47)}]))},
 services:{v:1,services:{podkop:'not_registered','sing-box':'not_registered',tailscale:'not_registered',dnsmasq:'not_registered'}}};
const passive={v:1,wan:'unavailable',wan6:'unavailable',tailscale_backend:'needs_approval',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'};
const probe={v:1,dns_a:'resolved',https:'tls_failure'};
const listeners={v:1,dns_listener:'not_observed',proxy_listener:'not_observed'};
test('manual v3 collector revalidates v2 and passive inputs, keeps passive default and admits only consented, validated active states',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-v3-'));
 try{
   for(const p of ['bin','lab','lab/snapshot','lab/network','lab/luci','lab/snapshot-v3'])mkdirSync(join(d,p));
   symlinkSync(ucode,join(d,'bin/ucode'));
   const dir=join(d,'lab/snapshot-v3');
   writeFileSync(join(dir,'collect.sh'),readFileSync(new URL('./collect.sh',import.meta.url),'utf8').replace('PATH=/usr/sbin:/usr/bin:/sbin:/bin','PATH='+join(d,'bin')+':/usr/sbin:/usr/bin:/sbin:/bin'));
   copyFileSync(new URL('./encode.uc',import.meta.url),join(dir,'encode.uc'));
   const files=['lab/snapshot/collect.sh','lab/network/collect.sh','lab/network/listeners.sh'];
   const put=(n,x)=>writeFileSync(join(d,files[n]),"printf '%s\\n' '"+JSON.stringify(x)+"'\n");
   for(const [n,x] of [base,passive,listeners].entries())put(n,x);
   const run=(...args)=>spawnSync('/bin/sh',[join(dir,'collect.sh'),...args],{encoding:'utf8',timeout:75000});
   assert.equal(run().status,2);
   let r=run('--network');assert.equal(r.status,0,r.stderr);
   const expected={...base,v:3,network:{...passive,dns_listener:listeners.dns_listener,proxy_listener:listeners.proxy_listener}};
   assert.deepEqual(JSON.parse(r.stdout),expected);
   assert.ok(Buffer.byteLength(r.stdout.trim())<=2048);
   console.log('rr_v3_max_fixture_bytes',Buffer.byteLength(r.stdout.trim()));
   const gate=join(d,'lab/luci/cache-policy.sh'), pf=join(d,'lab/network/probe.sh'),hit=join(d,'probed');
   const setPolicy=(body)=>writeFileSync(gate,'rr_active_probe_enabled() { '+body+'; }\n');
   const probeBody=(x)=>writeFileSync(pf,`[ "$1" = --probe ] || exit 2
printf x >>'${hit}'
printf '%s\n' '${JSON.stringify(x)}'
`);
   probeBody(probe);
   setPolicy('return 1');
   r=run('--network','--active-local');assert.equal(r.status,0);assert.deepEqual(JSON.parse(r.stdout),expected);
   assert.throws(()=>readFileSync(hit),{code:'ENOENT'});
   setPolicy('return 0');
   r=run('--network');assert.equal(r.status,0);assert.deepEqual(JSON.parse(r.stdout),expected);
   assert.throws(()=>readFileSync(hit),{code:'ENOENT'});
   r=run('--network','--active-local');assert.equal(r.status,0);assert.equal(readFileSync(hit,'utf8'),'x');
   assert.deepEqual(JSON.parse(r.stdout).network,{...expected.network,v:2,dns:'resolved',internet:'tls_failure'});
   assert.ok(Buffer.byteLength(r.stdout.trim())<=2048);
   const report=summarize([{minute:12000,payload:JSON.stringify(expected)},{minute:12001,payload:r.stdout.trim()}],12002,'hour');
   assert.equal(report.states.dns_a.not_tested,1);
   assert.equal(report.states.dns_a.resolved,1);
   assert.equal(report.states.https.tls_failure,1);
   assert.equal(report.consecutive_state_changes.https,0);
   setPolicy(`[ ! -e '${hit}' ]`);
   rmSync(hit);r=run('--network','--active-local');assert.equal(r.status,0);
   assert.equal(readFileSync(hit,'utf8'),'x');assert.deepEqual(JSON.parse(r.stdout),expected);
   setPolicy('return 0');probeBody({...probe,raw:'SECRET_FIXTURE'});
   r=run('--network','--active-local');assert.equal(r.status,0);assert.deepEqual(JSON.parse(r.stdout),expected);
   assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   put(1,{...passive,dns:'resolved',raw:'SECRET_FIXTURE'});
   r=run('--network');assert.equal(r.status,0);
   assert.deepEqual(JSON.parse(r.stdout).network,{...expected.network,wan:'unknown',wan6:'unknown',tailscale_backend:'unknown'});
   assert.ok(!r.stdout.includes('SECRET_FIXTURE'));
   put(2,{...listeners,raw:'SECRET_FIXTURE'});
   r=run('--network');assert.equal(r.status,0);assert.equal(JSON.parse(r.stdout).network,null);
   put(0,{...base,raw:'SECRET_FIXTURE'});
   r=run('--network');assert.equal(r.status,3);assert.equal(r.stdout,'');
 }finally{rmSync(d,{recursive:true,force:true});}
});
