import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtempSync,writeFileSync,readFileSync,mkdirSync,chmodSync,utimesSync,symlinkSync,unlinkSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
const base=new URL('./root/',import.meta.url);
const read=p=>readFileSync(new URL(p,base),'utf8');
const rpc=read('usr/share/rpcd/ucode/rr.diagnostics');
const view=read('www/luci-static/resources/view/status/rr-diagnostics.js');
const acl=JSON.parse(read('usr/share/rpcd/acl.d/luci-app-rr-diagnostics.json'));
const menu=JSON.parse(read('usr/share/luci/menu.d/luci-app-rr-diagnostics.json'));
const snapshot={v:3,telemetry:{v:1,uptime_s:123,mem_total_kib:524288,mem_available_kib:250000,load1_milli:250},inventory:null,services:null,network:{v:1,wan:'up',wan6:'unknown',tailscale_backend:'running',dns_listener:'tcp_udp',proxy_listener:'tcp_only',dns:'not_tested',internet:'not_tested',tailnet_peer:'not_tested',client_vpn:'not_tested'}};
test('real ucode read-only cache method rejects stale, malformed, symlink, permissions and invalid active claims',()=>{
 const d=mkdtempSync(join(tmpdir(),'rr-luci-'));
 try{
   const cache=join(d,'cache');mkdirSync(cache,{mode:0o700});
   const file=join(cache,'snapshot.json'),script=join(d,'test.uc');
   // Fixture path/UID only; actual parser, stat checks and method body unchanged.
   writeFileSync(script,rpc.replace("const directory='/tmp/rr-diagnostics-view';","const directory="+JSON.stringify(cache)+";").replace("const owner=0;","const owner="+process.getuid()+";")
     .replace("const parent=lstat('/tmp');","const parent=lstat("+JSON.stringify(d)+");")
     .replace('parent.uid!==0','parent.uid!==owner').replace("return {'rr.diagnostics':methods};","printf('%J\\n',methods.status.call({}));"));
   const run=()=>{const r=spawnSync(process.env.RR_UCODE,[script],{encoding:'utf8',timeout:3000});assert.equal(r.status,0,r.stderr);return JSON.parse(r.stdout);};
   function put(x){writeFileSync(file,typeof x==='string'?x:JSON.stringify(x),{mode:0o600});chmodSync(file,0o600);}
   assert.deepEqual(run(),{state:'unavailable'});
   put(snapshot);let r=run();assert.equal(r.state,'fresh');assert.deepEqual(r.network,snapshot.network);assert.equal(r.telemetry.uptime_s,123);assert.ok(r.age_s<=180);assert.equal(Object.hasOwn(r,'inventory'),false);
   const old=new Date(Date.now()-181000);utimesSync(file,old,old);assert.deepEqual(run(),{state:'stale'});
   put({...snapshot,network:{...snapshot.network,dns:'resolved'}});assert.deepEqual(run(),{state:'unavailable'});
   const active={...snapshot.network,v:2,dns:'resolved',internet:'http_response'};
   put({...snapshot,network:active});assert.deepEqual(run().network,active);
   put({...snapshot,network:{...active,tailnet_peer:'up'}});assert.deepEqual(run(),{state:'unavailable'});
   put({...snapshot,raw:'SECRET_FIXTURE'});assert.deepEqual(run(),{state:'unavailable'});
   put('x'.repeat(2050));assert.deepEqual(run(),{state:'unavailable'});
   put(snapshot);chmodSync(file,0o644);assert.deepEqual(run(),{state:'unavailable'});
   unlinkSync(file);const target=join(d,'outside');writeFileSync(target,JSON.stringify(snapshot),{mode:0o600});symlinkSync(target,file);assert.deepEqual(run(),{state:'unavailable'});
 }finally{rmSync(d,{recursive:true,force:true});}
});
test('LuCI declares exactly two read-only methods, renders safe text and no save/apply',async()=>{
 assert.deepEqual(acl,{'luci-app-rr-diagnostics':{description:'Read sanitized local diagnostics only',read:{ubus:{'rr.diagnostics':['status','history']}}}});
 assert.deepEqual(menu['admin/status/rr-diagnostics'].depends,{acl:['luci-app-rr-diagnostics']});
 let calls=0;
 const rpcMock={declare(d){assert.equal(d.object,'rr.diagnostics');assert.ok(['status','history'].includes(d.method));return ()=>{calls++;return Promise.reject(new Error('SECRET_FIXTURE'));};}};
 const ui=new Function('view','rpc','E','_',view)({extend:x=>x},rpcMock,(tag,attrs,children)=>({tag,attrs,children}),x=>x);
 assert.equal(ui.handleSave,null);assert.equal(ui.handleSaveApply,null);assert.equal(ui.handleReset,null);
 assert.deepEqual(await ui.load(),[{},{}]);assert.equal(calls,2);
 for(const d of [{state:'stale'}, {state:'fresh',age_s:181}, {state:'fresh',age_s:0,telemetry:{uptime_s:'SECRET_FIXTURE'},network:{wan:'<img src=x onerror=SECRET_FIXTURE>'}}]){
   const output=JSON.stringify(ui.render([d,{}]));assert.ok(!output.includes('SECRET_FIXTURE'));assert.ok(!output.includes('onerror'));
 }
 assert.ok(JSON.stringify(ui.render([{state:'fresh',age_s:0,...snapshot},{}])).includes('Router diagnostics'));
});

test('local history remains visible when fresh snapshot is unavailable; renders only allowed values',()=>{
 const ui=new Function('view','rpc','E','_',view)({extend:x=>x},{declare:()=>()=>Promise.resolve({})},(tag,attrs,children)=>({tag,attrs,children}),x=>x);
 const row={observed_wall_s:1700000000,uptime_s:123,mem_available_kib:1234,load1_milli:250,wan:'down',podkop:'stopped',sing_box:'unknown',tailscale:'SECRET_FIXTURE',dns_listener:'not_observed',proxy_listener:'unknown',dns:'resolved',internet:'tls_failure',raw:'SECRET_FIXTURE'};
 const result=JSON.stringify(ui.render([{state:'stale'},{state:'available',clock:'unverified',samples:[row]}]));
 assert.ok(result.includes('Local history'));assert.ok(result.includes('Down'));assert.ok(result.includes('Stopped'));assert.ok(result.includes('Resolved'));assert.ok(result.includes('TLS verification or negotiation failed'));assert.ok(!result.includes('SECRET_FIXTURE'));
});
