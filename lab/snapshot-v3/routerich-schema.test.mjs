import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,rmSync,mkdirSync,chmodSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {valid,handler} from '../cloud/receiver.mjs';
import {summarize} from '../cloud/report.mjs';
import {R6_PACKAGE_NAMES} from '../../src/inventory.mjs';

const shell=process.env.RR_UCODE;
assert.ok(shell);
const paths=['../snapshot/encode.uc','./encode.uc','../luci/publish.uc','../luci/history-append.uc',
 '../luci/root/usr/share/rpcd/ucode/rr.diagnostics'].map(n=>new URL(n,import.meta.url));
const i={v:2,manager:'opkg',packages:Object.fromEntries(R6_PACKAGE_NAMES.map(p=>[p,{state:'installed',version:'9'.repeat(18)}]))};
const s={v:2,services:Object.fromEntries(['podkop','sing-box','tailscale','dnsmasq','zeroblock','zapret2','xray'].map(p=>[p,'not_registered']))};
const t={v:1,uptime_s:4294967295,mem_total_kib:16777216,mem_available_kib:16777216,load1_milli:1000000};
const p={v:1,wan:'invalid_reply',wan6:'not_visible',tailscale_backend:'needs_approval',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'};
const l={v:1,dns_listener:'not_observed',proxy_listener:'not_observed'};
const a={v:1,dns_a:'server_failure',https:'connect_failure'};
const invoke=(script,args=[],input=undefined)=>spawnSync(shell,[script,...args],{encoding:'utf8',input,timeout:3000});
function good(r){assert.equal(r.status,0,r.stderr);return JSON.parse(r.stdout);}
test('r6 worst permitted output, publish and history, LuCI, receiver and report; wire cap unchanged',async()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-r6-schema-'));
 try{
   const put=(n,x)=>{const f=join(d,n);writeFileSync(f,JSON.stringify(x));return f;};
   const base=good(invoke(paths[0].pathname,[put('telemetry',t),put('apk',i),put('service',s)]));
   const r=invoke(paths[1].pathname,[put('base',base),put('passive',p),put('listeners',l),put('active',a)]);
   const snapshot=good(r);
   assert.ok(Buffer.byteLength(r.stdout)<=2049 && valid(snapshot));
   assert.ok(snapshot.network.wan6==='not_visible');
   const raw=r.stdout.trim();
   assert.deepEqual(good(invoke(paths[2].pathname,[],raw)),snapshot);
   const distro=join(d,'rr-view');mkdirSync(distro,{mode:0o700});
   const historyFile=join(distro,'history.json');
   const history=join(d,'history.uc');
   writeFileSync(history,readFileSync(paths[3],'utf8').replace('/tmp/rr-diagnostics-view/history.json',historyFile).replace('s.uid!==0','s.uid!=='+process.getuid()));
   const old={...snapshot,inventory:null,services:null};
   writeFileSync(historyFile,JSON.stringify({v:1,samples:Array.from({length:60},_=>({observed_wall_s:123,snapshot:old}))}),{mode:0o600});
   const rows=good(invoke(history,[],raw));
   assert.equal(rows.samples.length,60);
   assert.deepEqual(rows.samples[59].snapshot,snapshot);
   const dir=join(d,'policy');mkdirSync(dir,{mode:0o750});chmodSync(dir,0o750);
   writeFileSync(join(dir,'v3-enabled'),'1\n',{mode:0o640});
   const source=readFileSync(paths[4],'utf8');
   const uc=join(d,'lu-test.uc');
   writeFileSync(uc,source.replace("const owner=0;",'const owner='+process.getuid()+';')
     .replace('/tmp/rr-diagnostics-view',distro).replace('/etc/rr-diagnostics',dir)
     .replaceAll("parent.uid!==0","parent.uid!=="+process.getuid()).replaceAll("lstat('/tmp')","lstat("+JSON.stringify(d)+")")
     .replace('&&d.gid>0','&&d.gid>=0')
     .replace("return {'rr.diagnostics':methods};", "print(sprintf('%J',{status:getStatus(),history:getHistory()}));"));
   writeFileSync(join(distro,'snapshot.json'),raw+'\n',{mode:0o600});
   writeFileSync(historyFile,JSON.stringify({v:1,samples:Array.from({length:60},_=>({observed_wall_s:123,snapshot}))}));
   const lu=good(invoke(uc));
   assert.deepEqual(lu.status.inventory.packages['apk-mbedtls'],{state:'installed'});
   assert.equal(lu.history.samples.length,60);
   assert.equal(lu.history.samples[0].wan6,'not_visible');
   assert.equal(lu.history.samples[0].xray,'not_registered');
   assert.equal(lu.history.samples[0].sing_box_rr,'installed');
   assert.equal(JSON.stringify(lu).includes('999999999999999999'),false);
   const auth='a'.repeat(64),minute=20000;
   let saved=null;
   const env={RR_V3_ENABLED:'1',RR_V3_TOKEN:auth,DB:{prepare:()=>({bind:(_,m,p)=>({run:()=>{saved={minute:m,payload:p};return {success:true,meta:{changes:1}};}})})}};
   const receiver=handler((x,y)=>x.every((v,n)=>v===y[n]),()=>minute*60000);
   const send=x=>receiver.fetch(new Request('https://rr.invalid/v3/telemetry',{method:'POST',headers:{authorization:'Bearer '+auth,'content-type':'application/json'},body:x}),env);
   assert.equal((await send(raw)).status,200);
   const v7={...snapshot,services:{v:3,observed:31,services:Object.fromEntries(Object.keys(s.services).map(k=>[k,'unknown']))},
     network:{...snapshot.network,wan:'object_visible',wan6:'timed_out'}};
   const wire=JSON.stringify(v7);
   assert.deepEqual(good(invoke(paths[2].pathname,[],wire)),v7);
   assert.ok(Buffer.byteLength(wire)<2048);
   assert.equal((await send(wire)).status,200);
   assert.equal(summarize([saved],minute+1,'hour').states.proc_tailscaled.observed,1);
   assert.equal((await send(JSON.stringify({...v7,services:{...v7.services,observed:32}}))).status,400);
   assert.equal((await send(raw)).status,200);
   const after={...snapshot,services:{...s,services:{...s.services,xray:'denied'}}};
   const result=summarize([saved,{minute:minute+1,payload:JSON.stringify(after)}],minute+2,'hour');
   assert.equal(result.states.apk_mbedtls.installed,2);
   assert.equal(result.states.xray.denied,1);
   assert.equal(result.consecutive_state_changes.xray,0);
   const contaminated={...snapshot,services:{...s,services:{...s.services,raw:'SECRET_FIXTURE'}}};
   assert.equal((await send(JSON.stringify(contaminated))).status,400);
   assert.equal(invoke(paths[2].pathname,[],JSON.stringify(contaminated)).status,3);
   console.log('r6 complete upper-bound wire fixture: '+Buffer.byteLength(raw)+' B; projected LuCI history: '+Buffer.byteLength(JSON.stringify(lu.history))+' B');
 }finally{rmSync(d,{recursive:true,force:true});}
});
